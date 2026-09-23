"""
海关监听数据模块
负责 monitor_enterprises, monitor_change_records, monitor_schedule_config 表的 CRUD 操作
"""

import json
import logging
import sqlite3

try:
    from backend.src.shared.common.sql_helpers import safe_identifier
except ModuleNotFoundError:
    from utils.sql_helpers import safe_identifier  # Scrapy 子进程 fallback (PYTHONPATH=backend/)
from backend.src.apps.beef_crawler.db_modules import get_conn

logger = logging.getLogger(__name__)


def init_monitor_db():
    """初始化监听相关表结构"""
    from backend.src.apps.beef_crawler.config import DB_PATH

    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()

    c.executescript("""
        -- Monitor enterprises table (CIFER + Meat import list)
        CREATE TABLE IF NOT EXISTS monitor_enterprises (
            id                  INTEGER PRIMARY KEY AUTOINCREMENT,
            source              TEXT NOT NULL,
            enterprise_name     TEXT NOT NULL,
            register_no         TEXT,
            country             TEXT,
            region              TEXT,
            product_category    TEXT,
            product_types       TEXT,
            status              TEXT,
            note                TEXT,
            url                 TEXT,
            publish_time        TEXT,
            crawl_time          TEXT DEFAULT (datetime('now','localtime')),
            UNIQUE(source, enterprise_name, register_no, product_category)
        );
        CREATE INDEX IF NOT EXISTS idx_monitor_source ON monitor_enterprises(source);
        CREATE INDEX IF NOT EXISTS idx_monitor_country ON monitor_enterprises(country);
        CREATE INDEX IF NOT EXISTS idx_monitor_status ON monitor_enterprises(status);

        -- Monitor progress table (track crawl progress for 3 sources)
        CREATE TABLE IF NOT EXISTS monitor_progress (
            id              INTEGER PRIMARY KEY CHECK (id = 1),
            cifer_running   INTEGER DEFAULT 0,
            cifer_progress  REAL DEFAULT 0,
            cifer_current_page INTEGER DEFAULT 0,
            cifer_total_pages INTEGER DEFAULT 0,
            meat_running    INTEGER DEFAULT 0,
            meat_progress   REAL DEFAULT 0,
            meat_current_page INTEGER DEFAULT 0,
            meat_total_pages INTEGER DEFAULT 0,
            suspended_running INTEGER DEFAULT 0,
            suspended_progress REAL DEFAULT 0,
            suspended_current_page INTEGER DEFAULT 0,
            suspended_total_pages INTEGER DEFAULT 0,
            updated_at      TEXT DEFAULT (datetime('now','localtime'))
        );
        INSERT OR IGNORE INTO monitor_progress(id) VALUES(1);

        -- Monitor change records table
        CREATE TABLE IF NOT EXISTS monitor_change_records (
            id                  INTEGER PRIMARY KEY AUTOINCREMENT,
            source              TEXT NOT NULL,
            enterprise_name     TEXT NOT NULL,
            register_no         TEXT,
            change_type         TEXT NOT NULL,
            old_status          TEXT,
            new_status          TEXT,
            detected_at         TEXT DEFAULT (datetime('now','localtime'))
        );
        CREATE INDEX IF NOT EXISTS idx_monitor_changes_time ON monitor_change_records(detected_at DESC);
        CREATE INDEX IF NOT EXISTS idx_monitor_change_type ON monitor_change_records(change_type);

        -- Monitor schedule config (supports 3 independent data sources)
        CREATE TABLE IF NOT EXISTS monitor_schedule_config (
            id       INTEGER PRIMARY KEY CHECK (id = 1),
            enabled  INTEGER DEFAULT 1,
            interval_hours REAL DEFAULT 24,
            cifer_interval_hours REAL DEFAULT 24,
            meat_interval_hours REAL DEFAULT 24,
            suspended_interval_hours REAL DEFAULT 24,
            cifer_enabled INTEGER DEFAULT 1,
            meat_enabled INTEGER DEFAULT 1,
            suspended_enabled INTEGER DEFAULT 1,
            cifer_categories TEXT DEFAULT '["0101"]',
            updated_at TEXT DEFAULT (datetime('now','localtime'))
        );
        INSERT OR IGNORE INTO monitor_schedule_config(id, enabled, interval_hours, cifer_interval_hours, meat_interval_hours, suspended_interval_hours, cifer_enabled, meat_enabled, suspended_enabled, cifer_categories)
        VALUES(1, 1, 24, 24, 24, 24, 1, 1, 1, '["0101"]');
    """)
    conn.commit()
    # 安全迁移：为已有数据库添加 cifer_categories 列（列已存在则跳过）
    try:
        conn.execute("ALTER TABLE monitor_schedule_config ADD COLUMN cifer_categories TEXT DEFAULT '[\"0101\"]'")
        conn.commit()
    except sqlite3.OperationalError:
        pass  # 列已存在，静默跳过

    # 安全迁移：UNIQUE 约束增加 product_category（支持同企业注册多产品类别）
    _migrate_unique_with_product_category(conn)

    conn.close()


