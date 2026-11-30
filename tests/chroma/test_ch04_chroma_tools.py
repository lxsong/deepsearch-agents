# 保存为 test_ch04_chroma_tools.py，在项目根目录执行: uv run python test_ch04_chroma_tools.py
from types import SimpleNamespace

from app.agent.middlewares import stop_repeated_tool_errors
from app.api.context import reset_session_context, set_session_context, set_thread_context
from app.tools.chroma_tools import (
    _match_collection_name,
    list_knowledge_bases,
    search_knowledge_base,
)


def main():
    print("===== 1. 列出本地 Chroma 可用知识库清单 =====")
    kb_list_text = list_knowledge_bases.invoke({})
    print(kb_list_text)
    assert "ecommerce_kb" in kb_list_text and "finance_kb" in kb_list_text

    print("\n===== 2. 验证集合名多写法容错匹配（不消耗 Embedding 额度）=====")
    for alias in ("ecommerce_kb", "电商行业知识库", "电商行业", "电商"):
        matched, _ = _match_collection_name(alias)
        print(f"   入参 '{alias}' -> 自动归一化为 '{matched}'")
        assert matched == "ecommerce_kb"

    print("\n===== 3. 执行一次真实语义召回（验证带来源文件名、页码和相关度）=====")
    recall = search_knowledge_base.invoke(
        {"kb_name": "电商", "query": "数字人电商直播核心策略", "top_k": 2}
    )
    print(recall[:500] + "\n...(省略后续片段)...")
    assert "来源:" in recall and "相关度:" in recall

    print("\n===== 4. 验证传错知识库名触发软错误熔断护栏 =====")
    tid = "test_ch04_kb_guardrail"
    st = set_session_context("./app/output/session_ch04_guardrail")
    tt = set_thread_context(tid)
    stop_repeated_tool_errors.clear_thread(tid)

    bad_req = SimpleNamespace(
        tool_call={
            "name": "search_knowledge_base",
            "id": "call_bad_kb",
            "args": {"kb_name": "hr_salary_kb", "query": "年终奖制度"},
        }
    )
    try:
        for i in range(1, 4):
            res = stop_repeated_tool_errors.wrap_tool_call(
                bad_req, lambda r: search_knowledge_base.invoke(r.tool_call["args"])
            )
            text = res.content if hasattr(res, "content") else str(res)
            print(f"   [第 {i} 次] -> {text.splitlines()[0]}")
        assert hasattr(res, "status") and res.status == "error" and "工具调用护栏拦截" in res.content
        print("\nChroma 工具召回、容错匹配与软错误熔断联动全部验证通过！")
    finally:
        stop_repeated_tool_errors.clear_thread(tid)
        reset_session_context(st, tt)


if __name__ == "__main__":
    main()