"""
Chroma 本地知识库离线入库脚本

将 docs/knowledge_base/ 下的行业子目录解析、切片、调用线上 text-embedding-v3
生成向量并持久化到本地 Chroma 目录（默认 app/chroma_db）。

使用方式：
    # 增量/幂等入库（重复执行会按 chunk ID 覆盖更新，不会产生重复向量）
    uv run python -m app.chroma.ingest

    # 清空原有集合并全量重建（更换 Embedding 模型或调整切块大小后建议使用）
    uv run python -m app.chroma.ingest --rebuild
"""

from __future__ import annotations

import argparse
from pathlib import Path

from langchain_core.documents import Document
from langchain_text_splitters import RecursiveCharacterTextSplitter

from app.chroma.chroma_config import (
    DEFAULT_EMBEDDING_BATCH_SIZE,
    DEFAULT_KNOWLEDGE_BASE_DIR,
    get_chroma_client,
    get_embeddings,
    get_persist_dir,
    load_chroma_env,
    resolve_collection_meta,
)

try:
    import pypdf
except ImportError:
    pypdf = None

try:
    import docx
except ImportError:
    docx = None

SUPPORTED_EXTENSIONS = {".pdf", ".md", ".txt", ".docx"}


def extract_documents_from_file(
    file_path: Path, category: str, display_name: str
) -> list[Document]:
    """
    从单个文档中提取带页码与来源信息的原始 Document 列表。

    PDF 按页提取，保留 page 字段，方便后续检索结果精确标注“文件名 + 页码”。
    """
    ext = file_path.suffix.lower()
    docs: list[Document] = []

    if ext == ".pdf":
        if pypdf is None:
            raise RuntimeError("未安装 pypdf，无法解析 PDF 文件。")
        reader = pypdf.PdfReader(str(file_path))
        total_chars = 0
        for page_index, page in enumerate(reader.pages, start=1):
            text = (page.extract_text() or "").strip()
            if not text:
                continue
            total_chars += len(text)
            docs.append(
                Document(
                    page_content=text,
                    metadata={
                        "source": file_path.name,
                        "page": page_index,
                        "category": category,
                        "display_name": display_name,
                    },
                )
            )
        print(
            f"  [PDF] {file_path.name}: 共 {len(reader.pages)} 页，"
            f"有效文本页 {len(docs)} 页，提取字符数 {total_chars}"
        )
        if total_chars == 0:
            print(
                f"  [警告] {file_path.name} 未提取到文字，可能是纯图片扫描件 PDF，将跳过该文件。"
            )
        return docs

    if ext in {".md", ".txt"}:
        text = file_path.read_text(encoding="utf-8").strip()
        if text:
            docs.append(
                Document(
                    page_content=text,
                    metadata={
                        "source": file_path.name,
                        "page": 1,
                        "category": category,
                        "display_name": display_name,
                    },
                )
            )
        print(f"  [TEXT] {file_path.name}: 提取字符数 {len(text)}")
        return docs

    if ext == ".docx":
        if docx is None:
            raise RuntimeError("未安装 python-docx，无法解析 Word 文件。")
        word_doc = docx.Document(str(file_path))
        text = "\n".join(
            para.text.strip() for para in word_doc.paragraphs if para.text.strip()
        )
        if text:
            docs.append(
                Document(
                    page_content=text,
                    metadata={
                        "source": file_path.name,
                        "page": 1,
                        "category": category,
                        "display_name": display_name,
                    },
                )
            )
        print(f"  [DOCX] {file_path.name}: 提取字符数 {len(text)}")
        return docs

    return docs


