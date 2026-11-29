"""
DeepAgents 0.7.x / LangChain 1.4+ 中间件治理模块

提供两个生产级自定义中间件，与 LangChain 内置的 TodoListMiddleware 配合使用：
1. ModelRouterMiddleware：根据任务复杂度与多源协同需求，在每次模型调用前动态路由模型档位
   - 简单单源查询 -> fast_model (qwen-turbo)，降本提速
   - 常规分析/单源总结/附件解读 -> standard_model (qwen-plus)
   - 跨多源综合研报/文件交付 -> complex_model (qwen-max)
2. StopRepeatedToolErrorsMiddleware：工具错误熔断护栏
   - 同时识别“工具抛异常”和“工具返回错误字符串（如 SQL 报错、文件不存在）”
   - 同一调用（相同工具+参数）重复失败或同一工具连续失败达阈值时，直接短路返回止损提示，
     防止模型因参数反复填错陷入死循环烧光 Token。
"""

from __future__ import annotations

import json
import re
from collections import defaultdict
from typing import Any, Awaitable, Callable

from langchain.agents.middleware import AgentMiddleware
from langchain_core.messages import BaseMessage, HumanMessage, ToolMessage

from app.api.context import get_thread_context
from app.api.monitor import monitor

# 用于从用户消息中剔除 run_deep_agent 注入的【工作环境指令】后缀，
# 避免指令文本里的“文件”“read_file_content”等字眼误触发复杂档位路由
_ENV_INSTRUCTION_MARKER = "【工作环境指令】"
_UPLOADED_FILE_MARKER = "[已上传文件]"

# 复杂交付意图关键词（文档生成、跨源研报等）
_DELIVERY_KEYWORDS = (
    "markdown",
    ".md",
    "pdf",
    "研究报告",
    "研报",
    "分析报告",
    "生成报告",
    "生成文档",
    "生成文件",
    "导出",
    "白皮书",
    "深度调研",
    "综合报告",
)

# 常规分析意图关键词（需要较强归纳/推理，但不一定跨三源）
_ANALYSIS_KEYWORDS = (
    "分析",
    "总结",
    "对比",
    "比较",
    "梳理",
    "建议",
    "策略",
    "规划",
    "趋势",
    "统计",
    "排名",
    "汇总",
    "评估",
    "路线图",
)

# 三类数据源 + 附件线索，用于判断是否触发跨多源协同
_SOURCE_SIGNAL_GROUPS = (
    ("网络", "联网", "公开资料", "互联网", "搜索", "新闻", "政策", "网页", "外部资料", "tavily"),
    ("数据库", "mysql", "sql", "库存", "销量", "销售", "药品", "批次", "仓库", "数据表"),
    ("知识库", "chroma", "白皮书", "内部文档", "内部资料", "研报", "私有文档"),
    ("上传", "附件", "这份文件", "我的文件", "我的文档"),
)

# 业务工具在捕获异常后常返回中文错误提示而非直接抛错，这里统一识别
_SOFT_ERROR_PATTERNS = (
    "错误：",
    "错误:",
    "查询出现异常：",
    "查询出现异常:",
    "转换失败",
    "读取文件出错",
    "读取 excel 失败",
    "检索知识库",
    "失败，错误原因",
    "异常信息:",
    "异常信息：",
    "未找到名称为",
    "不存在",
    "traceback (most recent call last)",
)


def _extract_text(content: Any) -> str:
    """将 LangChain 消息的 str / list[dict] 内容统一提取为纯文本。"""
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        parts: list[str] = []
        for block in content:
            if isinstance(block, str):
                parts.append(block)
            elif isinstance(block, dict) and isinstance(block.get("text"), str):
                parts.append(block["text"])
        return "\n".join(parts)
    return str(content or "")


def _get_latest_user_prompt(messages: list[Any]) -> tuple[str, bool]:
    """
    提取最近一条用户原始问题，并检测是否携带已上传附件标记。

    :return: (剔除工作环境指令后的纯用户提问, 是否存在已上传附件)
    """
    for msg in reversed(messages):
        is_user = isinstance(msg, HumanMessage) or (
            isinstance(msg, dict) and msg.get("role") == "user"
        ) or getattr(msg, "type", None) == "human"
        if not is_user:
            continue

        raw_content = (
            msg.get("content", "") if isinstance(msg, dict) else getattr(msg, "content", "")
        )
        full_text = _extract_text(raw_content)
        has_uploads = _UPLOADED_FILE_MARKER in full_text
        clean_text = full_text.split(_ENV_INSTRUCTION_MARKER, 1)[0].strip()
        return clean_text, has_uploads

    return "", False


