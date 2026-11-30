"""
第 4 章端到端联调验收脚本：三专家同台路由 + Chroma 本地语义召回与页码溯源
前置条件：已执行过 uv run python -m app.chroma.ingest 完成向量入库
运行命令：uv run python verify_ch04_chroma_subagent.py
"""
from deepagents import create_deep_agent
from langchain_core.messages import AIMessage, ToolMessage

from app.agent.llm import standard_model
from app.agent.middlewares import stop_repeated_tool_errors
from app.agent.subagents.database_query_agent import database_query_agent
from app.agent.subagents.knowledge_base_agent import knowledge_base_agent
from app.agent.subagents.network_search_agent import network_search_agent
from app.api.context import reset_session_context, set_session_context, set_thread_context


def main():
    session_id = "thread_ch04_test"
    s_token = set_session_context(f"./app/output/session_{session_id}")
    t_token = set_thread_context(session_id)
    stop_repeated_tool_errors.clear_thread(session_id)

    try:
        # 三位专家同时挂载，检验主智能体依据排他性 description 做精准路由的能力
        test_coordinator = create_deep_agent(
            model=standard_model,
            tools=[],
            subagents=[network_search_agent, database_query_agent, knowledge_base_agent],
            system_prompt=(
                "你是研究团队负责人，手下有三位专家：\n"
                "1. 公开互联网信息 -> 派给 `网络搜索助手`\n"
                "2. 公司 MySQL 药品与销售数据 -> 派给 `数据库查询助手`\n"
                "3. 公司内部私有 PDF 研报/白皮书 -> 必须派给 `知识库助手`\n"
                "拿到专家返回的检索结果后，请整理为带明确 PDF 文件名和页码的 3 条精炼建议（300 字以内）。"
            ),
        )

        # question = (
        #     "请查阅公司内部知识库白皮书，总结其中关于“数字人电商直播”或“全球电商 AI 应用”的核心趋势，"
        #     "整理成 3 条可执行建议，并务必保留每条建议对应的内部 PDF 文件名与页码出处。"
        # )
        question = (
            "请只查询本地内部知识库中“电商行业”白皮书：提取 1 条关于“数字人电商直播”的核心观点，"
            "用 1~2 句话说明并标注来源 PDF 文件名和页码，总字数不超过 80 字。"
        )

        print("正在向三专家主智能体发送私有知识库调研任务，请留意下方 [Monitor:tool_start] 调用轨迹...\n")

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
        print("[第 4 章三专家路由与 Chroma 语义召回验收报告]")
        print("=" * 72)
        print(f"1. 主智能体选中的子智能体   : {routed_targets}")
        print(f"2. 主智能体收到的 ToolMessage: {parent_tool_msgs}")
        print(f"\n[主智能体最终整合报告（含出处页码）]:\n{final_answer}")

        assert "知识库助手" in routed_targets, f"路由错误，实际派给了: {routed_targets}"
        assert "数据库查询助手" not in routed_targets, "纯内部文档查询不应误触数据库助手！"
        assert "网络搜索助手" not in routed_targets, "明确查内部知识库不应误触网络搜索助手！"
        assert parent_tool_msgs and all(name == "task" for name in parent_tool_msgs)
        assert ".pdf" in final_answer.lower() or "页" in final_answer, "最终回答缺少 PDF 来源或页码标注！"

        print("\n第 4 章端到端联调验收通过！")
    finally:
        stop_repeated_tool_errors.clear_thread(session_id)
        reset_session_context(s_token, t_token)


if __name__ == "__main__":
    main()