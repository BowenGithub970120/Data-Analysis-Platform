"""
项目文档 RAG 索引引擎
=======================
- 构建项目文档/代码/DB Schema 的分块索引
- 基于关键词重叠度检索相关上下文
- 无需额外模型, 纯本地计算
"""

from __future__ import annotations

import json
import logging
import re
from pathlib import Path
from typing import TypedDict

logger = logging.getLogger(__name__)

# 项目根目录
_PROJECT_ROOT = Path(__file__).resolve().parents[4]  # backend/src/apps/ollama/doc_index.py → root
_INDEX_PATH = _PROJECT_ROOT / "database" / "rag_index.json"

# 索引配置
_CHUNK_SIZE = 800  # 字符
_CHUNK_OVERLAP = 100
_TOP_K = 5

# 文档源（相对于项目根目录）
_DOC_SOURCES: list[tuple[str, str]] = [
    # (路径模式, 类别标签)
    ("docs/*.md", "documentation"),
    ("DESIGN.md", "design"),
    ("README.md", "readme"),
    ("CODE_WIKI.md", "code_wiki"),
    ("deliverables/gstack/*.md", "deliverables"),
    ("CHANGELOG.md", "changelog"),
    ("CONTRIBUTING.md", "contributing"),
    ("backend/core/**/*.py", "backend_core"),
    ("backend/src/apps/**/api/**/*.py", "backend_api"),
    ("backend/db/models/*.py", "db_models"),
    ("database/DB_SCHEMA.md", "db_schema"),
    ("src/api/**/*.ts", "frontend_api"),
    ("src/config/app.config.ts", "frontend_config"),
    ("database/*.json", "db_config"),
]


class DocumentChunk(TypedDict):
    id: str
    source: str
    category: str
    title: str
    content: str
    keywords: list[str]


# ── 中文分词（简单） ────────────────────────────────────────────────


def _split_cn_en(text: str) -> list[str]:
    """中英文混合分词"""
    # 提取英文单词 + 中文连续字符
    tokens = re.findall(r"[a-zA-Z0-9_]+|[\u4e00-\u9fff]+", text.lower())
    return [t for t in tokens if len(t) > 1]


# ── 文档分块 ────────────────────────────────────────────────────────


def _chunk_text(text: str, chunk_size: int = _CHUNK_SIZE, overlap: int = _CHUNK_OVERLAP) -> list[str]:
    """将文本按段落边界切分为重叠块"""
    paragraphs = re.split(r"\n\n+", text)
    chunks: list[str] = []
    current = ""
    for para in paragraphs:
        if len(current) + len(para) > chunk_size and current:
            chunks.append(current.strip())
            current = current[-overlap:] if len(current) > overlap else ""
        current += para + "\n\n"
    if current.strip():
        chunks.append(current.strip())
    return chunks


# ── 索引构建 ────────────────────────────────────────────────────────


def build_index(force: bool = False) -> list[DocumentChunk]:
    """构建文档索引，返回 chunks 列表"""
    if not force and _INDEX_PATH.exists():
        try:
            data = json.loads(_INDEX_PATH.read_text(encoding="utf-8"))
            if data:
                logger.info(f"RAG 索引已存在 ({len(data)} 块), 跳过构建")
                return data
        except Exception as e:
            logger.exception("Unexpected error in doc_index")

            pass

    logger.info("开始构建 RAG 文档索引...")
    chunks: list[DocumentChunk] = []
    idx = 0

    for pattern, category in _DOC_SOURCES:
        paths = list(_PROJECT_ROOT.glob(pattern))
        for path in paths:
            try:
                text = path.read_text(encoding="utf-8", errors="replace")
            except Exception as e:
                logger.exception("Unexpected error in doc_index")

                continue

            title = path.name
            text_chunks = _chunk_text(text)
            for i, chunk_text in enumerate(text_chunks):
                chunk_id = f"{path.stem}_{i}"
                keywords = _split_cn_en(chunk_text)[:30]
                chunks.append(
                    {
                        "id": chunk_id,
                        "source": str(path.relative_to(_PROJECT_ROOT)),
                        "category": category,
                        "title": title if len(text_chunks) == 1 else f"{title} [{i + 1}/{len(text_chunks)}]",
                        "content": chunk_text,
                        "keywords": keywords,
                    }
                )
                idx += 1
        if paths:
            logger.debug(f"  已索引: {category} ({len(paths)} 文件)")

    # 持久化
    _INDEX_PATH.parent.mkdir(parents=True, exist_ok=True)
    _INDEX_PATH.write_text(json.dumps(chunks, ensure_ascii=False, indent=2), encoding="utf-8")
    logger.info(f"RAG 索引构建完成: {len(chunks)} 块")
    return chunks