def _migrate_unique_with_product_category(conn):
    """迁移 monitor_enterprises 表的 UNIQUE 约束，增加 product_category 字段

    SQLite 不支持 ALTER CONSTRAINT，需要重建表：
    1. 创建新表（含新约束）
    2. 复制数据（按新约束去重，保留最新记录）
    3. 删旧表、重命名新表
    """
    # 检查当前 UNIQUE 约束是否已包含 product_category
    schema_rows = conn.execute(
        "SELECT sql FROM sqlite_master WHERE type='table' AND name='monitor_enterprises'"
    ).fetchall()
    if not schema_rows:
        return

    current_sql = schema_rows[0][0]
    # 精确匹配 UNIQUE 约束行中是否包含 product_category
    import re

    unique_match = re.search(r"UNIQUE\s*\(([^)]+)\)", current_sql)
    if unique_match and "product_category" in unique_match.group(1):
        # UNIQUE 约束已包含 product_category，无需迁移
        return

    logger.info("[MonitorDB] 迁移 UNIQUE 约束：增加 product_category...")
    try:
        # 步骤1: 创建新表（crawl_time 不用 DEFAULT 函数，避免 SQLite 限制）
        conn.execute("""
            CREATE TABLE IF NOT EXISTS monitor_enterprises_new (
                id                  INTEGER PRIMARY KEY AUTOINCREMENT,
                source              TEXT NOT NULL,
                enterprise_name     TEXT NOT NULL,
                register_no         TEXT,
                country             TEXT,
                region              TEXT,
                product_category    TEXT,
                product_types       TEXT,
                status              TEXT,
                note                TEXT,
                url                 TEXT,
                publish_time        TEXT,
                crawl_time          TEXT,
                UNIQUE(source, enterprise_name, register_no, product_category)
            )
        """)

        # 步骤2: 复制数据（按新约束去重，保留最新记录）
        conn.execute("""
            INSERT OR IGNORE INTO monitor_enterprises_new
                (id, source, enterprise_name, register_no, country, region,
                 product_category, product_types, status, note, url, publish_time, crawl_time)
            SELECT id, source, enterprise_name, register_no, country, region,
                 product_category, product_types, status, note, url, publish_time, crawl_time
            FROM monitor_enterprises
            ORDER BY crawl_time DESC
        """)

        # 步骤3: 替换旧表
        conn.execute("DROP TABLE monitor_enterprises")
        conn.execute("ALTER TABLE monitor_enterprises_new RENAME TO monitor_enterprises")

        # 步骤4: 重建索引
        conn.execute("CREATE INDEX IF NOT EXISTS idx_monitor_source ON monitor_enterprises(source)")
        conn.execute("CREATE INDEX IF NOT EXISTS idx_monitor_country ON monitor_enterprises(country)")
        conn.execute("CREATE INDEX IF NOT EXISTS idx_monitor_status ON monitor_enterprises(status)")
        conn.execute("CREATE INDEX IF NOT EXISTS idx_monitor_category ON monitor_enterprises(product_category)")

        conn.commit()
        logger.info("[MonitorDB] UNIQUE 约束迁移完成")
    except Exception as e:
        logger.warning(f"[MonitorDB] UNIQUE 约束迁移失败（不影响现有功能）: {e}")
        # 回滚迁移，确保不丢数据
        try:
            conn.rollback()
        except Exception as e:
            logger.exception("Unexpected error in monitor_db")

            pass


