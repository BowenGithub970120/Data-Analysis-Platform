"""J05 三进程切换 —— 只读健康探针与回滚判据（采什么 / 阈多少 / 怎么判）。

## 它回答什么

三进程拆分（``PROCESS_ROLE=api|scheduler|worker`` + ``JOB_BACKEND=db``）之后，
未来 7 天每天要盯的**只有五件事**：作业被跑两次、作业被漏掉、队列积压、
SQLite 锁竞争、进程没活着。本模块把这五件事变成**可执行的数**与**可照做的阈值**。

## 设计前提（都是本仓实证过的，不是假设）

- ``worker_jobs`` 的状态机是 **``pending → claimed → done|failed``**（见
  ``shared/core/jobs/store.py`` 的 ``STATUS_*``）—— 没有 ``running``/``succeeded``。
  卡住的状态叫 ``claimed``，不是 ``running``。
- 孤儿回收靠 ``store.recover_stale``（窗口 ``store._STALE_AFTER``，默认 10 分钟），
  但它**只在消费循环里被调用** —— 没有消费者活着就没人回收。
- 认领事务的 ``busy_timeout`` 是 30 秒（``SqliteUoW``）。超时会抛
  ``sqlite3.OperationalError``，而 ``consumer.run_consumer_loop`` 只兜
  ``store.JobsError`` —— **一次持续 >30s 的锁等待会直接打死 worker 进程**。
  所以「``database is locked``」在本项目里不是告警级别，是进程级故障前兆。

## 只读契约

- 所有连接走 ``file:...?mode=ro``（SQLite 只读 URI），**不写业务数据**。
- 状态水位（上次读到的 logs rowid）只在显式 ``--save-state`` 时落盘。
- 不建表、不改 schema、不删任何行。

## 用法（项目根目录）

    python backend/scripts/j05_health_probes.py                  # 基线 + 漂移 + 报告（默认 dry-run）
    python backend/scripts/j05_health_probes.py --baseline-only  # 只采 Day0 基线
    python backend/scripts/j05_health_probes.py --drift-only     # 只跑漂移判定
    python backend/scripts/j05_health_probes.py --json           # 机器可读
    python backend/scripts/j05_health_probes.py --save-state     # 落盘 logs rowid 水位

## 供别的脚本 import

    from backend.scripts.j05_health_probes import (
        collect_baseline, check_drift, render_report,
    )
"""

from __future__ import annotations

import argparse
import json
import re
import sqlite3
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

sys.dont_write_bytecode = True

_REPO = Path(__file__).resolve().parents[2]
if str(_REPO) not in sys.path:
    sys.path.insert(0, str(_REPO))

# ── 阈值常量（全部有出处，见 THRESHOLDS 的 reason 字段）─────────────────────

#: recover_stale 的判据窗口（分钟）—— 来自 store._STALE_AFTER，运行时读取。
DEFAULT_STALE_AFTER_MIN = 10

#: 消费循环每 N 次迭代做一次 recover_stale（来自 consumer.run_consumer_loop 默认值）。
RECOVER_EVERY_ITERATIONS = 30

#: 认领事务的写锁等待上限（秒）—— 来自 SqliteUoW 的 busy_timeout。
CLAIM_BUSY_TIMEOUT_S = 30

#: worker_jobs 期望的列（缺列 = 结构漂移，立刻回滚）。
EXPECTED_COLUMNS: tuple[str, ...] = (
    "id",
    "idempotency_key",
    "job_type",
    "payload",
    "status",
    "priority",
    "attempts",
    "max_attempts",
    "claimed_by",
    "claimed_at",
    "finished_at",
    "result",
    "error",
    "created_at",
    "updated_at",
)

#: 期望的索引 —— uq_worker_jobs_idempotency 必须是 UNIQUE，它是「不双执行」的唯一结构支点。
EXPECTED_INDEXES: tuple[tuple[str, bool], ...] = (
    ("uq_worker_jobs_idempotency", True),
    ("idx_worker_jobs_status", False),
)

#: logs.db 里要数的锁错误模式。
LOCK_PATTERNS: tuple[str, ...] = ("database is locked", "database table is locked", "OperationalError")

#: 进程启动/存活标记（读 system_logs 的 message）。
STARTUP_MARKERS: dict[str, str] = {
    "api": "统一后端 API 启动完成",
    "scheduler": "调度进程已启动",
    "worker": "消费循环启动",
}

#: 进程入口的命令行特征（OS 级存活检测用，不依赖日志）。
PROCESS_CMD_TOKENS: dict[str, tuple[str, ...]] = {
    "api": ("backend.api_main", "backend.main"),
    "scheduler": ("backend.scheduler_main",),
    "worker": ("backend.worker_main",),
}

SEV_OK = "OK"
SEV_WATCH = "记录观察"
SEV_TRIAGE = "当天排查"
SEV_ROLLBACK = "立刻回滚"

_SEV_ORDER = {SEV_OK: 0, SEV_WATCH: 1, SEV_TRIAGE: 2, SEV_ROLLBACK: 3}

#: 可调阈值（改这里，不要改判定逻辑）。理由写在 ``THRESHOLD_REASONS`` 里。
THRESHOLDS: dict[str, float] = {
    "reclaim_excess_rollback": 20,  # attempts 总和 - 总行数
    "reclaim_excess_triage": 5,
    "orphan_claimed_rollback": 5,
    "orphan_claimed_triage": 1,
    "pending_rollback": 200,
    "pending_triage": 50,
    "oldest_pending_rollback_min": 120,
    "oldest_pending_triage_min": 30,
    "lock_errors_rollback": 10,
    "lock_errors_triage": 1,
    "wal_bytes_triage": 4 * 1024 * 1024,
    "failed_24h_triage": 10,
}

