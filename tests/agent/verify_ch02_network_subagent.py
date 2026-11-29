"""
第 2 章端到端联调验收脚本：
验证 [测试主智能体 -> task -> 网络搜索助手 -> Tavily] 完整链路与上下文隔离

运行命令：uv run python verify_ch02_network_subagent.py
"""
from deepagents import create_deep_agent
from langchain_core.messages import AIMessage, ToolMessage

from app.agent.llm import standard_model
from app.agent.middlewares import stop_repeated_tool_errors
from app.agent.subagents.network_search_agent import network_search_agent
from app.api.context import reset_session_context, set_session_context, set_thread_context


def main():
    session_id = "thread_ch02_test"
    # 1. 绑定当前测试会话的 ContextVar，并按规范清空本会话护栏计数
    s_token = set_session_context(f"./app/output/session_{session_id}")
    t_token = set_thread_context(session_id)
    stop_repeated_tool_errors.clear_thread(session_id)

    try:
        # 2. 组装最小化测试主智能体：
        #    - 使用第 1 章的 standard_model (qwen-plus) 兼顾路由准确度与测试成本
        #    - 主智能体自身不配搜索工具，强制走 task 委派给 network_search_agent
        # 组装最小化测试主智能体
        test_coordinator = create_deep_agent(
            model=standard_model,
            tools=[],
            subagents=[network_search_agent],
            system_prompt=(
                "你是研究团队负责人。当用户询问外部公开信息时，必须调用 `task` 委派给 `网络搜索助手`，"
                "并在任务描述中提醒它每次调用 internet_search 时设置 max_results=2 以节省篇幅；"
                "拿到结果后用不超过 80 字精炼回复用户并附 1 个来源链接。"
            ),
        )

        # 极简事实类测试问题（Token 消耗极低）
        question = "联网查一下 Python 3.13 的正式发布日期和 1 个核心新特性，用 2 句话概括并附 1 个来源链接，总字数不超过 80 字。"


        print("正在向测试主智能体发送联网调研任务，请留意下方实时打印的 [Monitor:tool_start] 埋点...\n")
        question = "联网查一下 Python 3.13 的正式发布日期和 1 个核心新特性，用 2 句话概括并附 1 个来源链接，总字数不超过 80 字。"

        result = test_coordinator.invoke(
            {"messages": [{"role": "user", "content": question}]}
        )

        # 3. 提取主智能体发起的 task 委派记录与收到的 ToolMessage
        task_calls = [
            call
            for msg in result["messages"]
            if isinstance(msg, AIMessage)
            for call in msg.tool_calls
            if call["name"] == "task"
        ]
        parent_tool_msgs = [
            msg.name for msg in result["messages"] if isinstance(msg, ToolMessage)
        ]

        print("\n" + "=" * 70)
        print("[第 2 章联调验收报告]")
        print("=" * 70)
        print(f"1. 主智能体委派目标 (subagent_type) : {[c['args'].get('subagent_type') for c in task_calls]}")
        print(f"2. 主智能体收到的 ToolMessage 列表  : {parent_tool_msgs} (Tavily 原始搜索结果已隔离在子智能体内)")
        print(f"\n[主智能体最终整合报告]:\n{result['messages'][-1].content}")

        # 4. 严谨断言：允许主智能体按需发起 1 次或多次 task 委派，但绝不允许直接裸调 internet_search
        assert any(
            call["args"].get("subagent_type") == "网络搜索助手" for call in task_calls
        ), "主智能体未正确路由至网络搜索助手！"
        assert parent_tool_msgs and all(
            name == "task" for name in parent_tool_msgs
        ), f"主智能体消息流应仅包含 task 返回，实际收到: {parent_tool_msgs}"

        print("\n第 2 章端到端联调验收通过！")
    finally:
        stop_repeated_tool_errors.clear_thread(session_id)
        reset_session_context(s_token, t_token)


if __name__ == "__main__":
    main()