# ─────────────────────────────────────────────
# 进度追踪管理
# ─────────────────────────────────────────────


def get_monitor_progress() -> dict:
    """获取所有爬虫的进度"""
    with get_conn() as conn:
        row = conn.execute("SELECT * FROM monitor_progress WHERE id=1").fetchone()
        if row:
            return {
                "cifer": {
                    "running": bool(row["cifer_running"]),
                    "progress": row["cifer_progress"] or 0,
                    "current_page": row["cifer_current_page"] or 0,
                    "total_pages": row["cifer_total_pages"] or 0,
                },
                "meat": {
                    "running": bool(row["meat_running"]),
                    "progress": row["meat_progress"] or 0,
                    "current_page": row["meat_current_page"] or 0,
                    "total_pages": row["meat_total_pages"] or 0,
                },
                "updated_at": row["updated_at"] or "",
            }
        return {
            "cifer": {"running": False, "progress": 0, "current_page": 0, "total_pages": 0},
            "meat": {"running": False, "progress": 0, "current_page": 0, "total_pages": 0},
            "updated_at": "",
        }


# 爬虫名称映射（统一维护）
_SPIDER_PREFIX_MAP = {
    "cifer": "cifer",
    "meat": "meat",
    "suspended": "suspended",
}


def _get_spider_prefix(spider_name: str) -> str | None:
    """获取爬虫对应的数据库字段前缀"""
    prefix = _SPIDER_PREFIX_MAP.get(spider_name)
    if not prefix:
        logger.error(f"[MonitorDB] 未知的爬虫名称: {spider_name}")
    return prefix


def update_monitor_progress(
    spider_name: str,
    running: bool = None,
    progress: float = None,
    current_page: int = None,
    total_pages: int = None,
) -> None:
    """
    更新爬虫进度
    spider_name: 'cifer', 'meat'
    """
    prefix = _get_spider_prefix(spider_name)
    if not prefix:
        return
    safe_identifier(prefix)  # 二次校验，防御注入

    updates = []
    values = []

    if running is not None:
        updates.append(f"{prefix}_running = ?")
        values.append(1 if running else 0)
    if progress is not None:
        updates.append(f"{prefix}_progress = ?")
        values.append(progress)
    if current_page is not None:
        updates.append(f"{prefix}_current_page = ?")
        values.append(current_page)
    if total_pages is not None:
        updates.append(f"{prefix}_total_pages = ?")
        values.append(total_pages)

    if updates:
        updates.append("updated_at = datetime('now','localtime')")
        values.append(1)  # id

        sql = f"UPDATE monitor_progress SET {', '.join(updates)} WHERE id = ?"
        with get_conn() as conn:
            conn.execute(sql, values)


def reset_monitor_progress(spider_name: str) -> None:
    """
    重置爬虫进度（爬取完成后调用）
    spider_name: 'cifer', 'meat'
    """
    prefix = _get_spider_prefix(spider_name)
    if not prefix:
        return
    safe_identifier(prefix)  # 二次校验，防御注入

    with get_conn() as conn:
        conn.execute(f"""
            UPDATE monitor_progress SET
                {prefix}_running = 0,
                {prefix}_progress = 0,
                {prefix}_current_page = 0,
                {prefix}_total_pages = 0,
                updated_at = datetime('now','localtime')
            WHERE id = 1
        """)


# ─────────────────────────────────────────────
# 监听配置管理
# ─────────────────────────────────────────────


