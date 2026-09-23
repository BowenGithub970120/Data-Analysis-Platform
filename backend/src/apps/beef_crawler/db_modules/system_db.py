"""
系统数据模块
负责 scheduler_config, crawl_logs, spider_schedule, crawl_progress, spider_crawl_state 表的 CRUD 操作
"""

import contextlib
import json
import logging
import sqlite3
from datetime import datetime

try:
    from backend.src.shared.common.sql_helpers import safe_identifier
except ModuleNotFoundError:
    from utils.sql_helpers import safe_identifier  # Scrapy 子进程 fallback (PYTHONPATH=backend/)
from backend.src.apps.beef_crawler.db_modules import get_conn

logger = logging.getLogger(__name__)


# ─── WebSocket 广播辅助函数 ───────────────────────────────────────────


def _broadcast_crawl_progress():
    """广播爬取进度到所有客户端（静默降级）"""
    try:
        from backend.src.apps.beef_crawler.websocket_service import broadcast_crawl_progress

        progress = get_crawl_progress()
        broadcast_crawl_progress(progress)
    except Exception as _exc:
        logger.exception("Suppressed error in system_db")
        pass  # WebSocket 不可用时静默降级


# 当前 schema 版本号 —— 每次新增迁移时递增此值
_SYSTEM_DB_VERSION = 4


def _get_db_version(c) -> int:
    """从 db_meta 表读取当前 schema 版本，表不存在时返回 0"""
    try:
        row = c.execute("SELECT value FROM db_meta WHERE key='system_db_version'").fetchone()
        return int(row[0]) if row else 0
    except sqlite3.OperationalError:
        return 0


def _set_db_version(c, version: int) -> None:
    c.execute(
        "INSERT OR REPLACE INTO db_meta(key, value) VALUES('system_db_version', ?)",
        (str(version),),
    )


