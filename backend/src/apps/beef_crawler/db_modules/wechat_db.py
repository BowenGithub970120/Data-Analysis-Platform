"""
微信公众号数据模块
负责 wechat_config 和 wechat_accounts 表的 CRUD 操作
"""

import logging
import sqlite3

from backend.src.apps.beef_crawler.db_modules import get_conn

logger = logging.getLogger(__name__)


def init_wechat_db():
    """初始化微信公众号相关表结构"""
    from backend.src.apps.beef_crawler.config import DB_PATH

    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()

    c.executescript("""
        CREATE TABLE IF NOT EXISTS wechat_config (
            id         INTEGER PRIMARY KEY CHECK (id = 1),
            cookie     TEXT DEFAULT '',
            token      TEXT DEFAULT '',
            appmsg_token TEXT DEFAULT '',
            fakeid     TEXT DEFAULT '',
            note       TEXT DEFAULT '',
            updated_at TEXT DEFAULT (datetime('now','localtime'))
        );
        INSERT OR IGNORE INTO wechat_config(id, cookie, token, note)
            VALUES(1, '', '', '登录 https://mp.weixin.qq.com 后获取 Cookie 和 Token');

        CREATE TABLE IF NOT EXISTS wechat_accounts (
            id              INTEGER PRIMARY KEY AUTOINCREMENT,
            account_name    TEXT NOT NULL,
            account_id      TEXT NOT NULL UNIQUE,
            enabled         INTEGER DEFAULT 1,
            last_crawl_time TEXT DEFAULT '',
            created_at      TEXT DEFAULT (datetime('now','localtime'))
        );
    """)

    # 写入内置账号（仅当表为空时插入，避免覆盖用户自定义配置）
    count = c.execute("SELECT COUNT(*) FROM wechat_accounts").fetchone()[0]
    if count == 0:
        c.execute(
            "INSERT OR IGNORE INTO wechat_accounts(account_name, account_id) VALUES(?, ?)",
            ("领鲜云冻品", "gh_370c168b9fae"),
        )
        c.execute(
            "INSERT OR IGNORE INTO wechat_accounts(account_name, account_id) VALUES(?, ?)",
            ("鸿鹏供应链", "gh_931181052074"),
        )

    conn.commit()
    conn.close()


# ─────────────────────────────────────────────
# 微信公众号配置
# ─────────────────────────────────────────────


def get_wechat_config() -> dict:
    """获取微信公众平台 Cookie/Token 配置"""
    with get_conn() as conn:
        row = conn.execute("SELECT cookie, token, updated_at, note FROM wechat_config WHERE id=1").fetchone()
        if row:
            return {
                "cookie": row["cookie"] or "",
                "token": row["token"] or "",
                "updated_at": row["updated_at"] or "",
                "note": row["note"] or "",
                "configured": bool(row["cookie"] and row["token"]),
            }
        return {"cookie": "", "token": "", "updated_at": "", "note": "", "configured": False}


def save_wechat_config(cookie: str, token: str) -> None:
    """保存微信公众平台 Cookie/Token 配置"""
    # 清理 cookie 和 token，移除可能的外层引号
    cleaned_cookie = cookie.strip().strip("'").strip('"')
    cleaned_token = token.strip().strip("'").strip('"')
    with get_conn() as conn:
        conn.execute(
            """UPDATE wechat_config
               SET cookie=?, token=?, updated_at=datetime('now','localtime')
               WHERE id=1""",
            (cleaned_cookie, cleaned_token),
        )


# ─────────────────────────────────────────────
# 微信公众号账号管理
# ─────────────────────────────────────────────


def get_wechat_accounts() -> list:
    """获取所有公众号账号（按 id 升序）"""
    with get_conn() as conn:
        rows = conn.execute(
            "SELECT id, name, gh_id, enabled, created_at FROM wechat_accounts ORDER BY id ASC"
        ).fetchall()
        return [dict(r) for r in rows]


def add_wechat_account(name: str, gh_id: str) -> dict:
    """新增公众号账号，返回新行数据。gh_id 重复则抛出 ValueError。"""
    name = name.strip()
    gh_id = gh_id.strip()
    if not name or not gh_id:
        raise ValueError("name 和 gh_id 均不能为空")
    with get_conn() as conn:
        try:
            c = conn.cursor()
            c.execute("INSERT INTO wechat_accounts(name, gh_id) VALUES(?, ?)", (name, gh_id))
            row_id = c.lastrowid
        except sqlite3.IntegrityError as err:
            raise ValueError(f"gh_id「{gh_id}」已存在") from err
        row = conn.execute(
            "SELECT id, name, gh_id, enabled, created_at FROM wechat_accounts WHERE id=?", (row_id,)
        ).fetchone()
        return dict(row)


def delete_wechat_account(account_id: int) -> bool:
    """删除指定账号，返回是否实际删除了行"""
    with get_conn() as conn:
        c = conn.cursor()
        c.execute("DELETE FROM wechat_accounts WHERE id=?", (account_id,))
        return c.rowcount > 0


def update_wechat_account_enabled(account_id: int, enabled: bool) -> bool:
    """启用/禁用指定账号，返回是否实际更新了行"""
    with get_conn() as conn:
        c = conn.cursor()
        c.execute("UPDATE wechat_accounts SET enabled=? WHERE id=?", (1 if enabled else 0, account_id))
        return c.rowcount > 0


def get_enabled_wechat_accounts() -> list:
    """获取所有已启用的公众号账号（供爬虫使用）"""
    with get_conn() as conn:
        rows = conn.execute("SELECT id, name, gh_id FROM wechat_accounts WHERE enabled=1 ORDER BY id ASC").fetchall()
        return [dict(r) for r in rows]


__all__ = [
    "init_wechat_db",
    "get_wechat_config",
    "save_wechat_config",
    "get_wechat_accounts",
    "add_wechat_account",
    "delete_wechat_account",
    "update_wechat_account_enabled",
    "get_enabled_wechat_accounts",
]