def get_monitor_schedule_config() -> dict:
    """Get monitor schedule config (supports 3 independent data sources)"""
    with get_conn() as conn:
        row = conn.execute("SELECT * FROM monitor_schedule_config WHERE id=1").fetchone()
        if row:
            # Safely get column values
            def safe_get(col_name, default):
                try:
                    val = row[col_name]
                    return val if val is not None else default
                except (KeyError, IndexError):
                    return default

            return {
                "enabled": bool(row["enabled"]),
                "interval_hours": row["interval_hours"] or 24,
                # 3 data source independent config
                "cifer_enabled": bool(safe_get("cifer_enabled", 1)),
                "cifer_interval_hours": safe_get("cifer_interval_hours", 24),
                "cifer_categories": json.loads(safe_get("cifer_categories", '["0101"]')),
                "meat_enabled": bool(safe_get("meat_enabled", 1)),
                "meat_interval_hours": safe_get("meat_interval_hours", 24),
                "updated_at": row["updated_at"] or "",
            }
        return {
            "enabled": True,
            "interval_hours": 24,
            "cifer_enabled": True,
            "cifer_interval_hours": 24,
            "cifer_categories": ["0101"],
            "meat_enabled": True,
            "meat_interval_hours": 24,
            "updated_at": "",
        }


def save_monitor_schedule_config(
    enabled: bool,
    interval_hours: float,
    cifer_enabled: bool = True,
    cifer_interval_hours: float = 24,
    meat_enabled: bool = True,
    meat_interval_hours: float = 24,
    cifer_categories: list[str] | None = None,
) -> None:
    """保存监听定时配置(支持三个数据源独立配置)"""
    categories_json = json.dumps(cifer_categories or ["0101"])
    with get_conn() as conn:
        conn.execute(
            """UPDATE monitor_schedule_config SET
                enabled = ?,
                interval_hours = ?,
                cifer_enabled = ?,
                cifer_interval_hours = ?,
                meat_enabled = ?,
                meat_interval_hours = ?,
                cifer_categories = ?,
                updated_at = datetime('now','localtime')
            WHERE id = 1""",
            (
                1 if enabled else 0,
                interval_hours,
                1 if cifer_enabled else 0,
                cifer_interval_hours,
                1 if meat_enabled else 0,
                meat_interval_hours,
                categories_json,
            ),
        )


# ─────────────────────────────────────────────
# 监听企业数据管理
# ─────────────────────────────────────────────


def insert_monitor_enterprise(enterprise: dict) -> bool:
    """
    插入监听企业数据。
    注意：监听爬虫每次都会清空对应数据源的旧数据，因此这里使用纯插入。
    """
    with get_conn() as conn:
        try:
            conn.execute(
                """
                INSERT INTO monitor_enterprises
                    (source, enterprise_name, register_no, country, region,
                     product_category, product_types, status, note, url, publish_time, crawl_time)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, datetime('now','localtime'))
            """,
                (
                    enterprise.get("source", ""),
                    enterprise.get("enterprise_name", ""),
                    enterprise.get("register_no", ""),
                    enterprise.get("country", ""),
                    enterprise.get("region", ""),
                    enterprise.get("product_category", ""),
                    enterprise.get("product_types", ""),
                    enterprise.get("status", ""),
                    enterprise.get("note", ""),
                    enterprise.get("url", ""),
                    enterprise.get("publish_time", ""),
                ),
            )
            return True
        except Exception as e:
            logger.error(f"插入监听企业数据失败: {e}")
            return False


def clear_monitor_enterprises_by_source(source: str) -> int:
    """清空指定数据源的监听企业数据，返回删除的行数"""
    with get_conn() as conn:
        cursor = conn.execute("DELETE FROM monitor_enterprises WHERE source = ?", (source,))
        deleted = cursor.rowcount
        conn.commit()
        logger.info(f"[MonitorDB] 清空数据源 {source}，删除 {deleted} 条记录")
        return deleted


