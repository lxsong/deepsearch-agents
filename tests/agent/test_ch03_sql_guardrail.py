# 保存为 test_ch03_sql_guardrail.py，在项目根目录执行: uv run python test_ch03_sql_guardrail.py
from types import SimpleNamespace

from app.agent.middlewares import stop_repeated_tool_errors
from app.api.context import reset_session_context, set_session_context, set_thread_context
from app.tools.db_tools import execute_sql_query


def main():
    tid = "test_ch03_sql_guardrail"
    s_token = set_session_context("./app/output/session_ch03_guardrail")
    t_token = set_thread_context(tid)
    stop_repeated_tool_errors.clear_thread(tid)

    # 模拟 LangChain 执行真实工具的 handler
    def real_sql_handler(req):
        return execute_sql_query.invoke(req.tool_call["args"])

    # 构造一条查不存在字段的错误 SQL（会返回中文软错误 "查询出现异常：..."）
    bad_req = SimpleNamespace(
        tool_call={
            "name": "execute_sql_query",
            "id": "call_bad_sql",
            "args": {"query": "SELECT non_exist_col FROM drugs LIMIT 1"},
        }
    )

    try:
        print("===== 阶段 1：连续用同一条错 SQL 调用 3 次 =====")
        for i in range(1, 4):
            res = stop_repeated_tool_errors.wrap_tool_call(bad_req, real_sql_handler)
            text = res.content if hasattr(res, "content") else str(res)
            print(f"[第 {i} 次] -> {text.splitlines()[0]}")
        assert hasattr(res, "status") and res.status == "error" and "工具调用护栏拦截" in res.content

        print("\n===== 阶段 2：改换不同错误 SQL 测试连续清零机制 =====")
        # 先重置，演示“报错 1 次 -> 修正后成功 -> 连续失败计数自动清零”
        stop_repeated_tool_errors.clear_thread(tid)
        stop_repeated_tool_errors.wrap_tool_call(bad_req, real_sql_handler)
        print("报错 1 次后 streak =", stop_repeated_tool_errors._tool_streaks[tid].get("execute_sql_query"))

        good_req = SimpleNamespace(
            tool_call={
                "name": "execute_sql_query",
                "id": "call_good_sql",
                "args": {"query": "SELECT generic_name FROM drugs LIMIT 1"},
            }
        )
        ok_res = stop_repeated_tool_errors.wrap_tool_call(good_req, real_sql_handler)
        print("修正后执行成功 ->", ok_res.replace("\n", " | "))
        print("成功后 streak =", stop_repeated_tool_errors._tool_streaks[tid].get("execute_sql_query", 0))
        assert stop_repeated_tool_errors._tool_streaks[tid].get("execute_sql_query", 0) == 0
        print("\nSQL 软错误识别、同参熔断与成功清零全链路验证通过！")
    finally:
        stop_repeated_tool_errors.clear_thread(tid)
        reset_session_context(s_token, t_token)


if __name__ == "__main__":
    main()