def classify_task_tier(messages: list[Any]) -> tuple[str, str]:
    """
    根据最新用户提问与当前对话轮次判断模型路由档位。

    :return: (tier, reason)，tier 取值为 "fast" | "standard" | "complex"
    """
    user_text, has_uploads = _get_latest_user_prompt(messages)
    lowered = user_text.lower()

    # 1. 明确要求交付 Markdown / PDF / 完整研报 -> 复杂档位（qwen-max）
    if any(keyword in lowered for keyword in _DELIVERY_KEYWORDS):
        return "complex", "检测到报告或文档交付任务"

    # 2. 命中多个信息源（例如同时涉及数据库 + 知识库 + 网络搜索）-> 复杂档位（qwen-max）
    matched_sources = sum(
        1
        for group in _SOURCE_SIGNAL_GROUPS
        if any(keyword in lowered for keyword in group)
    )
    if matched_sources >= 2:
        return "complex", f"检测到跨多源协同检索（命中 {matched_sources} 类信息源）"

    # 3. 结合多轮工具上下文进入深度汇总阶段 -> 自动升级到 complex / standard
    tool_message_count = sum(
        1
        for msg in messages
        if isinstance(msg, ToolMessage) or getattr(msg, "type", None) == "tool"
    )
    if tool_message_count >= 4:
        return "complex", f"多轮工具汇总阶段（已累计 {tool_message_count} 条工具结果）"

    # 4. 上传附件解读、长问题或分析总结类需求 -> 标准档位（qwen-plus）
    if has_uploads:
        return "standard", "检测到会话上传附件解读任务"
    if len(user_text) >= 90 or any(keyword in lowered for keyword in _ANALYSIS_KEYWORDS):
        return "standard", "检测到结构化分析与总结类任务"

    # 5. 其余单源事实查询、简短问答 -> 轻量高速档位（qwen-turbo）
    return "fast", "简单单源查询任务"


class ModelRouterMiddleware(AgentMiddleware):
    """
    分层模型路由中间件（支持同步 wrap_model_call 与异步 awrap_model_call）。

    根据任务复杂度在 fast / standard / complex 三档模型之间动态切换，
    在简单查询场景自动降级到 qwen-turbo 降本提速，在跨多源综合研报场景
    自动升级到 qwen-plus / qwen-max 保障推理与写作质量。
    """

    def __init__(
        self,
        fast_model: Any,
        standard_model: Any,
        complex_model: Any,
        model_names: dict[str, str] | None = None,
    ) -> None:
        super().__init__()
        self._models = {
            "fast": fast_model,
            "standard": standard_model,
            "complex": complex_model,
        }
        self._model_names = model_names or {
            "fast": "qwen-turbo",
            "standard": "qwen-plus",
            "complex": "qwen-max",
        }
        # 记录每个会话最近一次上报的路由档位，避免同一轮内每次模型调用重复刷屏
        self._last_reported_tier: dict[str, str] = {}

    def _select_model_request(self, request: Any) -> Any:
        messages = getattr(request, "messages", None)
        if not messages:
            state = getattr(request, "state", None)
            if isinstance(state, dict):
                messages = state.get("messages", [])
            else:
                messages = []

        tier, reason = classify_task_tier(list(messages))
        target_model = self._models[tier]
        model_label = self._model_names.get(tier, tier)

        thread_key = get_thread_context() or "default"
        if self._last_reported_tier.get(thread_key) != tier:
            self._last_reported_tier[thread_key] = tier
            monitor._emit(
                "model_route",
                f"模型路由已切换至 {model_label}（{reason}）",
                {"tier": tier, "model": model_label, "reason": reason},
            )

        return request.override(model=target_model)

    def clear_thread(self, thread_id: str) -> None:
        """在会话新一轮任务开始时清理路由缓存，便于前端清晰展示本轮路由决策。"""
        self._last_reported_tier.pop(thread_id, None)

    def wrap_model_call(
        self,
        request: Any,
        handler: Callable[[Any], Any],
    ) -> Any:
        routed_request = self._select_model_request(request)
        return handler(routed_request)

    async def awrap_model_call(
        self,
        request: Any,
        handler: Callable[[Any], Awaitable[Any]],
    ) -> Any:
        routed_request = self._select_model_request(request)
        return await handler(routed_request)


