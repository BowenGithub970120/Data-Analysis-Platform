"""
日志管理模块：系统日志、API 日志、操作审计的本地存储
数据库：database/logs.db
"""

import json
import logging
import sqlite3
import uuid
from datetime import datetime, timedelta
from typing import Any

from backend.src.shared.common.db_path import get_db_path

logger = logging.getLogger(__name__)


def safe_json_parse(value: Any, default=None) -> Any:
    """安全解析 JSON 字符串，解析失败返回 default"""
    if value is None:
        return default
    if isinstance(value, dict | list):
        return value
    try:
        return json.loads(value)
    except (json.JSONDecodeError, TypeError):
        return default


# ── 请求/响应体落库上限（字符数）──────────────────────────────────────────
# 设计依据（2026-09-24 实测 data/app/logs.db）：200,781 行访问日志里，只有 **7 行**
# 的 request_body 超过 64KB，却占了 22.1MB —— 接近全库体积的 15%，且全部来自
# /api/v1/market-insight/user-state 的整包状态同步；其余 5,710 行都在 8KB 以内。
# 上限远大于「正常报文」尺寸，只对异常大的整包同步生效，同时保留定位所需信息。
MAX_LOGGED_BODY_CHARS = 2048

# 截断标记的前缀。落库长度会略超上限（标记本身约 36 字符）—— 这是刻意的：
# 宁可多几十字节，也要保住「原始长度」这个信息。
# ⚠️ 该前缀同时是**幂等判据**：截断后的行长度仍 > 上限，若不复检标记，
# 重复写入/重复执行存量治理会叠出 `…[truncated…[truncated…` 的嵌套标记。
# shrink_logs.py 的 SQL 侧用同一个前缀做 `instr(...) = 0` 排除，由契约测试锁死。
TRUNCATION_MARKER_PREFIX = "…[truncated, original="


def serialize_body(value: Any, limit: int = MAX_LOGGED_BODY_CHARS) -> str | None:
    """序列化请求/响应体并按上限截断，超限时追加截断标记。

    截断而不是丢弃：前 ``limit`` 个字符足以定位「谁在传什么」，原始长度写进标记里，
    需要时可按 path + 时间回捞完整报文。

    **幂等**：已带截断标记的文本原样返回，不会二次截断（否则标记会嵌套）。

    ``default=str`` 兜底非 JSON 可序列化对象 —— **写日志失败绝不能影响业务请求**，
    所以这里绝不抛异常。
    """
    if not value:
        return None
    text = value if isinstance(value, str) else json.dumps(value, ensure_ascii=False, default=str)
    if len(text) <= limit or TRUNCATION_MARKER_PREFIX in text:
        return text
    return f"{text[:limit]}{TRUNCATION_MARKER_PREFIX}{len(text)} chars]"


# ── 高度重复字符串的字典表（2026-09-24，ADR-036）────────────────────────────
# 实测 data/app/logs.db：`user_agent` 占 23.9MB 却只有 **9 个 distinct 值**，
# `path` 占 10.4MB / 755 个，`ip_address` 占 1.7MB。与其每行存一份全文，
# 不如存字典 id —— 这是本轮「重建表」要回收的主要空间。
#
# 为什么是「字典表 + 进程内缓存」而不是每行照旧存 TEXT：
#   写日志是每个 API 请求都走的热路径。缓存让重复值只做一次 dict 查找、
#   零额外查询；只有首次遇到的值才落一次 INSERT。
# 并发安全：`UNIQUE(kind, value)` + `INSERT OR IGNORE` —— 多写入者竞争写同一个
#   值时只会有一个成功，其余忽略后各自查回**同一个 id**。id 一旦分配就不再变，
#   所以进程内缓存永不失效（无需失效逻辑）。
# 内存占用：path 755 + ua 9 + ip N，合计几千条，可忽略。
# 已知的字典种类。`path`/`ua`/`ip` 服务于 api_access_logs，
# `log_level`/`log_type`/`module` 服务于 system_logs（两者共用同一张 log_dict 表，
# 用 `kind` 区分命名空间）。
DICT_KINDS: tuple[str, ...] = ("path", "ua", "ip", "log_level", "log_type", "module")