def ingest_directory(
    source_dir: Path = DEFAULT_KNOWLEDGE_BASE_DIR,
    rebuild: bool = False,
    chunk_size: int = 800,
    chunk_overlap: int = 150,
) -> None:
    """
    扫描知识库根目录下的每个行业子目录，并分别写入对应的 Chroma Collection。
    """
    if not source_dir.exists():
        raise FileNotFoundError(f"知识库源目录不存在: {source_dir}")

    cfg = load_chroma_env()
    persist_dir = get_persist_dir()
    client = get_chroma_client()
    embeddings = get_embeddings()

    print(f"[Chroma Ingest] 源文档目录: {source_dir}")
    print(f"[Chroma Ingest] 持久化目录: {persist_dir}")
    print(f"[Chroma Ingest] Embedding 模型: {cfg['embedding_model']}")
    print(f"[Chroma Ingest] 切块参数: chunk_size={chunk_size}, chunk_overlap={chunk_overlap}")

    splitter = RecursiveCharacterTextSplitter(
        chunk_size=chunk_size,
        chunk_overlap=chunk_overlap,
        separators=["\n\n", "\n", "。", "！", "？", "；", " ", ""],
    )

    # 每个一级子目录对应一个独立知识库 Collection（例如：电商行业、金融行业）
    subdirs = sorted([p for p in source_dir.iterdir() if p.is_dir()])
    if not subdirs:
        print(f"[Chroma Ingest] 在 {source_dir} 下未发现任何行业子目录，无需入库。")
        return

    for subdir in subdirs:
        folder_name = subdir.name
        meta = resolve_collection_meta(folder_name)
        collection_name = meta["collection_name"]
        display_name = meta["display_name"]

        files = sorted(
            [
                f
                for f in subdir.rglob("*")
                if f.is_file() and f.suffix.lower() in SUPPORTED_EXTENSIONS
            ]
        )
        if not files:
            print(f"\n[跳过] 目录 {folder_name} 下没有可解析文档。")
            continue

        print(f"\n=== 开始处理知识库：{display_name} ({collection_name}) ===")

        raw_docs: list[Document] = []
        valid_file_names: list[str] = []
        for file_path in files:
            extracted = extract_documents_from_file(
                file_path, category=folder_name, display_name=display_name
            )
            if extracted:
                raw_docs.extend(extracted)
                valid_file_names.append(file_path.name)

        if not raw_docs:
            print(f"[跳过] {display_name} 未提取到任何有效文本。")
            continue

        chunks = splitter.split_documents(raw_docs)
        print(f"  [切块完成] 共生成 {len(chunks)} 个文本切片，开始调用线上 Embedding 并入库...")

        if rebuild:
            try:
                client.delete_collection(name=collection_name)
                print(f"  [重建模式] 已删除旧集合: {collection_name}")
            except Exception:
                pass

        # 把知识库中文名、业务描述和包含文件写入 Collection metadata，
        # 供 list_knowledge_bases 工具实时读取，作为子智能体路由依据
        collection = client.get_or_create_collection(
            name=collection_name,
            metadata={
                "hnsw:space": "cosine",
                "display_name": display_name,
                "category": folder_name,
                "description": meta["description"],
                "documents": "、".join(valid_file_names),
                "embedding_model": cfg["embedding_model"],
            },
        )

        # 按批向量化并 upsert，严格遵守 DashScope text-embedding-v3 单批 10 条限制
        batch_size = DEFAULT_EMBEDDING_BATCH_SIZE
        total_chunks = len(chunks)
        for start in range(0, total_chunks, batch_size):
            batch_docs = chunks[start : start + batch_size]
            texts = [doc.page_content for doc in batch_docs]
            metadatas = [doc.metadata for doc in batch_docs]
            ids = [
                f"{collection_name}:{doc.metadata.get('source', 'unknown')}:"
                f"p{doc.metadata.get('page', 0)}:c{start + idx}"
                for idx, doc in enumerate(batch_docs)
            ]

            vectors = embeddings.embed_documents(texts)
            collection.upsert(
                ids=ids,
                embeddings=vectors,
                documents=texts,
                metadatas=metadatas,
            )

            done = min(start + batch_size, total_chunks)
            if done % 50 == 0 or done == total_chunks:
                print(f"  [进度] {done}/{total_chunks} 个切片已写入")

        print(
            f"[完成] 知识库「{display_name}」入库成功，当前切片总数: {collection.count()}"
        )

    print("\n[Chroma Ingest] 全部知识库入库完成！")


def main() -> None:
    parser = argparse.ArgumentParser(
        description="将 docs/knowledge_base 下的本地文档向量化并导入 Chroma 知识库"
    )
    parser.add_argument(
        "--source-dir",
        type=Path,
        default=DEFAULT_KNOWLEDGE_BASE_DIR,
        help="知识库源文档根目录（默认 docs/knowledge_base）",
    )
    parser.add_argument(
        "--rebuild",
        action="store_true",
        help="清空已有集合后重新全量入库",
    )
    parser.add_argument(
        "--chunk-size",
        type=int,
        default=800,
        help="单个文本切片最大字符数（默认 800）",
    )
    parser.add_argument(
        "--chunk-overlap",
        type=int,
        default=150,
        help="相邻切片重叠字符数（默认 150）",
    )
    args = parser.parse_args()

    ingest_directory(
        source_dir=args.source_dir,
        rebuild=args.rebuild,
        chunk_size=args.chunk_size,
        chunk_overlap=args.chunk_overlap,
    )


if __name__ == "__main__":
    main()