def _normalize_call_signature(tool_name: str, args: Any) -> str:
    """将工具名与参数序列化为稳定的去重签名，用于识别重复参数错误调用。"""
    try:
        serialized_args = json.dumps(args, ensure_ascii=False, sort_keys=True, default=str)
    except Exception:
        serialized_args = str(args)
    compact = re.sub(r"\s+", " ", serialized_args).strip()
    return f"{tool_name}::{compact}"


def _detect_tool_error(result: Any) -> str | None:
    """
    判断工具返回结果是否代表失败。

    兼容两类错误：
    1. LangChain ToolMessage 明确标注 status == "error"
    2. 本项目工具捕获异常后返回的中文错误提示字符串
    """
    if isinstance(result, ToolMessage):
        if getattr(result, "status", None) == "error":
            return _extract_text(result.content)[:200]
        text = _extract_text(result.content).strip()
    elif isinstance(result, BaseMessage):
        text = _extract_text(result.content).strip()
    else:
        text = str(result or "").strip()

    lowered = text.lower()
    for pattern in _SOFT_ERROR_PATTERNS:
        if pattern in lowered:
            # 排除“成功”类正常回复中偶然提到“不存在”的情况
            if pattern == "不存在" and not any(
                prefix in lowered[:40] for prefix in ("错误", "文件", "目录", "未找到", "失败")
            ):
                continue
            return text[:200]

    return None