def init_system_db() -> None:
    """
    初始化系统相关表结构，支持版本化增量迁移。

    迁移历史：
      v1 — 初始建表（scheduler_config / crawl_logs / spider_schedule /
                    crawl_progress / spider_crawl_state）
      v2 — scheduler_config 新增 global_limit / per_spider_limits /
                    show_limit_settings / show_spider_schedules
      v3 — 无新增字段（预留，版本号对齐）
      v4 — scheduler_config 新增 proxy_enabled / proxy_url
    """
    from backend.src.apps.beef_crawler.config import DB_PATH

    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()

    # ── db_meta 元数据表（记录迁移版本，必须最先创建）────────────────
    c.execute("""
        CREATE TABLE IF NOT EXISTS db_meta (
            key   TEXT PRIMARY KEY,
            value TEXT NOT NULL
        )
    """)

    current_version = _get_db_version(c)
    logger.debug(f"[system_db] 当前 schema 版本: {current_version}, 目标版本: {_SYSTEM_DB_VERSION}")

    # ── v1：基础建表 ─────────────────────────────────────────────────
    if current_version < 1:
        logger.info("[system_db] 执行迁移 v1: 创建基础表")
        c.executescript("""
            CREATE TABLE IF NOT EXISTS scheduler_config (
                id                    INTEGER PRIMARY KEY CHECK (id = 1),
                enabled               INTEGER DEFAULT 0,
                interval_hours        INTEGER DEFAULT 6,
                global_limit          INTEGER DEFAULT 30,
                per_spider_limits     TEXT    DEFAULT '{}',
                show_limit_settings   INTEGER DEFAULT 0,
                show_spider_schedules INTEGER DEFAULT 0,
                proxy_enabled         INTEGER DEFAULT 0,
                proxy_url             TEXT    DEFAULT '',
                updated_at            TEXT    DEFAULT (datetime('now','localtime'))
            );
            INSERT OR IGNORE INTO scheduler_config(id, enabled, interval_hours, global_limit)
                VALUES(1, 0, 6, 30);

            CREATE TABLE IF NOT EXISTS crawl_logs (
                id         INTEGER PRIMARY KEY AUTOINCREMENT,
                started_at TEXT,
                ended_at   TEXT,
                status     TEXT,
                total_new  INTEGER DEFAULT 0,
                detail     TEXT
            );

            CREATE TABLE IF NOT EXISTS spider_schedule (
                id              INTEGER PRIMARY KEY AUTOINCREMENT,
                spider_name     TEXT UNIQUE NOT NULL,
                spider_title    TEXT NOT NULL,
                enabled         INTEGER DEFAULT 1,
                interval_hours  INTEGER DEFAULT 6,
                last_run_time   TEXT,
                next_run_time   TEXT,
                created_at      TEXT DEFAULT (datetime('now','localtime')),
                updated_at      TEXT DEFAULT (datetime('now','localtime'))
            );

            CREATE TABLE IF NOT EXISTS crawl_progress (
                id                INTEGER PRIMARY KEY CHECK (id = 1),
                running           INTEGER DEFAULT 0,
                current_spider    TEXT    DEFAULT '',
                total_spiders     INTEGER DEFAULT 0,
                completed_spiders INTEGER DEFAULT 0,
                spider_progress   TEXT    DEFAULT '{}',
                start_time        TEXT,
                updated_at        TEXT    DEFAULT (datetime('now','localtime'))
            );
            INSERT OR IGNORE INTO crawl_progress(id) VALUES(1);

            CREATE TABLE IF NOT EXISTS spider_crawl_state (
                spider_name       TEXT PRIMARY KEY,
                last_crawl_time   TEXT,
                last_article_date TEXT,
                total_articles    INTEGER DEFAULT 0,
                new_articles      INTEGER DEFAULT 0,
                updated_at        TEXT    DEFAULT (datetime('now','localtime'))
            );
        """)

    # ── v2：scheduler_config 补充列（旧库升级）──────────────────────
    if current_version < 2:
        logger.info("[system_db] 执行迁移 v2: scheduler_config 补充列")
        _migrations_v2 = [
            ("global_limit", "INTEGER", "30"),
            ("per_spider_limits", "TEXT", "'{}'"),
            ("show_limit_settings", "INTEGER", "0"),
            ("show_spider_schedules", "INTEGER", "0"),
        ]
        for col, col_type, default in _migrations_v2:
            try:
                c.execute(
                    f"ALTER TABLE scheduler_config ADD COLUMN {safe_identifier(col)} {col_type} DEFAULT {default}"
                )
                logger.debug(f"[system_db] v2: 新增列 scheduler_config.{col}")
            except sqlite3.OperationalError:
                pass  # 列已存在，跳过

    # ── v4：scheduler_config 代理配置列（旧库升级）──────────────────────
    if current_version < 4:
        logger.info("[system_db] 执行迁移 v4: scheduler_config 代理配置补充列")
        _migrations_v4 = [
            ("proxy_enabled", "INTEGER", "0"),
            ("proxy_url", "TEXT", "''"),
        ]
        for col, col_type, default in _migrations_v4:
            try:
                c.execute(
                    f"ALTER TABLE scheduler_config ADD COLUMN {safe_identifier(col)} {col_type} DEFAULT {default}"
                )
                logger.debug(f"[system_db] v4: 新增列 scheduler_config.{col}")
            except sqlite3.OperationalError:
                pass  # 列已存在，跳过

    # ── 更新版本号 ───────────────────────────────────────────────────
    _set_db_version(c, _SYSTEM_DB_VERSION)
    conn.commit()
    conn.close()
    logger.debug(f"[system_db] schema 已更新至 v{_SYSTEM_DB_VERSION}")


# ─────────────────────────────────────────────
# 定时配置管理
# ─────────────────────────────────────────────


def get_scheduler_config() -> dict:
    """获取定时配置"""
    with get_conn() as conn:
        row = conn.execute("SELECT * FROM scheduler_config WHERE id=1").fetchone()
        if row:
            raw_limits = json.loads(row["per_spider_limits"] or "{}")
            return {
                "enabled": bool(row["enabled"]),
                "interval_hours": int(row["interval_hours"] or 6),
                "global_limit": int(row["global_limit"] or 200),
                "per_spider_limits": {k: int(v) for k, v in raw_limits.items()},
                "show_limit_settings": bool(row["show_limit_settings"]),
                "show_spider_schedules": bool(row["show_spider_schedules"]),
                "proxy_enabled": bool(row["proxy_enabled"]),
                "proxy_url": row["proxy_url"] or "",
                "updated_at": row["updated_at"] or "",
            }
        return {
            "enabled": False,
            "interval_hours": 6,
            "global_limit": 200,
            "per_spider_limits": {},
            "show_limit_settings": False,
            "show_spider_schedules": False,
            "updated_at": "",
        }