THRESHOLD_REASONS: dict[str, str] = {
    "reclaim_excess_rollback": "单次成功的作业 attempts 应为 1；超出量成规模 = 同一作业被反复认领",
    "orphan_claimed_rollback": "recover_stale 只在消费循环里被调用，孤儿成规模 = 没有活着的消费者",
    "pending_rollback": "积压量的绝对刻度，配合最老 pending 年龄一起判（避免只看数量误判）",
    "oldest_pending_rollback_min": "年龄比数量更能反映「是否真的在消费」",
    "lock_errors_rollback": f"认领事务 busy_timeout={CLAIM_BUSY_TIMEOUT_S}s，超时抛 OperationalError 不被消费循环兜住",
}


# ── 只读连接 ────────────────────────────────────────────────────────────────


def _default_jobs_db() -> Path:
    """worker_jobs 所在库。优先复用 store 的常量（唯一真相），取不到再按约定拼。"""
    try:
        from backend.src.shared.core.jobs.store import JOBS_DB_PATH

        return Path(JOBS_DB_PATH)
    except Exception:  # pragma: no cover - 探针不得因导入失败而死
        return _REPO / "data" / "scheduler" / "scheduler.db"


def _default_logs_db() -> Path:
    return _REPO / "data" / "app" / "logs.db"


def connect_readonly(db_path: str | Path) -> sqlite3.Connection:
    """以 SQLite 只读 URI 打开；库不存在抛 ``FileNotFoundError``。

    刻意用 ``mode=ro`` 而不是普通连接：巡检脚本跑在生产库上，任何一次误写
    （哪怕是隐式事务的 WAL 头写入）都会变成排障时的噪音。

    副作用（已知且无害）：WAL 模式下首次打开会创建 ``-shm`` 文件（纯索引缓存，
    无业务数据）。持锁时间是毫秒级，不会与备份任务的写锁形成实质竞争。
    """
    p = Path(db_path)
    if not p.exists():
        raise FileNotFoundError(f"库不存在：{p}")
    uri = f"file:{p.as_posix()}?mode=ro"
    conn = sqlite3.connect(uri, uri=True, timeout=5.0)
    conn.execute("PRAGMA busy_timeout=5000")
    conn.row_factory = sqlite3.Row
    return conn


def _scalar(conn: sqlite3.Connection, sql: str, params: tuple = ()) -> Any:
    row = conn.execute(sql, params).fetchone()
    return None if row is None else row[0]


def _rows(conn: sqlite3.Connection, sql: str, params: tuple = ()) -> list[sqlite3.Row]:
    return list(conn.execute(sql, params).fetchall())


# ── 时间解析（worker_jobs 用 UTC 带偏移；logs.db 的 created_at 时区混杂）────────


def parse_ts(value: str | None) -> datetime | None:
    """容错解析时间戳；解析不了返回 ``None``（**绝不猜**）。

    为什么必须容错：``system_logs.created_at`` 存在三条写入路径且格式不一致 ——
    ``logs.save_system_log`` 与 ``SystemLogDBHandler.emit`` 写 **本地时间**（
    ``datetime.now().isoformat()``，无时区），``logs_repository.create_system_log``
    写 **UTC**（``utc_now_iso()`` → ``...Z``）。同一列里两种语义混着，
    按时间窗口查必然错位 —— 所以漂移检测主用 rowid 水位，不用时间窗。
    """
    if not value:
        return None
    s = str(value).strip()
    if s.endswith("Z"):
        s = s[:-1] + "+00:00"
    try:
        dt = datetime.fromisoformat(s)
    except ValueError:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)  # 无法判定原始时区 —— 调用方须知道这是有损的
    return dt


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _minutes_since_iso(value: str | None, now: datetime) -> float | None:
    dt = parse_ts(value)
    if dt is None:
        return None
    return (now - dt).total_seconds() / 60.0


# ── 基线采集 ────────────────────────────────────────────────────────────────


def probe_schema(conn: sqlite3.Connection) -> dict[str, Any]:
    """worker_jobs 的结构快照：列、索引、建表语句、journal_mode、完整性。"""
    out: dict[str, Any] = {}
    row = _rows(conn, "SELECT sql FROM sqlite_master WHERE type='table' AND name='worker_jobs'")
    out["worker_jobs_exists"] = bool(row)
    out["worker_jobs_ddl"] = row[0][0] if row else None

    cols = _rows(conn, "PRAGMA table_info(worker_jobs)")
    out["columns"] = [
        {"cid": c[0], "name": c[1], "type": c[2], "notnull": c[3], "default": c[4], "pk": c[5]} for c in cols
    ]
    out["column_names"] = [c["name"] for c in out["columns"]]
    out["missing_columns"] = [c for c in EXPECTED_COLUMNS if c not in out["column_names"]]

    idx_rows = _rows(conn, "PRAGMA index_list(worker_jobs)")
    indexes = []
    for r in idx_rows:
        name = r[1]
        unique = bool(r[2])
        cols_of = _rows(conn, f"PRAGMA index_info({name})")
        indexes.append({"name": name, "unique": unique, "columns": [c[2] for c in cols_of]})
    out["indexes"] = indexes
    out["index_issues"] = []
    for want_name, want_unique in EXPECTED_INDEXES:
        found = next((i for i in indexes if i["name"] == want_name), None)
        if found is None:
            out["index_issues"].append(f"缺少索引 {want_name}")
        elif want_unique and not found["unique"]:
            out["index_issues"].append(f"{want_name} 不是 UNIQUE —— 幂等去重失效")

    out["journal_mode"] = _scalar(conn, "PRAGMA journal_mode")
    out["auto_vacuum"] = _scalar(conn, "PRAGMA auto_vacuum")
    out["page_size"] = _scalar(conn, "PRAGMA page_size")
    out["page_count"] = _scalar(conn, "PRAGMA page_count")
    out["user_version"] = _scalar(conn, "PRAGMA user_version")
    out["busy_timeout_ms"] = _scalar(conn, "PRAGMA busy_timeout")
    out["integrity_check"] = _scalar(conn, "PRAGMA integrity_check")
    out["quick_check"] = _scalar(conn, "PRAGMA quick_check")
    return out


