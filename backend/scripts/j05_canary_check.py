"""J05 三进程形态**日检**巡检器（默认只读 / dry-run，不修复、不改数据）。

## 定位

``weekly_check.py`` 管「仓库整体健康」（门禁 + 备份 + 容量，周级）。
本脚本管「**三进程切换后的运行态**」（进程拓扑 + job 队列 + 库不变量，日级）——
两者互补，不重叠。

「观察 7 天」是真实时间跨度，不可能在一次会话里跑完。这个脚本是让那 7 天
**不需要人在场**：每天跑一次，产出一份人类可读的日检报告 + 一行看板记录，
命中阈值就在报告里直接给出「该回滚了」的结论。

## 默认只读

不加 ``--recover-stale`` 时**零写入**：只 SELECT / 只读 PRAGMA / 只读进程列表。
唯一会写的是报告文件本身（``--no-log`` 可关）。

## 用法（项目根目录）

    python backend/scripts/j05_canary_check.py                 # 日检（只读）
    python backend/scripts/j05_canary_check.py --json          # 机器可读
    python backend/scripts/j05_canary_check.py --baseline      # 采 Day0 基线
    python backend/scripts/j05_canary_check.py --no-log        # 不写 docs
    python backend/scripts/j05_canary_check.py --recover-stale # 唯一写动作：恢复卡住的 claimed

## 退出码

- ``0`` 全部在阈值内（🟢/🟡）
- ``1`` 命中 🟠（需要人介入）
- ``2`` 命中 🔴（达到回滚触发线）
"""

from __future__ import annotations

import argparse
import json
import os
import sqlite3
import subprocess
import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.dont_write_bytecode = True
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

JOBS_DB = ROOT / "data" / "scheduler" / "scheduler.db"
DATA_DIR = ROOT / "data"
# 备份根（2026-10-19 迁出仓库）：与 backup_sqlite.py / weekly_check.py 同源，
# 否则日检会每天报「备份缺失」，一个恒红的检查项等于没有检查。
BACKUP_ROOT = Path(os.environ.get("ART_DB_BACKUP_DIR") or (Path.home() / "Desktop" / "ART-db-backups"))
HEALTH_LOG = ROOT / "docs" / "health-log.md"
BASELINE_DIR = ROOT / "deliverables" / "gstack" / "_evidence"

J05_SECTION = "## J05 三进程日检"

# ─────────────────────────────────────────────────────────────────────────────
# 阈值表（可执行的判据，不是「如有异常则」）。
#   level: 🟡 观察 / 🟠 需人介入 / 🔴 达到回滚触发线
# 调查员（gstack-investigator）若给出不同阈值，改这里即可，脚本结构不用动。
# ─────────────────────────────────────────────────────────────────────────────
THRESHOLDS = {
    "pending_old_minutes": 30,  # pending 滞留超过这个分钟数 = worker 没在消费
    "stale_claimed_minutes": 10,  # 与 store._STALE_AFTER 对齐
    "failed_daily_max": 5,  # 单日新增 failed 上限
    "retry_ratio_max": 0.20,  # attempts>1 占已完成作业的比例上限
    "wal_file_max_mb": 64,  # scheduler.db-wal 体积上限（checkpoint 失联的信号）
    "data_growth_max_ratio": 0.10,  # data/ 相对基线单日增长上限
    "backup_max_age_hours": 24,
    "expected_api": 1,
    "expected_scheduler": 1,
    "expected_worker_min": 1,
}

GATES = [
    ("数据布局", "db_layout_check.py"),
    ("架构守护", "architecture_gate.py"),
    ("DDL 漂移", "ddl_drift_check.py"),
    ("后端规则", "backend_gate.py"),
]

RED_LEVEL = "🔴"
ORANGE_LEVEL = "🟠"
YELLOW_LEVEL = "🟡"


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _iso(dt: datetime) -> str:
    return dt.isoformat(timespec="seconds")


# ─────────────────────────────────────────────────────────────────────────────
# 采集器（全部只读）
# ─────────────────────────────────────────────────────────────────────────────