def save_scheduler_config(
    enabled: bool,
    interval_hours: int,
    global_limit: int = 30,
    per_spider_limits: dict = None,
    show_limit_settings: bool = False,
    show_spider_schedules: bool = False,
    proxy_enabled: bool = False,
    proxy_url: str = "",
) -> None:
    """保存定时配置"""
    if per_spider_limits is None:
        per_spider_limits = {}
    with get_conn() as conn:
        conn.execute(
            """UPDATE scheduler_config SET
                enabled = ?,
                interval_hours = ?,
                global_limit = ?,
                per_spider_limits = ?,
                show_limit_settings = ?,
                show_spider_schedules = ?,
                proxy_enabled = ?,
                proxy_url = ?,
                updated_at = datetime('now','localtime')
            WHERE id = 1""",
            (
                1 if enabled else 0,
                interval_hours,
                global_limit,
                json.dumps(per_spider_limits),
                1 if show_limit_settings else 0,
                1 if show_spider_schedules else 0,
                1 if proxy_enabled else 0,
                proxy_url or "",
            ),
        )


# ─────────────────────────────────────────────
# 爬虫日志管理
# ─────────────────────────────────────────────


def add_crawl_log(started_at, ended_at, status, total_new, detail):
    """添加爬虫日志"""
    with get_conn() as conn:
        conn.execute(
            "INSERT INTO crawl_logs(started_at, ended_at, status, total_new, detail) VALUES(?,?,?,?,?)",
            (started_at, ended_at, status, total_new, json.dumps(detail, ensure_ascii=False)),
        )


def get_crawl_logs(limit=10):
    """获取爬虫日志"""
    with get_conn() as conn:
        rows = conn.execute("SELECT * FROM crawl_logs ORDER BY id DESC LIMIT ?", (limit,)).fetchall()
        result = []
        for r in rows:
            item = dict(r)
            with contextlib.suppress(Exception):
                item["detail"] = json.loads(item["detail"])
            result.append(item)
        return result


# ─────────────────────────────────────────────
# 爬虫定时配置管理
# ─────────────────────────────────────────────


def get_spider_schedules() -> list:
    """获取所有爬虫的定时配置"""
    with get_conn() as conn:
        rows = conn.execute(
            "SELECT id, spider_name, spider_title, enabled, interval_hours, last_run_time, next_run_time FROM spider_schedule ORDER BY id ASC"
        ).fetchall()
        return [dict(r) for r in rows]


def get_spider_schedule(spider_name: str) -> dict:
    """获取单个爬虫的定时配置"""
    with get_conn() as conn:
        row = conn.execute("SELECT * FROM spider_schedule WHERE spider_name=?", (spider_name,)).fetchone()
        return dict(row) if row else None


def update_spider_schedule(spider_name: str, enabled: bool, interval_hours: int) -> bool:
    """更新爬虫的定时配置"""
    with get_conn() as conn:
        c = conn.cursor()
        c.execute(
            """UPDATE spider_schedule
               SET enabled=?, interval_hours=?, updated_at=datetime('now','localtime')
               WHERE spider_name=?""",
            (1 if enabled else 0, interval_hours, spider_name),
        )
        return c.rowcount > 0


def update_spider_run_time(spider_name: str, last_run_time: str, next_run_time: str) -> bool:
    """更新爬虫的运行时间"""
    with get_conn() as conn:
        c = conn.cursor()
        c.execute(
            """UPDATE spider_schedule
               SET last_run_time=?, next_run_time=?
               WHERE spider_name=?""",
            (last_run_time, next_run_time, spider_name),
        )
        return c.rowcount > 0