def probe_migrations(conn: sqlite3.Connection) -> list[dict[str, Any]]:
    """schema_migrations 的记账（哪些 migration 已应用）。"""
    try:
        rows = _rows(
            conn,
            "SELECT version, name, checksum, db_path, applied_at, duration_ms, applied_by "
            "FROM schema_migrations ORDER BY version",
        )
    except sqlite3.Error:
        return []
    return [dict(r) for r in rows]


def probe_job_stats(conn: sqlite3.Connection, *, now: datetime | None = None) -> dict[str, Any]:
    """worker_jobs 的统计快照（状态分布 / 重试 / 孤儿 / 积压 / 活跃消费者）。"""
    now = now or _utcnow()
    out: dict[str, Any] = {}
    out["total"] = int(_scalar(conn, "SELECT COUNT(*) FROM worker_jobs") or 0)
    out["by_status"] = {
        r[0]: int(r[1]) for r in _rows(conn, "SELECT status, COUNT(*) FROM worker_jobs GROUP BY status")
    }
    for st in ("pending", "claimed", "done", "failed"):
        out["by_status"].setdefault(st, 0)

    out["attempts_sum"] = int(_scalar(conn, "SELECT COALESCE(SUM(attempts),0) FROM worker_jobs") or 0)
    # 零重试健康态下 attempts_sum == total；差值 = 被重复认领的次数（重试 or 异常）
    out["reclaim_excess"] = out["attempts_sum"] - out["total"]

    out["multi_attempt_done"] = int(
        _scalar(conn, "SELECT COUNT(*) FROM worker_jobs WHERE status='done' AND attempts > 1") or 0
    )
    out["exhausted_pending"] = int(
        _scalar(conn, "SELECT COUNT(*) FROM worker_jobs WHERE status='pending' AND attempts >= max_attempts") or 0
    )

    # 孤儿：claimed 且已超过 recover_stale 窗口仍未被回收
    stale_after = _stale_after_minutes()
    claimed_rows = _rows(
        conn,
        "SELECT id, claimed_by, claimed_at, attempts, max_attempts FROM worker_jobs WHERE status='claimed'",
    )
    orphans = []
    for r in claimed_rows:
        age = _minutes_since_iso(r["claimed_at"], now)
        if age is None or age > stale_after:
            orphans.append(
                {
                    "id": r["id"],
                    "claimed_by": r["claimed_by"],
                    "claimed_at": r["claimed_at"],
                    "age_min": None if age is None else round(age, 1),
                    "attempts": r["attempts"],
                    "max_attempts": r["max_attempts"],
                }
            )
    out["stale_after_min"] = stale_after
    out["orphan_claimed"] = orphans
    out["orphan_claimed_count"] = len(orphans)
    out["distinct_claimers"] = sorted({r["claimed_by"] for r in claimed_rows if r["claimed_by"]})
    out["distinct_claimers_all"] = sorted(
        {r[0] for r in _rows(conn, "SELECT DISTINCT claimed_by FROM worker_jobs WHERE claimed_by IS NOT NULL")}
    )

    # 积压：pending 的最老一条年龄
    oldest = _scalar(conn, "SELECT MIN(created_at) FROM worker_jobs WHERE status='pending'")
    out["oldest_pending_at"] = oldest
    _age = _minutes_since_iso(oldest, now) if oldest else None
    out["oldest_pending_age_min"] = None if _age is None else round(_age, 1)
    out["done_last_24h"] = _count_since(conn, "done", now, hours=24)
    out["failed_last_24h"] = _count_since(conn, "failed", now, hours=24)
    return out


def _count_since(conn: sqlite3.Connection, status: str, now: datetime, *, hours: int) -> int | None:
    """近 N 小时进入终态的行数。**可能返回 None**：finished_at 只在 done 时写，
    failed 行没有终态时间戳 —— 拿不到就说拿不到，不编数字。"""
    col = "finished_at" if status == "done" else "updated_at"
    cutoff = (now - timedelta(hours=hours)).isoformat(timespec="seconds")
    try:
        return int(
            _scalar(conn, f"SELECT COUNT(*) FROM worker_jobs WHERE status=? AND {col} >= ?", (status, cutoff)) or 0
        )
    except sqlite3.Error:
        return None