def _load_index() -> list[DocumentChunk]:
    """加载索引（不存在则构建）"""
    if _INDEX_PATH.exists():
        try:
            return json.loads(_INDEX_PATH.read_text(encoding="utf-8"))
        except Exception as e:
            logger.exception("Unexpected error in doc_index")

            pass
    return build_index()


# ── 检索 ────────────────────────────────────────────────────────────


def search(query: str, top_k: int = _TOP_K) -> list[DocumentChunk]:
    """关键词检索：返回 top_k 个最相关的文档块"""
    chunks = _load_index()
    if not chunks or not query.strip():
        return []

    query_tokens = set(_split_cn_en(query))
    if not query_tokens:
        return chunks[:top_k]

    scored: list[tuple[int, DocumentChunk]] = []
    for c in chunks:
        kw_set = set(c["keywords"])
        score = len(query_tokens & kw_set)  # 关键词重叠数
        if score > 0:
            scored.append((score, c))

    scored.sort(key=lambda x: x[0], reverse=True)
    return [c for _, c in scored[:top_k]]


def format_context(chunks: list[DocumentChunk]) -> str:
    """将检索到的 chunks 格式化为 prompt 上下文"""
    if not chunks:
        return ""

    lines = ["以下是项目相关文档片段，请基于这些信息回答用户问题：", ""]
    for c in chunks:
        source = c["source"]
        lines.append(f"--- 来源: {c['category']}/{source} ({c['title']}) ---")
        lines.append(c["content"][:1500])
        lines.append("")
    return "\n".join(lines)


# ── 数据库 Schema（预定义，轻量） ────────────────────────────────────

_DB_OVERVIEW = """
## 项目数据库概览

### 核心数据库
- **unified.db** (数据库/database/data/): 统一业务库, 31张表, 覆盖量化分析/市场数据/策略/交易/爬虫等
- **beef_crawler.db**: 牛肉爬虫数据库, 包含文章/微信/监听/过滤/系统配置等表
- **wechat_miniapp.db**: 微信小程序爬虫数据库

### 关键表
- **market_ohlcv**: 市场OHLCV数据 (symbol, date, open, high, low, close, volume)
- **backtest_results**: 回测结果 (strategy_name, params, metrics, created_at)
- **factor_definitions**: 因子定义 (name, expression, category, created_at)
- **monitor_enterprises**: 海关监听企业 (source, enterprise_name, register_no, product_category)
- **mooket_macro_data**: 牧集宏观数据 (factor_code, date, value)
- **articles**: 爬虫文章 (title, source, url, summary, publish_time)

### 技术栈
- **后端**: FastAPI (端口8002) + SQLAlchemy ORM + Supabase Auth + APScheduler
- **前端**: Vue 3 + Pinia + Element Plus + TypeScript + ECharts
- **数据库**: SQLite (WAL模式) + PostgreSQL (可选)
- **AI**: Ollama 本地模型 (deepseek-r1:8b)
- **部署**: Docker Compose + Nginx
"""

# ── 上下文增强查询 ────────────────────────────────────────────────────


def build_enhanced_context(user_query: str) -> str:
    """构建增强上下文：文档检索 + 数据库 Schema"""
    parts: list[str] = []

    # 1. 文档检索
    doc_chunks = search(user_query, top_k=5)
    if doc_chunks:
        parts.append(format_context(doc_chunks))

    # 2. 数据库 Schema（始终注入，帮助模型理解数据结构）
    parts.append(_DB_OVERVIEW)

    return "\n".join(parts)