def init_spider_schedules(default_interval_hours: int = 6) -> None:
    """初始化所有爬虫的默认配置"""
    spider_list = [
        ("usda_fas", "USDA外国农业服务局"),
        ("globo_rural", "Globo Rural（巴西）"),
        ("mla_au", "MLA澳大利亚肉类与畜牧业"),
        ("nahs_cattle", "全国畜牧总站"),
        ("mofcom_meat", "商务部大宗农产品进口（肉类）"),
        ("moa_data", "农业农村部数据中心"),
        ("wechat_mp", "微信公众号"),
        ("yuhu_baiying", "玉湖百应"),
        ("la_nacion", "La Nación（阿根廷）"),
        ("infobae", "Infobae（阿根廷）"),
        ("bls", "BLS（美国劳工统计局）"),
        ("rss_beef", "RSS订阅源"),
        ("drovers", "Drovers（美国）"),
        ("inac", "INAC（阿根廷）"),
        ("fegasacruz", "Fegasacruz（阿根廷）"),
        ("scot_consultoria", "Scot Consultoria（巴西）"),
        ("pfsc_analysis_report", "全国农产品批发市场价格信息系统（PFSC）"),
    ]

    with get_conn() as conn:
        for spider_name, spider_title in spider_list:
            conn.execute(
                """INSERT OR IGNORE INTO spider_schedule(spider_name, spider_title, enabled, interval_hours)
                   VALUES(?, ?, 1, ?)""",
                (spider_name, spider_title, default_interval_hours),
            )


# ─────────────────────────────────────────────
# 爬取进度管理
# ─────────────────────────────────────────────


def init_crawl_progress(spider_names: list) -> None:
    """初始化爬取进度"""
    spider_progress = {
        name: {"status": "pending", "items": 0, "start_time": "", "end_time": ""} for name in spider_names
    }
    with get_conn() as conn:
        conn.execute(
            """UPDATE crawl_progress SET
                running = 1,
                current_spider = '',
                total_spiders = ?,
                completed_spiders = 0,
                spider_progress = ?,
                start_time = datetime('now','localtime'),
                updated_at = datetime('now','localtime')
            WHERE id = 1""",
            (len(spider_names), json.dumps(spider_progress, ensure_ascii=False)),
        )
    # 广播进度更新
    _broadcast_crawl_progress()


def reset_crawl_progress() -> None:
    """重置爬取进度，将所有爬虫状态设为 pending（用于清理残留状态）"""
    with get_conn() as conn:
        row = conn.execute("SELECT spider_progress FROM crawl_progress WHERE id=1").fetchone()
        if row and row["spider_progress"]:
            progress = json.loads(row["spider_progress"])
            # 将所有非 completed 状态重置为 pending
            for _spider_name, spider_data in progress.items():
                if spider_data.get("status") != "completed":
                    spider_data["status"] = "pending"
                    spider_data["start_time"] = ""
                    spider_data["end_time"] = ""
            conn.execute(
                """UPDATE crawl_progress SET
                    running = 0,
                    current_spider = '',
                    spider_progress = ?,
                    updated_at = datetime('now','localtime')
                WHERE id = 1""",
                (json.dumps(progress, ensure_ascii=False),),
            )
        else:
            # 如果没有进度数据，直接重置 running 状态
            conn.execute(
                """UPDATE crawl_progress SET
                    running = 0,
                    current_spider = '',
                    updated_at = datetime('now','localtime')
                WHERE id = 1"""
            )
    # 广播进度更新
    _broadcast_crawl_progress()