# 进程内字典 id 缓存：``(kind, value) -> log_dict.id``。
#
# ⚠️ 隐含不变量：**一个进程只服务一个 logs.db**。生产环境成立（DB_PATH 由锚点解析、
# 全局唯一），所以缓存永远不会失效 —— UNIQUE(kind,value) 保证「同一个值永远是同一个 id」。
# 一旦违反（例如测试里把 DB_PATH patch 到多个临时库、或脚本运行时切换库），
# 缓存会把**上一个库的 id** 返回给当前库，表现为「写入成功但查不到」这类静默错误。
# 违反该不变量的调用方必须显式调用 :func:`reset_dict_cache`。
_DICT_CACHE: dict[tuple[str, str], int] = {}


def reset_dict_cache() -> None:
    """清空字典 id 缓存。**仅供「同一进程内切换了 logs.db」的场景**（如测试）。"""
    _DICT_CACHE.clear()


# log_dict 的 DDL —— **唯一一份**。`logs.py::init_database()` 与
# `repositories/logs_repository.py::init_db()` 都必须建这张表：
# 两套仓储都靠 `resolve_dict_id` 写字典，谁少建一次，谁就会在**全新库上**
# 报 `no such table: log_dict`（2026-09-24 由 `test_repositories_logs` 实测抓到：
# 该测试只跑 repo 的 init_db，于是暴露 repo 侧漏建）。
DICT_TABLE_DDL = """
    CREATE TABLE IF NOT EXISTS log_dict (
        id    INTEGER PRIMARY KEY,
        kind  TEXT NOT NULL,
        value TEXT NOT NULL,
        UNIQUE (kind, value)
    )
"""


def ensure_dict_table(cursor: sqlite3.Cursor) -> None:
    """幂等建 `log_dict`；供 logs.db 的两条初始化路径共同调用。"""
    cursor.execute(DICT_TABLE_DDL)


def resolve_dict_id(cursor: sqlite3.Cursor, kind: str, value: Any) -> int | None:
    """把重复字符串解析成 ``log_dict.id``（首次出现时落库，之后走内存缓存）。

    **这是 log_dict 的唯一访问器**：`logs.py` 与 `repositories/logs_repository.py`
    两套仓储都从这里拿 id，避免各自实现导致字典表被写重复。

    ``None`` → ``None``（保持「可空列」语义）；空串**会**入库 —— 有些列在 schema 里
    是 ``NOT NULL``，写入侧需要一个占位值。
    """
    if value is None:
        return None
    text = str(value)
    key = (kind, text)
    cached = _DICT_CACHE.get(key)
    if cached is not None:
        return cached

    cursor.execute("INSERT OR IGNORE INTO log_dict (kind, value) VALUES (?, ?)", (kind, text))
    row = cursor.execute("SELECT id FROM log_dict WHERE kind = ? AND value = ?", (kind, text)).fetchone()
    dict_id = row[0] if row else None
    if dict_id is not None:
        _DICT_CACHE[key] = dict_id
    return dict_id


