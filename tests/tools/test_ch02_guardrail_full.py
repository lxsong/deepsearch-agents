# 保存为 test_ch02_guardrail_full.py，在项目根目录执行: uv run python test_ch02_guardrail_full.py
from types import SimpleNamespace

from app.agent.middlewares import stop_repeated_tool_errors
from app.api.context import reset_session_context, set_session_context, set_thread_context


def make_req(call_id: str, args: dict):
    """构造与 LangChain AgentMiddleware 一致的 tool_call 请求对象"""
    return SimpleNamespace(
        tool_call={"name": "internet_search", "id": call_id, "args": args}
    )


def main():
    tid_a = "ch02_user_A"
    tid_b = "ch02_user_B"
    s_token = set_session_context("./app/output/session_guardrail")
    t_token = set_thread_context(tid_a)
    stop_repeated_tool_errors.clear_thread(tid_a)
    stop_repeated_tool_errors.clear_thread(tid_b)

    try:
        # =====================================================================
        # 场景 1：同参重复失败 2 次后熔断（验证 JSON 键顺序不同仍被归一化识别！）
        # =====================================================================
        print("=== 场景 1：相同参数（不同键顺序）重复失败 2 次 -> 第 3 次短路熔断 ===")
        api_hits = 0

        def always_timeout(_req):
            nonlocal api_hits
            api_hits += 1
            raise TimeoutError("Tavily API request timed out")

        r1 = stop_repeated_tool_errors.wrap_tool_call(
            make_req("c1", {"query": "AI电商", "topic": "news"}), always_timeout
        )
        # 注意第 2、3 次故意调换字典键顺序，验证 _normalize_call_signature 的 sort_keys=True
        r2 = stop_repeated_tool_errors.wrap_tool_call(
            make_req("c2", {"topic": "news", "query": "AI电商"}), always_timeout
        )
        r3 = stop_repeated_tool_errors.wrap_tool_call(
            make_req("c3", {"query": "AI电商", "topic": "news"}), always_timeout
        )
        print(f"   底层实际请求次数={api_hits} (期望=2) | 第3次返回: {r3.content.splitlines()[0]}")
        assert api_hits == 2 and "工具调用护栏拦截" in r3.content

        # =====================================================================
        # 场景 2：会话隔离验证（用户 A 已被熔断，用户 B 完全不受影响！）
        # =====================================================================
        print("\n=== 场景 2：并发会话隔离（切换至用户 B，正常调用不受 A 熔断影响）===")
        t_token_b = set_thread_context(tid_b)
        try:
            ok_b = stop_repeated_tool_errors.wrap_tool_call(
                make_req("cb1", {"query": "AI电商", "topic": "news"}),
                lambda _req: "搜索成功：返回 5 条结果",
            )
            print(f"   用户 B 调用结果: {ok_b}")
            assert ok_b == "搜索成功：返回 5 条结果"
        finally:
            reset_session_context(set_session_context("./app/output/session_guardrail"), t_token_b)

        # =====================================================================
        # 场景 3：每次换不同参数，但工具连续失败 3 次 -> 第 4 次触发连败熔断
        # =====================================================================
        print("\n=== 场景 3：微调关键词绕过同参检查，但连续失败 3 次 -> 第 4 次连败熔断 ===")
        stop_repeated_tool_errors.clear_thread(tid_a)
        streak_hits = 0

        def always_fail_key(_req):
            nonlocal streak_hits
            streak_hits += 1
            raise RuntimeError("401 Unauthorized: Invalid TAVILY_API_KEY")

        for idx in range(1, 5):
            res = stop_repeated_tool_errors.wrap_tool_call(
                make_req(f"s{idx}", {"query": f"换第{idx}个关键词"}), always_fail_key
            )
            print(f"   [第 {idx} 次] 穿透={streak_hits} | {res.content.splitlines()[0]}")
        assert streak_hits == 3 and "已连续失败 3 次" in res.content

        # =====================================================================
        # 场景 4：失败 2 次后成功 1 次 -> 连续失败计数自动清零！
        # =====================================================================
        print("\n=== 场景 4：偶发失败 2 次后成功 1 次 -> 自动清零计数 ===")
        stop_repeated_tool_errors.clear_thread(tid_a)
        stop_repeated_tool_errors.wrap_tool_call(make_req("k1", {"query": "q1"}), always_fail_key)
        stop_repeated_tool_errors.wrap_tool_call(make_req("k2", {"query": "q2"}), always_fail_key)
        print("   失败 2 次后当前 streak =", stop_repeated_tool_errors._tool_streaks[tid_a].get("internet_search"))

        stop_repeated_tool_errors.wrap_tool_call(
            make_req("k3", {"query": "q3"}), lambda _req: "搜索恢复正常"
        )
        streak_after_ok = stop_repeated_tool_errors._tool_streaks[tid_a].get("internet_search", 0)
        print("   成功 1 次后当前 streak =", streak_after_ok)
        assert streak_after_ok == 0

        print("\n四项防呆熔断规则（同参去重 / 会话隔离 / 连败熔断 / 成功清零）全部验证通过！")
    finally:
        stop_repeated_tool_errors.clear_thread(tid_a)
        stop_repeated_tool_errors.clear_thread(tid_b)
        reset_session_context(s_token, t_token)


if __name__ == "__main__":
    main()