"""J05 P0-2 验证：worker 进程**启动时**是否会把上一次被硬杀留下的超期 claimed 作业捞回来。

## 背景

`store.recover_stale()` 的唯一调用点在 `consumer.run_consumer_loop` **循环内部**。
Windows 上 SIGTERM 处理器实测不触发，停 worker 只能 TerminateProcess 硬杀 ——
进程死了，那段恢复代码根本没机会跑，被杀那一刻认领到的作业就**永久留在 claimed**。

修复：`worker_main.main()` 在进入消费循环**之前**先调一次 `store.recover_stale()`。

## 怎么验

1. 手工插一条**超期**的 claimed 作业（`claimed_at` = 30 分钟前，模拟被硬杀的 worker 留下的）；
2. 起真实 worker 进程；
3. 断言：
   - worker 日志出现 `启动自愈：恢复 1 条超期 claimed 作业`；
   - 该行 `error` 字段被 `recover_stale` 打上 `[stale-recovered]` 标记（这个标记是持久的，
     即使之后被消费成 done 也还在 —— 所以不会因为"作业被吃掉"而查不到证据）；
   - 终态是 pending（放回队列）或 done（被本次 worker 消费），**绝不能还是 claimed**。

用法（项目根目录）::

    python backend/scripts/j05_startup_recovery_probe.py

交叉负对照（P0-1 × P0-2）：**库里躺着超期 claimed + 外部持住写锁** 同时发生。
这是真实运维里最容易撞上的组合：worker 被硬杀 → 留下 claimed → 你重启 worker →
偏偏此刻还有别人占着写锁（备份 / 别的进程在灌数据）。修复前，循环内那次
``recover_stale`` 自己就会撞锁抛 ``OperationalError``（它同样走 ``BEGIN IMMEDIATE``），
进程带着这条 claimed 一起死 —— **没人再捞**。::

    python backend/scripts/j05_startup_recovery_probe.py --hold 45 --wait 70
"""

from __future__ import annotations

import argparse
import json
import os
import signal
import subprocess
import sys
import threading
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from backend.src.shared.core.jobs import store  # noqa: E402

LOG_DIR = ROOT / "deliverables" / "gstack" / "_evidence"
CREATE_NEW_PROCESS_GROUP = 0x00000200

KEY = "j05-p02-startup-recovery"


def _hold_write_lock(hold: float) -> None:
    """外部连接 BEGIN IMMEDIATE 持住写锁 `hold` 秒（不写任何数据，只占锁）。"""
    import sqlite3

    conn = sqlite3.connect(store.JOBS_DB_PATH, timeout=30, isolation_level=None)
    try:
        conn.execute("PRAGMA busy_timeout=30000")
        conn.execute("BEGIN IMMEDIATE")
        print(f"[lock] 已持住写锁 {hold:.0f}s（BEGIN IMMEDIATE，不写数据）")
        time.sleep(hold)
        conn.execute("ROLLBACK")
        print("[lock] 已释放写锁")
    finally:
        conn.close()


def _now_iso(offset_min: int = 0) -> str:
    return (datetime.now(timezone.utc) - timedelta(minutes=offset_min)).isoformat(timespec="seconds")


def seed_stale_claimed() -> int:
    """插一条 30 分钟前就被某台「已死 worker」认领、至今未完成的作业。"""
    conn = store._connect()
    try:
        conn.execute("DELETE FROM worker_jobs WHERE idempotency_key=?", (KEY,))
        cur = conn.execute(
            "INSERT INTO worker_jobs "
            "(idempotency_key, job_type, payload, status, priority, max_attempts, "
            " attempts, claimed_by, claimed_at, created_at, updated_at) "
            "VALUES (?,?,?,?,?,?,?,?,?,?,?)",
            (
                KEY,
                "ping",
                json.dumps({"msg": "j05-p02-stale", "seq": 1}, ensure_ascii=False),
                store.STATUS_CLAIMED,
                5,
                3,
                0,
                "dead-worker-999",  # 假装是上一台被硬杀的 worker
                _now_iso(30),  # claimed_at = 30 分钟前，早已超过 _STALE_AFTER(10min)
                _now_iso(30),
                _now_iso(30),
            ),
        )
        return int(cur.lastrowid)
    finally:
        conn.close()


def read_row(job_id: int) -> dict | None:
    conn = store._connect()
    try:
        row = conn.execute(
            "SELECT id, status, attempts, claimed_by, COALESCE(error,''), COALESCE(result,'') "
            "FROM worker_jobs WHERE id=?",
            (job_id,),
        ).fetchone()
        if row is None:
            return None
        return {
            "id": row[0],
            "status": row[1],
            "attempts": row[2],
            "claimed_by": row[3],
            "error": row[4],
            "result": row[5],
        }
    finally:
        conn.close()


