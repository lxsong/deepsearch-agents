# 保存为 test_ch05_middlewares.py，在项目根目录执行: uv run python test_ch05_middlewares.py
import asyncio
from types import SimpleNamespace
from langchain_core.messages import HumanMessage, ToolMessage

from app.agent.llm import MODEL_NAMES, complex_model, fast_model, standard_model
from app.agent.middlewares import ModelRouterMiddleware, classify_task_tier
from app.api.context import reset_session_context, set_session_context, set_thread_context

ENV_SUFFIX = """
【工作环境指令】
工作目录: output/session_demo
规则：1. 新生成文件必须保存到工作目录 2. 使用 read_file_content 读取附件
"""


async def main():
    print("===== 1. 验证 classify_task_tier 五级决策漏斗 =====")
    cases = [
        ("你好，数据库里有哪些表？" + ENV_SUFFIX, [], "fast"),
        ("请对比分析华北区和华东区的销售趋势" + ENV_SUFFIX, [], "standard"),
        ("请总结我上传的材料\n【工作环境指令】\n[已上传文件]\n- 提纲.txt", [], "standard"),
        ("请结合数据库销量和知识库白皮书做调研" + ENV_SUFFIX, [], "complex"),
        ("查一下机器人新闻并生成 Markdown 报告" + ENV_SUFFIX, [], "complex"),
        ("继续回答上一个问题" + ENV_SUFFIX, [ToolMessage(content="ok", tool_call_id=str(i)) for i in range(4)], "complex"),
    ]

    for user_text, extra_msgs, expected_tier in cases:
        msgs = [HumanMessage(content=user_text), *extra_msgs]
        tier, reason = classify_task_tier(msgs)
        preview = user_text.split("【工作环境指令】")[0].strip()
        print(f"   提问: {preview:<24} -> 档位: {tier:<8} ({MODEL_NAMES[tier]}) | 原因: {reason}")
        assert tier == expected_tier, f"期望 {expected_tier}，实际 {tier}"

    print("\n===== 2. 验证 ModelRouterMiddleware 异步拦截与 request.override =====")
    router = ModelRouterMiddleware(fast_model, standard_model, complex_model, MODEL_NAMES)
    tid = "test_ch05_router"
    st = set_session_context("./app/output/session_router")
    tt = set_thread_context(tid)

    class FakeRequest:
        def __init__(self, messages, model=None):
            self.messages = messages
            self.model = model

        def override(self, model):
            return FakeRequest(self.messages, model=model)

    async def fake_handler(routed_req):
        return routed_req.model

    try:
        req_fast = FakeRequest([HumanMessage(content="数据库有几张表？" + ENV_SUFFIX)])
        chosen = await router.awrap_model_call(req_fast, fake_handler)
        assert chosen is fast_model, "简单查询应动态切换为 fast_model！"

        req_max = FakeRequest([HumanMessage(content="写一份行业研报并导出 PDF" + ENV_SUFFIX)])
        chosen_max = await router.awrap_model_call(req_max, fake_handler)
        assert chosen_max is complex_model, "PDF 交付任务应动态升级为 complex_model！"
        print("   -> 异步模型动态切换与路由事件去重上报验证通过！")
    finally:
        router.clear_thread(tid)
        reset_session_context(st, tt)


if __name__ == "__main__":
    asyncio.run(main())