def collect_processes() -> dict:
    """枚举 backend.*_main 进程（Windows：PowerShell CIM；失败则降级为空）。"""
    ps = (
        "Get-CimInstance Win32_Process -Filter \"Name='python.exe'\" | "
        "Select-Object ProcessId,CommandLine | ConvertTo-Json -Compress"
    )
    try:
        out = subprocess.run(
            ["powershell", "-NoProfile", "-Command", ps],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=60,
        )
        raw = (out.stdout or "").strip()
        if not raw:
            return {"api": [], "scheduler": [], "worker": [], "other": [], "error": "powershell 无输出"}
        data = json.loads(raw)
        items = data if isinstance(data, list) else [data]
    except Exception as exc:  # noqa: BLE001 - 进程枚举失败不得让整份日检崩掉
        return {"api": [], "scheduler": [], "worker": [], "other": [], "error": f"{type(exc).__name__}: {exc}"}

    buckets: dict[str, list] = {"api": [], "scheduler": [], "worker": [], "other": []}
    for it in items:
        cmd = str(it.get("CommandLine") or "")
        pid = it.get("ProcessId")
        for key in ("api", "scheduler", "worker"):
            if f"backend.{key}_main" in cmd:
                buckets[key].append(pid)
                break
        else:
            if "python" in cmd:
                buckets["other"].append(pid)
    return buckets


def collect_queue() -> dict:
    """worker_jobs 队列健康（只读 SELECT）。"""
    if not JOBS_DB.exists():
        return {"error": f"库不存在：{JOBS_DB}"}
    conn = sqlite3.connect(JOBS_DB, timeout=30)
    conn.execute("PRAGMA busy_timeout=30000")
    try:
        by_status = {s: n for s, n in conn.execute("SELECT status, COUNT(*) FROM worker_jobs GROUP BY status")}
        now = _now()
        stale_cut = _iso(now - timedelta(minutes=THRESHOLDS["stale_claimed_minutes"]))
        old_cut = _iso(now - timedelta(minutes=THRESHOLDS["pending_old_minutes"]))
        stale_claimed = conn.execute(
            "SELECT COUNT(*) FROM worker_jobs WHERE status='claimed' AND claimed_at < ?", (stale_cut,)
        ).fetchone()[0]
        old_pending = conn.execute(
            "SELECT COUNT(*) FROM worker_jobs WHERE status='pending' AND created_at < ?", (old_cut,)
        ).fetchone()[0]
        retry_rows = conn.execute(
            "SELECT COUNT(*) FROM worker_jobs WHERE attempts > 1 AND status IN ('done','failed')"
        ).fetchone()[0]
        finished_rows = conn.execute("SELECT COUNT(*) FROM worker_jobs WHERE status IN ('done','failed')").fetchone()[0]
        claimers = {
            str(c): n
            for c, n in conn.execute(
                "SELECT claimed_by, COUNT(*) FROM worker_jobs WHERE claimed_by IS NOT NULL GROUP BY claimed_by"
            ).fetchall()
        }
        oldest_pending = conn.execute("SELECT MIN(created_at) FROM worker_jobs WHERE status='pending'").fetchone()[0]
        return {
            "by_status": by_status,
            "stale_claimed": int(stale_claimed),
            "old_pending": int(old_pending),
            "retry_rows": int(retry_rows),
            "finished_rows": int(finished_rows),
            "retry_ratio": round(retry_rows / finished_rows, 4) if finished_rows else 0.0,
            "claimers": claimers,
            "oldest_pending_created_at": oldest_pending,
        }
    finally:
        conn.close()