def clear_monitor_enterprises_by_source_and_categories(source: str, categories: list[str]) -> int:
    """清空指定数据源中特定类别的监听企业数据，保留其他类别不变

    Args:
        source: 数据来源（如 '海关总署CIFER查询'）
        categories: 要清除的产品类别列表（如 ['0101-牛肉产品', '0102-猪肉产品']）

    Returns:
        删除的行数
    """
    if not categories:
        return 0
    with get_conn() as conn:
        placeholders = ",".join("?" * len(categories))
        cursor = conn.execute(
            f"DELETE FROM monitor_enterprises WHERE source = ? AND product_category IN ({placeholders})",
            [source] + list(categories),
        )
        deleted = cursor.rowcount
        conn.commit()
        logger.info(f"[MonitorDB] 按类别清空数据源 {source}，categories={categories}，删除 {deleted} 条记录")
        return deleted


def get_monitor_enterprises(page: int = 1, page_size: int = 100) -> dict:
    """获取监听企业数据(带统计信息)"""
    offset = (page - 1) * page_size
    with get_conn() as conn:
        rows = conn.execute(
            """
            SELECT * FROM monitor_enterprises
            ORDER BY crawl_time DESC
            LIMIT ? OFFSET ?
        """,
            (page_size, offset),
        ).fetchall()
        enterprises = [
            {
                "id": r["id"],
                "source": r["source"],
                "enterprise_name": r["enterprise_name"],
                "register_no": r["register_no"],
                "country": r["country"],
                "region": r["region"],
                "product_category": r["product_category"],
                "product_types": r["product_types"],
                "status": r["status"],
                "note": r.get("note", ""),
                "url": r["url"],
                "publish_time": r["publish_time"],
                "crawl_time": r["crawl_time"],
            }
            for r in rows
        ]

        cifer_row = conn.execute(
            "SELECT COUNT(*) as cnt FROM monitor_enterprises WHERE source = ?", ("海关总署CIFER查询",)
        ).fetchone()
        cifer_count = cifer_row["cnt"] if cifer_row else 0

        meat_row = conn.execute(
            "SELECT COUNT(*) as cnt FROM monitor_enterprises WHERE source = ?", ("输华肉类产品名单",)
        ).fetchone()
        meat_import_count = meat_row["cnt"] if meat_row else 0

        last_update_row = conn.execute(
            "SELECT crawl_time FROM monitor_enterprises ORDER BY crawl_time DESC LIMIT 1"
        ).fetchone()
        last_update = last_update_row["crawl_time"][:10] if last_update_row else "-"

        change_rows = conn.execute("""
            SELECT * FROM monitor_change_records
            ORDER BY detected_at DESC
            LIMIT 20
        """).fetchall()
        change_records = [
            {
                "id": r["id"],
                "source": r["source"],
                "enterprise_name": r["enterprise_name"],
                "register_no": r["register_no"],
                "change_type": r["change_type"],
                "old_status": r["old_status"],
                "new_status": r["new_status"],
                "detected_at": r["detected_at"],
            }
            for r in change_rows
        ]

        new_count = len([c for c in change_records if c["change_type"] == "新增"])
        removed_count = len([c for c in change_records if c["change_type"] == "取消"])
        updated_count = len([c for c in change_records if c["change_type"] == "变更"])

        return {
            "enterprises": enterprises,
            "stats": {
                "total_enterprises": cifer_count + meat_import_count,
                "cifer_count": cifer_count,
                "meat_import_count": meat_import_count,
                "last_update": last_update,
            },
            "change_summary": {
                "total": new_count + removed_count + updated_count,
                "new_count": new_count,
                "removed_count": removed_count,
                "updated_count": updated_count,
            },
            "change_records": change_records,
        }