def main() -> int:
    ap = argparse.ArgumentParser(description="J05 P0-2 启动自愈验证")
    ap.add_argument("--wait", type=float, default=12.0, help="worker 起来后观察秒数")
    ap.add_argument("--hold", type=float, default=0.0, help=">0 时额外持住写锁 N 秒（P0-1×P0-2 交叉负对照）")
    args = ap.parse_args()

    LOG_DIR.mkdir(parents=True, exist_ok=True)
    print("═" * 72)
    print(" J05 P0-2 验证：worker 启动自愈（捞回被硬杀留下的 claimed）")
    print("═" * 72)

    job_id = seed_stale_claimed()
    print("\n── 1) 已插入超期 claimed 作业 ──")
    print(f"  {read_row(job_id)}")

    env = dict(os.environ)
    env.update(
        {
            "PYTHONPATH": str(ROOT),
            "PYTHONUNBUFFERED": "1",
            "PROCESS_ROLE": "worker",
            "JOB_BACKEND": "db",
            "WORKER_ID": "p02-probe",
        }
    )
    if args.hold > 0:
        threading.Thread(target=_hold_write_lock, args=(args.hold,), daemon=True).start()
        time.sleep(1.0)  # 等持锁线程真的拿到 BEGIN IMMEDIATE，再起 worker

    log_file = LOG_DIR / "startup_recovery_worker.log"
    fh = log_file.open("w", encoding="utf-8")
    proc = subprocess.Popen(
        [sys.executable, "-m", "backend.worker_main"],
        cwd=str(ROOT),
        env=env,
        stdout=fh,
        stderr=subprocess.STDOUT,
        creationflags=CREATE_NEW_PROCESS_GROUP,
    )
    print(f"\n── 2) 起 worker 进程 pid={proc.pid}，观察 {args.wait:.0f}s ──")
    crash_at: float | None = None
    t0 = time.time()
    while time.time() - t0 < args.wait:
        if proc.poll() is not None:
            crash_at = time.time() - t0
            break
        time.sleep(0.5)
    alive = proc.poll() is None
    print(f"  worker 存活：{alive}" + (f"（崩溃于 {crash_at:.1f}s，rc={proc.returncode}）" if not alive else ""))

    sig = getattr(signal, "CTRL_BREAK_EVENT", None)
    if proc.poll() is None:
        try:
            os.kill(proc.pid, sig) if sig is not None else proc.terminate()
        except Exception:  # noqa: BLE001
            pass
        try:
            proc.wait(timeout=10)
        except subprocess.TimeoutExpired:
            proc.terminate()

    text = log_file.read_text(encoding="utf-8", errors="replace")
    log_ok = "启动自愈：恢复 1 条超期 claimed 作业" in text
    heal_failed = "启动自愈失败" in text
    # 「启动自愈这段代码跑过」的判据：成功恢复 或 撞锁后明确记了失败（都证明路径存在且被执行）。
    # 修复前两者都不会出现 —— 这正是负对照的区分点。
    startup_heal_ran = log_ok or heal_failed
    locked = "database is locked" in text
    traceback_seen = "Traceback (most recent call last)" in text
    print(f"  启动自愈代码路径已执行：{startup_heal_ran}")
    print(f"  日志出现「启动自愈：恢复 …」：{log_ok}    出现「启动自愈失败」：{heal_failed}")
    print(f"  日志出现 'database is locked'：{locked}   出现 Traceback：{traceback_seen}")
    for ln in text.splitlines():
        if "启动自愈" in ln or "恢复" in ln or "SQLite 错误" in ln:
            print(f"    {ln.strip()}")

    final = read_row(job_id)
    print("\n── 3) 作业终态 ──")
    print(f"  {final}")

    marked = bool(final) and "[stale-recovered]" in (final.get("error") or "")
    not_claimed = bool(final) and final["status"] != "claimed"
    verdict = "PASS" if (startup_heal_ran and marked and not_claimed and alive) else "FAIL"

    print("\n" + "═" * 72)
    print(f"  I0 worker 观察期内存活  : {alive}")
    print(f"  I1 启动自愈代码路径已执行: {startup_heal_ran}")
    print(f"  I2 行被打上 [stale-recovered]: {marked}")
    print(f"  I3 终态不再是 claimed    : {not_claimed}（actual={final['status'] if final else '—'}）")
    print(f" 判定：{verdict}")
    print("═" * 72)

    # 清理：锁可能还没释放，重试几次；实在删不掉就把 id 打印出来让人手工清。
    for attempt in range(10):
        try:
            conn = store._connect()
            try:
                conn.execute("DELETE FROM worker_jobs WHERE idempotency_key=?", (KEY,))
            finally:
                conn.close()
            print("已清理本次验证插入的作业行。")
            break
        except Exception as exc:  # noqa: BLE001 - 清理失败不该让探针崩
            if attempt == 9:
                print(f"[warn] 清理失败（{type(exc).__name__}: {exc}），请手工删除 id={job_id} 行。")
            else:
                time.sleep(3)
    return 0 if verdict == "PASS" else 1


if __name__ == "__main__":
    sys.exit(main())