def collect_db_invariants() -> dict:
    """库级不变量 —— **不**断言机器环境，只断结构与协议。"""
    if not JOBS_DB.exists():
        return {"error": f"库不存在：{JOBS_DB}"}
    conn = sqlite3.connect(JOBS_DB, timeout=30)
    conn.execute("PRAGMA busy_timeout=30000")
    try:
        journal = conn.execute("PRAGMA journal_mode").fetchone()[0]
        busy = conn.execute("PRAGMA busy_timeout").fetchone()[0]
        tables = [r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table' ORDER BY name")]
        migrations = conn.execute("SELECT COUNT(*) FROM schema_migrations").fetchone()[0]
        try:
            quick = conn.execute("PRAGMA quick_check").fetchone()[0]
        except sqlite3.DatabaseError as exc:
            quick = f"error: {exc}"
        wal = JOBS_DB.with_name(JOBS_DB.name + "-wal")
        wal_mb = round(wal.stat().st_size / (1024**2), 2) if wal.exists() else 0.0
        return {
            "journal_mode": journal,
            "busy_timeout": busy,
            "has_worker_jobs": "worker_jobs" in tables,
            "tables": tables,
            "migrations_applied": int(migrations),
            "quick_check": quick,
            "wal_size_mb": wal_mb,
        }
    finally:
        conn.close()


def collect_capacity() -> tuple[float, float | None]:
    total = 0
    for p in DATA_DIR.rglob("*"):
        if p.is_file():
            try:
                total += p.stat().st_size
            except OSError:
                pass
    size_gb = total / (1024**3)
    files = list(BACKUP_ROOT.rglob("*.db")) if BACKUP_ROOT.exists() else []
    age = None
    if files:
        newest = max(files, key=lambda p: p.stat().st_mtime)
        age = (time.time() - newest.stat().st_mtime) / 3600
    return size_gb, age


def run_gates(py: str) -> list[tuple[str, int, float]]:
    out = []
    for name, script in GATES:
        t0 = time.perf_counter()
        try:
            rc = subprocess.run(
                [py, str(ROOT / "backend" / "scripts" / script)],
                cwd=str(ROOT),
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=600,
            ).returncode
        except subprocess.TimeoutExpired:
            rc = 124
        out.append((name, rc, time.perf_counter() - t0))
    return out


# ─────────────────────────────────────────────────────────────────────────────
# 判据
# ─────────────────────────────────────────────────────────────────────────────


def evaluate(
    procs: dict, queue: dict, db: dict, gates: list, size_gb: float, backup_age: float | None, baseline: dict | None
) -> list[dict]:
    """产出 findings：每条含 id / 实测值 / 阈值 / 级别 / 建议动作。"""
    f: list[dict] = []

    def add(fid, name, value, limit, level, action):
        f.append({"id": fid, "name": name, "value": value, "threshold": limit, "level": level, "action": action})

    # ---- 进程拓扑 ----
    n_api = len(procs.get("api", []))
    n_sch = len(procs.get("scheduler", []))
    n_wk = len(procs.get("worker", []))
    add(
        "P1",
        "进程拓扑",
        f"api={n_api} scheduler={n_sch} worker={n_wk}",
        f"api={THRESHOLDS['expected_api']} scheduler={THRESHOLDS['expected_scheduler']} worker>={THRESHOLDS['expected_worker_min']}",
        "✅" if (n_api == 1 and n_sch == 1 and n_wk >= 1) else ORANGE_LEVEL,
        "缺失进程 → 按 SOP 第 3 步补起；若连续 2 日缺失 → 回滚单进程",
    )
    if n_api > 1 or n_sch > 1:
        add(
            "P2",
            "重复进程",
            f"api={n_api} scheduler={n_sch}",
            "各 1",
            ORANGE_LEVEL,
            "同一角色起了多份 → 杀多余实例（taskkill /PID），否则调度任务会重复触发",
        )
    if procs.get("error"):
        add("P0", "进程枚举", procs["error"], "可枚举", YELLOW_LEVEL, "巡检器自身降级，人工确认进程")

    # ---- 队列 ----
    if queue.get("error"):
        add("Q0", "队列读取", queue["error"], "可读", RED_LEVEL, "库不可读 → 立即回滚并排查")
        return f

    st = queue["by_status"]
    add(
        "Q1",
        "pending 滞留",
        f"old_pending={queue['old_pending']} (oldest={queue['oldest_pending_created_at'] or '—'})",
        f"0 条老于 {THRESHOLDS['pending_old_minutes']}min",
        "✅" if queue["old_pending"] == 0 else ORANGE_LEVEL,
        "worker 没在消费 → 查 worker 进程存活与其日志",
    )
    add(
        "Q2",
        "stale claimed",
        queue["stale_claimed"],
        f"0 条老于 {THRESHOLDS['stale_claimed_minutes']}min",
        "✅" if queue["stale_claimed"] == 0 else YELLOW_LEVEL,
        "recover_stale 会自愈；连续 3 日 >0 说明 worker 认领后必崩 → 🟠 需人介入",
    )
    failed = st.get("failed", 0)
    add(
        "Q3",
        "failed 累计",
        failed,
        f"单日新增 ≤ {THRESHOLDS['failed_daily_max']}",
        "✅" if failed <= THRESHOLDS["failed_daily_max"] else ORANGE_LEVEL,
        "查 worker_jobs.error 列定位 handler 异常",
    )
    add(
        "Q4",
        "重试比例",
        queue["retry_ratio"],
        f"≤ {THRESHOLDS['retry_ratio_max']}",
        "✅" if queue["retry_ratio"] <= THRESHOLDS["retry_ratio_max"] else ORANGE_LEVEL,
        "attempts>1 占比高 = 作业在被反复认领，查认领后崩溃/超时",
    )
    claimed_now = st.get("claimed", 0)
    add("Q5", "在途 claimed", claimed_now, "瞬时值，仅记录", "✅", "—")

    # ---- 库不变量 ----
    if db.get("error"):
        add("D0", "库读取", db["error"], "可读", RED_LEVEL, "立即回滚")
    else:
        add(
            "D1",
            "journal_mode",
            db["journal_mode"],
            "wal",
            "✅" if db["journal_mode"] == "wal" else RED_LEVEL,
            "非 WAL = 多进程并发前提丢失 → **立即回滚**",
        )
        add(
            "D2",
            "quick_check",
            db["quick_check"],
            "ok",
            "✅" if db["quick_check"] == "ok" else RED_LEVEL,
            "库损坏 → **立即回滚**并从备份恢复",
        )
        add(
            "D3",
            "migrations 已应用",
            db["migrations_applied"],
            2,
            "✅" if db["migrations_applied"] >= 2 else ORANGE_LEVEL,
            "0002 未应用 = worker_jobs 缺失",
        )
        add(
            "D4",
            "wal 文件体积",
            f"{db['wal_size_mb']} MB",
            f"≤ {THRESHOLDS['wal_file_max_mb']} MB",
            "✅" if db["wal_size_mb"] <= THRESHOLDS["wal_file_max_mb"] else ORANGE_LEVEL,
            "checkpoint 未跑或存在长事务 → 查是否有进程占着写锁",
        )

    # ---- 门禁 ----
    bad = [n for n, rc, _ in gates if rc != 0]
    add(
        "G1",
        "四道 Python 门禁",
        ",".join(bad) or "全绿",
        "全绿",
        "✅" if not bad else ORANGE_LEVEL,
        "无 CI 项目里门禁是唯一真门禁；连续 2 日失败 → 🔴 回滚后修",
    )

    # ---- 容量 / 备份 ----
    if backup_age is None:
        add("B1", "备份新鲜度", "无备份", f"≤ {THRESHOLDS['backup_max_age_hours']}h", ORANGE_LEVEL, "立即手动备份")
    else:
        add(
            "B1",
            "备份新鲜度",
            f"{backup_age:.1f}h",
            f"≤ {THRESHOLDS['backup_max_age_hours']}h",
            "✅" if backup_age <= THRESHOLDS["backup_max_age_hours"] else YELLOW_LEVEL,
            "查 ART-DBBackup 计划任务是否真的跑了",
        )
    add("C1", "data/ 体积", f"{size_gb:.2f} GB", "—", "✅", "—")
    if baseline:
        base_gb = baseline.get("data_size_gb")
        if base_gb:
            growth = (size_gb - base_gb) / base_gb
            add(
                "C2",
                "data/ 相对基线增长",
                f"{growth * 100:.2f}%",
                f"≤ {THRESHOLDS['data_growth_max_ratio'] * 100:.0f}%",
                "✅" if growth <= THRESHOLDS["data_growth_max_ratio"] else YELLOW_LEVEL,
                "异常增长 → 查哪个库在膨胀（可能是日志表未清理）",
            )
    return f


def overall(findings: list[dict]) -> str:
    levels = {x["level"] for x in findings}
    if RED_LEVEL in levels:
        return RED_LEVEL
    if ORANGE_LEVEL in levels:
        return ORANGE_LEVEL
    if YELLOW_LEVEL in levels:
        return YELLOW_LEVEL
    return "🟢"


# ─────────────────────────────────────────────────────────────────────────────
# 报告
# ─────────────────────────────────────────────────────────────────────────────


def render_text(ts: str, procs, queue, db, gates, size_gb, backup_age, findings, verdict) -> str:
    L = []
    L.append("═" * 74)
    L.append(f" J05 三进程日检  {ts}")
    L.append("═" * 74)
    L.append("")
    L.append("── 进程拓扑 ──")
    L.append(
        f"  api={len(procs.get('api', []))}  scheduler={len(procs.get('scheduler', []))}  "
        f"worker={len(procs.get('worker', []))}  其他python={len(procs.get('other', []))}"
    )
    if procs.get("error"):
        L.append(f"  ⚠ {procs['error']}")
    L.append("")
    L.append("── worker_jobs 队列 ──")
    if queue.get("error"):
        L.append(f"  ❌ {queue['error']}")
    else:
        L.append(f"  状态：{queue['by_status'] or '空表'}")
        L.append(
            f"  stale claimed(>{THRESHOLDS['stale_claimed_minutes']}min)={queue['stale_claimed']}  "
            f"old pending(>{THRESHOLDS['pending_old_minutes']}min)={queue['old_pending']}"
        )
        L.append(f"  attempts>1 行数={queue['retry_rows']}/{queue['finished_rows']}  重试比例={queue['retry_ratio']}")
        L.append(f"  认领者分布：{queue['claimers'] or '—'}")
    L.append("")
    L.append("── 库不变量 ──")
    if db.get("error"):
        L.append(f"  ❌ {db['error']}")
    else:
        L.append(
            f"  journal_mode={db['journal_mode']}  busy_timeout={db['busy_timeout']}  quick_check={db['quick_check']}"
        )
        L.append(
            f"  worker_jobs 表={'✅' if db['has_worker_jobs'] else '❌'}  "
            f"已应用迁移={db['migrations_applied']}  wal={db['wal_size_mb']}MB"
        )
    L.append("")
    L.append("── 门禁 ──")
    for name, rc, secs in gates:
        L.append(f"  {'✅' if rc == 0 else '❌'} {name:8s} rc={rc} {secs:5.1f}s")
    L.append("")
    L.append("── 容量 / 备份 ──")
    L.append(f"  data/ = {size_gb:.2f} GB   最新备份距今 = {'无' if backup_age is None else f'{backup_age:.1f}h'}")
    L.append("")
    L.append("── 判据 ──")
    for x in findings:
        L.append(f"  {x['level']} {x['id']} {x['name']}: 实测 {x['value']} （阈值 {x['threshold']}）")
        if x["level"] in (RED_LEVEL, ORANGE_LEVEL, YELLOW_LEVEL):
            L.append(f"        └─ 动作：{x['action']}")
    L.append("")
    L.append("═" * 74)
    L.append(f" 结论：{verdict}  " + ("**已达回滚触发线，执行 SOP 总回滚**" if verdict == RED_LEVEL else ""))
    L.append("═" * 74)
    return "\n".join(L)


def append_health_log(ts_local: str, verdict: str, queue: dict, findings: list[dict]) -> None:
    BASELINE_DIR.mkdir(parents=True, exist_ok=True)
    problems = [f"{x['id']}:{x['name']}={x['value']}" for x in findings if x["level"] in (RED_LEVEL, ORANGE_LEVEL)]
    q = queue.get("by_status", {}) if not queue.get("error") else {}
    row = (
        f"| {ts_local} | {verdict} | "
        f"{q.get('pending', 0)}/{q.get('claimed', 0)}/{q.get('done', 0)}/{q.get('failed', 0)} | "
        f"{queue.get('stale_claimed', '—')} | {'; '.join(problems) or '—'} |\n"
    )
    need_header = False
    if HEALTH_LOG.exists():
        need_header = J05_SECTION not in HEALTH_LOG.read_text(encoding="utf-8", errors="replace")
    else:
        need_header = True
    with HEALTH_LOG.open("a", encoding="utf-8") as f:
        if need_header:
            f.write(
                f"\n{J05_SECTION}\n\n"
                "| 时间 | 结论 | pending/claimed/done/failed | stale claimed | 需处理 |\n"
                "|---|---|---|---|---|\n"
            )
        f.write(row)


# ─────────────────────────────────────────────────────────────────────────────


def main() -> int:
    ap = argparse.ArgumentParser(description="J05 三进程日检（默认只读）")
    ap.add_argument("--json", action="store_true", help="输出机器可读 JSON")
    ap.add_argument("--no-log", action="store_true", help="不写 docs/health-log.md")
    ap.add_argument("--baseline", action="store_true", help="把本次结果存为基线（Day0 用）")
    ap.add_argument("--baseline-file", default=None, help="对比用的基线文件路径")
    ap.add_argument(
        "--recover-stale", action="store_true", help="唯一写动作：调用 store.recover_stale() 恢复卡住的 claimed"
    )
    args = ap.parse_args()

    for s in (sys.stdout, sys.stderr):
        rec = getattr(s, "reconfigure", None)
        if callable(rec):
            try:
                rec(encoding="utf-8")
            except (ValueError, OSError):
                pass

    ts = _now()
    procs = collect_processes()
    queue = collect_queue()
    db = collect_db_invariants()
    gates = run_gates(sys.executable)
    size_gb, backup_age = collect_capacity()

    baseline = None
    bpath = Path(args.baseline_file) if args.baseline_file else (BASELINE_DIR / "j05_baseline_latest.json")
    if bpath.exists():
        try:
            baseline = json.loads(bpath.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            baseline = None

    findings = evaluate(procs, queue, db, gates, size_gb, backup_age, baseline)
    verdict = overall(findings)
    text = render_text(_iso(ts), procs, queue, db, gates, size_gb, backup_age, findings, verdict)

    if args.json:
        print(
            json.dumps(
                {
                    "timestamp": _iso(ts),
                    "verdict": verdict,
                    "processes": procs,
                    "queue": queue,
                    "db": db,
                    "gates": [{"name": n, "rc": rc} for n, rc, _ in gates],
                    "data_size_gb": round(size_gb, 3),
                    "backup_age_hours": backup_age,
                    "findings": findings,
                },
                ensure_ascii=False,
                indent=2,
            )
        )
    else:
        print(text)

    if args.recover_stale:
        n = 0
        try:
            from backend.src.shared.core.jobs import store

            n = store.recover_stale()
        except Exception as exc:  # noqa: BLE001
            print(f"[recover-stale] 失败：{type(exc).__name__}: {exc}")
        print(f"[recover-stale] 已恢复 {n} 条 stale claimed 作业（本次是**写**操作，唯一授权表 worker_jobs）")

    if not args.no_log:
        append_health_log(datetime.now().strftime("%Y-%m-%d %H:%M"), verdict, queue, findings)
        print(f"\n已追加看板行：{HEALTH_LOG.relative_to(ROOT).as_posix()}")

    if args.baseline or not bpath.exists():
        BASELINE_DIR.mkdir(parents=True, exist_ok=True)
        payload = {
            "captured_at": _iso(ts),
            "verdict": verdict,
            "data_size_gb": round(size_gb, 3),
            "backup_age_hours": backup_age,
            "processes": {k: len(v) for k, v in procs.items() if isinstance(v, list)},
            "queue": queue,
            "db": {
                k: db.get(k)
                for k in ("journal_mode", "busy_timeout", "migrations_applied", "quick_check", "wal_size_mb")
            },
        }
        bpath.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"基线已写入：{bpath.relative_to(ROOT).as_posix()}")

    return {"🟢": 0, YELLOW_LEVEL: 0, ORANGE_LEVEL: 1, RED_LEVEL: 2}[verdict]


if __name__ == "__main__":
    sys.exit(main())
