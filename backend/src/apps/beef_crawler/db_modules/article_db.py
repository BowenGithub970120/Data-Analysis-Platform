"""
文章数据模块
负责 articles 表的 CRUD 操作，包括全文搜索、归档等

[WARN] ADR-001: 表结构由 backend.src.apps.beef_crawler.orm.Article 管理，
本模块只处理数据迁移和种子数据。
"""

import logging
import sqlite3
from datetime import datetime, timedelta

from sqlalchemy.exc import OperationalError as _SAOperationalError

try:
    from backend.src.shared.common.sql_helpers import safe_identifier
except ModuleNotFoundError:
    from utils.sql_helpers import safe_identifier  # Scrapy 子进程 fallback (PYTHONPATH=backend/)
from backend.src.apps.beef_crawler.db_modules import get_conn, get_url_hash, invalidate_stats_cache, is_chinese

logger = logging.getLogger(__name__)


def init_article_db():
    """初始化文章表：仅处理字段迁移和 FTS5 同步（表结构由 ORM 创建）"""
    with get_conn() as conn:
        c = conn.cursor()

        # 历史迁移：补充旧 SQLite 数据库可能缺失的字段
        for col, col_type, default in [
            ("product_type", "TEXT", "''"),
            ("content", "TEXT", "''"),
            ("content_fetched_at", "TEXT", "''"),
            ("images_dir", "TEXT", "''"),
            ("pdf_urls", "TEXT", "NULL"),
            ("pdf_count", "INTEGER", "0"),
            ("file_urls", "TEXT", "NULL"),
            ("file_info", "TEXT", "NULL"),
        ]:
            try:
                c.execute(f"ALTER TABLE articles ADD COLUMN {safe_identifier(col)} {col_type} DEFAULT {default}")
            except (sqlite3.OperationalError, _SAOperationalError):
                pass  # 列已存在，正常情况
            except Exception:
                logger.exception("Unexpected error in article_db")

                logger.error("Failed to add column %s to articles table", col, exc_info=True)

        # FTS5 全文索引同步
        try:
            c.execute("""
                CREATE VIRTUAL TABLE IF NOT EXISTS articles_fts USING fts5(
                    title, summary, source,
                    tokenize='unicode61'
                )
            """)
            c.execute("""
                INSERT INTO articles_fts(rowid, title, summary, source)
                SELECT id, title, COALESCE(summary,''), COALESCE(source,'') FROM articles
                WHERE id NOT IN (SELECT rowid FROM articles_fts)
            """)
        except Exception:
            logger.exception("Unexpected error in article_db")

            logger.error("Failed to sync FTS5 index for articles", exc_info=True)

        # 创建日期字段索引以优化查询性能
        try:
            c.execute("CREATE INDEX IF NOT EXISTS idx_articles_publish_time ON articles(publish_time)")
            c.execute("CREATE INDEX IF NOT EXISTS idx_articles_crawl_time ON articles(crawl_time)")
        except Exception:
            logger.exception("Unexpected error in article_db")

            logger.error("Failed to create indexes for articles table", exc_info=True)


def _build_fts_query(keyword: str) -> str:
    """构建 FTS5 查询语句"""
    keyword = keyword.strip()
    if not keyword:
        return ""

    if is_chinese(keyword, threshold=0.0):  # 任意中文字符即视为中文查询
        try:
            import jieba

            words = list(jieba.cut(keyword))
            words = [w.strip() for w in words if w.strip()]
            if not words:
                return keyword + "*"
            return " OR ".join(w + "*" for w in words)
        except ImportError:
            return keyword + "*"
    else:
        return keyword + "*"


