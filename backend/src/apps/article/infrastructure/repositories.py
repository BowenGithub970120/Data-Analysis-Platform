"""文章管理领域 - 仓储实现"""

import json
import sqlite3
import uuid
from datetime import datetime
from typing import Any

from backend.utils.db_path import get_db_path

from ..domain.entities import Article, ArticleCategory, ArticleVersion
from ..domain.repositories import ArticleCategoryRepository, ArticleRepository, ArticleVersionRepository


def _generate_id() -> str:
    """生成 UUID"""
    return str(uuid.uuid4())


def _safe_fromisoformat(value: str | None) -> datetime | None:
    """安全解析 ISO 时间字符串，失败返回 None。"""
    if not value:
        return None
    try:
        return datetime.fromisoformat(value)
    except (ValueError, TypeError):
        return None


def _now_str() -> str:
    """获取当前时间字符串"""
    return datetime.now().isoformat()


def _loads_json_list(value: str | None) -> list:
    """解析 JSON 列表"""
    if not value:
        return []
    try:
        return json.loads(value)
    except (json.JSONDecodeError, TypeError):
        return []


class SQLiteArticleRepository(ArticleRepository):
    """文章 SQLite 仓储实现"""

    def __init__(self, db_path: str | None = None):
        self._db_path = db_path or get_db_path("article_management.db")

    def _get_connection(self):
        """获取数据库连接"""
        conn = sqlite3.connect(self._db_path, timeout=30)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA journal_mode=WAL")
        conn.execute("PRAGMA busy_timeout=30000")
        return conn

    def get_by_id(self, article_id: str) -> Article | None:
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
        self, criteria: dict[str, Any] | None = None, pagination: dict[str, Any] | None = None
    ) -> tuple[list[Article], int]:
        """获取文章列表"""
        conn = self._get_connection()
        try:
            query = "SELECT * FROM articles WHERE 1=1"
            params = []

            if criteria:
                if "keyword" in criteria and criteria["keyword"]:
                    query += " AND (title LIKE ? OR content LIKE ?)"
                    keyword = f"%{criteria['keyword']}%"
                    params.extend([keyword, keyword])
                if "category" in criteria and criteria["category"]:
                    query += " AND category = ?"
                    params.append(criteria["category"])
                if "status" in criteria and criteria["status"]:
                    query += " AND status = ?"
                    params.append(criteria["status"])

            count_query = query.replace("SELECT *", "SELECT COUNT(*)")
            total = conn.execute(count_query, params).fetchone()[0]

            query += " ORDER BY created_at DESC"

            if pagination:
                page = pagination.get("page", 1)
                page_size = pagination.get("page_size", 10)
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
            if not article.id:
                article.id = _generate_id()
                tags = json.dumps(article.tags or [], ensure_ascii=False)
                conn.execute(
                    """INSERT INTO articles
                       (id, title, content, summary, cover, category, tags, status, author, source, created_at, updated_at, publish_time)
                       VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                    (
                        article.id,
                        article.title,
                        article.content,
                        article.summary,
                        article.cover,
                        article.category,
                        tags,
                        article.status,
                        article.author,
                        article.source,
                        article.created_at.isoformat(),
                        article.updated_at.isoformat(),
                        article.publish_time.isoformat() if article.publish_time else None,
                    ),
                )
            else:
                tags = json.dumps(article.tags or [], ensure_ascii=False)
                conn.execute(
                    """UPDATE articles
                       SET title = ?, content = ?, summary = ?, cover = ?,
                           category = ?, tags = ?, status = ?, author = ?, source = ?,
                           updated_at = ?, publish_time = ?
                       WHERE id = ?""",
                    (
                        article.title,
                        article.content,
                        article.summary,
                        article.cover,
                        article.category,
                        tags,
                        article.status,
                        article.author,
                        article.source,
                        article.updated_at.isoformat(),
                        article.publish_time.isoformat() if article.publish_time else None,
                        article.id,
                    ),
                )
            conn.commit()
            return article
        finally:
            conn.close()

    def delete(self, article_id: str) -> bool:
        """删除文章"""
        conn = self._get_connection()
        try:
            cursor = conn.execute("DELETE FROM articles WHERE id = ?", (article_id,))
            conn.commit()
            return cursor.rowcount > 0
        finally:
            conn.close()

    def search(self, keyword: str, pagination: dict[str, Any] | None = None) -> tuple[list[Article], int]:
        """搜索文章"""
        return self.get_all(
            criteria={"keyword": keyword},
            pagination=pagination,
        )

    @staticmethod
    def _row_to_entity(row: dict) -> Article:
        """将数据库行转换为实体"""
        return Article(
            id=row["id"],
            title=row.get("title", ""),
            content=row.get("content", ""),
            summary=row.get("summary", ""),
            cover=row.get("cover", ""),
            category=row.get("category", ""),
            tags=_loads_json_list(row.get("tags")),
            status=row.get("status", "draft"),
            author=row.get("author", ""),
            source=row.get("source", "原创"),
            created_at=_safe_fromisoformat(row["created_at"]) or datetime.now(),
            updated_at=_safe_fromisoformat(row["updated_at"]) or datetime.now(),
            publish_time=_safe_fromisoformat(row["publish_time"]),
        )


class SQLiteArticleVersionRepository(ArticleVersionRepository):
    """文章版本 SQLite 仓储实现"""

    def __init__(self, db_path: str | None = None):
        self._db_path = db_path or get_db_path("article_versions.db")

    def _get_connection(self):
        """获取数据库连接"""
        conn = sqlite3.connect(self._db_path, timeout=30)
        conn.row_factory = sqlite3.Row
        return conn

    def get_by_id(self, version_id: int) -> ArticleVersion | None:
        """根据ID获取版本"""
        conn = self._get_connection()
        try:
            row = conn.execute("SELECT * FROM article_versions WHERE id = ?", (version_id,)).fetchone()
            if not row:
                return None
            return self._row_to_entity(dict(row))
        finally:
            conn.close()

    def get_by_article_id(self, article_id: str) -> list[ArticleVersion]:
        """根据文章ID获取所有版本"""
        conn = self._get_connection()
        try:
            rows = conn.execute(
                "SELECT * FROM article_versions WHERE article_id = ? ORDER BY version_number DESC",
                (article_id,),
            ).fetchall()
            return [self._row_to_entity(dict(row)) for row in rows]
        finally:
            conn.close()

    def get_latest_version(self, article_id: str) -> ArticleVersion | None:
        """获取文章最新版本"""
        conn = self._get_connection()
        try:
            row = conn.execute(
                "SELECT * FROM article_versions WHERE article_id = ? ORDER BY version_number DESC LIMIT 1",
                (article_id,),
            ).fetchone()
            if not row:
                return None
            return self._row_to_entity(dict(row))
        finally:
            conn.close()

    def save(self, version: ArticleVersion) -> ArticleVersion:
        """保存版本"""
        conn = self._get_connection()
        try:
            if version.id is None:
                cursor = conn.execute(
                    """INSERT INTO article_versions (article_id, version_number, content, changed_by, change_description, created_at)
                       VALUES (?, ?, ?, ?, ?, ?)""",
                    (
                        version.article_id,
                        version.version_number,
                        version.content,
                        version.changed_by,
                        version.change_description,
                        version.created_at.isoformat(),
                    ),
                )
                version.id = cursor.lastrowid
            else:
                conn.execute(
                    """UPDATE article_versions
                       SET content = ?, changed_by = ?, change_description = ?
                       WHERE id = ?""",
                    (
                        version.content,
                        version.changed_by,
                        version.change_description,
                        version.id,
                    ),
                )
            conn.commit()
            return version
        finally:
            conn.close()

    def delete_by_article_id(self, article_id: str) -> int:
        """删除文章的所有版本"""
        conn = self._get_connection()
        try:
            cursor = conn.execute("DELETE FROM article_versions WHERE article_id = ?", (article_id,))
            conn.commit()
            return cursor.rowcount
        finally:
            conn.close()

    @staticmethod
    def _row_to_entity(row: dict) -> ArticleVersion:
        """将数据库行转换为实体"""
        return ArticleVersion(
            id=row["id"],
            article_id=row["article_id"],
            version_number=row["version_number"],
            content=row.get("content", ""),
            changed_by=row.get("changed_by", ""),
            change_description=row.get("change_description", ""),
            created_at=_safe_fromisoformat(row["created_at"]) or datetime.now(),
        )


class SQLiteArticleCategoryRepository(ArticleCategoryRepository):
    """文章分类 SQLite 仓储实现"""

    def __init__(self, db_path: str | None = None):
        self._db_path = db_path or get_db_path("article_categories.db")

    def _get_connection(self):
        """获取数据库连接"""
        conn = sqlite3.connect(self._db_path, timeout=30)
        conn.row_factory = sqlite3.Row
        return conn

    def get_by_id(self, category_id: int) -> ArticleCategory | None:
        """根据ID获取分类"""
        conn = self._get_connection()
        try:
            row = conn.execute("SELECT * FROM article_categories WHERE id = ?", (category_id,)).fetchone()
            if not row:
                return None
            return self._row_to_entity(dict(row))
        finally:
            conn.close()

    def get_by_name(self, name: str) -> ArticleCategory | None:
        """根据名称获取分类"""
        conn = self._get_connection()
        try:
            row = conn.execute("SELECT * FROM article_categories WHERE name = ?", (name,)).fetchone()
            if not row:
                return None
            return self._row_to_entity(dict(row))
        finally:
            conn.close()

    def get_all(self, enabled_only: bool = False) -> list[ArticleCategory]:
        """获取所有分类"""
        conn = self._get_connection()
        try:
            query = "SELECT * FROM article_categories"
            if enabled_only:
                query += " WHERE enabled = 1"
            query += " ORDER BY sort_order, name"

            rows = conn.execute(query).fetchall()
            return [self._row_to_entity(dict(row)) for row in rows]
        finally:
            conn.close()

    def get_children(self, parent_id: int) -> list[ArticleCategory]:
        """获取子分类"""
        conn = self._get_connection()
        try:
            rows = conn.execute(
                "SELECT * FROM article_categories WHERE parent_id = ? ORDER BY sort_order, name",
                (parent_id,),
            ).fetchall()
            return [self._row_to_entity(dict(row)) for row in rows]
        finally:
            conn.close()

    def save(self, category: ArticleCategory) -> ArticleCategory:
        """保存分类"""
        conn = self._get_connection()
        try:
            if category.id is None:
                cursor = conn.execute(
                    """INSERT INTO article_categories (name, description, parent_id, sort_order, enabled)
                       VALUES (?, ?, ?, ?, ?)""",
                    (
                        category.name,
                        category.description,
                        category.parent_id,
                        category.sort_order,
                        1 if category.enabled else 0,
                    ),
                )
                category.id = cursor.lastrowid
            else:
                conn.execute(
                    """UPDATE article_categories
                       SET name = ?, description = ?, parent_id = ?, sort_order = ?, enabled = ?
                       WHERE id = ?""",
                    (
                        category.name,
                        category.description,
                        category.parent_id,
                        category.sort_order,
                        1 if category.enabled else 0,
                        category.id,
                    ),
                )
            conn.commit()
            return category
        finally:
            conn.close()

    def delete(self, category_id: int) -> bool:
        """删除分类"""
        conn = self._get_connection()
        try:
            cursor = conn.execute("DELETE FROM article_categories WHERE id = ?", (category_id,))
            conn.commit()
            return cursor.rowcount > 0
        finally:
            conn.close()

    @staticmethod
    def _row_to_entity(row: dict) -> ArticleCategory:
        """将数据库行转换为实体"""
        return ArticleCategory(
            id=row["id"],
            name=row["name"],
            description=row.get("description", ""),
            parent_id=row["parent_id"],
            sort_order=row.get("sort_order", 0),
            enabled=bool(row.get("enabled", 1)),
        )
