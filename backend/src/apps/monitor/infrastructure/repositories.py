"""监控上下文 - 基础设施层（持久化仓储实现）

修复说明（2026-06-06）：
- 原 InMemoryAlertRepository / InMemoryMetricRepository 为纯内存实现，
  get_repos() 每次请求创建新实例，导致跨请求数据不可见（功能不work）。
- 替换为 SQLAlchemy 持久化仓储，使用 get_db() 获取 session。
- Alert 实体映射到 quant_alert_events 表，Metric 实体映射到内存字典
  （Metric 是临时指标，无持久化需求）。
"""

import logging
import sqlite3
from datetime import datetime, timezone


def _safe_fromisoformat(value):
    """安全解析 ISO 时间字符串，失败返回 None。"""
    if not value:
        return None
    try:
        from datetime import datetime as _dt

        return _dt.fromisoformat(value)
    except (ValueError, TypeError):
        return None


from backend.src.shared.core.config import settings

from ..domain.entities import Alert, AlertLevel, AlertStatus, Metric
from ..domain.repositories import AlertRepository, MetricRepository

logger = logging.getLogger(__name__)


# ── 辅助函数 ──────────────────────────────────────────────────────────────────


def _parse_alert(row: sqlite3.Row | dict) -> Alert:
    """将数据库行转换为 DDD Alert 实体"""
    return Alert(
        id=_safe_get(row, "id"),
        name=_safe_get(row, "name", ""),
        level=AlertLevel(_safe_get(row, "severity", "info")),
        status=AlertStatus(_safe_get(row, "status", "pending")),
        message=_safe_get(row, "message", ""),
        metric_name=_safe_get(row, "metric_name", ""),
        metric_value=float(_safe_get(row, "metric_value", 0) or 0),
        threshold=float(_safe_get(row, "threshold", 0) or 0),
        strategy_id=_safe_get(row, "strategy_id", None),
        created_at=_parse_dt(_safe_get(row, "created_at", None)),
        triggered_at=_parse_dt(_safe_get(row, "triggered_at", None)),
    )


def _safe_get(obj, key: str, default=None):
    """安全获取字段值（兼容 sqlite3.Row / dict / ORM 对象）

    sqlite3.Row 本身不支持属性访问，因此统一通过下标取值并捕获 KeyError。
    """
    if isinstance(obj, dict):
        return obj.get(key, default)
    # sqlite3.Row 和 ORM 对象都支持下标访问
    try:
        return obj[key]
    except (KeyError, IndexError, TypeError):
        return getattr(obj, key, default)


def _parse_dt(val: str | None) -> datetime | None:
    """解析 ISO 时间字符串"""
    if not val:
        return None
    try:
        return _safe_fromisoformat(val)
    except (ValueError, TypeError):
        return None


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _db_conn() -> sqlite3.Connection:
    """获取 raw sqlite3 连接（用于直接 SQL 操作）"""
    conn = sqlite3.connect(str(settings.DB_DIR / "unified.db"), timeout=30)
    conn.row_factory = sqlite3.Row
    return conn


# ── 确保表存在 ────────────────────────────────────────────────────────────────