def insert_article(article: dict) -> bool:
    """
    插入一篇文章，URL 去重（重复则忽略）。
    返回 True 表示新插入，False 表示已存在。
    """
    invalidate_stats_cache()
    url_hash = get_url_hash(article["url"])
    crawl_time = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    with get_conn() as conn:
        c = conn.cursor()
        c.execute(
            """
            INSERT OR IGNORE INTO articles
                (title, url, url_hash, source, category, summary, publish_time, crawl_time,
                 product_type, pdf_urls, pdf_count, file_urls, file_info)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
            (
                article.get("title", "").strip(),
                article["url"],
                url_hash,
                article.get("source", ""),
                article.get("category", "新闻"),
                article.get("summary", ""),
                article.get("publish_time", ""),
                crawl_time,
                article.get("product_type", ""),
                article.get("pdf_urls"),
                article.get("pdf_count", 0),
                article.get("file_urls"),
                article.get("file_info"),
            ),
        )
        inserted = c.rowcount > 0
        if inserted:
            new_id = c.lastrowid
            try:
                c.execute(
                    "INSERT INTO articles_fts(rowid, title, summary, source) VALUES(?, ?, ?, ?)",
                    (
                        new_id,
                        article.get("title", "").strip(),
                        article.get("summary", "") or "",
                        article.get("source", "") or "",
                    ),
                )
            except sqlite3.OperationalError:
                logger.warning("FTS5 insert skipped for article id=%s (index may not exist)", new_id)
            except Exception:
                logger.exception("Unexpected error in article_db")

                logger.error("FTS5 insert failed for article id=%s", new_id, exc_info=True)
        return inserted


def query_articles(
    keyword="",
    source="",
    category="",
    product_type="",
    page=1,
    page_size=20,
    sort_by="publish_time",
    order="desc",
    date_from="",
    date_to="",
):
    """
    查询文章列表，支持关键词、来源、分类、产品类型、发布时间范围过滤与排序分页。
    """
    allowed_sort = {"publish_time", "crawl_time", "source", "title", "created_at"}
    allowed_order = {"asc", "desc"}
    sort_by = sort_by if sort_by in allowed_sort else "publish_time"
    order = order if order in allowed_order else "desc"

    # 使用字典映射替代 f-string 拼接，防止白名单被意外移除时产生注入
    ORDER_COLUMNS = {
        "publish_time": "publish_time",
        "crawl_time": "crawl_time",
        "source": "source",
        "title": "title",
        "created_at": "created_at",
    }
    order_col = ORDER_COLUMNS.get(sort_by, "publish_time")
    order_dir = "DESC" if order == "desc" else "ASC"

    conditions = ["is_junk = 0"]
    params = []

    if keyword:
        fts_query = _build_fts_query(keyword)
        if fts_query:
            conditions.append("id IN (SELECT rowid FROM articles_fts WHERE articles_fts MATCH ?)")
            params.append(fts_query)

    if source:
        conditions.append("source = ?")
        params.append(source)
    if category:
        conditions.append("category = ?")
        params.append(category)
    if product_type:
        conditions.append("product_type = ?")
        params.append(product_type)
    if date_from:
        conditions.append("publish_time >= ?")
        params.append(date_from)
    if date_to:
        conditions.append("publish_time <= ?")
        date_to_val = date_to
        if len(date_to_val) == 10:  # YYYY-MM-DD
            date_to_val += " 23:59:59"
        params.append(date_to_val)

    where_sql = "WHERE " + " AND ".join(conditions) if conditions else ""
    count_sql = f"SELECT COUNT(*) FROM articles {where_sql}"
    data_sql = f"""
        SELECT id, title, url, source, category, summary, publish_time, crawl_time, product_type, created_at
        FROM articles {where_sql}
        ORDER BY {order_col} {order_dir}
        LIMIT ? OFFSET ?
    """
    offset = (page - 1) * page_size
    with get_conn() as conn:
        c = conn.cursor()
        total = c.execute(count_sql, params).fetchone()[0]
        rows = c.execute(data_sql, params + [page_size, offset]).fetchall()
        items = [dict(r) for r in rows]
    return {"total": total, "page": page, "page_size": page_size, "items": items}


def get_all_sources() -> list:
    """获取数据库中所有来源名称（去重，按文章数降序）"""
    with get_conn() as conn:
        rows = conn.execute(
            "SELECT source FROM articles WHERE source != '' AND is_junk = 0 GROUP BY source ORDER BY COUNT(*) DESC"
        ).fetchall()
        return [r["source"] for r in rows]


def get_filter_options() -> dict:
    """获取筛选器所需的全量选项（来源、分类、产品类型），纯 DISTINCT 查询，效率高。"""
    with get_conn() as conn:
        sources = [
            r[0]
            for r in conn.execute(
                "SELECT source FROM articles WHERE source != '' AND is_junk = 0 GROUP BY source ORDER BY COUNT(*) DESC"
            ).fetchall()
        ]
        categories = [
            r[0]
            for r in conn.execute(
                "SELECT DISTINCT category FROM articles WHERE category != '' AND is_junk = 0 ORDER BY category"
            ).fetchall()
        ]
        product_types = [
            r[0]
            for r in conn.execute(
                "SELECT DISTINCT product_type FROM articles WHERE product_type != '' AND is_junk = 0 ORDER BY product_type"
            ).fetchall()
        ]
    return {"source": sources, "category": categories, "product_type": product_types}


def get_stats():
    """获取统计数据（60 秒缓存）"""
    import time

    import backend.src.apps.beef_crawler.db_modules as _db_mod

    now = time.time()
    if _db_mod._stats_cache and (now - _db_mod._stats_cache_time) < _db_mod._STATS_CACHE_TTL:
        return _db_mod._stats_cache

    with get_conn() as conn:
        c = conn.cursor()
        total = c.execute("SELECT COUNT(*) FROM articles WHERE is_junk = 0").fetchone()[0]
        today = datetime.now().strftime("%Y-%m-%d")
        today_new = c.execute(
            "SELECT COUNT(*) FROM articles WHERE crawl_time LIKE ? AND is_junk = 0", (f"{today}%",)
        ).fetchone()[0]
        sources = c.execute(
            "SELECT source, COUNT(*) AS cnt FROM articles WHERE is_junk = 0 GROUP BY source ORDER BY cnt DESC"
        ).fetchall()
        categories = c.execute(
            "SELECT category, COUNT(*) AS cnt FROM articles WHERE is_junk = 0 GROUP BY category ORDER BY cnt DESC"
        ).fetchall()
        last_crawl = c.execute("SELECT crawl_time FROM articles ORDER BY crawl_time DESC LIMIT 1").fetchone()

    result = {
        "total": total,
        "today_new": today_new,
        "source_count": len(sources),
        "last_crawl_time": last_crawl[0] if last_crawl else None,
        "sources": [{"name": r["source"], "count": r["cnt"]} for r in sources],
        "categories": [{"name": r["category"], "count": r["cnt"]} for r in categories],
    }
    # 写回缓存（只用一次导入，不重复）
    _db_mod._stats_cache = result
    _db_mod._stats_cache_time = now
    return result


def archive_old_articles(days: int = 180) -> int:
    """将 days 天前抓取的文章移入归档表"""
    invalidate_stats_cache()
    cutoff_dt = (datetime.now() - timedelta(days=days)).strftime("%Y-%m-%d")

    with get_conn() as conn:
        c = conn.cursor()
        old_rows = c.execute("SELECT * FROM articles WHERE crawl_time < ?", (cutoff_dt,)).fetchall()
        if not old_rows:
            return 0

        c.executemany(
            """
            INSERT OR IGNORE INTO articles_archive
                (id, title, url, url_hash, source, category, summary,
                 publish_time, crawl_time, product_type, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
            [
                (
                    r["id"],
                    r["title"],
                    r["url"],
                    r["url_hash"],
                    r["source"],
                    r["category"],
                    r["summary"],
                    r["publish_time"],
                    r["crawl_time"],
                    r.get("product_type", ""),
                    r.get("created_at", ""),
                )
                for r in old_rows
            ],
        )

        old_ids = [r["id"] for r in old_rows]
        placeholders = ",".join("?" * len(old_ids))

        try:
            c.execute(f"DELETE FROM articles_fts WHERE rowid IN ({placeholders})", old_ids)
        except sqlite3.OperationalError:
            pass  # FTS5 index may not exist

        c.execute(f"DELETE FROM articles WHERE id IN ({placeholders})", old_ids)
        archived = c.rowcount

    return archived


def delete_article(article_id: int) -> bool:
    """删除单篇文章"""
    invalidate_stats_cache()
    with get_conn() as conn:
        c = conn.cursor()
        c.execute("DELETE FROM articles WHERE id=?", (article_id,))
        return c.rowcount > 0


def batch_delete_articles(article_ids: list) -> int:
    """批量删除文章"""
    invalidate_stats_cache()
    if not article_ids:
        return 0
    placeholders = ",".join("?" * len(article_ids))
    with get_conn() as conn:
        c = conn.cursor()
        c.execute(f"DELETE FROM articles WHERE id IN ({placeholders})", article_ids)
        return c.rowcount


__all__ = [
    "init_article_db",
    "insert_article",
    "query_articles",
    "get_all_sources",
    "get_stats",
    "archive_old_articles",
    "delete_article",
    "batch_delete_articles",
]
