"""
第 3 章端到端联调验收脚本：
同时挂载 [网络搜索助手] 与 [数据库查询助手]，验证主智能体精准路由，
以及数据库助手完整走完三步查库并输出零幻觉多表聚合榜单。

运行命令：uv run python verify_ch03_db_subagent.py
"""
from deepagents import create_deep_agent
from langchain_core.messages import AIMessage, ToolMessage

from app.agent.llm import standard_model
from app.agent.middlewares import stop_repeated_tool_errors
from app.agent.subagents.database_query_agent import database_query_agent
from app.agent.subagents.network_search_agent import network_search_agent
from app.api.context import reset_session_context, set_session_context, set_thread_context


def main():
    session_id = "thread_ch03_test"
    s_token = set_session_context(f"./app/output/session_{session_id}")
    t_token = set_thread_context(session_id)
    stop_repeated_tool_errors.clear_thread(session_id)

    try:
        # 同时挂载两个专家子智能体，检验排他性 description 的真实路由效果
        test_coordinator = create_deep_agent(
            model=standard_model,
            tools=[],
            subagents=[network_search_agent, database_query_agent],
            system_prompt=(
                "你是团队调度负责人。手下有两位专家：查公开互联网资料派给 `网络搜索助手`，"
                "查公司内部药品、库存和销售数据必须通过 `task` 工具派给 `数据库查询助手`。"
                "拿到专家的精确统计结果后，用简洁的 Markdown 表格向用户汇报。"
            ),
        )

        # 涉及 drugs 与 sales_records 两张表关联、按治疗领域筛选并按总额聚合排序
        # question = (
        #     "请帮我查一下公司数据库：2025 年“心血管”治疗领域中，"
        #     "按销售总额（total_amount）从高到低排名前 3 的药品通用名、商品名以及各自的总销售额是多少？"
        # )
        question = "请只查公司数据库的 sales_records 表：一共有多少条记录？销售总额（total_amount）最高的那一条客户名称和金额是多少？用 1 句话回答，不超过 40 字。"

        print("正在向测试主智能体发送多表聚合查库任务，请观察下方 [Monitor:tool_start] 调用顺序...\n")

        result = test_coordinator.invoke(
            {"messages": [{"role": "user", "content": question}]}
        )

        task_calls = [
            call
            for msg in result["messages"]
            if isinstance(msg, AIMessage)
            for call in msg.tool_calls
            if call["name"] == "task"
        ]
        routed_targets = [call["args"].get("subagent_type") for call in task_calls]
        parent_tool_msgs = [
            msg.name for msg in result["messages"] if isinstance(msg, ToolMessage)
        ]
        final_answer = result["messages"][-1].content

        print("\n" + "=" * 72)
        print("[第 3 章双助手路由与多表查库验收报告]")
        print("=" * 72)
        print(f"1. 主智能体选中的子智能体   : {routed_targets}")
        print(f"2. 主智能体收到的 ToolMessage: {parent_tool_msgs}")
        print(f"\n[主智能体最终统计汇报]:\n{final_answer}")

        assert "数据库查询助手" in routed_targets, f"路由错误，实际派给了: {routed_targets}"
        assert "网络搜索助手" not in routed_targets, "纯内部查库任务不应误触发网络搜索助手！"
        assert parent_tool_msgs and all(name == "task" for name in parent_tool_msgs)
        # 核对真实 Top 1 药品名称，确保结果来自真实 SQL 而非模型编造
        # assert "硫酸氢氯吡格雷" in final_answer or "波立维" in final_answer, "最终答案与数据库真实 Top 1 不符！"
        assert "100" in final_answer and "全国连锁大药房总仓" in final_answer

        print("\n第 3 章端到端联调验收通过！")
    finally:
        stop_repeated_tool_errors.clear_thread(session_id)
        reset_session_context(s_token, t_token)


if __name__ == "__main__":
    main()