# 保存为 test_ch02_tavily_tool.py，在项目根目录执行: uv run python test_ch02_tavily_tool.py
from app.tools.tavily_tool import internet_search


def main():
    # 通过 LangChain Tool 标准的 .invoke() 接口直接测试（不消耗大模型 Token）
    response = internet_search.invoke(
        {
            "query": "2026年人工智能电商应用趋势",
            "topic": "general",
            "max_results": 3,
            "include_raw_content": False,
        }
    )

    results = response.get("results", [])
    total_chars = sum(len(item.get("content", "")) for item in results)

    print(f"\n搜索词: {response.get('query')}")
    print(f"召回条数: {len(results)} | 摘要总字符数: {total_chars} (轻量可控，不会撑爆上下文)\n")

    for idx, item in enumerate(results, start=1):
        print(f"[{idx}] 标题: {item.get('title')}")
        print(f"    相关度 score: {item.get('score', 0):.4f}")
        print(f"    来源 URL    : {item.get('url')}")
        print(f"    摘要预览    : {item.get('content', '')[:120].replace(chr(10), ' ')}...\n")

    assert len(results) > 0, "Tavily 未返回有效结果，请检查 TAVILY_API_KEY 或网络连通性！"


if __name__ == "__main__":
    main()