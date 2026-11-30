"""
Chroma 本地知识库检索工具模块

封装两个给知识库子智能体使用的 LangChain 工具，延续“先发现、再检索”的两步设计：
1. list_knowledge_bases：列出本地 Chroma 中有哪些可用知识库（Collection）、描述和文档清单
2. search_knowledge_base：对指定知识库执行语义向量检索，返回带出处（文件名、页码）的原文片段
"""

from __future__ import annotations

from langchain_core.tools import tool

from app.api.monitor import monitor
from app.chroma.chroma_config import get_chroma_client, get_vectorstore


def _match_collection_name(kb_name: str) -> tuple[str | None, list[str]]:
    """
    兼容模型传入 Collection 英文名（如 ecommerce_kb）、中文展示名（如 电商行业知识库）
    或行业分类名（如 电商行业），降低模型传参格式偏差带来的调用失败率。
    """
    client = get_chroma_client()
    collections = client.list_collections()
    available_names: list[str] = []

    target = kb_name.strip()
    for col in collections:
        meta = col.metadata or {}
        display_name = str(meta.get("display_name", ""))
        category = str(meta.get("category", ""))
        available_names.append(f"{col.name}({display_name or col.name})")

        if target in {col.name, display_name, category}:
            return col.name, available_names

    # 宽松匹配：如果模型只传了关键词（例如“电商”或“金融”），尝试子串匹配
    for col in collections:
        meta = col.metadata or {}
        display_name = str(meta.get("display_name", ""))
        category = str(meta.get("category", ""))
        if target and (
            target in display_name or target in category or target in col.name
        ):
            return col.name, available_names

    return None, available_names


@tool
def list_knowledge_bases() -> str:
    """
    查询本地 Chroma 向量库中所有可用的内部知识库列表、功能介绍和收录文档清单。

    作用：让模型先了解“当前有哪些知识库、分别包含哪些研报或白皮书”，再决定后续检索哪个知识库。
    调用 search_knowledge_base 之前，应先调用本工具确认知识库名称。
    :return: 可用知识库清单；若尚未入库或发生异常，则返回中文提示
    """
    monitor.report_tool(tool_name="Chroma 知识库列表查询工具：list_knowledge_bases")

    try:
        client = get_chroma_client()
        collections = client.list_collections()
        if not collections:
            return (
                "当前本地 Chroma 向量库中没有任何可用知识库。"
                "请先执行离线入库命令：uv run python -m app.chroma.ingest"
            )

        lines: list[str] = []
        for col in collections:
            meta = col.metadata or {}
            display_name = meta.get("display_name", col.name)
            description = meta.get("description", "暂无描述")
            documents = meta.get("documents", "未知文档列表")
            chunk_count = col.count()
            lines.append(
                f"- 知识库标识: {col.name} | 名称: {display_name} | 切片数: {chunk_count}\n"
                f"  简介: {description}\n"
                f"  收录文档: {documents}"
            )

        return "\n".join(lines)
    except Exception as e:
        return f"查询本地 Chroma 知识库列表异常，错误信息: {str(e)}"


@tool
def search_knowledge_base(kb_name: str, query: str, top_k: int = 5) -> str:
    """
    在指定的本地 Chroma 知识库中执行语义向量检索，返回最相关的原文片段及出处。

    注意：调用此工具之前，必须先调用 list_knowledge_bases 确认可用的知识库标识（kb_name）。
    :param kb_name: 知识库标识（例如 ecommerce_kb、finance_kb，或对应的中文名称）
    :param query: 本次语义检索的查询问题或关键词
    :param top_k: 返回的最相关片段数量，默认 5（范围 1~10）
    :return: 带来源文件名、页码和相似度得分的原文片段列表
    """
    safe_top_k = max(1, min(int(top_k), 10))
    monitor.report_tool(
        tool_name="Chroma 知识库向量检索工具：search_knowledge_base",
        args={"kb_name": kb_name, "query": query, "top_k": safe_top_k},
    )

    try:
        matched_name, available_names = _match_collection_name(kb_name)
        if not matched_name:
            if not available_names:
                return (
                    "本地 Chroma 知识库尚未初始化，请先运行："
                    "uv run python -m app.chroma.ingest"
                )
            return (
                f"未找到名称为「{kb_name}」的知识库。"
                f"当前可用知识库：{', '.join(available_names)}"
            )

        vectorstore = get_vectorstore(matched_name)
        results = vectorstore.similarity_search_with_score(query, k=safe_top_k)

        if not results:
            return f"在知识库「{matched_name}」中未检索到与「{query}」相关的内容。"

        formatted_chunks: list[str] = [
            f"知识库「{matched_name}」针对「{query}」的 Top-{len(results)} 检索结果："
        ]
        for idx, (doc, distance) in enumerate(results, start=1):
            source = doc.metadata.get("source", "未知文档")
            page = doc.metadata.get("page", "未知")
            # 余弦距离越小表示越相似，换算为直观的相关度分值（0~1 附近）
            similarity = max(0.0, 1.0 - float(distance))
            content = doc.page_content.strip()
            formatted_chunks.append(
                f"\n[片段 {idx} | 来源: {source} | 第 {page} 页 | 相关度: {similarity:.3f}]\n"
                f"{content}"
            )

        return "\n".join(formatted_chunks)
    except Exception as e:
        return f"检索知识库「{kb_name}」失败，错误原因：{str(e)}"


if __name__ == "__main__":
    # 本地调试入口：运行前请先执行 uv run python -m app.chroma.ingest 完成向量入库
    print("===== 1. 可用知识库列表 =====")
    print(list_knowledge_bases.invoke({}))

    print("\n===== 2. 语义向量检索测试 =====")
    print(
        search_knowledge_base.invoke(
            {
                "kb_name": "ecommerce_kb",
                "query": "2026 年数字人电商直播有哪些核心趋势与落地策略？",
                "top_k": 3,
            }
        )
    )