def update_crawl_progress_start_spider(spider_name: str) -> None:
    """更新单个爬虫开始状态"""
    with get_conn() as conn:
        row = conn.execute("SELECT spider_progress FROM crawl_progress WHERE id=1").fetchone()
        if row:
            progress = json.loads(row["spider_progress"] or "{}")
            if spider_name in progress:
                progress[spider_name]["status"] = "running"
                progress[spider_name]["start_time"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            conn.execute(
                """UPDATE crawl_progress SET
                    current_spider = ?,
                    spider_progress = ?,
                    updated_at = datetime('now','localtime')
                WHERE id = 1""",
                (spider_name, json.dumps(progress, ensure_ascii=False)),
            )
    # 广播进度更新
    _broadcast_crawl_progress()


def update_crawl_progress_finish_spider(spider_name: str, items: int = 0, error: str = "") -> None:
    """更新单个爬虫完成状态"""
    with get_conn() as conn:
        row = conn.execute("SELECT spider_progress, completed_spiders FROM crawl_progress WHERE id=1").fetchone()
        if row:
            progress = json.loads(row["spider_progress"] or "{}")
            if spider_name in progress:
                # 检查是否已经完成过，避免重复计数
                old_status = progress[spider_name].get("status", "")
                progress[spider_name]["status"] = "error" if error else "completed"
                progress[spider_name]["items"] = items
                progress[spider_name]["end_time"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                if error:
                    progress[spider_name]["error"] = error

                # 只有从未完成状态变为完成状态时才增加计数
                completed = row["completed_spiders"]
                if old_status not in ("completed", "error"):
                    completed += 1
            else:
                completed = row["completed_spiders"]

            conn.execute(
                """UPDATE crawl_progress SET
                    completed_spiders = ?,
                    spider_progress = ?,
                    updated_at = datetime('now','localtime')
                WHERE id = 1""",
                (completed, json.dumps(progress, ensure_ascii=False)),
            )
    # 广播进度更新
    _broadcast_crawl_progress()


def finish_crawl_progress() -> None:
    """结束爬取进度"""
    with get_conn() as conn:
        conn.execute(
            """UPDATE crawl_progress SET
                running = 0,
                current_spider = '',
                updated_at = datetime('now','localtime')
            WHERE id = 1"""
        )
    # 广播进度更新
    _broadcast_crawl_progress()


def get_crawl_progress() -> dict:
    """获取当前爬取进度"""
    with get_conn() as conn:
        row = conn.execute("SELECT * FROM crawl_progress WHERE id=1").fetchone()
        if row:
            progress = json.loads(row["spider_progress"] or "{}")
            total = row["total_spiders"] or 0
            completed = row["completed_spiders"] or 0
            return {
                "running": bool(row["running"]),
                "current_spider": row["current_spider"] or "",
                "total_spiders": total,
                "completed_spiders": completed,
                "progress_percent": int(completed / total * 100) if total > 0 else 0,
                "start_time": row["start_time"] or "",
                "spider_progress": progress,
            }
        return {
            "running": False,
            "current_spider": "",
            "total_spiders": 0,
            "completed_spiders": 0,
            "progress_percent": 0,
            "start_time": "",
            "spider_progress": {},
        }


# ─────────────────────────────────────────────
# 爬虫增量爬取状态
# ─────────────────────────────────────────────


def get_spider_crawl_state(spider_name: str) -> dict:
    """获取爬虫的增量爬取状态"""
    with get_conn() as conn:
        row = conn.execute("SELECT * FROM spider_crawl_state WHERE spider_name=?", (spider_name,)).fetchone()
        if row:
            return {
                "spider_name": row["spider_name"],
                "last_crawl_time": row["last_crawl_time"] or "",
                "last_article_date": row["last_article_date"] or "",
                "total_articles": row["total_articles"] or 0,
                "new_articles": row["new_articles"] or 0,
                "updated_at": row["updated_at"] or "",
            }
        return None


def update_spider_crawl_state(spider_name: str, last_article_date: str, new_articles: int = 0) -> None:
    """更新爬虫的增量爬取状态"""
    with get_conn() as conn:
        conn.execute(
            """INSERT INTO spider_crawl_state (spider_name, last_crawl_time, last_article_date, new_articles, updated_at)
               VALUES (?, datetime('now','localtime'), ?, ?, datetime('now','localtime'))
               ON CONFLICT(spider_name) DO UPDATE SET
                   last_crawl_time=excluded.last_crawl_time,
                   last_article_date=excluded.last_article_date,
                   new_articles=excluded.new_articles,
                   total_articles=spider_crawl_state.total_articles + excluded.new_articles,
                   updated_at=excluded.updated_at""",
            (spider_name, last_article_date, new_articles),
        )


def get_all_spider_crawl_states() -> list:
    """获取所有爬虫的增量爬取状态"""
    with get_conn() as conn:
        rows = conn.execute("SELECT * FROM spider_crawl_state ORDER BY updated_at DESC").fetchall()
        return [
            {
                "spider_name": r["spider_name"],
                "last_crawl_time": r["last_crawl_time"] or "",
                "last_article_date": r["last_article_date"] or "",
                "total_articles": r["total_articles"] or 0,
                "new_articles": r["new_articles"] or 0,
                "updated_at": r["updated_at"] or "",
            }
            for r in rows
        ]


__all__ = [
    "init_system_db",
    "get_scheduler_config",
    "save_scheduler_config",
    "add_crawl_log",
    "get_crawl_logs",
    "get_spider_schedules",
    "get_spider_schedule",
    "update_spider_schedule",
    "update_spider_run_time",
    "init_spider_schedules",
    "init_crawl_progress",
    "update_crawl_progress_start_spider",
    "update_crawl_progress_finish_spider",
    "finish_crawl_progress",
    "get_crawl_progress",
    "get_spider_crawl_state",
    "update_spider_crawl_state",
    "get_all_spider_crawl_states",
]
