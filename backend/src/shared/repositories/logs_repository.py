"""
Logs Repository Layer
===================
Logs 业务域的数据访问层。

层级：Repository 层
"""

from __future__ import annotations

import hashlib
import json
import logging
import os
import sqlite3
import uuid
from datetime import datetime
from typing import Any

logger = logging.getLogger(__name__)

from backend.src.shared.common.db_path import get_db_path
from backend.src.shared.core.helpers import utc_now_iso

# 字典表（log_dict）的唯一访问器与 DDL 都在 core/logs.py —— 两套仓储共用同一实现，
# 避免各自写一份导致字典项重复/表漏建。`logs.py` 对本模块的依赖是**函数内延迟导入**
# （见其 create_login_log），所以这里顶层导入不会形成循环。
from backend.src.shared.core.logs import ensure_dict_table, resolve_dict_id

DB_PATH = get_db_path("logs.db")

# SHA-256 固定 salt — 与 backend/core/masking.py 中的 hash_email() 保持一致
_EMAIL_HASH_SALT = "audit-log-email-salt-v1"


def _hash_email(email: str) -> str:
    """对邮箱做 SHA-256 哈希（固定 salt），用于 login_logs 存储。"""
    if not email:
        return ""
    return hashlib.sha256((email.strip().lower() + _EMAIL_HASH_SALT).encode()).hexdigest()


def _db_conn() -> sqlite3.Connection:
    """获取数据库连接。"""
    conn = sqlite3.connect(DB_PATH, timeout=30)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA busy_timeout=30000")
    return conn


def _gen_id() -> str:
    return f"{int(datetime.now().timestamp() * 1000)}-{uuid.uuid4().hex[:9]}"


def _row_to_dict(row: sqlite3.Row) -> dict[str, Any]:
    return dict(row)


def _op_row_to_dict(row: sqlite3.Row) -> dict[str, Any]:
    """将 operation_logs 行转为 dict，并将 operation_module 别名回 module。
    兼容：INSERT 用 operation_module 列名，SELECT 返回 module 键。
    """
    d = dict(row)
    if "operation_module" in d:
        d["module"] = d.pop("operation_module")
    return d


def _safe_json_parse(value: Any, default=None) -> Any:
    if value is None:
        return default
    if isinstance(value, dict | list):
        return value
    try:
        return json.loads(value)
    except (json.JSONDecodeError, TypeError):
        return default


def _get_db_size_bytes() -> int:
    total = 0
    for suffix in ("", "-wal", "-shm"):
        path = f"{DB_PATH}{suffix}"
        if os.path.exists(path):
            total += os.path.getsize(path)
    return total


#: `system_logs` 的**对外投影**：字典 id 还原成原字符串、`id` CAST 回 TEXT，
#: 字段名与顺序与改造前逐字一致 —— 上层（`monitor` 日志页）零改动。
_SYSTEM_LOGS_SELECT = """
    SELECT CAST(s.id AS TEXT)    AS id,
           COALESCE(l.value, '') AS log_level,
           t.value               AS log_type,
           COALESCE(m.value, '') AS module,
           s.message             AS message,
           s.stack_trace         AS stack_trace,
           s.request_id          AS request_id,
           s.user_id             AS user_id,
           s.ip_address          AS ip_address,
           s.created_at          AS created_at
      FROM system_logs s
      LEFT JOIN log_dict l ON l.kind = 'log_level' AND l.id = s.log_level_id
      LEFT JOIN log_dict t ON t.kind = 'log_type'  AND t.id = s.log_type_id
      LEFT JOIN log_dict m ON m.kind = 'module'    AND m.id = s.module_id
"""