class StopRepeatedToolErrorsMiddleware(AgentMiddleware):
    """
    工具重复报错熔断护栏中间件（支持同步 wrap_tool_call 与异步 awrap_tool_call）。

    核心防呆策略：
    - 相同调用（相同工具名 + 相同参数）累计失败达到 `max_same_call_errors` 次，立即熔断；
    - 同一个工具连续失败达到 `max_tool_error_streak` 次（即便微调参数仍持续报错），立即熔断；
    - 一旦该工具成功返回正常结果，自动清零连续失败计数，不影响后续正常使用。
    """

    def __init__(
        self,
        max_same_call_errors: int = 2,
        max_tool_error_streak: int = 3,
    ) -> None:
        super().__init__()
        self.max_same_call_errors = max(1, max_same_call_errors)
        self.max_tool_error_streak = max(1, max_tool_error_streak)
        # 按 thread_id 隔离错误计数，避免并发会话互相干扰
        self._same_call_errors: dict[str, dict[str, int]] = defaultdict(dict)
        self._tool_streaks: dict[str, dict[str, int]] = defaultdict(dict)

    def clear_thread(self, thread_id: str) -> None:
        """新任务开始时重置当前会话的工具错误状态。"""
        self._same_call_errors.pop(thread_id, None)
        self._tool_streaks.pop(thread_id, None)

    def _extract_call_meta(self, request: Any) -> tuple[str, str, Any, str]:
        tool_call = getattr(request, "tool_call", None) or {}
        tool_name = str(tool_call.get("name") or getattr(request, "name", "unknown_tool"))
        tool_call_id = str(tool_call.get("id") or "")
        args = tool_call.get("args", {})
        signature = _normalize_call_signature(tool_name, args)
        return tool_name, tool_call_id, args, signature

    def _check_circuit_breaker(
        self, thread_key: str, tool_name: str, tool_call_id: str, signature: str
    ) -> ToolMessage | None:
        same_count = self._same_call_errors[thread_key].get(signature, 0)
        streak_count = self._tool_streaks[thread_key].get(tool_name, 0)

        if (
            same_count >= self.max_same_call_errors
            or streak_count >= self.max_tool_error_streak
        ):
            reason = (
                f"工具 `{tool_name}` 相同参数已重复失败 {same_count} 次"
                if same_count >= self.max_same_call_errors
                else f"工具 `{tool_name}` 已连续失败 {streak_count} 次"
            )
            monitor._emit(
                "tool_guardrail",
                f"护栏已熔断重复报错工具调用：{reason}",
                {
                    "tool_name": tool_name,
                    "same_call_errors": same_count,
                    "tool_error_streak": streak_count,
                },
            )
            guardrail_message = (
                f"【工具调用护栏拦截】{reason}，已自动熔断本次重复调用以防止死循环消耗 Token。\n"
                "请立即停止使用相同或无效参数重试该工具，改为：\n"
                "1. 检查前置查询工具（如先查表结构、知识库列表或文件名）获取准确参数；\n"
                "2. 换用其他可用信息源；\n"
                "3. 若当前依赖服务或文件确实不可用，请基于已有信息直接整理答复，并向用户如实说明限制。"
            )
            return ToolMessage(
                content=guardrail_message,
                tool_call_id=tool_call_id,
                name=tool_name,
                status="error",
            )
        return None

    def _record_outcome(
        self, thread_key: str, tool_name: str, signature: str, error_summary: str | None
    ) -> None:
        if error_summary:
            self._same_call_errors[thread_key][signature] = (
                self._same_call_errors[thread_key].get(signature, 0) + 1
            )
            self._tool_streaks[thread_key][tool_name] = (
                self._tool_streaks[thread_key].get(tool_name, 0) + 1
            )
        else:
            # 只要本次工具执行成功，就清零该工具的连续失败计数与该签名计数
            self._tool_streaks[thread_key].pop(tool_name, None)
            self._same_call_errors[thread_key].pop(signature, None)

    def _build_exception_message(
        self,
        thread_key: str,
        tool_name: str,
        tool_call_id: str,
        signature: str,
        exc: Exception,
    ) -> ToolMessage:
        error_text = f"工具 `{tool_name}` 执行异常：{type(exc).__name__}: {exc}"
        self._record_outcome(thread_key, tool_name, signature, error_text)
        streak = self._tool_streaks[thread_key].get(tool_name, 1)
        remaining = max(0, self.max_tool_error_streak - streak)
        hint = (
            f"（该工具已连续失败 {streak} 次，剩余允许重试次数：{remaining}；请先修正参数后再试）"
            if remaining > 0
            else "（已达最大连续失败次数，再次重复调用将被护栏直接拦截，请更换方案或直接回复用户）"
        )
        return ToolMessage(
            content=f"{error_text}\n{hint}",
            tool_call_id=tool_call_id,
            name=tool_name,
            status="error",
        )

    def wrap_tool_call(
        self,
        request: Any,
        handler: Callable[[Any], Any],
    ) -> Any:
        thread_key = get_thread_context() or "default"
        tool_name, tool_call_id, _, signature = self._extract_call_meta(request)

        blocked = self._check_circuit_breaker(thread_key, tool_name, tool_call_id, signature)
        if blocked is not None:
            return blocked

        try:
            result = handler(request)
        except Exception as exc:
            return self._build_exception_message(
                thread_key, tool_name, tool_call_id, signature, exc
            )

        error_summary = _detect_tool_error(result)
        self._record_outcome(thread_key, tool_name, signature, error_summary)
        return result

    async def awrap_tool_call(
        self,
        request: Any,
        handler: Callable[[Any], Awaitable[Any]],
    ) -> Any:
        thread_key = get_thread_context() or "default"
        tool_name, tool_call_id, _, signature = self._extract_call_meta(request)

        blocked = self._check_circuit_breaker(thread_key, tool_name, tool_call_id, signature)
        if blocked is not None:
            return blocked

        try:
            result = await handler(request)
        except Exception as exc:
            return self._build_exception_message(
                thread_key, tool_name, tool_call_id, signature, exc
            )

        error_summary = _detect_tool_error(result)
        self._record_outcome(thread_key, tool_name, signature, error_summary)
        return result


# 供主智能体与各专家子智能体共用的工具错误熔断实例，便于按 thread_id 统一重置
stop_repeated_tool_errors = StopRepeatedToolErrorsMiddleware(
    max_same_call_errors=2,
    max_tool_error_streak=3,
)
