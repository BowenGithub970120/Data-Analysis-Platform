"""爬虫领域 - 仓储实现"""

import ast
import logging
import sqlite3
from datetime import datetime

from backend.src.shared.core.config import settings

logger = logging.getLogger(__name__)

# ORDER BY 的列名无法用参数化占位符绑定，必须以白名单约束，防止 SQL 注入
_ALLOWED_SORT_COLUMNS = {
    "id": "id",
    "title": "title",
    "source": "source",
    "category": "category",
    "product_type": "product_type",
    "publish_time": "publish_time",
}
_ALLOWED_SORT_ORDER = frozenset({"ASC", "DESC"})


def _safe_deserialize(value: str | None) -> dict:
    """安全反序列化存储的 dict 字符串（Python repr 格式）。"""
    if not value:
        return {}
    try:
        return ast.literal_eval(value)
    except (ValueError, SyntaxError):
        import json as _json

        try:
            return _json.loads(value)
        except (_json.JSONDecodeError, TypeError):
            return {}


def _safe_fromisoformat(value):
    """安全解析 ISO 时间字符串，失败返回 None。"""
    if not value:
        return None
    try:
        from datetime import datetime as _dt

        return _dt.fromisoformat(value)
    except (ValueError, TypeError):
        return None


from typing import Any

from ..domain.entities import Article, CrawlTask, DataSource
from ..domain.repositories import ArticleRepository, CrawlTaskRepository, DataSourceRepository