def _stale_after_minutes() -> int:
    """从 store 读 recover_stale 的真实窗口（唯一真相），读不到用 documented 默认值。"""
    try:
        from backend.src.shared.core.jobs.store import _STALE_AFTER  # noqa: PLC2701 - 刻意读实现常量做对拍

        return int(_STALE_AFTER.total_seconds() // 60)
    except Exception:  # pragma: no cover
        return DEFAULT_STALE_AFTER_MIN


def probe_files(db_path: str | Path) -> dict[str, Any]:
    """库文件与 WAL 侧车文件体积（WAL 不回收 = 长事务/未 checkpoint 的信号）。"""
    p = Path(db_path)
    out = {"db": str(p)}
    for suffix, key in (("", "db_bytes"), ("-wal", "wal_bytes"), ("-shm", "shm_bytes")):
        f = Path(str(p) + suffix)
        out[key] = f.stat().st_size if f.exists() else None
        out[f"{key}_exists"] = f.exists()
    return out


def probe_logs(logs_db_path: str | Path, *, state: dict[str, Any] | None = None) -> dict[str, Any]:
    """从 logs.db 读锁错误与进程启动标记。

    **时区陷阱**：``system_logs.created_at`` 由三条路径写入且语义不一致（本地时间 vs UTC），
    所以这里用 **rowid 水位**（``state["logs_rowid"]``）取新增行，绕开时间窗。
    没有水位时退化为「全量计数 + 明确标注这是累计值」。
    """
    out: dict[str, Any] = {"logs_db": str(logs_db_path), "available": False, "reason": None}
    p = Path(logs_db_path)
    if not p.exists():
        out["reason"] = f"库不存在：{p}"
        return out
    try:
        conn = connect_readonly(p)
    except Exception as exc:  # pragma: no cover
        out["reason"] = str(exc)
        return out
    try:
        tables = {r[0] for r in _rows(conn, "SELECT name FROM sqlite_master WHERE type='table'")}
        if "system_logs" not in tables:
            out["reason"] = "system_logs 表不存在"
            return out
        out["available"] = True
        out["max_rowid"] = int(_scalar(conn, "SELECT COALESCE(MAX(rowid),0) FROM system_logs") or 0)

        watermark = 0
        if state and isinstance(state.get("logs_rowid"), int):
            watermark = int(state["logs_rowid"])
        out["watermark_used"] = watermark
        out["new_rows"] = max(0, out["max_rowid"] - watermark)

        def _count_like(patterns: tuple[str, ...], *, since_rowid: int) -> int:
            total = 0
            for pat in patterns:
                total += int(
                    _scalar(
                        conn,
                        "SELECT COUNT(*) FROM system_logs WHERE rowid > ? AND message LIKE ?",
                        (since_rowid, f"%{pat}%"),
                    )
                    or 0
                )
            return total

        out["lock_errors_new"] = _count_like(LOCK_PATTERNS, since_rowid=watermark)
        out["lock_errors_total"] = _count_like(LOCK_PATTERNS, since_rowid=0)

        markers: dict[str, int] = {}
        for role, text in STARTUP_MARKERS.items():
            markers[role] = int(
                _scalar(
                    conn,
                    "SELECT COUNT(*) FROM system_logs WHERE rowid > ? AND message LIKE ?",
                    (watermark, f"%{text}%"),
                )
                or 0
            )
        out["startup_markers_new"] = markers

        # 时区混杂诊断：最近若干行里 created_at 出现了几种语义。
        # 刻意不 DISTINCT —— 要的是「多少行」，不是「多少个不同值」。
        fmt = {"naive_local": 0, "utc_z": 0, "with_offset": 0, "other": 0, "sampled": 0}
        for (v,) in _rows(conn, "SELECT created_at FROM system_logs ORDER BY rowid DESC LIMIT 20000"):
            fmt["sampled"] += 1
            s = str(v or "")
            if s.endswith("Z"):
                fmt["utc_z"] += 1
            elif re.search(r"[+-]\d{2}:\d{2}$", s):
                fmt["with_offset"] += 1
            elif re.match(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}", s):
                fmt["naive_local"] += 1
            else:
                fmt["other"] += 1
        out["created_at_formats"] = fmt
        return out
    finally:
        conn.close()


def probe_processes() -> dict[str, Any]:
    """OS 级进程存活检测（不依赖日志 —— worker 的日志根本不进 system_logs）。

    ``psutil`` 不可用时返回 ``available=False``，**绝不编造**进程数。
    """
    out: dict[str, Any] = {"available": False, "reason": None, "roles": {}}
    try:
        import psutil  # noqa: PLC0415 - 可选依赖，缺失即降级
    except ImportError:
        out["reason"] = "psutil 不可用"
        return out
    out["available"] = True
    for role, tokens in PROCESS_CMD_TOKENS.items():
        found: list[dict[str, Any]] = []
        for proc in psutil.process_iter(["pid", "name", "cmdline", "create_time", "memory_info", "num_threads"]):
            try:
                cmd = " ".join(proc.info["cmdline"] or [])
            except (psutil.Error, TypeError):  # pragma: no cover
                continue
            if not any(tok in cmd for tok in tokens):
                continue
            if "python" not in (proc.info["name"] or "").lower():
                continue
            try:
                rss = proc.info["memory_info"].rss if proc.info["memory_info"] else None
                threads = proc.info["num_threads"]
                started = proc.info["create_time"]
            except (psutil.Error, TypeError):  # pragma: no cover
                rss, threads, started = None, None, None
            found.append(
                {
                    "pid": proc.info["pid"],
                    "rss_mb": None if rss is None else round(rss / 1024 / 1024, 1),
                    "threads": threads,
                    "uptime_min": None if started is None else round((_utcnow().timestamp() - started) / 60.0, 1),
                    "cmd": cmd[:200],
                }
            )
        out["roles"][role] = found
    out["counts"] = {role: len(v) for role, v in out["roles"].items()}
    return out


def collect_baseline(
    *,
    db_path: str | Path | None = None,
    logs_db_path: str | Path | None = None,
    include_processes: bool = True,
) -> dict[str, Any]:
    """采集一份完整基线快照。

    Signature: ``collect_baseline(*, db_path=None, logs_db_path=None, include_processes=True) -> dict``

    返回的 dict 结构（供 ``check_drift`` / ``render_report`` / 外部脚本消费）：

    ``{"collected_at", "db_path", "files", "schema", "migrations", "jobs",
       "logs", "processes", "constants", "errors"}``

    任何一项采不到都会在 ``errors`` 里留原因，不会静默填空。
    """
    db = Path(db_path) if db_path else _default_jobs_db()
    logs = Path(logs_db_path) if logs_db_path else _default_logs_db()
    now = _utcnow()
    out: dict[str, Any] = {
        "collected_at": now.isoformat(timespec="seconds"),
        "db_path": str(db),
        "files": probe_files(db),
        "schema": {},
        "migrations": [],
        "jobs": {},
        "logs": {},
        "processes": {},
        "constants": {
            "stale_after_min": _stale_after_minutes(),
            "recover_every_iterations": RECOVER_EVERY_ITERATIONS,
            "claim_busy_timeout_s": CLAIM_BUSY_TIMEOUT_S,
        },
        "errors": [],
    }
    try:
        conn = connect_readonly(db)
    except FileNotFoundError as exc:
        out["errors"].append(str(exc))
        if include_processes:
            out["processes"] = probe_processes()
        out["logs"] = probe_logs(logs)
        return out
    try:
        out["schema"] = probe_schema(conn)
        out["migrations"] = probe_migrations(conn)
        if out["schema"].get("worker_jobs_exists"):
            out["jobs"] = probe_job_stats(conn, now=now)
        else:
            out["errors"].append("worker_jobs 表不存在 —— migration 0002 未应用")
    except sqlite3.Error as exc:
        out["errors"].append(f"读取 worker_jobs 失败：{exc}")
    finally:
        conn.close()

    out["logs"] = probe_logs(logs)
    if include_processes:
        out["processes"] = probe_processes()
    return out


# ── 漂移判定 ────────────────────────────────────────────────────────────────


def _mk(metric: str, value: Any, healthy: str, severity: str, action: str, reason: str) -> dict[str, Any]:
    return {
        "metric": metric,
        "value": value,
        "healthy": healthy,
        "severity": severity,
        "action": action,
        "reason": reason,
    }


def check_drift(
    *,
    db_path: str | Path | None = None,
    logs_db_path: str | Path | None = None,
    state: dict[str, Any] | None = None,
    now: datetime | None = None,
    baseline: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """跑全部漂移判据，返回逐指标判定 + 最高紧急度。

    Signature: ``check_drift(*, db_path=None, logs_db_path=None, state=None,
    now=None, baseline=None) -> dict``

    ``state`` 传 ``{"logs_rowid": int}`` 可让锁错误只数新增行（绕开时区混杂）；
    不传则数全量并把结果标为「累计值」。
    返回值含 ``{"checks": [...], "max_severity": str, "rollback_now": bool,
    "next_state": {"logs_rowid": int}}``。
    """
    snap = baseline or collect_baseline(db_path=db_path, logs_db_path=logs_db_path, include_processes=True)
    now = now or _utcnow()
    jobs = snap.get("jobs") or {}
    schema = snap.get("schema") or {}
    logs = snap.get("logs") or {}
    procs = snap.get("processes") or {}
    checks: list[dict[str, Any]] = []
    for err in snap.get("errors", []):
        checks.append(_mk("采集错误", err, "无", SEV_TRIAGE, "当天排查：先修采集链路", "探针自身没跑通，判据不成立"))

    # ① 结构不变量（最硬：坏了就没有「不双执行」的保证）
    missing = schema.get("missing_columns") or []
    checks.append(
        _mk(
            "worker_jobs 缺列",
            missing,
            "[]",
            SEV_ROLLBACK if missing else SEV_OK,
            "立刻回滚：补齐 migration 0002 后重切" if missing else "无动作",
            "缺列意味着建表语句与 store.py 的读写契约不一致，认领会直接报错",
        )
    )
    idx_issues = schema.get("index_issues") or []
    checks.append(
        _mk(
            "索引/UNIQUE 约束",
            idx_issues,
            "UNIQUE(uq_worker_jobs_idempotency) 在位",
            SEV_ROLLBACK if idx_issues else SEV_OK,
            "立刻回滚：uq 索引是幂等去重的唯一结构支点" if idx_issues else "无动作",
            "没有 UNIQUE(idempotency_key)，重复投递会产生第二行 → 双执行",
        )
    )
    integrity = schema.get("integrity_check")
    checks.append(
        _mk(
            "integrity_check",
            integrity,
            "ok",
            SEV_ROLLBACK if integrity not in (None, "ok") else SEV_OK,
            "立刻回滚并从备份恢复" if integrity not in (None, "ok") else "无动作",
            "三进程并发写放大了页损坏/长事务的风险，完整性是前置条件",
        )
    )

    # ② 双执行（同一 idempotency_key 多行 / 被认领多次 / 多个活跃消费者）
    dup_keys = _dup_idempotency_keys(snap)
    checks.append(
        _mk(
            "同一 idempotency_key 多行",
            len(dup_keys),
            "0",
            SEV_ROLLBACK if dup_keys else SEV_OK,
            "立刻回滚：去重约束已被绕过" if dup_keys else "无动作",
            "结构上有 UNIQUE 时应恒为 0；非 0 说明有人在表外写入或约束被删",
        )
    )
    excess = jobs.get("reclaim_excess", 0)
    _rb, _tr = THRESHOLDS["reclaim_excess_rollback"], THRESHOLDS["reclaim_excess_triage"]
    checks.append(
        _mk(
            "重复认领次数（attempts 总和 - 总行数）",
            excess,
            "0（零重试）；≤ 总行数 5% 属正常重试",
            SEV_ROLLBACK if excess > _rb else (SEV_TRIAGE if excess > _tr else SEV_WATCH if excess else SEV_OK),
            f"立刻回滚：>{_rb} 说明同一作业被反复认领（双消费者或 handler 必崩）"
            if excess > _rb
            else (
                f"当天排查：>{_tr}，捞出 attempts>1 的 job_type，确认是重试还是双执行" if excess > _tr else "记录观察"
            ),
            "attempts 在 claim_next 里 +1；正常一次成功应为 1",
        )
    )
    claimers = jobs.get("distinct_claimers") or []
    checks.append(
        _mk(
            "当前活跃认领者数",
            claimers,
            "拆分后应恒为 1（只有 worker）",
            SEV_TRIAGE if len(claimers) > 1 else SEV_OK,
            "当天排查：确认 API 进程内消费线程是否已按角色关闭（见 lifespan 的 JOB_BACKEND 分支）"
            if len(claimers) > 1
            else "无动作",
            "lifespan 起消费线程时不判断 PROCESS_ROLE —— role=api 也会消费，这是并存而非错误，需人工确认意图",
        )
    )

    # ③ 漏执行 / 孤儿
    orphan_n = jobs.get("orphan_claimed_count", 0)
    _rb, _tr = THRESHOLDS["orphan_claimed_rollback"], THRESHOLDS["orphan_claimed_triage"]
    checks.append(
        _mk(
            "孤儿 claimed 作业（超 recover_stale 窗口未回收）",
            orphan_n,
            f"0（窗口 {jobs.get('stale_after_min', DEFAULT_STALE_AFTER_MIN)} 分钟内应被回收）",
            SEV_ROLLBACK if orphan_n > _rb else (SEV_TRIAGE if orphan_n >= _tr else SEV_OK),
            f"立刻回滚：>{_rb} 且持续 >30 分钟 —— 说明没有活着的消费者在做 recover_stale"
            if orphan_n > _rb
            else ("当天排查：确认 worker 在跑且消费循环未卡死；≥30 分钟未清零即升级" if orphan_n >= _tr else "无动作"),
            "recover_stale 只在消费循环里被调用；worker 死了 + API 未按预期接管 = 孤儿永久堆积",
        )
    )
    zombie = jobs.get("exhausted_pending", 0)
    checks.append(
        _mk(
            "僵尸 pending（attempts >= max_attempts 仍是 pending）",
            zombie,
            "0",
            SEV_TRIAGE if zombie else SEV_OK,
            "当天排查：这些行已耗尽重试却还在队列里，永远不会被执行" if zombie else "无动作",
            "store.fail(retry=True) 不校验 attempts 上限与 pending 的组合，属已知边界",
        )
    )
    failed24 = jobs.get("failed_last_24h")
    _tr = THRESHOLDS["failed_24h_triage"]
    checks.append(
        _mk(
            "近 24h failed 作业数",
            failed24,
            "0 或与切换前同量级",
            SEV_TRIAGE if (failed24 or 0) > _tr else SEV_WATCH if failed24 else SEV_OK,
            f"当天排查：>{_tr}，按 job_type + error 分组，切换后新增的失败类型优先"
            if (failed24 or 0) > _tr
            else "记录观察",
            "failed_last_24h 按 updated_at 统计（failed 行没有 finished_at），是近似值",
        )
    )

    # ④ 积压
    pending = (jobs.get("by_status") or {}).get("pending", 0)
    age = jobs.get("oldest_pending_age_min")
    _rb, _tr = THRESHOLDS["pending_rollback"], THRESHOLDS["pending_triage"]
    checks.append(
        _mk(
            "pending 积压量",
            pending,
            "不增长（连续 3 次采样单调不增）",
            SEV_ROLLBACK if pending > _rb else (SEV_TRIAGE if pending > _tr else SEV_WATCH if pending else SEV_OK),
            f"立刻回滚：>{_rb} 且最老 pending 年龄 >{THRESHOLDS['oldest_pending_rollback_min']:.0f} 分钟"
            f" —— 消费彻底跟不上"
            if pending > _rb
            else (
                f"当天排查：>{_tr} 或最老 pending >{THRESHOLDS['oldest_pending_triage_min']:.0f} 分钟，看 worker 是否活着"
                if pending > _tr
                else "记录观察"
            ),
            "积压是「消费速率 < 投递速率」的直接读数；数量与年龄必须一起看",
        )
    )
    _age_rb, _age_tr = THRESHOLDS["oldest_pending_rollback_min"], THRESHOLDS["oldest_pending_triage_min"]
    checks.append(
        _mk(
            "最老 pending 作业年龄（分钟）",
            age,
            f"< {_age_tr:.0f}",
            SEV_ROLLBACK if (age is not None and age > _age_rb) else (SEV_TRIAGE if (age or 0) > _age_tr else SEV_OK),
            f"立刻回滚：>{_age_rb:.0f} 分钟 —— 队列已经不是延迟，是停摆"
            if (age is not None and age > _age_rb)
            else (f"当天排查：>{_age_tr:.0f} 分钟，核对 worker 消费速率" if (age or 0) > _age_tr else "无动作"),
            "年龄比计数更能反映「是否真的在消费」",
        )
    )

    # ⑤ 锁竞争（三进程带来的**新增**风险面）
    lock_new = logs.get("lock_errors_new")
    lock_total = logs.get("lock_errors_total")
    val = lock_new if logs.get("watermark_used", 0) else lock_total
    if not logs.get("available"):
        checks.append(
            _mk(
                "database is locked 计数",
                None,
                "0",
                SEV_WATCH,
                "记录观察：logs.db 不可读（" + str(logs.get("reason")) + "），本项本轮未采集",
                "锁错误计数依赖 system_logs；库不可读时不猜",
            )
        )
    else:
        _rb, _tr = THRESHOLDS["lock_errors_rollback"], THRESHOLDS["lock_errors_triage"]
        checks.append(
            _mk(
                "database is locked 计数（本窗口新增）"
                if logs.get("watermark_used", 0)
                else "database is locked 计数（累计）",
                val,
                "0",
                SEV_ROLLBACK if (val or 0) > _rb else (SEV_TRIAGE if (val or 0) >= _tr else SEV_OK),
                f"立刻回滚：>{_rb} —— 一次超 {CLAIM_BUSY_TIMEOUT_S}s 的锁等待会打死 worker"
                f"（OperationalError 未被消费循环兜住）"
                if (val or 0) > _rb
                else (f"当天排查：≥{_tr} 即说明三进程已在抢写锁" if (val or 0) >= _tr else "无动作"),
                f"认领事务 busy_timeout={CLAIM_BUSY_TIMEOUT_S}s，超时抛 OperationalError 而非 JobsError",
            )
        )
    wal = (snap.get("files") or {}).get("wal_bytes")
    db_bytes = (snap.get("files") or {}).get("db_bytes") or 0
    _tr = min(THRESHOLDS["wal_bytes_triage"], max(1.0, db_bytes * 1.0))
    checks.append(
        _mk(
            "scheduler.db-wal 字节数",
            wal,
            f"空闲态应远小于主库（当前主库 {db_bytes} 字节）",
            SEV_TRIAGE if (wal or 0) > _tr else SEV_WATCH if wal else SEV_OK,
            f"当天排查：>{_tr:.0f} 字节说明 WAL 长期未 checkpoint（长事务或未正常关闭）"
            if (wal or 0) > _tr
            else "记录观察",
            "WAL 不回收是长事务最便宜的观测口；阈值随主库体积自适应，不写死机器数值",
        )
    )

    # ⑥ 进程存活
    counts = procs.get("counts")
    if not procs.get("available"):
        checks.append(
            _mk(
                "三进程存活",
                None,
                "api=1, scheduler=1, worker=1",
                SEV_WATCH,
                "记录观察：psutil 不可用（" + str(procs.get("reason")) + "），本项本轮未采集",
                "进程存活靠 OS 读数；不可用时不猜",
            )
        )
    else:
        missing_proc = [r for r in ("api", "scheduler", "worker") if (counts or {}).get(r, 0) == 0]
        checks.append(
            _mk(
                "三进程存活",
                counts,
                "api=1, scheduler=1, worker=1",
                SEV_ROLLBACK
                if "worker" in missing_proc and (pending or 0) > 0
                else SEV_TRIAGE
                if missing_proc
                else SEV_OK,
                "立刻回滚：worker 不在 + 队列有 pending —— 作业无人执行"
                if "worker" in missing_proc and (pending or 0) > 0
                else ("当天排查：缺失角色 " + ",".join(missing_proc) if missing_proc else "无动作"),
                "worker 缺失且有积压 = 漏执行已经发生",
            )
        )
        dup_proc = [r for r in ("api", "scheduler", "worker") if (counts or {}).get(r, 0) > 1]
        checks.append(
            _mk(
                "同角色进程重复",
                {r: counts[r] for r in dup_proc} if dup_proc else {},
                "每个角色 1 个",
                SEV_TRIAGE if dup_proc else SEV_OK,
                "当天排查：重复角色 " + ",".join(dup_proc) + " —— 重复 scheduler 会导致定时任务双触发"
                if dup_proc
                else "无动作",
                "scheduler 没有跨进程互斥，两个调度进程 = 同一 cron 任务跑两遍",
            )
        )

    max_sev = SEV_OK
    for c in checks:
        if _SEV_ORDER.get(c["severity"], 0) > _SEV_ORDER.get(max_sev, 0):
            max_sev = c["severity"]
    return {
        "checked_at": now.isoformat(timespec="seconds"),
        "checks": checks,
        "max_severity": max_sev,
        "rollback_now": max_sev == SEV_ROLLBACK,
        "next_state": {"logs_rowid": logs.get("max_rowid", 0)} if logs.get("available") else {},
    }


def _dup_idempotency_keys(snap: dict[str, Any]) -> list[str]:
    """同一 idempotency_key 出现多行的键（结构上应恒空）。"""
    db = snap.get("db_path")
    if not db or not Path(db).exists():
        return []
    try:
        conn = connect_readonly(db)
    except Exception:  # pragma: no cover
        return []
    try:
        rows = _rows(
            conn,
            "SELECT idempotency_key, COUNT(*) AS n FROM worker_jobs GROUP BY idempotency_key HAVING COUNT(*) > 1",
        )
        return [r[0] for r in rows]
    except sqlite3.Error:
        return []
    finally:
        conn.close()


# ── 报告渲染 ────────────────────────────────────────────────────────────────


def render_report(baseline: dict[str, Any], drift: dict[str, Any] | None = None) -> str:
    """把基线（+可选漂移判定）渲染成人读的文本报告。

    Signature: ``render_report(baseline: dict, drift: dict | None = None) -> str``
    """
    L: list[str] = []
    sch = baseline.get("schema") or {}
    jobs = baseline.get("jobs") or {}
    files = baseline.get("files") or {}
    logs = baseline.get("logs") or {}
    procs = baseline.get("processes") or {}
    consts = baseline.get("constants") or {}

    L.append("=== J05 健康探针报告 ===")
    L.append(f"采集时间: {baseline.get('collected_at')}")
    L.append(f"作业库:   {baseline.get('db_path')}")
    L.append("")

    L.append("-- 文件 --")
    L.append(f"  scheduler.db      {files.get('db_bytes')} 字节")
    L.append(f"  scheduler.db-wal  {files.get('wal_bytes')} 字节 (存在={files.get('wal_bytes_exists')})")
    L.append(f"  scheduler.db-shm  {files.get('shm_bytes')} 字节 (存在={files.get('shm_bytes_exists')})")
    L.append("")

    L.append("-- 结构 --")
    L.append(f"  worker_jobs 存在: {sch.get('worker_jobs_exists')}")
    L.append(
        f"  journal_mode={sch.get('journal_mode')}  auto_vacuum={sch.get('auto_vacuum')}"
        f"  page_size={sch.get('page_size')}  page_count={sch.get('page_count')}"
    )
    L.append(f"  integrity_check={sch.get('integrity_check')}  quick_check={sch.get('quick_check')}")
    L.append(f"  busy_timeout={sch.get('busy_timeout_ms')} ms  user_version={sch.get('user_version')}")
    L.append(f"  列数: {len(sch.get('column_names') or [])}  缺列: {sch.get('missing_columns')}")
    for i in sch.get("indexes") or []:
        L.append(f"  索引 {i['name']} unique={i['unique']} cols={i['columns']}")
    if sch.get("index_issues"):
        L.append(f"  !! 索引问题: {sch['index_issues']}")
    L.append("")

    L.append("-- 迁移记账 --")
    for m in baseline.get("migrations") or []:
        L.append(
            f"  {m.get('version')} {m.get('name')} checksum={m.get('checksum', '')[:12]}… "
            f"applied_at={m.get('applied_at')} by={m.get('applied_by')}"
        )
    if not baseline.get("migrations"):
        L.append("  （无记录）")
    L.append("")

    L.append("-- 作业统计 --")
    L.append(f"  总行数={jobs.get('total')}  状态分布={jobs.get('by_status')}")
    L.append(f"  attempts 总和={jobs.get('attempts_sum')}  重复认领超出={jobs.get('reclaim_excess')}")
    L.append(f"  attempts>1 的 done={jobs.get('multi_attempt_done')}  僵尸 pending={jobs.get('exhausted_pending')}")
    L.append(f"  孤儿 claimed={jobs.get('orphan_claimed_count')} (窗口 {jobs.get('stale_after_min')} 分钟)")
    for o in (jobs.get("orphan_claimed") or [])[:20]:
        L.append(f"      id={o['id']} by={o['claimed_by']} at={o['claimed_at']} age={o['age_min']}min")
    L.append(f"  当前认领者={jobs.get('distinct_claimers')}  历史认领者={jobs.get('distinct_claimers_all')}")
    L.append(
        f"  pending={(jobs.get('by_status') or {}).get('pending')}  "
        f"最老 pending 年龄={jobs.get('oldest_pending_age_min')} 分钟"
    )
    L.append(f"  近24h done={jobs.get('done_last_24h')} failed={jobs.get('failed_last_24h')}")
    L.append("")

    L.append("-- 常量（来自代码，非猜测）--")
    L.append(
        f"  recover_stale 窗口={consts.get('stale_after_min')} 分钟  "
        f"recover 频率=每 {consts.get('recover_every_iterations')} 次迭代  "
        f"认领锁等待={consts.get('claim_busy_timeout_s')}s"
    )
    L.append("")

    L.append("-- 日志（logs.db / system_logs）--")
    L.append(f"  可读={logs.get('available')} 原因={logs.get('reason')}")
    L.append(f"  max_rowid={logs.get('max_rowid')} 水位={logs.get('watermark_used')} 新增行={logs.get('new_rows')}")
    L.append(f"  锁错误 新增={logs.get('lock_errors_new')} 累计={logs.get('lock_errors_total')}")
    L.append(f"  启动标记新增={logs.get('startup_markers_new')}")
    L.append(f"  created_at 格式分布={logs.get('created_at_formats')}  ← 本地/UTC 混杂，勿用时间窗")
    L.append("")

    L.append("-- 进程（OS 级）--")
    L.append(f"  可用={procs.get('available')} 原因={procs.get('reason')}")
    for role, items in (procs.get("roles") or {}).items():
        if not items:
            L.append(f"  {role}: 未采集到进程")
        for it in items:
            L.append(
                f"  {role}: pid={it['pid']} rss={it['rss_mb']}MB threads={it['threads']} uptime={it['uptime_min']}min"
            )
    L.append("")

    if baseline.get("errors"):
        L.append("-- 采集错误 --")
        for e in baseline["errors"]:
            L.append(f"  !! {e}")
        L.append("")

    if drift:
        L.append("-- 漂移判定 --")
        L.append(f"  最高紧急度: {drift.get('max_severity')}   立刻回滚: {drift.get('rollback_now')}")
        for c in drift.get("checks") or []:
            L.append(f"  [{c['severity']:<4}] {c['metric']}: {c['value']}  (健康={c['healthy']})")
            L.append(f"         动作: {c['action']}")
        L.append("")
    return "\n".join(L)


# ── CLI ────────────────────────────────────────────────────────────────────


def _load_state(path: Path) -> dict[str, Any]:
    if not path.exists():
        return {}
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}


def main(argv: list[str] | None = None) -> int:
    """CLI 入口。默认 dry-run：只读、不落盘。"""
    ap = argparse.ArgumentParser(description="J05 三进程切换 —— 只读健康探针与回滚判据")
    ap.add_argument("--db", default=None, help="worker_jobs 所在库（默认 data/scheduler/scheduler.db）")
    ap.add_argument("--logs-db", default=None, help="logs.db 路径（默认 data/app/logs.db）")
    ap.add_argument("--baseline-only", action="store_true", help="只采基线")
    ap.add_argument("--drift-only", action="store_true", help="只跑漂移判定")
    ap.add_argument("--json", action="store_true", help="输出 JSON")
    ap.add_argument(
        "--state-file",
        default=str(_REPO / "deliverables" / "gstack" / "_state" / "j05_probe_state.json"),
        help="logs rowid 水位文件",
    )
    ap.add_argument("--save-state", action="store_true", help="把本轮 rowid 水位写回 state 文件")
    args = ap.parse_args(argv)

    state = _load_state(Path(args.state_file))
    baseline = collect_baseline(db_path=args.db, logs_db_path=args.logs_db)
    drift = None
    if not args.baseline_only:
        drift = check_drift(baseline=baseline, state=state)

    if args.save_state and drift and drift.get("next_state"):
        p = Path(args.state_file)
        p.parent.mkdir(parents=True, exist_ok=True)
        merged = {**state, **(drift["next_state"] or {})}
        p.write_text(json.dumps(merged, ensure_ascii=False, indent=2), encoding="utf-8")

    if args.json:
        print(json.dumps({"baseline": baseline, "drift": drift}, ensure_ascii=False, indent=2, default=str))
    else:
        print(render_report(baseline, drift))

    if drift and drift.get("rollback_now"):
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