# API 访问日志的**对外投影**：把字典 id 还原成原始字符串，并用别名保证
# 字段名/顺序与改造前逐字一致 —— 上层（`/api/logs/api-access`）与任何消费者
# 都不需要改动。`id` 用 CAST 成 TEXT，维持「字符串 id」的类型契约
# （内部已改为 INTEGER rowid）。
_API_ACCESS_SELECT = """
    SELECT CAST(a.id AS TEXT)    AS id,
           a.timestamp           AS timestamp,
           a.method              AS method,
           COALESCE(p.value, '') AS path,
           a.status_code         AS status_code,
           a.response_time       AS response_time,
           a.user_id             AS user_id,
           i.value               AS ip_address,
           u.value               AS user_agent,
           a.request_body        AS request_body,
           a.response_body       AS response_body,
           a.error_message       AS error_message,
           a.created_at          AS created_at
      FROM api_access_logs a
      LEFT JOIN log_dict p ON p.kind = 'path' AND p.id = a.path_id
      LEFT JOIN log_dict i ON i.kind = 'ip'   AND i.id = a.ip_id
      LEFT JOIN log_dict u ON u.kind = 'ua'   AND u.id = a.ua_id
     WHERE 1=1
"""


# 数据库路径
DB_PATH = get_db_path("logs.db")


def get_db_connection():
    """获取数据库连接（WAL 模式 + 并发超时保护）"""
    conn = sqlite3.connect(DB_PATH, timeout=30)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA busy_timeout=30000")
    return conn


def init_database():
    """初始化数据库表"""
    conn = get_db_connection()
    cursor = conn.cursor()
    try:
        # 系统监控日志表
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS system_monitor_logs (
                id TEXT PRIMARY KEY,
                timestamp TEXT NOT NULL,
                cpu_usage REAL,
                memory_usage REAL,
                disk_usage REAL,
                network_sent INTEGER,
                network_recv INTEGER,
                process_count INTEGER,
                details TEXT,
                created_at TEXT NOT NULL
            )
        """)

        # 字典表：高度重复字符串（path / user_agent / ip / log_level / log_type /
        # module）的取值池。必须在 api_access_logs 与 system_logs 之前建 —— 它们都引用 id。
        # 刻意不带 AUTOINCREMENT：字典表只增不删，无需防 id 重用，
        # 省掉 sqlite_sequence 表与其维护开销（UNIQUE 已经保证了幂等）。
        # DDL 只有一份，见模块顶部的 DICT_TABLE_DDL；repo 的 init_db 也复用它。
        ensure_dict_table(cursor)

        # API 访问日志表
        #
        # ⚠️ 2026-09-24（ADR-036）起结构变更：
        #   * `id`：TEXT uuid → INTEGER rowid（省 autoindex 8.7MB + 数据 6.9MB）
        #   * `path` / `ip_address` / `user_agent`：TEXT 全文 → `log_dict.id` 引用
        #     （列名相应改为 `path_id` / `ip_id` / `ua_id`），把 36MB 的重复字符串
        #     压成几千条字典项
        #
        # **已有库不会因这段 DDL 自动迁移** —— `CREATE TABLE IF NOT EXISTS` 对
        # 已存在的表是空操作。必须跑 `backend/scripts/rebuild_api_access_logs.py`
        # （内含备份、逐列校验与回滚说明）。
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS api_access_logs (
                id INTEGER PRIMARY KEY,
                timestamp TEXT NOT NULL,
                method TEXT NOT NULL,
                path_id INTEGER NOT NULL,
                status_code INTEGER,
                response_time REAL,
                user_id TEXT,
                ip_id INTEGER,
                ua_id INTEGER,
                request_body TEXT,
                response_body TEXT,
                error_message TEXT,
                created_at TEXT NOT NULL
            )
        """)

        # 操作审计日志表
        #
        # ⚠️ 2026-09-24：本表此前被**两处独立建表**（这里与
        # `repositories/logs_repository.py::init_db`），而两套 DDL 的列集不同 ——
        # `CREATE TABLE IF NOT EXISTS` 让「谁先跑谁决定 schema」，另一方要么建索引
        # 失败（如 `idx_operation_logs_user_email`）、要么查询报 no such column。
        # 真库之所以没炸，是因为历史演进中它已积累了并集 23 列。
        # 现在两处**都按并集写**，并由 `test_operation_logs_ddl_contract.py` 锁死一致。
        # 纯加法：不删列、不改现有列，老数据零影响。
        cursor.execute("""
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
            )
        """)

        # 登录日志表
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS login_logs (
                id TEXT PRIMARY KEY,
                user_email TEXT NOT NULL DEFAULT '',
                ip_address TEXT,
                user_agent TEXT,
                login_status TEXT NOT NULL DEFAULT '',
                fail_reason TEXT,
                login_time TEXT NOT NULL,
                created_at TEXT NOT NULL
            )
        """)

        # 错误日志表
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS error_logs (
                id TEXT PRIMARY KEY,
                timestamp TEXT NOT NULL,
                level TEXT NOT NULL,
                module TEXT,
                function TEXT,
                error_type TEXT,
                error_message TEXT,
                stack_trace TEXT,
                user_id TEXT,
                request_path TEXT,
                created_at TEXT NOT NULL
            )
        """)

        conn.commit()

        # 创建索引（在表创建后）
        try:
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_system_monitor_timestamp ON system_monitor_logs(timestamp)")
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_api_access_timestamp ON api_access_logs(timestamp)")
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_operation_timestamp ON operation_logs(timestamp)")
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_error_timestamp ON error_logs(timestamp)")
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_api_access_user ON api_access_logs(user_id)")
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_operation_user ON operation_logs(user_id)")
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_login_logs_user_email ON login_logs(user_email)")
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_login_logs_login_time ON login_logs(login_time DESC)")
            conn.commit()
        except Exception as e:
            logger.warning(f"创建索引时出现警告: {e}")

    finally:
        conn.close()


