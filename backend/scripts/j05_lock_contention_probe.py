"""J05 P0-1 负对照：**外部进程持住写锁**时，worker 进程会不会被 `database is locked` 打死。

## 它在证伪什么

`consumer.run_consumer_loop` 原来只兜 `store.JobsError`。而 `claim_next` 走
`SqliteUoW`（`BEGIN IMMEDIATE`，`timeout=30`）抛的是 **`sqlite3.OperationalError`** ——
不是 `JobsError` 的子类。三进程同抢 `data/scheduler/scheduler.db` 时，只要任一方
`BEGIN IMMEDIATE` 在 30 秒内拿不到写锁，异常就穿透循环、穿透 `worker_main.main()`，
**worker 进程整个崩掉**。

正常争抢测不出这个（本批 100 作业/10 进程实测 0 锁错 —— 那是因为每个事务都很快）。
必须**人为把写锁按住超过 busy_timeout**，才是这条缺陷的负对照。

## 判据

- **修复前**：worker 进程**必须崩**（exit code ≠ 0 且日志含 Traceback）——
  这证明负对照有牙齿（与并发认领的 FALSIFIED 负对照同思路）。
- **修复后**：同一负对照下 worker **必须活着**，且日志出现 `database is locked` 的
  ERROR + 退避，循环继续。

## 用法（项目根目录）

    python backend/scripts/j05_lock_contention_probe.py --hold 110 --wait 95
"""

from __future__ import annotations

import argparse
import os
import signal
import sqlite3
import subprocess
import sys
import threading
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

LOG_DIR = ROOT / "deliverables" / "gstack" / "_evidence"
CREATE_NEW_PROCESS_GROUP = 0x00000200
LOCK_ACQUIRED = threading.Event()


def _hold_write_lock(db: Path, hold: float) -> None:
    """外部连接 BEGIN IMMEDIATE 持住写锁 `hold` 秒（不写任何数据，只占锁）。"""
    conn = sqlite3.connect(db, timeout=30, isolation_level=None)
    try:
        conn.execute("PRAGMA busy_timeout=30000")
        conn.execute("BEGIN IMMEDIATE")
        LOCK_ACQUIRED.set()
        print(f"[lock] 已持住写锁 {hold:.0f}s（BEGIN IMMEDIATE，不写数据）")
        time.sleep(hold)
        conn.execute("ROLLBACK")
        print("[lock] 已释放写锁")
    finally:
        conn.close()


def main() -> int:
    ap = argparse.ArgumentParser(description="J05 P0-1 锁竞争负对照")
    ap.add_argument("--db", default=None, help="被测库；默认真库 data/scheduler/scheduler.db")
    ap.add_argument("--hold", type=float, default=110.0, help="持锁秒数（必须 > busy_timeout 30s × 2）")
    ap.add_argument("--wait", type=float, default=95.0, help="最多观察 worker 多少秒")
    args = ap.parse_args()

    db = Path(args.db) if args.db else ROOT / "data" / "scheduler" / "scheduler.db"
    LOG_DIR.mkdir(parents=True, exist_ok=True)
    log_file = LOG_DIR / "lock_contention_worker.log"

    print("═" * 72)
    print(" J05 P0-1 负对照：外部持写锁 → worker 进程是否会崩")
    print("═" * 72)
    print(f"  库={db}  持锁={args.hold:.0f}s  观察={args.wait:.0f}s")

    t = threading.Thread(target=_hold_write_lock, args=(db, args.hold), daemon=True)
    t.start()
    LOCK_ACQUIRED.wait(timeout=30)

    env = dict(os.environ)
    env.update(
        {
            "PYTHONPATH": str(ROOT),
            "PYTHONUNBUFFERED": "1",
            "PROCESS_ROLE": "worker",
            "JOB_BACKEND": "db",
            "WORKER_ID": "lock-probe",
        }
    )
    fh = log_file.open("w", encoding="utf-8")
    proc = subprocess.Popen(
        [sys.executable, "-m", "backend.worker_main"],
        cwd=str(ROOT),
        env=env,
        stdout=fh,
        stderr=subprocess.STDOUT,
        creationflags=CREATE_NEW_PROCESS_GROUP,
    )
    print(f"  spawn worker pid={proc.pid}  日志={log_file.relative_to(ROOT).as_posix()}")

    t0 = time.time()
    exited_at = None
    while time.time() - t0 < args.wait:
        if proc.poll() is not None:
            exited_at = time.time() - t0
            break
        time.sleep(0.5)
    alive = proc.poll() is None

    if alive:
        sig = getattr(signal, "CTRL_BREAK_EVENT", None)
        try:
            os.kill(proc.pid, sig) if sig is not None else proc.terminate()
        except Exception:  # noqa: BLE001
            pass
        try:
            proc.wait(timeout=10)
        except subprocess.TimeoutExpired:
            proc.terminate()

    text = log_file.read_text(encoding="utf-8", errors="replace") if log_file.exists() else ""
    crashed = (not alive) and proc.returncode != 0
    locked_seen = "database is locked" in text
    traceback_seen = "Traceback (most recent call last)" in text

    print("\n── 结果 ──")
    print(f"  worker 存活（观察期内未崩）：{alive}")
    print(f"  崩溃时刻：{f'{exited_at:.1f}s' if exited_at else '—'}")
    print(f"  退出码：{proc.returncode}")
    print(f"  日志出现 'database is locked'：{locked_seen}")
    print(f"  日志出现 Traceback：{traceback_seen}")
    if traceback_seen:
        tail = [ln for ln in text.strip().splitlines() if ln.strip()][-3:]
        print("  Traceback 末尾：")
        for ln in tail:
            print(f"    {ln}")

    verdict = "CRASHED" if crashed else ("SURVIVED" if locked_seen else "NOT_EXERCISED")
    print("\n" + "═" * 72)
    print(f" 判定：{verdict}")
    print("  修复前期望 CRASHED（证明负对照有牙齿）；修复后期望 SURVIVED")
    print("═" * 72)
    return 0


if __name__ == "__main__":
    sys.exit(main())
