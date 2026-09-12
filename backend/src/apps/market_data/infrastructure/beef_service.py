"""
BeefService — 牛肉爬虫模块数据库操作服务层

将 4 个 Router（articles / article_crawler / cifer_monitor / meat_import）
中散落的 sqlite3 直连操作统一收归此处，Router 仅保留参数校验与调用。
"""

import contextlib
import hashlib
import json
import logging
import sqlite3
from datetime import datetime

logger = logging.getLogger(__name__)

# ── 默认数据库路径（通过 db_path 工具函数获取）──────────
from backend.utils.db_path import get_db_path

_DEFAULT_DB_PATH = get_db_path("beef_cattle_articles.db")

# ── 照片库文章过滤（标题前缀，列表/统计/筛选统一排除）──────────
# 爬虫会从部分源（如 FEGASACRUZ / Publiagro 玻利维亚）抓取"📷照片库|..."类图集文章，
# 这类内容不属于正常行情文章，一律不出现在列表/统计/筛选中。
_PHOTO_GALLERY_LIKE = "📷照片库%"

# update_article 允许更新的列白名单（动态 SET 子句防注入）
_ARTICLE_UPDATABLE_COLUMNS = frozenset(
    {"title", "content", "source", "url", "publish_time", "category", "product_type", "metadata"}
)


