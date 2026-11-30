# 保存为 test_ch04_chroma_config.py，在项目根目录执行: uv run python test_ch04_chroma_config.py
from app.chroma.chroma_config import (
    get_embeddings,
    load_chroma_env,
    resolve_collection_meta,
)


def main():
    cfg = load_chroma_env()
    print("1. 当前 Chroma 环境配置:")
    print(f"   - Embedding 模型 : {cfg['embedding_model']}")
    print(f"   - 持久化目录     : {cfg['persist_dir']}")

    print("\n2. 验证预置目录与自定义目录的 Collection 命名映射:")
    for folder in ("电商行业", "金融行业", "Product_FAQ", "医疗合规"):
        meta = resolve_collection_meta(folder)
        print(f"   - 目录「{folder}」 -> collection={meta['collection_name']} | 展示名={meta['display_name']}")

    assert resolve_collection_meta("电商行业")["collection_name"] == "ecommerce_kb"
    assert resolve_collection_meta("医疗合规")["collection_name"].startswith("kb_")

    print("\n3. 检查 OpenAIEmbeddings 避坑参数配置:")
    emb = get_embeddings()
    assert emb.check_embedding_ctx_length is False, "必须关闭 check_embedding_ctx_length！"
    assert emb.chunk_size == 10, "DashScope 单批上限为 10！"
    print(f"   - check_embedding_ctx_length={emb.check_embedding_ctx_length}, chunk_size={emb.chunk_size}")
    print("\nChroma 配置底座验证通过！")


if __name__ == "__main__":
    main()