class LogsRepository:
    """Logs 数据访问层。"""

    def init_db(self) -> None:
        """初始化数据库表。"""
        conn = _db_conn()
        try:
            # ⚠️ 先建共享字典表 `log_dict`：本模块的 `create_system_log` 走
            # `resolve_dict_id` 写字典，**必须由本路径自己保证表存在** ——
            # 否则「只跑 repo 的 init_db」的场景（本类测试、任何只引仓储的调用方）
            # 在全新库上会报 `no such table: log_dict`。
            # DDL 只有一份（core/logs.py::DICT_TABLE_DDL），这条漏建就是
            # 2026-09-24 由 test_repositories_logs 实测抓出来的回归。
            ensure_dict_table(conn.cursor())
            conn.commit()
            conn.executescript(
                """
                -- ⚠️ 2026-09-24：`operation_logs` 被本模块与 `core/logs.py::init_database`
                -- **两处独立建表**，此前两套 DDL 列集不同 → 「谁先跑谁决定 schema」，
                -- 另一方要么建索引失败、要么查询报 no such column（全新部署必踩）。
                -- 现在两处**都按并集 23 列写**，由
                -- `tests/test_operation_logs_ddl_contract.py` 锁死一致。纯加法，老数据零影响。
                CREATE TABLE IF NOT EXISTS operation_logs (
                    id               TEXT PRIMARY KEY,
                    timestamp        TEXT,
                    user_id          TEXT,
                    user_name        TEXT,
                    operation_type   TEXT NOT NULL DEFAULT '',
                    operation_module TEXT NOT NULL DEFAULT '',
                    operation_desc   TEXT,
                    target_type      TEXT,
                    target_id        TEXT,
                    before_data      TEXT,
                    after_data       TEXT,
                    ip_address       TEXT,
                    status           TEXT,
                    error_message    TEXT,
                    created_at       TEXT NOT NULL,
                    user_email       TEXT,
                    request_method   TEXT,
                    request_url      TEXT,
                    request_params   TEXT,
                    response_status  INTEGER,
                    response_message TEXT,
                    user_agent       TEXT,
                    execution_time   INTEGER
                );
                -- ⚠️ 2026-09-24（ADR-036）：结构变更，处置同 api_access_logs ——
                --   * `id`：TEXT uuid → INTEGER rowid（省 autoindex 4.9MB + 数据 3.9MB）
                --   * `log_level` / `log_type` / `module` → `log_dict.id` 引用
                --     （实测 113,598 行里只有 2 / 3 / 69 个不同取值 → 省 2.4MB）
                --   * `message` 保持 TEXT：45,280 个不同取值（高基数，字典化无收益）
                -- **已有库不会因这段 DDL 自动迁移**，需跑
                -- `backend/scripts/rebuild_system_logs.py`（含备份与逐列校验）。
                -- 默认值 0 只是「未适配写入点」的兜底，读取侧用 COALESCE 还原成 ''。
                CREATE TABLE IF NOT EXISTS system_logs (
                    id           INTEGER PRIMARY KEY,
                    log_level_id INTEGER NOT NULL DEFAULT 0,
                    log_type_id  INTEGER,
                    module_id    INTEGER NOT NULL DEFAULT 0,
                    message      TEXT NOT NULL DEFAULT '',
                    stack_trace  TEXT,
                    request_id   TEXT,
                    user_id      TEXT,
                    ip_address   TEXT,
                    created_at   TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS login_logs (
                    id           TEXT PRIMARY KEY,
                    user_email   TEXT NOT NULL DEFAULT '',
                    ip_address   TEXT,
                    user_agent   TEXT,
                    login_status TEXT NOT NULL DEFAULT '',
                    fail_reason  TEXT,
                    login_time   TEXT NOT NULL,
                    created_at   TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS online_users (
                    id               TEXT PRIMARY KEY,
                    user_id          TEXT NOT NULL DEFAULT '',
                    user_email       TEXT NOT NULL DEFAULT '',
                    user_name        TEXT,
                    ip_address       TEXT,
                    user_agent       TEXT,
                    session_id       TEXT UNIQUE NOT NULL DEFAULT '',
                    status           TEXT DEFAULT 'online',
                    login_time       TEXT NOT NULL,
                    last_active_time TEXT NOT NULL,
                    created_at       TEXT NOT NULL,
                    updated_at       TEXT NOT NULL
                );
                CREATE INDEX IF NOT EXISTS idx_operation_logs_created_at ON operation_logs(created_at DESC);
                CREATE INDEX IF NOT EXISTS idx_operation_logs_user_email ON operation_logs(user_email);
                CREATE INDEX IF NOT EXISTS idx_system_logs_created_at    ON system_logs(created_at DESC);
                CREATE INDEX IF NOT EXISTS idx_system_logs_level         ON system_logs(log_level_id);
                CREATE INDEX IF NOT EXISTS idx_login_logs_user_email     ON login_logs(user_email);
                CREATE INDEX IF NOT EXISTS idx_login_logs_login_time     ON login_logs(login_time DESC);
                CREATE INDEX IF NOT EXISTS idx_online_users_user_id     ON online_users(user_id);
                CREATE INDEX IF NOT EXISTS idx_online_users_session_id   ON online_users(session_id);
                CREATE INDEX IF NOT EXISTS idx_online_users_status       ON online_users(status);
            """
            )
            conn.commit()
            # 向后兼容 ALTER：添加 repository 层新增的列（old schema 中不存在）
            for sql, col_name in [
                ("ALTER TABLE operation_logs ADD COLUMN request_method   TEXT", "request_method"),
                ("ALTER TABLE operation_logs ADD COLUMN request_url      TEXT", "request_url"),
                ("ALTER TABLE operation_logs ADD COLUMN request_params   TEXT", "request_params"),
                ("ALTER TABLE operation_logs ADD COLUMN response_status  TEXT", "response_status"),
                ("ALTER TABLE operation_logs ADD COLUMN response_message TEXT", "response_message"),
                ("ALTER TABLE operation_logs ADD COLUMN user_agent      TEXT", "user_agent"),
                ("ALTER TABLE operation_logs ADD COLUMN execution_time    INTEGER", "execution_time"),
            ]:
                try:
                    cur = conn.execute("PRAGMA table_info(operation_logs)")
                    existing_cols = {row[1] for row in cur.fetchall()}
                    if col_name not in existing_cols:
                        conn.execute(sql)
                except Exception as _exc:
                    logger.exception("Suppressed error in logs_repository")
                    pass
        except Exception as exc:
            conn.close()
            raise RuntimeError(f"初始化日志数据库失败: {exc}") from exc
        finally:
            conn.close()

    # ── 操作日志 ──────────────────────────────────────────────────────────

    def list_operation_logs(
        self,
        user_email: str | None = None,
        module: str | None = None,
        operation_type: str | None = None,
        start_time: str | None = None,
        end_time: str | None = None,
        page: int = 1,
        page_size: int = 20,
    ) -> tuple[list[dict], int]:
        """获取操作日志列表。"""
        conn = _db_conn()
        try:
            where, params = [], []
            if user_email:
                where.append("user_email LIKE ?")
                params.append(f"%{user_email}%")
            if module:
                where.append("operation_module = ?")
                params.append(module)
            if operation_type:
                where.append("operation_type = ?")
                params.append(operation_type)
            if start_time:
                where.append("created_at >= ?")
                params.append(start_time)
            if end_time:
                where.append("created_at <= ?")
                params.append(end_time)
            w = ("WHERE " + " AND ".join(where)) if where else ""
            offset = (page - 1) * page_size
            total = conn.execute("SELECT COUNT(*) FROM operation_logs " + w, params).fetchone()[0]
            rows = conn.execute(
                "SELECT * FROM operation_logs " + w + " ORDER BY created_at DESC LIMIT ? OFFSET ?",
                params + [page_size, offset],
            ).fetchall()
            return [_op_row_to_dict(r) for r in rows], total
        finally:
            conn.close()

    def create_operation_log(self, data: dict) -> str:
        """创建操作日志。返回日志 ID。

        兼容新旧字段名：
        - module / operation_module → operation_module（实际列名）
        - response_status / response_message → 写入新加列（向后兼容旧数据）
        """
        log_id = _gen_id()
        now = utc_now_iso()
        conn = _db_conn()
        try:
            conn.execute(
                """INSERT INTO operation_logs
                (id,user_email,user_name,operation_module,operation_type,operation_desc,
                 request_method,request_url,request_params,response_status,response_message,
                 ip_address,user_agent,execution_time,created_at)
                VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                [
                    log_id,
                    data.get("user_email"),
                    data.get("user_name"),
                    data.get("operation_module") or data.get("module"),  # 兼容新旧字段
                    data.get("operation_type"),
                    data.get("operation_desc"),
                    data.get("request_method"),
                    data.get("request_url"),
                    data.get("request_params"),
                    data.get("response_status"),
                    data.get("response_message"),
                    data.get("ip_address"),
                    data.get("user_agent"),
                    data.get("execution_time"),
                    now,
                ],
            )
            conn.commit()
            return log_id
        finally:
            conn.close()

    def clear_operation_logs(self) -> tuple[int, int]:
        """清空操作日志。返回 (operation_count, access_count)。"""
        conn = _db_conn()
        try:
            deleted_op = conn.execute("DELETE FROM operation_logs").rowcount
            deleted_access = conn.execute("DELETE FROM api_access_logs").rowcount
            conn.commit()
            return deleted_op, deleted_access
        finally:
            conn.close()

    # ── 系统日志 ──────────────────────────────────────────────────────────

    def list_system_logs(
        self,
        log_level: str | None = None,
        log_type: str | None = None,
        module: str | None = None,
        start_time: str | None = None,
        end_time: str | None = None,
        page: int = 1,
        page_size: int = 20,
    ) -> tuple[list[dict], int]:
        """获取系统日志列表。

        过滤走字典表子查询（`log_level` 等已改为引用列），返回结构与改造前一致。
        """
        conn = _db_conn()
        try:
            where, params = [], []
            if log_level:
                where.append("s.log_level_id IN (SELECT id FROM log_dict WHERE kind = 'log_level' AND value = ?)")
                params.append(log_level)
            if log_type:
                where.append("s.log_type_id IN (SELECT id FROM log_dict WHERE kind = 'log_type' AND value = ?)")
                params.append(log_type)
            if module:
                where.append("s.module_id IN (SELECT id FROM log_dict WHERE kind = 'module' AND value = ?)")
                params.append(module)
            if start_time:
                where.append("s.created_at >= ?")
                params.append(start_time)
            if end_time:
                where.append("s.created_at <= ?")
                params.append(end_time)
            w = ("WHERE " + " AND ".join(where)) if where else ""
            offset = (page - 1) * page_size
            total = conn.execute("SELECT COUNT(*) FROM system_logs s " + w, params).fetchone()[0]
            rows = conn.execute(
                _SYSTEM_LOGS_SELECT + w + " ORDER BY s.created_at DESC LIMIT ? OFFSET ?",
                params + [page_size, offset],
            ).fetchall()
            return [_row_to_dict(r) for r in rows], total
        finally:
            conn.close()

    def create_system_log(self, data: dict) -> str:
        """创建系统日志。返回记录 id（字符串，与原返回值类型一致）。"""
        now = utc_now_iso()
        conn = _db_conn()
        try:
            cur = conn.cursor()
            cur.execute(
                """INSERT INTO system_logs
                (log_level_id,log_type_id,module_id,message,stack_trace,request_id,user_id,ip_address,created_at)
                VALUES (?,?,?,?,?,?,?,?,?)""",
                [
                    resolve_dict_id(cur, "log_level", data.get("log_level") or ""),
                    resolve_dict_id(cur, "log_type", data.get("log_type")),
                    resolve_dict_id(cur, "module", data.get("module") or ""),
                    data.get("message"),
                    data.get("stack_trace"),
                    data.get("request_id"),
                    data.get("user_id"),
                    data.get("ip_address"),
                    now,
                ],
            )
            log_id = cur.lastrowid
            conn.commit()
            return str(log_id)
        finally:
            conn.close()

    def clear_system_logs(self) -> tuple[int, int, int]:
        """清空系统日志。返回 (system, error, monitor)。"""
        conn = _db_conn()
        try:
            deleted_sys = conn.execute("DELETE FROM system_logs").rowcount
            deleted_err = conn.execute("DELETE FROM error_logs").rowcount
            deleted_mon = conn.execute("DELETE FROM system_monitor_logs").rowcount
            conn.commit()
            return deleted_sys, deleted_err, deleted_mon
        finally:
            conn.close()

    # ── 登录日志 ──────────────────────────────────────────────────────────

    def list_login_logs(
        self,
        user_email: str | None = None,
        ip_address: str | None = None,
        login_status: str | None = None,
        start_time: str | None = None,
        end_time: str | None = None,
        page: int = 1,
        page_size: int = 20,
    ) -> tuple[list[dict], int]:
        """获取登录日志列表。user_email 查询参数自动哈希匹配。"""
        conn = _db_conn()
        try:
            where, params = [], []
            if user_email:
                where.append("user_email = ?")
                params.append(_hash_email(user_email))
            if ip_address:
                where.append("ip_address LIKE ?")
                params.append(f"%{ip_address}%")
            if login_status:
                where.append("login_status = ?")
                params.append(login_status)
            if start_time:
                where.append("login_time >= ?")
                params.append(start_time)
            if end_time:
                where.append("login_time <= ?")
                params.append(end_time)
            w = ("WHERE " + " AND ".join(where)) if where else ""
            offset = (page - 1) * page_size
            total = conn.execute("SELECT COUNT(*) FROM login_logs " + w, params).fetchone()[0]
            rows = conn.execute(
                "SELECT * FROM login_logs " + w + " ORDER BY login_time DESC LIMIT ? OFFSET ?",
                params + [page_size, offset],
            ).fetchall()
            return [_row_to_dict(r) for r in rows], total
        finally:
            conn.close()

    def create_login_log(self, data: dict) -> str:
        """创建登录日志。user_email 以 SHA-256 哈希存储（不可逆）。"""
        log_id = _gen_id()
        now = utc_now_iso()
        conn = _db_conn()
        try:
            conn.execute(
                """INSERT INTO login_logs
                (id,user_email,ip_address,user_agent,login_status,fail_reason,login_time,created_at)
                VALUES (?,?,?,?,?,?,?,?)""",
                [
                    log_id,
                    _hash_email(data.get("user_email")),
                    data.get("ip_address"),
                    data.get("user_agent"),
                    data.get("login_status"),
                    data.get("fail_reason"),
                    data.get("login_time") or now,
                    now,
                ],
            )
            conn.commit()
            return log_id
        finally:
            conn.close()

    def clear_login_logs(self) -> int:
        """清空登录日志。"""
        conn = _db_conn()
        try:
            cur = conn.execute("DELETE FROM login_logs")
            conn.commit()
            return cur.rowcount
        finally:
            conn.close()

    # ── 在线用户 ──────────────────────────────────────────────────────────

    def list_online_users(
        self,
        user_email: str | None = None,
        status: str | None = None,
        page: int = 1,
        page_size: int = 20,
    ) -> tuple[list[dict], int]:
        """获取在线用户列表（去重）。"""
        conn = _db_conn()
        try:
            where, params = [], []
            if user_email:
                where.append("user_email LIKE ?")
                params.append(f"%{user_email}%")
            if status:
                where.append("status = ?")
                params.append(status)
            w = ("WHERE " + " AND ".join(where)) if where else ""

            subquery = (
                "SELECT id FROM online_users "
                "WHERE id IN (SELECT id FROM online_users " + w + " ORDER BY last_active_time DESC) "
                "GROUP BY user_email"
            )

            count_sql = "SELECT COUNT(*) FROM (" + subquery + ") AS unique_users"
            total = conn.execute(count_sql, params).fetchone()[0]
            offset = (page - 1) * page_size
            rows = conn.execute(
                "SELECT * FROM online_users WHERE id IN (" + subquery + ") "
                "ORDER BY last_active_time DESC LIMIT ? OFFSET ?",
                params + [page_size, offset],
            ).fetchall()
            return [_row_to_dict(r) for r in rows], total
        finally:
            conn.close()

    def upsert_online_user(self, data: dict, ip_address: str | None = None) -> dict | None:
        """创建/更新在线用户。"""
        now = utc_now_iso()
        conn = _db_conn()
        try:
            existing = conn.execute(
                "SELECT id FROM online_users WHERE session_id = ?", [data.get("session_id")]
            ).fetchone()
            if existing:
                conn.execute(
                    """UPDATE online_users SET
                    user_id=?,user_email=?,user_name=?,ip_address=?,
                    user_agent=?,status=?,last_active_time=?,updated_at=?
                    WHERE session_id=?""",
                    [
                        data.get("user_id"),
                        data.get("user_email"),
                        data.get("user_name"),
                        ip_address,
                        data.get("user_agent"),
                        data.get("status") or "online",
                        data.get("last_active_time") or now,
                        now,
                        data.get("session_id"),
                    ],
                )
                conn.commit()
                return {"id": existing["id"]}
            else:
                new_id = data.get("id") or _gen_id()
                conn.execute(
                    """INSERT INTO online_users
                    (id,user_id,user_email,user_name,ip_address,user_agent,session_id,
                     status,login_time,last_active_time,created_at,updated_at)
                    VALUES (?,?,?,?,?,?,?,?,?,?,?,?)""",
                    [
                        new_id,
                        data.get("user_id"),
                        data.get("user_email"),
                        data.get("user_name"),
                        ip_address,
                        data.get("user_agent"),
                        data.get("session_id"),
                        data.get("status") or "online",
                        data.get("login_time") or now,
                        data.get("last_active_time") or now,
                        now,
                        now,
                    ],
                )
                conn.commit()
                return {"id": new_id}
        finally:
            conn.close()

    def update_online_user_status(self, session_id: str, data: dict) -> bool:
        """更新在线用户状态。"""
        now = utc_now_iso()
        conn = _db_conn()
        try:
            cur = conn.execute(
                """UPDATE online_users SET status=?, last_active_time=?, ip_address=?, updated_at=?
                WHERE session_id=?""",
                [
                    data.get("status") or "online",
                    data.get("last_active_time") or now,
                    data.get("ip_address"),
                    now,
                    session_id,
                ],
            )
            conn.commit()
            return cur.rowcount > 0
        finally:
            conn.close()

    def force_offline(self, session_id: str) -> bool:
        """强制用户下线。"""
        now = utc_now_iso()
        conn = _db_conn()
        try:
            cur = conn.execute(
                "UPDATE online_users SET status=?,updated_at=? WHERE session_id=?", ["offline", now, session_id]
            )
            conn.commit()
            return cur.rowcount > 0
        finally:
            conn.close()

    def cleanup_offline_users(self) -> int:
        """清理离线用户。"""
        conn = _db_conn()
        try:
            cur = conn.execute("DELETE FROM online_users WHERE status = ?", ["offline"])
            conn.commit()
            return cur.rowcount
        finally:
            conn.close()

    # ── 维护 ──────────────────────────────────────────────────────────────

    def vacuum(self) -> dict:
        """压缩数据库。"""
        before_bytes = _get_db_size_bytes()
        conn = sqlite3.connect(DB_PATH, timeout=60)
        try:
            conn.execute("PRAGMA busy_timeout=60000")
            conn.execute("PRAGMA wal_checkpoint(TRUNCATE)")
            conn.execute("VACUUM")
            conn.execute("PRAGMA wal_checkpoint(TRUNCATE)")
        finally:
            conn.close()
        after_bytes = _get_db_size_bytes()
        return {
            "before_bytes": before_bytes,
            "after_bytes": after_bytes,
            "saved_bytes": max(before_bytes - after_bytes, 0),
        }


# ── 依赖注入单例 ───────────────────────────────────────────────────────────


_logs_repository: LogsRepository | None = None


def get_logs_repository() -> LogsRepository:
    """LogsRepository 单例。"""
    global _logs_repository
    if _logs_repository is None:
        _logs_repository = LogsRepository()
    return _logs_repository
