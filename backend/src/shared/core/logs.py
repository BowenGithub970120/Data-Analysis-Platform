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

        # API 访问日志表
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS api_access_logs (
                id TEXT PRIMARY KEY,
                timestamp TEXT NOT NULL,
                method TEXT NOT NULL,
                path TEXT NOT NULL,
                status_code INTEGER,
                response_time REAL,
                user_id TEXT,
                ip_address TEXT,
                user_agent TEXT,
                request_body TEXT,
                response_body TEXT,
                error_message TEXT,
                created_at TEXT NOT NULL
            )
        """)

        # 操作审计日志表
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS operation_logs (
                id TEXT PRIMARY KEY,
                timestamp TEXT NOT NULL,
                user_id TEXT,
                user_name TEXT,
                operation_type TEXT NOT NULL,
                operation_module TEXT NOT NULL,
                operation_desc TEXT,
                target_type TEXT,
                target_id TEXT,
                before_data TEXT,
                after_data TEXT,
                ip_address TEXT,
                status TEXT,
                error_message TEXT,
                created_at TEXT NOT NULL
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
    """保存 API 访问日志"""
    conn = get_db_connection()
    cursor = conn.cursor()
    try:
        log_id = generate_id()
        now = datetime.now().isoformat()

        cursor.execute(
            """
            INSERT INTO api_access_logs (
                id, timestamp, method, path, status_code, response_time,
                user_id, ip_address, user_agent, request_body, response_body,
                error_message, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
            (
                log_id,
                data.get("timestamp", now),
                data.get("method"),
                data.get("path"),
                data.get("status_code"),
                data.get("response_time"),
                data.get("user_id"),
                data.get("ip_address"),
                data.get("user_agent"),
                serialize_body(data.get("request_body")),
                serialize_body(data.get("response_body")),
                data.get("error_message"),
                now,
            ),
        )

        conn.commit()
    finally:
        conn.close()

    return log_id


def get_api_access_logs(
    start_time: str | None = None,
    end_time: str | None = None,
    user_id: str | None = None,
    method: str | None = None,
    path: str | None = None,
    status_code: int | None = None,
    limit: int = 100,
) -> list[dict[str, Any]]:
    """获取 API 访问日志"""
    conn = get_db_connection()
    cursor = conn.cursor()
    try:
        query = "SELECT * FROM api_access_logs WHERE 1=1"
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

        if method:
            query += " AND method = ?"
            params.append(method)

        if path:
            query += " AND path LIKE ?"
            params.append(f"%{path}%")

        if status_code:
            query += " AND status_code = ?"
            params.append(status_code)

        query += " ORDER BY timestamp DESC LIMIT ?"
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
    """保存系统日志到 system_logs 表。

    由 LoggingMiddleware 在检测到 4xx/5xx 响应时调用。
    """
    log_id = generate_id()
    now = datetime.now().isoformat()
    conn = get_db_connection()
    try:
        conn.execute(
            """INSERT INTO system_logs
               (id, log_level, log_type, module, message, stack_trace,
                request_id, user_id, ip_address, created_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            [
                log_id,
                data.get("log_level", "info"),
                data.get("log_type", "general"),
                data.get("module", "unknown"),
                data.get("message", "")[:8000],
                data.get("stack_trace")[:16000] if data.get("stack_trace") else None,
                data.get("request_id"),
                data.get("user_id"),
                data.get("ip_address"),
                now,
            ],
        )
        conn.commit()
    finally:
        conn.close()
    return log_id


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

            import uuid as _uuid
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
                conn.execute(
                    """INSERT INTO system_logs
                       (id, log_level, log_type, module, message, stack_trace,
                        request_id, user_id, ip_address, created_at)
                       VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                    [
                        str(_uuid.uuid4()),
                        log_level,
                        log_type,
                        module,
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