def get_monitor_filter_options() -> dict:
    """获取海关监听数据的全库筛选选项（DISTINCT 查询，不受分页影响）"""
    with get_conn() as conn:

        def distinct(sql, *args):
            rows = conn.execute(sql, args).fetchall()
            return sorted([r[0] for r in rows if r[0]])

        # CIFER 准入工厂筛选项
        cifer_countries = distinct(
            "SELECT DISTINCT country FROM monitor_enterprises WHERE source=?", "海关总署CIFER查询"
        )
        cifer_categories = distinct(
            "SELECT DISTINCT product_category FROM monitor_enterprises WHERE source=?", "海关总署CIFER查询"
        )
        cifer_statuses = distinct("SELECT DISTINCT status FROM monitor_enterprises WHERE source=?", "海关总署CIFER查询")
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
            raw = row[0]
            if not raw:
                continue
            try:
                import json

                extra = json.loads(raw)
                china_reg_no = (extra.get("china_reg_no") or "").strip()
                local_reg_no = (extra.get("local_reg_no") or "").strip()
                if china_reg_no:
                    cifer_china_reg_nos.add(china_reg_no)
                if local_reg_no:
                    cifer_local_reg_nos.add(local_reg_no)
            except Exception:
                logger.exception("Unexpected error in monitor_db")

                continue

        cifer_china_reg_nos = sorted(cifer_china_reg_nos)
        cifer_local_reg_nos = sorted(cifer_local_reg_nos)

        # 输华肉类名单筛选项
        meat_countries = distinct("SELECT DISTINCT country FROM monitor_enterprises WHERE source=?", "输华肉类产品名单")
        meat_categories = distinct(
            "SELECT DISTINCT product_category FROM monitor_enterprises WHERE source=?", "输华肉类产品名单"
        )
        meat_product_types = distinct(
            "SELECT DISTINCT product_types FROM monitor_enterprises WHERE source=?", "输华肉类产品名单"
        )
        meat_statuses = distinct("SELECT DISTINCT status FROM monitor_enterprises WHERE source=?", "输华肉类产品名单")
        meat_notes = distinct(
            "SELECT DISTINCT note FROM monitor_enterprises WHERE source=? AND note != ''", "输华肉类产品名单"
        )

        # 全局国家列表（合并两个数据源，去重排序）
        all_countries = sorted(set(cifer_countries) | set(meat_countries))

        return {
            "all_countries": all_countries,
            "cifer": {
                "country": cifer_countries,
                "product_category": cifer_categories,
                "china_reg_no": cifer_china_reg_nos,
                "local_reg_no": cifer_local_reg_nos,
                "enterprise_name": cifer_enterprise_names,
                "status": cifer_statuses,
            },
            "meat": {
                "country": meat_countries,
                "product_category": meat_categories,
                "product_types": meat_product_types,
                "status": meat_statuses,
                "note": meat_notes,
            },
        }


def get_all_monitor_enterprises() -> list:
    """获取所有监听企业数据(不分页)"""
    with get_conn() as conn:
        rows = conn.execute("""
            SELECT * FROM monitor_enterprises
            ORDER BY source, enterprise_name
        """).fetchall()
        return [
            {
                "id": r["id"],
                "source": r["source"],
                "enterprise_name": r["enterprise_name"],
                "register_no": r["register_no"],
                "country": r["country"],
                "region": r["region"],
                "product_category": r["product_category"],
                "product_types": r["product_types"],
                "status": r["status"],
                "note": r.get("note", ""),
                "url": r["url"],
                "publish_time": r["publish_time"],
                "crawl_time": r["crawl_time"],
            }
            for r in rows
        ]


def batch_delete_monitor_enterprises(ids: list) -> int:
    """批量删除监听企业记录，返回实际删除数量"""
    if not ids:
        return 0
    placeholders = ",".join("?" for _ in ids)
    with get_conn() as conn:
        cursor = conn.execute(
            f"DELETE FROM monitor_enterprises WHERE id IN ({placeholders})",
            ids,
        )
        deleted = cursor.rowcount
        conn.commit()
        logger.info(f"[MonitorDB] 批量删除 {deleted} 条企业记录")
        return deleted


# ─────────────────────────────────────────────
# 变化记录管理
# ─────────────────────────────────────────────