class BeefService:
    """牛肉爬虫模块数据库服务，统一管理 beef_cattle_articles.db 的所有读写操作。"""

    def __init__(self, db_path: str | None = None):
        self.db_path = db_path or _DEFAULT_DB_PATH

    # ── 连接管理 ─────────────────────────────────────────────

    def _get_conn(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path, timeout=30)
        conn.row_factory = sqlite3.Row
        return conn

    # ── 工具方法 ─────────────────────────────────────────────

    @staticmethod
    def get_url_hash(url: str) -> str:
        return hashlib.sha256(url.encode("utf-8")).hexdigest()[:32]

    @staticmethod
    def is_chinese(text: str, threshold: float = 0.5) -> bool:
        if not text:
            return False
        chi_count = sum(1 for c in text if "\u4e00" <= c <= "\u9fff")
        return (chi_count / len(text)) > threshold

    # ── Articles 查询 ──────────────────────────────────────

    def query_articles(
        self,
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
        allowed_sort = {"publish_time", "crawl_time", "source", "title", "created_at"}
        allowed_order = {"asc", "desc"}
        sort_by = sort_by if sort_by in allowed_sort else "publish_time"
        order = order if order in allowed_order else "desc"

        conditions = ["is_junk = 0", "title NOT LIKE ?"]
        params = [_PHOTO_GALLERY_LIKE]

        if keyword:
            fts_query = self._build_fts_query(keyword)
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
        count_sql = f"SELECT COUNT(*) AS cnt FROM articles {where_sql}"
        data_sql = f"""
            SELECT id, title, url, source, category, summary, publish_time, crawl_time, product_type, created_at
            FROM articles {where_sql}
            ORDER BY {sort_by} {order}
            LIMIT ? OFFSET ?
        """
        offset = (page - 1) * page_size

        with contextlib.closing(self._get_conn()) as conn:
            c = conn.cursor()
            total_row = c.execute(count_sql, params).fetchone()
            total = total_row["cnt"] if total_row else 0
            rows = c.execute(data_sql, params + [page_size, offset]).fetchall()
            items = [dict(r) for r in rows]

        return {"total": total, "page": page, "page_size": page_size, "items": items}

    def _build_fts_query(self, keyword: str) -> str:
        if not keyword:
            return ""
        if self.is_chinese(keyword, threshold=0.0):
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

    def get_all_sources(self) -> list:
        with contextlib.closing(self._get_conn()) as conn:
            rows = conn.execute(
                "SELECT source FROM articles WHERE source != '' AND is_junk = 0 AND title NOT LIKE ? "
                "GROUP BY source ORDER BY COUNT(*) DESC",
                (_PHOTO_GALLERY_LIKE,),
            ).fetchall()
        return [r["source"] for r in rows]

    def get_filter_options(self) -> dict:
        with contextlib.closing(self._get_conn()) as conn:
            sources = [
                r["source"]
                for r in conn.execute(
                    "SELECT source FROM articles WHERE source != '' AND is_junk = 0 AND title NOT LIKE ? "
                    "GROUP BY source ORDER BY COUNT(*) DESC",
                    (_PHOTO_GALLERY_LIKE,),
                ).fetchall()
            ]
            categories = [
                r["category"]
                for r in conn.execute(
                    "SELECT DISTINCT category FROM articles WHERE category != '' AND is_junk = 0 AND title NOT LIKE ? "
                    "ORDER BY category",
                    (_PHOTO_GALLERY_LIKE,),
                ).fetchall()
            ]
            product_types = [
                r["product_type"]
                for r in conn.execute(
                    "SELECT DISTINCT product_type FROM articles WHERE product_type != '' AND is_junk = 0 AND title NOT LIKE ? "
                    "ORDER BY product_type",
                    (_PHOTO_GALLERY_LIKE,),
                ).fetchall()
            ]
        return {"source": sources, "category": categories, "product_type": product_types}

    def get_articles_stats(self, cache_manager=None) -> dict:
        if cache_manager is not None:
            cached = cache_manager.get("articles_stats")
            if cached is not None:
                return cached

        with contextlib.closing(self._get_conn()) as conn:
            c = conn.cursor()
            total = c.execute(
                "SELECT COUNT(*) AS cnt FROM articles WHERE is_junk = 0 AND title NOT LIKE ?", (_PHOTO_GALLERY_LIKE,)
            ).fetchone()["cnt"]
            today = datetime.now().strftime("%Y-%m-%d")
            today_new = c.execute(
                "SELECT COUNT(*) AS cnt FROM articles WHERE crawl_time LIKE ? AND is_junk = 0 AND title NOT LIKE ?",
                (f"{today}%", _PHOTO_GALLERY_LIKE),
            ).fetchone()["cnt"]
            sources_rows = c.execute(
                "SELECT source, COUNT(*) AS cnt FROM articles WHERE is_junk = 0 AND title NOT LIKE ? "
                "GROUP BY source ORDER BY cnt DESC",
                (_PHOTO_GALLERY_LIKE,),
            ).fetchall()
            categories_rows = c.execute(
                "SELECT category, COUNT(*) AS cnt FROM articles WHERE is_junk = 0 AND title NOT LIKE ? "
                "GROUP BY category ORDER BY cnt DESC",
                (_PHOTO_GALLERY_LIKE,),
            ).fetchall()
            last_crawl_row = c.execute("SELECT crawl_time FROM articles ORDER BY crawl_time DESC LIMIT 1").fetchone()

        result = {
            "total": total,
            "today_new": today_new,
            "source_count": len(sources_rows),
            "last_crawl_time": last_crawl_row["crawl_time"] if last_crawl_row else None,
            "sources": [{"name": r["source"], "count": r["cnt"]} for r in sources_rows],
            "categories": [{"name": r["category"], "count": r["cnt"]} for r in categories_rows],
        }
        if cache_manager is not None:
            cache_manager.set("articles_stats", result, ttl=60)
        return result

    def update_article(self, article_id: int, data: dict) -> bool:
        """更新文章字段（列名必须命中 _ARTICLE_UPDATABLE_COLUMNS 白名单，防动态 SET 子句注入）"""
        if not data:
            return False
        invalid_columns = set(data) - _ARTICLE_UPDATABLE_COLUMNS
        if invalid_columns:
            raise ValueError(f"非法的文章更新列: {sorted(invalid_columns)}")
        set_clauses = []
        values = []
        for key, val in data.items():
            set_clauses.append(f"{key}=?")
            values.append(val)
        values.append(article_id)
        sql = f"UPDATE articles SET {', '.join(set_clauses)} WHERE id=?"
        with contextlib.closing(self._get_conn()) as conn:
            c = conn.cursor()
            c.execute(sql, values)
            conn.commit()
            return c.rowcount > 0

    def delete_article(self, article_id: int, cache_manager=None) -> bool:
        if cache_manager is not None:
            cache_manager.delete("articles_stats")
        with contextlib.closing(self._get_conn()) as conn:
            c = conn.cursor()
            c.execute("DELETE FROM articles WHERE id=?", (article_id,))
            conn.commit()
            return c.rowcount > 0

    def batch_delete_articles(self, article_ids: list, cache_manager=None) -> int:
        if cache_manager is not None:
            cache_manager.delete("articles_stats")
        if not article_ids:
            return 0
        placeholders = ",".join("?" * len(article_ids))
        with contextlib.closing(self._get_conn()) as conn:
            c = conn.cursor()
            sql = "DELETE FROM articles WHERE id IN (" + placeholders + ")"
            c.execute(sql, article_ids)
            conn.commit()
            return c.rowcount

    def get_categories(self) -> list:
        with contextlib.closing(self._get_conn()) as conn:
            rows = conn.execute(
                "SELECT DISTINCT category AS name FROM articles WHERE category != '' AND is_junk = 0 AND title NOT LIKE ? "
                "ORDER BY category",
                (_PHOTO_GALLERY_LIKE,),
            ).fetchall()
        return [{"id": str(i), "name": r["name"]} for i, r in enumerate(rows)]

    def get_tags(self) -> list:
        with contextlib.closing(self._get_conn()) as conn:
            rows = conn.execute(
                "SELECT DISTINCT source AS name FROM articles WHERE source != '' AND is_junk = 0 AND title NOT LIKE ? "
                "ORDER BY source",
                (_PHOTO_GALLERY_LIKE,),
            ).fetchall()
        return [{"id": str(i), "name": r["name"]} for i, r in enumerate(rows)]

    # ── Article Crawler 进度/日志 ───────────────────────────

    def insert_crawl_progress(
        self, running, current_spider, total_spiders, completed_spiders, spider_progress, start_time, updated_at
    ):
        with contextlib.closing(self._get_conn()) as conn:
            conn.execute(
                """INSERT OR REPLACE INTO crawl_progress
                   (id, running, current_spider, total_spiders, completed_spiders,
                    spider_progress, start_time, updated_at)
                VALUES (1, ?, ?, ?, ?, ?, ?, ?)""",
                (
                    1 if running else 0,
                    current_spider,
                    total_spiders,
                    completed_spiders,
                    spider_progress,
                    start_time,
                    updated_at,
                ),
            )
            conn.commit()

    def insert_crawl_log(self, started_at, status, total_new=0, detail="", ended_at=None):
        with contextlib.closing(self._get_conn()) as conn:
            if ended_at:
                conn.execute(
                    "INSERT INTO crawl_logs (started_at, ended_at, status, detail) VALUES (?, ?, ?, ?)",
                    (started_at, ended_at, status, detail),
                )
            else:
                conn.execute(
                    "INSERT INTO crawl_logs (started_at, status, total_new, detail) VALUES (?, ?, ?, ?)",
                    (started_at, status, total_new, detail),
                )
            conn.commit()

    def update_crawl_progress_stopped(self, updated_at):
        with contextlib.closing(self._get_conn()) as conn:
            conn.execute(
                "UPDATE crawl_progress SET running=0, updated_at=? WHERE id=1",
                (updated_at,),
            )
            conn.commit()

    def get_crawl_progress(self) -> dict | None:
        with contextlib.closing(self._get_conn()) as conn:
            c = conn.cursor()
            row = c.execute("SELECT * FROM crawl_progress ORDER BY updated_at DESC LIMIT 1").fetchone()
            if not row:
                return None
            return dict(row)

    def get_crawl_logs(self, limit: int = 10) -> list:
        with contextlib.closing(self._get_conn()) as conn:
            c = conn.cursor()
            rows = c.execute(
                "SELECT id, started_at, ended_at, status, total_new, detail "
                "FROM crawl_logs ORDER BY started_at DESC LIMIT ?",
                (limit,),
            ).fetchall()
            logs = []
            for r in rows:
                logs.append(
                    {
                        "id": r["id"],
                        "started_at": r["started_at"] or "",
                        "ended_at": r["ended_at"] or "",
                        "status": r["status"] or "",
                        "total_new": r["total_new"] or 0,
                        "detail": r["detail"] or "",
                    }
                )
            return logs

    # ── CIFER Monitor ──────────────────────────────────────

    def get_cifer_schedule_config(self) -> dict:
        with contextlib.closing(self._get_conn()) as conn:
            row = conn.execute("SELECT * FROM monitor_schedule_config WHERE id=1").fetchone()
            if row:

                def g(col, default):
                    try:
                        v = row[col]
                        return v if v is not None else default
                    except Exception as _exc:
                        logger.exception("Suppressed error in beef_service")
                        return default

                # 解析 cifer_categories JSON
                import json as _json

                cat_raw = g("cifer_categories", '["0101"]')
                try:
                    cifer_categories = _json.loads(cat_raw) if isinstance(cat_raw, str) else cat_raw
                except Exception as _exc:
                    logger.exception("Suppressed error in beef_service")
                    cifer_categories = ["0101"]
                return {
                    "enabled": bool(g("enabled", 1)),
                    "interval_hours": g("interval_hours", 24),
                    "cifer_enabled": bool(g("cifer_enabled", 1)),
                    "cifer_interval_hours": g("cifer_interval_hours", 24),
                    "cifer_categories": cifer_categories,
                    "updated_at": row["updated_at"] or "",
                }
            return {
                "enabled": True,
                "interval_hours": 24,
                "cifer_enabled": True,
                "cifer_interval_hours": 24,
                "cifer_categories": ["0101"],
                "updated_at": "",
            }

    def save_cifer_schedule_config(
        self, enabled, interval_hours, cifer_enabled, cifer_interval_hours, cifer_categories=None
    ):
        import json as _json

        categories_json = _json.dumps(cifer_categories or ["0101"])
        with contextlib.closing(self._get_conn()) as conn:
            conn.execute(
                """
                UPDATE monitor_schedule_config SET
                    enabled = ?, interval_hours = ?,
                    cifer_enabled = ?, cifer_interval_hours = ?,
                    cifer_categories = ?,
                    updated_at = datetime('now','localtime')
                WHERE id = 1
            """,
                (1 if enabled else 0, interval_hours, 1 if cifer_enabled else 0, cifer_interval_hours, categories_json),
            )
            conn.commit()

    def clear_cifer_change_records(self) -> int:
        with contextlib.closing(self._get_conn()) as conn:
            cursor = conn.execute("DELETE FROM monitor_change_records WHERE source = ?", ("海关总署CIFER查询",))
            deleted = cursor.rowcount
            conn.commit()
            return deleted

    def get_cifer_filter_options(self) -> dict:
        with contextlib.closing(self._get_conn()) as conn:

            def distinct(sql, *args):
                rows = conn.execute(sql, args).fetchall()
                result = []
                for r in rows:
                    val = r[0]
                    if val:
                        result.append(val)
                return sorted(set(result))

            cifer_countries = distinct(
                "SELECT DISTINCT country FROM monitor_enterprises WHERE source=?", "海关总署CIFER查询"
            )
            cifer_categories = distinct(
                "SELECT DISTINCT product_category FROM monitor_enterprises WHERE source=?", "海关总署CIFER查询"
            )
            cifer_statuses = distinct(
                "SELECT DISTINCT status FROM monitor_enterprises WHERE source=?", "海关总署CIFER查询"
            )
            cifer_enterprise_names = distinct(
                "SELECT DISTINCT enterprise_name FROM monitor_enterprises WHERE source=?", "海关总署CIFER查询"
            )
            cifer_rows = conn.execute(
                "SELECT product_types FROM monitor_enterprises WHERE source=? AND product_types != ''",
                ("海关总署CIFER查询",),
            ).fetchall()
            cifer_china_reg_nos = set()
            cifer_local_reg_nos = set()
            for row in cifer_rows:
                raw = row["product_types"]
                if not raw:
                    continue
                try:
                    extra = json.loads(raw)
                    china = (extra.get("china_reg_no") or "").strip()
                    local = (extra.get("local_reg_no") or "").strip()
                    if china:
                        cifer_china_reg_nos.add(china)
                    if local:
                        cifer_local_reg_nos.add(local)
                except Exception as _exc:
                    logger.exception("Suppressed error in beef_service")
                    continue

            return {
                "country": cifer_countries,
                "product_category": cifer_categories,
                "china_reg_no": sorted(cifer_china_reg_nos),
                "local_reg_no": sorted(cifer_local_reg_nos),
                "enterprise_name": cifer_enterprise_names,
                "status": cifer_statuses,
            }

    def get_cifer_enterprises(self, change_records=None) -> list:
        change_records = change_records or []
        prev_map = {}
        for cr in change_records:
            key = (
                cr.get("source", ""),
                (str(cr.get("enterprise_name") or "")).strip(),
                cr.get("register_no", ""),
                cr.get("product_category", ""),
            )
            prev_map[key] = cr.get("status", "")

        with contextlib.closing(self._get_conn()) as conn:
            rows = conn.execute(
                "SELECT * FROM monitor_enterprises WHERE source=? ORDER BY enterprise_name",
                ("海关总署CIFER查询",),
            ).fetchall()

            enterprises = []
            for r in rows:
                record = dict(r)
                key = (
                    record.get("source", ""),
                    (str(record.get("enterprise_name") or "")).strip(),
                    record.get("register_no", ""),
                    record.get("product_category", ""),
                )
                record["old_status"] = prev_map.get(key, "")
                enterprises.append(record)
            return enterprises

    def batch_delete_cifer_enterprises(self, ids) -> int:
        if not ids:
            return 0
        placeholders = ",".join("?" * len(ids))
        with contextlib.closing(self._get_conn()) as conn:
            cursor = conn.execute(
                f"DELETE FROM monitor_enterprises WHERE id IN ({placeholders}) AND source=?",
                ids + ["海关总署CIFER查询"],
            )
            conn.commit()
            return cursor.rowcount

    def clear_cifer_enterprises_by_categories(self, categories: list[str]) -> int:
        """按类别清除 CIFER 企业数据，保留未清除类别的数据

        Args:
            categories: 要清除的产品类别列表

        Returns:
            删除的行数
        """
        if not categories:
            return 0
        placeholders = ",".join("?" * len(categories))
        with contextlib.closing(self._get_conn()) as conn:
            cursor = conn.execute(
                f"DELETE FROM monitor_enterprises WHERE source=? AND product_category IN ({placeholders})",
                ["海关总署CIFER查询"] + list(categories),
            )
            conn.commit()
            return cursor.rowcount

    # ── Meat Import ────────────────────────────────────────

    def get_meat_schedule_config(self) -> dict:
        with contextlib.closing(self._get_conn()) as conn:
            row = conn.execute("SELECT * FROM monitor_schedule_config WHERE id=1").fetchone()
            if row:

                def g(col, default):
                    try:
                        v = row[col]
                        return v if v is not None else default
                    except Exception as _exc:
                        logger.exception("Suppressed error in beef_service")
                        return default

                return {
                    "enabled": bool(g("enabled", 1)),
                    "interval_hours": g("interval_hours", 24),
                    "meat_enabled": bool(g("meat_enabled", 1)),
                    "meat_interval_hours": g("meat_interval_hours", 24),
                    "updated_at": row["updated_at"] or "",
                }
            return {
                "enabled": True,
                "interval_hours": 24,
                "meat_enabled": True,
                "meat_interval_hours": 24,
                "updated_at": "",
            }

    def save_meat_schedule_config(self, enabled, interval_hours, meat_enabled, meat_interval_hours):
        with contextlib.closing(self._get_conn()) as conn:
            conn.execute(
                """
                UPDATE monitor_schedule_config SET
                    enabled = ?, interval_hours = ?,
                    meat_enabled = ?, meat_interval_hours = ?,
                    updated_at = datetime('now','localtime')
                WHERE id = 1
            """,
                (1 if enabled else 0, interval_hours, 1 if meat_enabled else 0, meat_interval_hours),
            )
            conn.commit()

    def clear_meat_change_records(self) -> int:
        with contextlib.closing(self._get_conn()) as conn:
            cursor = conn.execute("DELETE FROM monitor_change_records WHERE source = ?", ("输华肉类产品名单",))
            deleted = cursor.rowcount
            conn.commit()
            return deleted

    def get_meat_filter_options(self) -> dict:
        with contextlib.closing(self._get_conn()) as conn:

            def distinct(sql, *args):
                rows = conn.execute(sql, args).fetchall()
                result = []
                for r in rows:
                    val = r[0]
                    if val:
                        result.append(val)
                return sorted(set(result))

            meat_countries = distinct(
                "SELECT DISTINCT country FROM monitor_enterprises WHERE source=?", "输华肉类产品名单"
            )
            meat_categories = distinct(
                "SELECT DISTINCT product_category FROM monitor_enterprises WHERE source=?", "输华肉类产品名单"
            )
            meat_product_types = distinct(
                "SELECT DISTINCT product_types FROM monitor_enterprises WHERE source=? AND product_types != ''",
                "输华肉类产品名单",
            )
            meat_statuses = distinct(
                "SELECT DISTINCT status FROM monitor_enterprises WHERE source=?", "输华肉类产品名单"
            )
            meat_notes = distinct(
                "SELECT DISTINCT note FROM monitor_enterprises WHERE source=? AND note != ''", "输华肉类产品名单"
            )

            return {
                "country": meat_countries,
                "product_category": meat_categories,
                "product_types": meat_product_types,
                "status": meat_statuses,
                "note": meat_notes,
            }

    def get_meat_enterprises(self, change_records=None) -> list:
        change_records = change_records or []
        prev_map = {}
        for cr in change_records:
            key = (
                cr.get("source", ""),
                (str(cr.get("enterprise_name") or "")).strip(),
                cr.get("register_no", ""),
                cr.get("product_category", ""),
            )
            prev_map[key] = cr.get("status", "")

        with contextlib.closing(self._get_conn()) as conn:
            rows = conn.execute(
                "SELECT * FROM monitor_enterprises WHERE source=? ORDER BY enterprise_name",
                ("输华肉类产品名单",),
            ).fetchall()

            enterprises = []
            for r in rows:
                record = dict(r)
                key = (
                    record.get("source", ""),
                    (str(record.get("enterprise_name") or "")).strip(),
                    record.get("register_no", ""),
                    record.get("product_category", ""),
                )
                record["old_status"] = prev_map.get(key, "")
                enterprises.append(record)
            return enterprises

    def batch_delete_meat_enterprises(self, ids) -> int:
        if not ids:
            return 0
        placeholders = ",".join("?" * len(ids))
        with contextlib.closing(self._get_conn()) as conn:
            cursor = conn.execute(
                f"DELETE FROM monitor_enterprises WHERE id IN ({placeholders}) AND source=?",
                ids + ["输华肉类产品名单"],
            )
            conn.commit()
            return cursor.rowcount

    # ── Crawler Facade（委托 DDD CrawlerProcessService）─────────────────

    def start_crawler(self, name: str, **kwargs) -> tuple[bool, str]:
        """启动价格爬虫 — Facade 方法，Router 通过此方法间接访问 DDD 域服务"""
        from backend.src.apps.crawler.domain.services import CrawlerProcessService

        return CrawlerProcessService.start_crawler(name, **kwargs)

    def stop_crawler(self, name: str) -> None:
        """停止价格爬虫 — Facade 方法"""
        from backend.src.apps.crawler.domain.services import CrawlerProcessService

        CrawlerProcessService.stop_crawler(name)


# ── 模块级单例 ──────────────────────────────────────────────
beef_service = BeefService()