def generate_id() -> str:
    """生成 UUID"""
    return str(uuid.uuid4())


# ==================== 系统监控日志 ====================


def save_system_monitor_log(data: dict[str, Any]) -> str:
    """保存系统监控日志"""
    conn = get_db_connection()
    cursor = conn.cursor()
    try:
        log_id = generate_id()
        now = datetime.now().isoformat()

        cursor.execute(
            """
            INSERT INTO system_monitor_logs (
                id, timestamp, cpu_usage, memory_usage, disk_usage,
                network_sent, network_recv, process_count, details, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
            (
                log_id,
                data.get("timestamp", now),
                data.get("cpu", {}).get("usage"),
                data.get("memory", {}).get("percent"),
                max([d.get("percent", 0) for d in data.get("disk", [])]) if data.get("disk") else None,
                data.get("network", {}).get("bytes_sent"),
                data.get("network", {}).get("bytes_recv"),
                data.get("process", {}).get("total"),
                json.dumps(data, ensure_ascii=False),
                now,
            ),
        )

        conn.commit()
    finally:
        conn.close()

    return log_id


def get_system_monitor_logs(
    start_time: str | None = None, end_time: str | None = None, limit: int = 100
) -> list[dict[str, Any]]:
    """获取系统监控日志"""
    conn = get_db_connection()
    cursor = conn.cursor()
    try:
        query = "SELECT * FROM system_monitor_logs WHERE 1=1"
        params = []

        if start_time:
            query += " AND timestamp >= ?"
            params.append(start_time)

        if end_time:
            query += " AND timestamp <= ?"
            params.append(end_time)

        query += " ORDER BY timestamp DESC LIMIT ?"
        params.append(limit)

        cursor.execute(query, params)
        rows = cursor.fetchall()

        logs = []
        for row in rows:
            log = dict(row)
            log["details"] = safe_json_parse(log.get("details"))
            logs.append(log)

    finally:
        conn.close()
    return logs


# ==================== API 访问日志 ====================


def save_api_access_log(data: dict[str, Any]) -> str:
    """保存 API 访问日志，返回记录 id（字符串形式，与原返回值类型一致）。

    `path` / `ip_address` / `user_agent` 经 ``resolve_dict_id`` 落字典表后
    只存 id（见 ADR-036）。`method` / `path` 在 schema 里是 NOT NULL，
    这里对缺失值用空串占位 —— 原实现遇到 ``None`` 会直接抛 IntegrityError，
    即「日志字段缺失导致整个请求的审计丢失」，那是更坏的失败方式。
    """
    conn = get_db_connection()
    cursor = conn.cursor()
    try:
        now = datetime.now().isoformat()

        cursor.execute(
            """
            INSERT INTO api_access_logs (
                timestamp, method, path_id, status_code, response_time,
                user_id, ip_id, ua_id, request_body, response_body,
                error_message, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
            (
                data.get("timestamp", now),
                data.get("method") or "",
                resolve_dict_id(cursor, "path", data.get("path") or ""),
                data.get("status_code"),
                data.get("response_time"),
                data.get("user_id"),
                resolve_dict_id(cursor, "ip", data.get("ip_address")),
                resolve_dict_id(cursor, "ua", data.get("user_agent")),
                serialize_body(data.get("request_body")),
                serialize_body(data.get("response_body")),
                data.get("error_message"),
                now,
            ),
        )

        log_id = cursor.lastrowid
        conn.commit()
    finally:
        conn.close()

    return str(log_id)


def get_api_access_logs(
    start_time: str | None = None,
    end_time: str | None = None,
    user_id: str | None = None,
    method: str | None = None,
    path: str | None = None,
    status_code: int | None = None,
    limit: int = 100,
) -> list[dict[str, Any]]:
    """获取 API 访问日志。

    对外字段与改造前逐字一致（`path` / `ip_address` / `user_agent` 由
    ``_API_ACCESS_SELECT`` 从字典表还原，`id` CAST 回 TEXT）。
    """
    conn = get_db_connection()
    cursor = conn.cursor()
    try:
        query = _API_ACCESS_SELECT
        params: list[Any] = []

        if start_time:
            query += " AND a.timestamp >= ?"
            params.append(start_time)

        if end_time:
            query += " AND a.timestamp <= ?"
            params.append(end_time)

        if user_id:
            query += " AND a.user_id = ?"
            params.append(user_id)

        if method:
            query += " AND a.method = ?"
            params.append(method)

        if path:
            # path 已进字典表：先用字典表筛出候选 id（755 条，很快），
            # 再让主表走 path_id 过滤 —— 语义与原来的 `path LIKE ?` 等价
            query += " AND a.path_id IN (SELECT id FROM log_dict WHERE kind = 'path' AND value LIKE ?)"
            params.append(f"%{path}%")

        if status_code:
            query += " AND a.status_code = ?"
            params.append(status_code)

        query += " ORDER BY a.timestamp DESC LIMIT ?"
        params.append(limit)

        cursor.execute(query, params)
        rows = cursor.fetchall()

        logs = []
        for row in rows:
            log = dict(row)
            log["request_body"] = safe_json_parse(log.get("request_body"))
            log["response_body"] = safe_json_parse(log.get("response_body"))
            logs.append(log)

    finally:
        conn.close()
    return logs


# ==================== 操作审计日志 ====================


def save_operation_log(data: dict[str, Any]) -> str:
    """保存操作审计日志"""
    conn = get_db_connection()
    cursor = conn.cursor()
    try:
        log_id = generate_id()
        now = datetime.now().isoformat()

        cursor.execute(
            """
            INSERT INTO operation_logs (
                id, timestamp, user_id, user_name, operation_type, operation_module,
                operation_desc, target_type, target_id, before_data, after_data,
                ip_address, status, error_message, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
            (
                log_id,
                data.get("timestamp", now),
                data.get("user_id"),
                data.get("user_name"),
                data.get("operation_type"),
                data.get("operation_module"),
                data.get("operation_desc"),
                data.get("target_type"),
                data.get("target_id"),
                json.dumps(data.get("before_data"), ensure_ascii=False) if data.get("before_data") else None,
                json.dumps(data.get("after_data"), ensure_ascii=False) if data.get("after_data") else None,
                data.get("ip_address"),
                data.get("status", "success"),
                data.get("error_message"),
                now,
            ),
        )

        conn.commit()
    finally:
        conn.close()

    return log_id


def get_operation_logs(
    start_time: str | None = None,
    end_time: str | None = None,
    user_id: str | None = None,
    operation_type: str | None = None,
    operation_module: str | None = None,
    limit: int = 100,
) -> list[dict[str, Any]]:
    """获取操作审计日志"""
    conn = get_db_connection()
    cursor = conn.cursor()
    try:
        query = "SELECT * FROM operation_logs WHERE 1=1"
        params = []

        if start_time:
            query += " AND timestamp >= ?"
            params.append(start_time)

        if end_time:
            query += " AND timestamp <= ?"
            params.append(end_time)

        if user_id:
            query += " AND user_id = ?"
            params.append(user_id)

        if operation_type:
            query += " AND operation_type = ?"
            params.append(operation_type)

        if operation_module:
            query += " AND operation_module = ?"
            params.append(operation_module)

        query += " ORDER BY timestamp DESC LIMIT ?"
        params.append(limit)

        cursor.execute(query, params)
        rows = cursor.fetchall()

        logs = []
        for row in rows:
            log = dict(row)
            log["before_data"] = safe_json_parse(log.get("before_data"))
            log["after_data"] = safe_json_parse(log.get("after_data"))
            logs.append(log)

    finally:
        conn.close()
    return logs


# ==================== 错误日志 ====================


def save_error_log(data: dict[str, Any]) -> str:
    """保存错误日志"""
    conn = get_db_connection()
    cursor = conn.cursor()
    try:
        log_id = generate_id()
        now = datetime.now().isoformat()

        cursor.execute(
            """
            INSERT INTO error_logs (
                id, timestamp, level, module, function, error_type,
                error_message, stack_trace, user_id, request_path, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
            (
                log_id,
                data.get("timestamp", now),
                data.get("level", "ERROR"),
                data.get("module"),
                data.get("function"),
                data.get("error_type"),
                data.get("error_message"),
                data.get("stack_trace"),
                data.get("user_id"),
                data.get("request_path"),
                now,
            ),
        )

        conn.commit()
    finally:
        conn.close()

    return log_id


def get_error_logs(
    start_time: str | None = None,
    end_time: str | None = None,
    level: str | None = None,
    module: str | None = None,
    limit: int = 100,
) -> list[dict[str, Any]]:
    """获取错误日志"""
    conn = get_db_connection()
    cursor = conn.cursor()
    try:
        query = "SELECT * FROM error_logs WHERE 1=1"
        params = []

        if start_time:
            query += " AND timestamp >= ?"
            params.append(start_time)

        if end_time:
            query += " AND timestamp <= ?"
            params.append(end_time)

        if level:
            query += " AND level = ?"
            params.append(level)

        if module:
            query += " AND module = ?"
            params.append(module)

        query += " ORDER BY timestamp DESC LIMIT ?"
        params.append(limit)

        cursor.execute(query, params)
        rows = cursor.fetchall()

        logs = [dict(row) for row in rows]

    finally:
        conn.close()
    return logs


# ==================== 日志统计 ====================


def get_log_statistics(days: int = 7) -> dict[str, Any]:
    """获取日志统计信息（合并多次 COUNT 查询，减少数据库往返次数）"""
    conn = get_db_connection()
    cursor = conn.cursor()
    try:
        start_time = (datetime.now() - timedelta(days=days)).isoformat()

        # 一条 SQL 同时统计 API 访问总数和错误数
        cursor.execute(
            """
            SELECT
                COUNT(*) AS api_total,
                SUM(CASE WHEN status_code >= 400 THEN 1 ELSE 0 END) AS api_errors
            FROM api_access_logs
            WHERE timestamp >= ?
            """,
            (start_time,),
        )
        row = cursor.fetchone()
        api_total = row[0] or 0
        api_errors = row[1] or 0

        # 一条 SQL 同时统计操作日志总数和失败数
        cursor.execute(
            """
            SELECT
                COUNT(*) AS operation_total,
                SUM(CASE WHEN status = 'failed' THEN 1 ELSE 0 END) AS operation_failed
            FROM operation_logs
            WHERE timestamp >= ?
            """,
            (start_time,),
        )
        row = cursor.fetchone()
        operation_total = row[0] or 0
        operation_failed = row[1] or 0

        # 一条 SQL 同时统计错误日志总数和按级别分组
        cursor.execute(
            """
            SELECT level, COUNT(*) as count
            FROM error_logs
            WHERE timestamp >= ?
            GROUP BY level
            """,
            (start_time,),
        )
        error_rows = cursor.fetchall()
        error_by_level = {r[0]: r[1] for r in error_rows}
        error_total = sum(error_by_level.values())

        # 系统监控统计
        cursor.execute("SELECT COUNT(*) FROM system_monitor_logs WHERE timestamp >= ?", (start_time,))
        monitor_total = cursor.fetchone()[0] or 0

    finally:
        conn.close()

    return {
        "period_days": days,
        "api_access": {
            "total": api_total,
            "errors": api_errors,
            "success_rate": round((api_total - api_errors) / api_total * 100, 2) if api_total > 0 else 100,
        },
        "operations": {
            "total": operation_total,
            "failed": operation_failed,
            "success_rate": round((operation_total - operation_failed) / operation_total * 100, 2)
            if operation_total > 0
            else 100,
        },
        "errors": {"total": error_total, "by_level": error_by_level},
        "system_monitor": {"total": monitor_total},
    }


# ==================== 日志清理 ====================


def clean_old_logs(days: int = 30) -> dict[str, int]:
    """清理旧日志"""
    conn = get_db_connection()
    cursor = conn.cursor()
    try:
        cutoff_time = (datetime.now() - timedelta(days=days)).isoformat()

        # 清理系统监控日志
        cursor.execute("DELETE FROM system_monitor_logs WHERE timestamp < ?", (cutoff_time,))
        system_deleted = cursor.rowcount

        # 清理 API 访问日志
        cursor.execute("DELETE FROM api_access_logs WHERE timestamp < ?", (cutoff_time,))
        api_deleted = cursor.rowcount

        # 清理操作审计日志（保留更久）
        operation_cutoff = (datetime.now() - timedelta(days=days * 3)).isoformat()
        cursor.execute("DELETE FROM operation_logs WHERE timestamp < ?", (operation_cutoff,))
        operation_deleted = cursor.rowcount

        # 清理错误日志
        cursor.execute("DELETE FROM error_logs WHERE timestamp < ?", (cutoff_time,))
        error_deleted = cursor.rowcount

        conn.commit()
    finally:
        conn.close()

    return {
        "system_monitor": system_deleted,
        "api_access": api_deleted,
        "operations": operation_deleted,
        "errors": error_deleted,
        "total": system_deleted + api_deleted + operation_deleted + error_deleted,
    }


# ==================== 登录日志 ====================


def save_login_log(data: dict[str, Any]) -> str:
    """保存登录日志（自动记录，登录成功/失败均记录）

    委托给 LogsRepository.create_login_log()，消除与 services/logs_service.py 的 SQL 重复。
    user_email 在 repository 层自动 SHA-256 哈希存储（不可逆）。

    Args:
        data: {user_email, ip_address, user_agent, login_status, fail_reason, login_time}

    Returns:
        日志ID
    """
    try:
        from backend.src.shared.repositories.logs_repository import LogsRepository

        repo = LogsRepository()
        return repo.create_login_log(data)
    except Exception as e:
        logger.warning(f"保存登录日志失败: {e}")
        return ""


# ==================== 系统日志（标准 logging Handler） ====================


def save_system_log(data: dict[str, Any]) -> str:
    """保存系统日志到 system_logs 表，返回记录 id（字符串）。

    由 LoggingMiddleware 在检测到 4xx/5xx 响应时调用。
    `log_level` / `log_type` / `module` 经 ``resolve_dict_id`` 落字典表后只存 id
    （见 ADR-036）；`message` 保持 TEXT（45,280 个不同取值，字典化无收益）。
    """
    now = datetime.now().isoformat()
    conn = get_db_connection()
    try:
        cur = conn.cursor()
        cur.execute(
            """INSERT INTO system_logs
               (log_level_id, log_type_id, module_id, message, stack_trace,
                request_id, user_id, ip_address, created_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            [
                resolve_dict_id(cur, "log_level", data.get("log_level", "info") or ""),
                resolve_dict_id(cur, "log_type", data.get("log_type", "general")),
                resolve_dict_id(cur, "module", data.get("module", "unknown") or ""),
                data.get("message", "")[:8000],
                data.get("stack_trace")[:16000] if data.get("stack_trace") else None,
                data.get("request_id"),
                data.get("user_id"),
                data.get("ip_address"),
                now,
            ],
        )
        log_id = cur.lastrowid
        conn.commit()
    finally:
        conn.close()
    return str(log_id)


class SystemLogDBHandler(logging.Handler):
    """将 WARNING+ 级别日志写入 system_logs 表。

    安装到 root logger，自动捕获所有模块的结构化日志。
    event_dict 中的 log_level/log_type/module/message/request_id/user_id 自动映射。
    """

    # 最小写入级别：只记录 WARNING 及更高级别
    MIN_LEVEL_NAME = "WARNING"

    # 应排除的模块前缀（避免自身写日志产生的循环）
    EXCLUDE_MODULES = {"backend.src.shared.repositories.logs_repository", "backend.src.shared.core.logs"}

    def emit(self, record: logging.LogRecord) -> None:
        try:
            if record.name in self.EXCLUDE_MODULES:
                return

            from datetime import datetime as _dt

            log_level = record.levelname.lower()
            log_type = "system" if record.levelno >= logging.ERROR else "general"
            module = record.name.rsplit(".", 1)[-1] if record.name else "unknown"
            message = record.getMessage()

            # 提取扩展字段
            request_id = getattr(record, "request_id", None) or None
            user_id = getattr(record, "user_id", None) or None
            stack_trace = record.exc_text or None

            if record.exc_info and not stack_trace:
                try:
                    import traceback as _tb

                    stack_trace = "".join(_tb.format_exception(*record.exc_info))
                except Exception:
                    pass

            conn = get_db_connection()
            try:
                cur = conn.cursor()
                cur.execute(
                    """INSERT INTO system_logs
                       (log_level_id, log_type_id, module_id, message, stack_trace,
                        request_id, user_id, ip_address, created_at)
                       VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                    [
                        resolve_dict_id(cur, "log_level", log_level or ""),
                        resolve_dict_id(cur, "log_type", log_type),
                        resolve_dict_id(cur, "module", module or ""),
                        message[:8000] if message else "",  # 截断超长消息
                        stack_trace[:16000] if stack_trace else None,
                        request_id,
                        user_id,
                        getattr(record, "ip_address", None),
                        _dt.now().isoformat(),
                    ],
                )
                conn.commit()
            finally:
                conn.close()
        except Exception:
            # 静默失败：日志写入异常不能中断主流程
            pass


_install_system_log_handler: bool = False


def install_system_log_handler() -> None:
    """安装 system_logs DB handler 到 root logger。

    在 lifespan startup 中 init_all_databases() 之后调用一次。
    """
    global _install_system_log_handler
    if _install_system_log_handler:
        return
    handler = SystemLogDBHandler()
    handler.setLevel(logging.WARNING)
    root = logging.getLogger()
    root.addHandler(handler)
    _install_system_log_handler = True
    logger.info("[OK] system_logs DB handler 已安装")


# 初始化数据库
init_database()
