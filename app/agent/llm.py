"""
大模型初始化模块（支持分层模型路由）

负责从 .env 中读取模型配置，创建项目统一复用的分层模型实例：
- fast_model     (LLM_QWEN_TURBO，默认 qwen-turbo)：用于简单单源事实查询，降本提速
- standard_model (LLM_QWEN_PLUS，默认 qwen-plus)：用于常规分析、单源深度总结或附件解读
- complex_model  (LLM_QWEN_MAX，默认 qwen-max)：用于跨多源综合研报与长文档生成

向后兼容说明：
保留模块级 `model` 导出（指向 complex_model），未配置轻量模型时会自动回退到主模型，
避免非通义千问兼容接口在未显式配置 turbo/plus 时报错。
"""

from __future__ import annotations

import os
from typing import Any

from dotenv import find_dotenv, load_dotenv
from langchain.chat_models import init_chat_model

# find_dotenv 会从当前目录向上查找 .env，适合脚本和 Web 服务从不同入口启动的场景
load_dotenv(find_dotenv())


def _resolve_tier_model_name(env_key: str, qwen_default: str, fallback: str) -> str:
    """
    解析指定档位的模型名称。

    1. 若 .env 中显式配置了对应环境变量（如 LLM_QWEN_TURBO），直接使用；
    2. 否则若主模型属于 Qwen 系列，自动匹配同系列轻量/标准型号；
    3. 否则安全回退到主模型名，兼容其他 OpenAI 协议供应商。
    """
    explicit = (os.getenv(env_key) or "").strip()
    if explicit:
        return explicit
    if fallback.lower().startswith("qwen"):
        return qwen_default
    return fallback


def _build_chat_model(model_name: str) -> Any:
    """统一通过 OpenAI 兼容协议初始化聊天模型。"""
    return init_chat_model(
        model=model_name,
        model_provider="openai",
    )


COMPLEX_MODEL_NAME = (os.getenv("LLM_QWEN_MAX") or "qwen-max").strip()
STANDARD_MODEL_NAME = _resolve_tier_model_name(
    "LLM_QWEN_PLUS", "qwen-plus", COMPLEX_MODEL_NAME
)
FAST_MODEL_NAME = _resolve_tier_model_name(
    "LLM_QWEN_TURBO", "qwen-turbo", COMPLEX_MODEL_NAME
)

# 避免同名模型重复实例化，复用同一对象
_model_cache: dict[str, Any] = {}


def _get_cached_model(model_name: str) -> Any:
    if model_name not in _model_cache:
        _model_cache[model_name] = _build_chat_model(model_name)
    return _model_cache[model_name]


complex_model = _get_cached_model(COMPLEX_MODEL_NAME)
standard_model = _get_cached_model(STANDARD_MODEL_NAME)
fast_model = _get_cached_model(FAST_MODEL_NAME)

# 保持向后兼容：主智能体默认模型及其他引用 `from app.agent.llm import model` 的模块继续可用
model = complex_model

MODEL_NAMES = {
    "fast": FAST_MODEL_NAME,
    "standard": STANDARD_MODEL_NAME,
    "complex": COMPLEX_MODEL_NAME,
}