def _ensure_monitor_alert_table():
    """确保 monitor_alerts 表存在（DDD Monitor 域专用表）"""
    conn = _db_conn()
    try:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS monitor_alerts (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL DEFAULT '',
                severity TEXT NOT NULL DEFAULT 'info',
                status TEXT NOT NULL DEFAULT 'pending',
                message TEXT NOT NULL DEFAULT '',
                metric_name TEXT NOT NULL DEFAULT '',
                metric_value REAL NOT NULL DEFAULT 0.0,
                threshold REAL NOT NULL DEFAULT 0.0,
                strategy_id INTEGER,
                created_at TEXT NOT NULL,
                triggered_at TEXT
            )
        """)
        conn.commit()
    finally:
        conn.close()


_ensure_monitor_alert_table()


# ── 持久化仓储实现 ────────────────────────────────────────────────────────────


class SqliteAlertRepository(AlertRepository):
    """SQLite 持久化告警仓储

    使用 monitor_alerts 表（独立于 Legacy quant_alert_events 表），
    通过 get_db() 获取 SQLAlchemy Session 进行 CRUD。
    """

    def save(self, alert: Alert) -> Alert:
        conn = _db_conn()
        try:
            now = _now_iso()
            if alert.id is None:
                # 新建
                cursor = conn.execute(
                    """INSERT INTO monitor_alerts 
                       (name, severity, status, message, metric_name, metric_value, threshold, strategy_id, created_at)
                       VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                    (
                        alert.name,
                        alert.level.value,
                        alert.status.value,
                        alert.message,
                        alert.metric_name,
                        alert.metric_value,
                        alert.threshold,
                        alert.strategy_id,
                        now,
                    ),
                )
                alert.id = cursor.lastrowid
                alert.created_at = _safe_fromisoformat(now)
                conn.commit()
                return alert
            else:
                # 更新现有
                conn.execute(
                    """UPDATE monitor_alerts SET 
                       name=?, severity=?, status=?, message=?, metric_name=?, 
                       metric_value=?, threshold=?, strategy_id=?, triggered_at=?
                       WHERE id=?""",
                    (
                        alert.name,
                        alert.level.value,
                        alert.status.value,
                        alert.message,
                        alert.metric_name,
                        alert.metric_value,
                        alert.threshold,
                        alert.strategy_id,
                        alert.triggered_at.isoformat() if alert.triggered_at else None,
                        alert.id,
                    ),
                )
                conn.commit()
                return alert
        finally:
            conn.close()

    def get_by_id(self, alert_id: int) -> Alert | None:
        conn = _db_conn()
        try:
            row = conn.execute("SELECT * FROM monitor_alerts WHERE id = ?", (alert_id,)).fetchone()
            if row is None:
                return None
            return _parse_alert(row)
        finally:
            conn.close()

    def list_active(self) -> list[Alert]:
        conn = _db_conn()
        try:
            rows = conn.execute(
                """SELECT * FROM monitor_alerts 
                   WHERE status IN ('pending', 'triggered', 'acknowledged')
                   ORDER BY created_at DESC"""
            ).fetchall()
            return [_parse_alert(r) for r in rows]
        finally:
            conn.close()

    def list_by_level(self, level: AlertLevel) -> list[Alert]:
        conn = _db_conn()
        try:
            rows = conn.execute(
                "SELECT * FROM monitor_alerts WHERE severity = ? ORDER BY created_at DESC",
                (level.value,),
            ).fetchall()
            return [_parse_alert(r) for r in rows]
        finally:
            conn.close()

    def list_by_strategy(self, strategy_id: int) -> list[Alert]:
        conn = _db_conn()
        try:
            rows = conn.execute(
                """SELECT * FROM monitor_alerts 
                   WHERE strategy_id = ? AND status IN ('pending', 'triggered', 'acknowledged')
                   ORDER BY created_at DESC""",
                (strategy_id,),
            ).fetchall()
            return [_parse_alert(r) for r in rows]
        finally:
            conn.close()


class SqliteMetricRepository(MetricRepository):
    """SQLite 持久化指标仓储

    Metric 实体是临时监控指标，使用独立表持久化以支持历史查询。
    """

    def save(self, metric: Metric) -> Metric:
        conn = _db_conn()
        try:
            conn.execute("""
                CREATE TABLE IF NOT EXISTS monitor_metrics (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    name TEXT NOT NULL,
                    value REAL NOT NULL,
                    unit TEXT NOT NULL DEFAULT '',
                    timestamp TEXT NOT NULL
                )
            """)
            conn.execute(
                "INSERT INTO monitor_metrics (name, value, unit, timestamp) VALUES (?, ?, ?, ?)",
                (metric.name, metric.value, metric.unit, metric.timestamp.isoformat()),
            )
            conn.commit()
            return metric
        finally:
            conn.close()

    def list_by_name(self, name: str, start_time: datetime, end_time: datetime) -> list[Metric]:
        conn = _db_conn()
        try:
            conn.execute("""
                CREATE TABLE IF NOT EXISTS monitor_metrics (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    name TEXT NOT NULL,
                    value REAL NOT NULL,
                    unit TEXT NOT NULL DEFAULT '',
                    timestamp TEXT NOT NULL
                )
            """)
            rows = conn.execute(
                """SELECT * FROM monitor_metrics 
                   WHERE name = ? AND timestamp >= ? AND timestamp <= ?
                   ORDER BY timestamp DESC""",
                (name, start_time.isoformat(), end_time.isoformat()),
            ).fetchall()
            return [
                Metric(
                    name=r["name"],
                    value=r["value"],
                    unit=r["unit"],
                    timestamp=_safe_fromisoformat(r["timestamp"]),
                )
                for r in rows
            ]
        finally:
            conn.close()