def add_monitor_change_record(change: dict) -> None:
    """添加变化记录"""
    with get_conn() as conn:
        conn.execute(
            """
            INSERT INTO monitor_change_records
                (source, enterprise_name, register_no, change_type, old_status, new_status)
            VALUES (?, ?, ?, ?, ?, ?)
        """,
            (
                change.get("source", ""),
                change.get("enterprise_name", ""),
                change.get("register_no", ""),
                change.get("change_type", ""),
                change.get("old_status", ""),
                change.get("new_status", ""),
            ),
        )


def get_monitor_change_records(limit: int = 100) -> list:
    """获取变化记录"""
    with get_conn() as conn:
        rows = conn.execute(
            """
            SELECT * FROM monitor_change_records
            ORDER BY detected_at DESC
            LIMIT ?
        """,
            (limit,),
        ).fetchall()
        return [
            {
                "id": r["id"],
                "source": r["source"],
                "enterprise_name": r["enterprise_name"],
                "register_no": r["register_no"],
                "change_type": r["change_type"],
                "old_status": r["old_status"],
                "new_status": r["new_status"],
                "detected_at": r["detected_at"],
            }
            for r in rows
        ]


def detect_monitor_changes(previous_enterprises: list = None) -> dict:
    """
    检测监听数据变化，对比当前数据与传入的旧快照，返回新增/取消/变更的企业。
    必须传入 previous_enterprises（清空旧数据前读取的快照）。
    若不传则跳过检测，返回空结果。
    """
    import logging

    logger = logging.getLogger(__name__)

    # 未传旧快照则无法对比，直接返回
    if previous_enterprises is None:
        logger.info("[变化检测] 未传旧快照，跳过变化检测")
        return {"total": 0, "new_count": 0, "removed_count": 0, "updated_count": 0}

    current_enterprises = get_all_monitor_enterprises()
    current_map = {
        (e["source"], e["enterprise_name"], e["register_no"], e.get("product_category", "")): e
        for e in current_enterprises
    }

    prev_map = {
        (e["source"], e["enterprise_name"], e["register_no"], e.get("product_category", "")): e
        for e in previous_enterprises
    }

    new_count = 0
    removed_count = 0
    updated_count = 0
    changes_detected = []

    for key, current in current_map.items():
        if key not in prev_map:
            new_count += 1
            changes_detected.append(
                {
                    "source": current["source"],
                    "enterprise_name": current["enterprise_name"],
                    "register_no": current["register_no"],
                    "change_type": "新增",
                    "old_status": "",
                    "new_status": current.get("status", ""),
                }
            )
        else:
            prev = prev_map[key]
            if prev.get("status") != current.get("status"):
                updated_count += 1
                changes_detected.append(
                    {
                        "source": current["source"],
                        "enterprise_name": current["enterprise_name"],
                        "register_no": current["register_no"],
                        "change_type": "变更",
                        "old_status": prev.get("status", ""),
                        "new_status": current.get("status", ""),
                    }
                )

    for key, prev in prev_map.items():
        if key not in current_map:
            removed_count += 1
            changes_detected.append(
                {
                    "source": prev["source"],
                    "enterprise_name": prev["enterprise_name"],
                    "register_no": prev["register_no"],
                    "change_type": "取消",
                    "old_status": prev.get("status", ""),
                    "new_status": "",
                }
            )

    for change in changes_detected:
        add_monitor_change_record(change)

    total = new_count + removed_count + updated_count
    if total > 0:
        logger.info(f"[变化检测] 新增: {new_count}, 取消: {removed_count}, 变更: {updated_count}")

    return {
        "total": total,
        "new_count": new_count,
        "removed_count": removed_count,
        "updated_count": updated_count,
    }


__all__ = [
    "init_monitor_db",
    "get_monitor_schedule_config",
    "save_monitor_schedule_config",
    "insert_monitor_enterprise",
    "get_monitor_enterprises",
    "get_all_monitor_enterprises",
    "get_monitor_filter_options",
    "add_monitor_change_record",
    "get_monitor_change_records",
    "detect_monitor_changes",
    "get_monitor_progress",
    "update_monitor_progress",
    "reset_monitor_progress",
]
