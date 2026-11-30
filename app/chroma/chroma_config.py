"""
Chroma 向量知识库配置与客户端管理模块

集中管理：
1. 线上 Embedding 模型配置（默认复用 .env 中的 OPENAI_API_KEY / OPENAI_BASE_URL 调用通义千问 text-embedding-v3）
2. 本地 Chroma 持久化目录解析
3. docs/knowledge_base 目录与 Chroma Collection 的中英文元数据映射

这样无论是离线入库脚本（ingest.py）还是在线检索工具（chroma_tools.py），
都能共享完全一致的 Embedding 模型与持久化路径，避免出现“入库和查询向量维度不一致”的问题。
"""

from __future__ import annotations

import hashlib
import os
import re
from pathlib import Path
from typing import Any

import chromadb
from dotenv import find_dotenv, load_dotenv
from langchain_chroma import Chroma
from langchain_openai import OpenAIEmbeddings

# 当前文件位于 app/chroma/chroma_config.py：
# parents[1] 为 app/，parents[2] 为仓库根目录
APP_DIR = Path(__file__).resolve().parents[1]
REPO_ROOT = Path(__file__).resolve().parents[2]

DEFAULT_EMBEDDING_MODEL = "text-embedding-v3"
DEFAULT_PERSIST_DIR = APP_DIR / "chroma_db"
DEFAULT_KNOWLEDGE_BASE_DIR = REPO_ROOT / "docs" / "knowledge_base"

# DashScope 兼容接口调用 text-embedding-v3 时，单次请求的文本条数上限为 10
DEFAULT_EMBEDDING_BATCH_SIZE = 10

# 预置行业目录到 Chroma Collection 的映射
# 注意：Chroma Collection 名称只允许 ASCII 字母、数字、下划线和短横线（3~63 字符），不能直接使用中文
KNOWLEDGE_BASE_CATALOG: dict[str, dict[str, str]] = {
    "电商行业": {
        "collection_name": "ecommerce_kb",
        "display_name": "电商行业知识库",
        "description": "收录电商行业内部研报与白皮书，覆盖全球电商 AI 应用趋势、2026 数字人电商直播策略与运营方法论。",
    },
    "金融行业": {
        "collection_name": "finance_kb",
        "display_name": "金融行业知识库",
        "description": "收录金融行业内部研报，覆盖中国货币政策执行报告、贝莱德全球投资展望与投资者情绪调查报告。",
    },
}


def load_chroma_env() -> dict[str, Any]:
    """
    加载 Chroma 与线上 Embedding 所需的环境变量。

    优先读取 EMBEDDING_API_KEY / EMBEDDING_BASE_URL；若未单独配置，
    则自动复用项目已有的 OPENAI_API_KEY / OPENAI_BASE_URL，减少教学配置成本。
    """
    load_dotenv(find_dotenv())

    api_key = os.getenv("EMBEDDING_API_KEY") or os.getenv("OPENAI_API_KEY")
    base_url = os.getenv("EMBEDDING_BASE_URL") or os.getenv("OPENAI_BASE_URL")
    embedding_model = os.getenv("EMBEDDING_MODEL") or DEFAULT_EMBEDDING_MODEL

    persist_dir_env = os.getenv("CHROMA_PERSIST_DIR")
    if persist_dir_env:
        persist_path = Path(persist_dir_env)
        if not persist_path.is_absolute():
            persist_path = (REPO_ROOT / persist_path).resolve()
    else:
        persist_path = DEFAULT_PERSIST_DIR

    return {
        "api_key": api_key,
        "base_url": base_url,
        "embedding_model": embedding_model,
        "persist_dir": persist_path,
    }


def resolve_collection_meta(folder_name: str) -> dict[str, str]:
    """
    将知识库子目录名映射为合规的 Chroma Collection 名称和中文业务元数据。

    如果用户在 docs/knowledge_base/ 下新增了自定义中文目录，也会自动生成
    稳定的合法 ASCII Collection 名称，无需改代码即可入库。
    """
    if folder_name in KNOWLEDGE_BASE_CATALOG:
        meta = dict(KNOWLEDGE_BASE_CATALOG[folder_name])
        meta["category"] = folder_name
        return meta

    ascii_slug = re.sub(r"[^a-zA-Z0-9_-]+", "_", folder_name).strip("_").lower()
    if len(ascii_slug) >= 3 and re.match(r"^[a-zA-Z0-9].*[a-zA-Z0-9]$", ascii_slug):
        collection_name = f"{ascii_slug[:50]}_kb"
    else:
        digest = hashlib.md5(folder_name.encode("utf-8")).hexdigest()[:8]
        collection_name = f"kb_{digest}"

    return {
        "collection_name": collection_name,
        "display_name": f"{folder_name}知识库",
        "description": f"收录「{folder_name}」目录下的内部非结构化文档资料。",
        "category": folder_name,
    }


def get_embeddings() -> OpenAIEmbeddings:
    """
    创建线上 Embedding 模型实例（默认通义千问 text-embedding-v3）。

    关键参数说明：
    - check_embedding_ctx_length=False：关闭 tiktoken 预编码，直接发送原始字符串。
      阿里云百炼 DashScope 兼容接口不接受 token ID 数组作为 input，必须关闭此项。
    - chunk_size=10：限制单次向 API 发送的文本条数，避免触发 DashScope 单批上限（10 条）。
    """
    cfg = load_chroma_env()
    if not cfg["api_key"]:
        raise ValueError(
            "未检测到 OPENAI_API_KEY（或 EMBEDDING_API_KEY），请在 .env 中配置后再使用 Chroma 知识库。"
        )

    kwargs: dict[str, Any] = {
        "model": cfg["embedding_model"],
        "api_key": cfg["api_key"],
        "check_embedding_ctx_length": False,
        "chunk_size": DEFAULT_EMBEDDING_BATCH_SIZE,
        "model_kwargs": {"encoding_format": "float"},
    }
    if cfg["base_url"]:
        kwargs["base_url"] = cfg["base_url"]

    return OpenAIEmbeddings(**kwargs)


def get_persist_dir() -> Path:
    """获取并确保本地 Chroma 持久化目录存在。"""
    persist_dir: Path = load_chroma_env()["persist_dir"]
    persist_dir.mkdir(parents=True, exist_ok=True)
    return persist_dir


def get_chroma_client() -> chromadb.PersistentClient:
    """获取持久化 Chroma 客户端，用于列举 Collection 或重建知识库。"""
    return chromadb.PersistentClient(path=str(get_persist_dir()))


def get_vectorstore(collection_name: str) -> Chroma:
    """
    获取指定 Collection 对应的 LangChain Chroma 向量库封装。

    入库和检索统一通过此工厂创建，确保使用同一持久化目录与同一 Embedding 模型。
    """
    return Chroma(
        client=get_chroma_client(),
        collection_name=collection_name,
        embedding_function=get_embeddings(),
    )