class SQLiteArticleRepository(ArticleRepository):
    """文章 SQLite 仓储实现"""

    def __init__(self, db_path: str = ""):
        if db_path:
            self._db_path = db_path
        else:
            _default = settings.DB_DIR_APP / "beef.db"
            if not _default.exists():
                logger.warning(
                    "SQLiteArticleRepository: 默认数据库文件不存在: %s。请确认 beef.db 已正确放置在 data/app/ 目录下。",
                    _default,
                )
            self._db_path = str(_default)

    def _get_connection(self):
        """获取数据库连接"""
        conn = sqlite3.connect(self._db_path, timeout=30)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA journal_mode=WAL")
        conn.execute("PRAGMA busy_timeout=30000")
        return conn

    def get_by_id(self, article_id: int) -> Article | None:
        """根据ID获取文章"""
        conn = self._get_connection()
        try:
            row = conn.execute("SELECT * FROM articles WHERE id = ?", (article_id,)).fetchone()
            if not row:
                return None
            return self._row_to_entity(dict(row))
        finally:
            conn.close()

    def get_all(
        self,
        filters: dict[str, Any] | None = None,
        page: int = 1,
        page_size: int = 20,
        sort_by: str = "publish_time",
        order: str = "desc",
    ) -> tuple[list[Article], int]:
        """获取文章列表"""
        conn = self._get_connection()
        try:
            query = "SELECT * FROM articles WHERE 1=1"
            params = []

            if filters:
                if "keyword" in filters and filters["keyword"]:
                    query += " AND (title LIKE ? OR content LIKE ?)"
                    keyword = f"%{filters['keyword']}%"
                    params.extend([keyword, keyword])
                if "source" in filters and filters["source"]:
                    query += " AND source = ?"
                    params.append(filters["source"])
                if "category" in filters and filters["category"]:
                    query += " AND category = ?"
                    params.append(filters["category"])
                if "product_type" in filters and filters["product_type"]:
                    query += " AND product_type = ?"
                    params.append(filters["product_type"])
                if "date_from" in filters and filters["date_from"]:
                    query += " AND publish_time >= ?"
                    params.append(filters["date_from"])
                if "date_to" in filters and filters["date_to"]:
                    query += " AND publish_time <= ?"
                    params.append(filters["date_to"])

            count_query = query.replace("SELECT *", "SELECT COUNT(*)")
            row = conn.execute(count_query, params).fetchone()
            total = int(row[0]) if row and row[0] is not None else 0

            # 列名无法参数化：用白名单约束列与方向，order 仅允许 ASC/DESC，其余回退安全默认
            sort_col = _ALLOWED_SORT_COLUMNS.get(sort_by, "publish_time")
            sort_dir = "DESC" if str(order).strip().upper() == "DESC" else "ASC"
            query += f" ORDER BY {sort_col} {sort_dir}"
            query += " LIMIT ? OFFSET ?"
            params.extend([page_size, (page - 1) * page_size])

            rows = conn.execute(query, params).fetchall()
            articles = [self._row_to_entity(dict(row)) for row in rows]

            return articles, total
        finally:
            conn.close()

    def save(self, article: Article) -> Article:
        """保存文章"""
        conn = self._get_connection()
        try:
            if article.id is None:
                cursor = conn.execute(
                    """INSERT INTO articles
                       (title, content, source, url, publish_time, category, product_type, crawled_at, metadata)
                       VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                    (
                        article.title,
                        article.content,
                        article.source,
                        article.url,
                        article.publish_time.isoformat() if article.publish_time else None,
                        article.category,
                        article.product_type,
                        article.crawled_at.isoformat(),
                        str(article.metadata),
                    ),
                )
                article.id = cursor.lastrowid
            else:
                conn.execute(
                    """UPDATE articles
                       SET title = ?, content = ?, source = ?, url = ?,
                           publish_time = ?, category = ?, product_type = ?,
                           crawled_at = ?, metadata = ?
                       WHERE id = ?""",
                    (
                        article.title,
                        article.content,
                        article.source,
                        article.url,
                        article.publish_time.isoformat() if article.publish_time else None,
                        article.category,
                        article.product_type,
                        article.crawled_at.isoformat(),
                        str(article.metadata),
                        article.id,
                    ),
                )
            conn.commit()
            return article
        finally:
            conn.close()

    def delete(self, article_id: int) -> bool:
        """删除文章"""
        conn = self._get_connection()
        try:
            cursor = conn.execute("DELETE FROM articles WHERE id = ?", (article_id,))
            conn.commit()
            return cursor.rowcount > 0
        finally:
            conn.close()

    def batch_delete(self, article_ids: list[int]) -> int:
        """批量删除文章"""
        if not article_ids:
            return 0

        conn = self._get_connection()
        try:
            placeholders = ",".join(["?" for _ in article_ids])
            cursor = conn.execute(f"DELETE FROM articles WHERE id IN ({placeholders})", article_ids)
            conn.commit()
            return cursor.rowcount
        finally:
            conn.close()

    def get_sources(self) -> list[str]:
        """获取所有来源"""
        conn = self._get_connection()
        try:
            rows = conn.execute("SELECT DISTINCT source FROM articles WHERE source != '' ORDER BY source").fetchall()
            return [row["source"] for row in rows]
        finally:
            conn.close()

    def get_filter_options(self) -> dict[str, Any]:
        """获取筛选选项"""
        conn = self._get_connection()
        try:
            sources = self.get_sources()
            categories = [
                row["category"]
                for row in conn.execute(
                    "SELECT DISTINCT category FROM articles WHERE category != '' ORDER BY category"
                ).fetchall()
            ]
            product_types = [
                row["product_type"]
                for row in conn.execute(
                    "SELECT DISTINCT product_type FROM articles WHERE product_type != '' ORDER BY product_type"
                ).fetchall()
            ]
            return {
                "sources": sources,
                "categories": categories,
                "productTypes": product_types,
            }
        finally:
            conn.close()

    def get_stats(self) -> dict[str, Any]:
        """获取统计信息"""
        conn = self._get_connection()
        try:
            row = conn.execute("SELECT COUNT(*) FROM articles").fetchone()
            total = int(row[0]) if row and row[0] is not None else 0
            source_stats = conn.execute(
                "SELECT source, COUNT(*) as count FROM articles GROUP BY source ORDER BY count DESC"
            ).fetchall()
            return {
                "total": total,
                "bySource": {row["source"]: row["count"] for row in source_stats},
            }
        finally:
            conn.close()

    @staticmethod
    def _row_to_entity(row: dict) -> Article:
        """将数据库行转换为实体"""
        return Article(
            id=row["id"],
            title=row.get("title", ""),
            content=row.get("content", ""),
            source=row.get("source", ""),
            url=row.get("url", ""),
            publish_time=_safe_fromisoformat(row["publish_time"]) if row.get("publish_time") else None,
            category=row.get("category", ""),
            product_type=row.get("product_type", ""),
            crawled_at=_safe_fromisoformat(row["crawled_at"]) if row.get("crawled_at") else datetime.now(),
            metadata=_safe_deserialize(row["metadata"]),
        )


class SQLiteCrawlTaskRepository(CrawlTaskRepository):
    """爬取任务 SQLite 仓储实现"""

    def __init__(self, db_path: str = ""):
        self._schema_ready = False
        if db_path:
            self._db_path = db_path
        else:
            _default = settings.DB_DIR_APP / "crawl_tasks.db"
            # 库文件按需惰性创建（首次访问 /api/crawler/tasks/* 时），启动期不建库，
            # 也不再因「文件尚不存在」打 WARNING —— 那是正常使用形态而非故障。
            self._db_path = str(_default)

    def _ensure_schema(self, conn: sqlite3.Connection) -> None:
        """幂等保障 crawl_tasks 表存在。

        DDL 唯一真相源在 ``backend/src/db/migrations/app/crawl_tasks/0001_init.sql``
        （ADR-036 / backend_gate：建表语句只能出现在 migrations/）。仓储不内联
        DDL，首次取连接时读取该 SQL 执行，之后靠 ``_schema_ready`` 短路。
        """
        if self._schema_ready:
            return
        from backend.src.shared.core.paths import BACKEND_SRC_DIR

        ddl_file = BACKEND_SRC_DIR / "db" / "migrations" / "app" / "crawl_tasks" / "0001_init.sql"
        conn.executescript(ddl_file.read_text(encoding="utf-8"))
        self._schema_ready = True

    def _get_connection(self):
        """获取数据库连接"""
        conn = sqlite3.connect(self._db_path, timeout=30)
        conn.row_factory = sqlite3.Row
        self._ensure_schema(conn)
        return conn

    def get_by_id(self, task_id: int) -> CrawlTask | None:
        """根据ID获取任务"""
        conn = self._get_connection()
        try:
            row = conn.execute("SELECT * FROM crawl_tasks WHERE id = ?", (task_id,)).fetchone()
            if not row:
                return None
            return self._row_to_entity(dict(row))
        finally:
            conn.close()

    def get_all(self, status: str | None = None) -> list[CrawlTask]:
        """获取所有任务"""
        conn = self._get_connection()
        try:
            query = "SELECT * FROM crawl_tasks"
            params = []
            if status:
                query += " WHERE status = ?"
                params.append(status)
            query += " ORDER BY created_at DESC"

            rows = conn.execute(query, params).fetchall()
            return [self._row_to_entity(dict(row)) for row in rows]
        finally:
            conn.close()

    def save(self, task: CrawlTask) -> CrawlTask:
        """保存任务"""
        conn = self._get_connection()
        try:
            if task.id is None:
                cursor = conn.execute(
                    """INSERT INTO crawl_tasks (name, source, status, config, created_at, updated_at)
                       VALUES (?, ?, ?, ?, ?, ?)""",
                    (
                        task.name,
                        task.source,
                        task.status,
                        str(task.config),
                        task.created_at.isoformat(),
                        task.updated_at.isoformat(),
                    ),
                )
                task.id = cursor.lastrowid
            else:
                conn.execute(
                    """UPDATE crawl_tasks
                       SET name = ?, source = ?, status = ?, config = ?,
                           created_at = ?, updated_at = ?
                       WHERE id = ?""",
                    (
                        task.name,
                        task.source,
                        task.status,
                        str(task.config),
                        task.created_at.isoformat(),
                        task.updated_at.isoformat(),
                        task.id,
                    ),
                )
            conn.commit()
            return task
        finally:
            conn.close()

    def delete(self, task_id: int) -> bool:
        """删除任务"""
        conn = self._get_connection()
        try:
            cursor = conn.execute("DELETE FROM crawl_tasks WHERE id = ?", (task_id,))
            conn.commit()
            return cursor.rowcount > 0
        finally:
            conn.close()

    @staticmethod
    def _row_to_entity(row: dict) -> CrawlTask:
        """将数据库行转换为实体"""
        return CrawlTask(
            id=row["id"],
            name=row["name"],
            source=row["source"],
            status=row["status"],
            config=_safe_deserialize(row["config"]),
            created_at=_safe_fromisoformat(row["created_at"]) if row.get("created_at") else datetime.now(),
            updated_at=_safe_fromisoformat(row["updated_at"]) if row.get("updated_at") else datetime.now(),
        )


class SQLiteDataSourceRepository(DataSourceRepository):
    """数据源 SQLite 仓储实现"""

    def __init__(self, db_path: str = ""):
        if db_path:
            self._db_path = db_path
        else:
            _default = settings.DB_DIR_APP / "data_sources.db"
            if not _default.exists():
                logger.warning(
                    "SQLiteDataSourceRepository: 默认数据库文件不存在: %s。"
                    "请确认 data_sources.db 已正确放置在 data/app/ 目录下。",
                    _default,
                )
            self._db_path = str(_default)

    def _get_connection(self):
        """获取数据库连接"""
        conn = sqlite3.connect(self._db_path, timeout=30)
        conn.row_factory = sqlite3.Row
        return conn

    def get_by_id(self, source_id: int) -> DataSource | None:
        """根据ID获取数据源"""
        conn = self._get_connection()
        try:
            row = conn.execute("SELECT * FROM data_sources WHERE id = ?", (source_id,)).fetchone()
            if not row:
                return None
            return self._row_to_entity(dict(row))
        finally:
            conn.close()

    def get_by_name(self, name: str) -> DataSource | None:
        """根据名称获取数据源"""
        conn = self._get_connection()
        try:
            row = conn.execute("SELECT * FROM data_sources WHERE name = ?", (name,)).fetchone()
            if not row:
                return None
            return self._row_to_entity(dict(row))
        finally:
            conn.close()

    def get_all(self, enabled_only: bool = False) -> list[DataSource]:
        """获取所有数据源"""
        conn = self._get_connection()
        try:
            query = "SELECT * FROM data_sources"
            if enabled_only:
                query += " WHERE enabled = 1"
            query += " ORDER BY name"

            rows = conn.execute(query).fetchall()
            return [self._row_to_entity(dict(row)) for row in rows]
        finally:
            conn.close()

    def save(self, source: DataSource) -> DataSource:
        """保存数据源"""
        conn = self._get_connection()
        try:
            if source.id is None:
                cursor = conn.execute(
                    """INSERT INTO data_sources (name, url, source_type, enabled, last_crawled)
                       VALUES (?, ?, ?, ?, ?)""",
                    (
                        source.name,
                        source.url,
                        source.source_type,
                        1 if source.enabled else 0,
                        source.last_crawled.isoformat() if source.last_crawled else None,
                    ),
                )
                source.id = cursor.lastrowid
            else:
                conn.execute(
                    """UPDATE data_sources
                       SET name = ?, url = ?, source_type = ?, enabled = ?, last_crawled = ?
                       WHERE id = ?""",
                    (
                        source.name,
                        source.url,
                        source.source_type,
                        1 if source.enabled else 0,
                        source.last_crawled.isoformat() if source.last_crawled else None,
                        source.id,
                    ),
                )
            conn.commit()
            return source
        finally:
            conn.close()

    def delete(self, source_id: int) -> bool:
        """删除数据源"""
        conn = self._get_connection()
        try:
            cursor = conn.execute("DELETE FROM data_sources WHERE id = ?", (source_id,))
            conn.commit()
            return cursor.rowcount > 0
        finally:
            conn.close()

    @staticmethod
    def _row_to_entity(row: dict) -> DataSource:
        """将数据库行转换为实体"""
        return DataSource(
            id=row["id"],
            name=row["name"],
            url=row["url"],
            source_type=row["source_type"],
            enabled=bool(row["enabled"]),
            last_crawled=_safe_fromisoformat(row["last_crawled"]) if row.get("last_crawled") else None,
        )
