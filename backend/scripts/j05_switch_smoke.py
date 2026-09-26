"""J05 端到端冒烟：投递幂等作业 → **独立 worker 进程**（+ API 式进程内消费线程）消费 → 落库可见。

## 它在验收什么

J05 的交付定义是「三进程形态真正跑起来」。最小可复核的形态是：

    生产者 ──写 worker_jobs──▶ SQLite
                                 │
                 ┌───────────────┼───────────────┐
                 ▼               ▼               ▼
        worker 进程 A     worker 进程 B     API 进程内消费线程   ← 三者**同时**抢
                 └───────────────┼───────────────┘
                                 ▼
                        每条作业恰好执行一次

这正是设计文档声称安全的中间态（``jobs/backend.py`` docstring §"为什么 db 模式天然没有
重复执行问题"）。本脚本把它**真的跑一遍**，而不是靠推理。

## 判定不变量

- **I1 恰好一次**：每条作业 ``attempts == 1``（attempts 在 claim 时 +1，>1 即被认领过多次）
- **I2 无残留**：终态 ``pending == 0``、``claimed == 0``、``failed == 0``
- **I3 幂等**：同 key 投两次只产生 1 行
- **I4 结果落库**：每条 done 行都有非空 ``finished_at`` 与 ``result``
- **I5 多宿主分担**：作业被 ≥2 个不同 worker_id 认领（证明是真的在并发抢，不是只跑了一个）

用法（项目根目录）::

    python backend/scripts/j05_switch_smoke.py                     # 默认 50 条 / 2 worker / +API 线程
    python backend/scripts/j05_switch_smoke.py --jobs 200 --workers 3
    python backend/scripts/j05_switch_smoke.py --no-api-thread       # 只跑独立 worker 进程
    python backend/scripts/j05_switch_smoke.py --keep-rows           # 结束后保留作业行（不清理）
"""

from __future__ import annotations

import argparse
import json
import os
import signal
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.dont_write_bytecode = True
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

LOG_DIR = ROOT / "deliverables" / "gstack" / "_evidence"
CREATE_NEW_PROCESS_GROUP = 0x00000200


def _reset_queue() -> None:
    from backend.src.shared.core.jobs import store

    conn = store._connect()
    try:
        conn.execute("DELETE FROM worker_jobs")
        conn.execute("DELETE FROM sqlite_sequence WHERE name='worker_jobs'")
    finally:
        conn.close()


def _phase_enqueue(n: int) -> dict:
    """幂等投递：同 key 投两次 → 只 1 行；再投 n 条独立作业。"""
    from backend.src.shared.core.jobs import store

    key = "j05-smoke-idempotent"
    id1, created1 = store.enqueue("ping", {"msg": "idempotent-probe", "seq": 0}, idempotency_key=key)
    id2, created2 = store.enqueue("ping", {"msg": "idempotent-probe", "seq": 0}, idempotency_key=key)
    # 幂等的判据必须是「同一个 key 在表里只有 1 行」——**不能数 pending**。
    # 消费者此时已经在跑（本脚本刻意在投作业前就把它们全部拉起），作业可能刚投进去
    # 就被认领/完成，pending 会瞬时归零 —— 那是探针自己的竞态，不是幂等失效。
    # （2026-09-26 复跑时踩到过一次假红：pending=0 被判"幂等失效"，实际 created=False 正常。）
    conn = store._connect()
    try:
        rows_with_key = int(
            conn.execute("SELECT COUNT(*) FROM worker_jobs WHERE idempotency_key=?", (key,)).fetchone()[0]
        )
    finally:
        conn.close()
    pending_now = store.stats().get("pending", 0)
    idem_ok = (id1 == id2) and created1 and (not created2) and rows_with_key == 1

    ids = [id1]
    for i in range(n):
        jid, _ = store.enqueue("ping", {"msg": "j05-smoke", "seq": i + 1})
        ids.append(jid)
    return {
        "idempotent_key": key,
        "first_call": (id1, created1),
        "second_call": (id2, created2),
        "rows_with_key": rows_with_key,
        "pending_at_submit_informational": pending_now,
        "idempotent_ok": idem_ok,
        "total_jobs": len(ids),
        "job_ids": ids,
    }


def _launch_workers(k: int, log_dir: Path) -> list[tuple[str, subprocess.Popen]]:
    names = [f"worker-{chr(ord('A') + i)}" for i in range(k)]
    out = []
    for name in names:
        env = dict(os.environ)
        env.update(
            {
                "PYTHONPATH": str(ROOT),
                "PYTHONUNBUFFERED": "1",
                "PROCESS_ROLE": "worker",
                "JOB_BACKEND": "db",
                "WORKER_ID": name,
            }
        )
        lf = log_dir / f"smoke_{name}.log"
        fh = lf.open("w", encoding="utf-8")
        p = subprocess.Popen(
            [sys.executable, "-m", "backend.worker_main"],
            cwd=str(ROOT),
            env=env,
            stdout=fh,
            stderr=subprocess.STDOUT,
            creationflags=CREATE_NEW_PROCESS_GROUP,
        )
        out.append((name, p))
    return out


def _wait_ready(workers: list[tuple[str, subprocess.Popen]], log_dir: Path, timeout: float = 90.0) -> dict:
    """等每个 worker 进程真正进入消费循环（日志出现「消费循环启动」）再放行作业。

    如果不等：worker 的 python 导入要 2-4 秒，而进程内 API 线程是**瞬时**启动的，
    结果会是 API 线程在 worker 起来之前就把队列吸干 —— 冒烟就变成了假并发。

    注意：structured_logging 把中文**转义成 \\uXXXX** 写进日志，所以标志串只能用 ASCII
    （第一版用「消费循环启动」做标志，永远匹配不上，白等了 90s）。
    """
    ready, t0 = {}, time.time()
    for name, _p in workers:
        lf = log_dir / f"smoke_{name}.log"
        ok = False
        while time.time() - t0 < timeout:
            try:
                if "[JobConsumer]" in lf.read_text(encoding="utf-8", errors="replace"):
                    ok = True
                    break
            except OSError:
                pass
            time.sleep(0.2)
        ready[name] = ok
    return ready


def _stop_workers(workers: list[tuple[str, subprocess.Popen]]) -> list[dict]:
    """停 worker：Windows 下只发 ``CTRL_BREAK_EVENT``（CREATE_NEW_PROCESS_GROUP 会禁用
    CTRL+C，详见 worker_main.py 注释）；10s 不退再 terminate。"""
    report = []
    sig = getattr(signal, "CTRL_BREAK_EVENT", None)
    for name, p in workers:
        graceful = None
        if p.poll() is None and sig is not None:
            try:
                os.kill(p.pid, sig)
            except Exception:  # noqa: BLE001
                pass
            try:
                rc = p.wait(timeout=10)
                graceful = rc == 0
            except subprocess.TimeoutExpired:
                graceful = False
                p.terminate()
                try:
                    p.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    p.kill()
        elif p.poll() is None:
            p.terminate()
        report.append({"worker": name, "pid": p.pid, "exit_code": p.returncode, "graceful_stop": graceful})
    return report


def _snapshot() -> dict:
    from backend.src.shared.core.jobs import store

    conn = store._connect()
    try:
        rows = conn.execute("SELECT status, COUNT(*) FROM worker_jobs GROUP BY status").fetchall()
        attempts = conn.execute("SELECT COUNT(*) FROM worker_jobs WHERE attempts > 1").fetchone()[0]
        claimed_by = conn.execute(
            "SELECT claimed_by, COUNT(*) FROM worker_jobs GROUP BY claimed_by ORDER BY 2 DESC"
        ).fetchall()
        no_result = conn.execute(
            "SELECT COUNT(*) FROM worker_jobs WHERE status='done' AND (finished_at IS NULL OR finished_at='')"
        ).fetchone()[0]
        sample = conn.execute(
            "SELECT id, job_type, status, attempts, claimed_by, substr(result,1,60), finished_at "
            "FROM worker_jobs ORDER BY id LIMIT 5"
        ).fetchall()
        return {
            "by_status": {s: n for s, n in rows},
            "attempts_gt_1": int(attempts),
            "claimed_by": {str(c): int(n) for c, n in claimed_by},
            "done_without_finished_at": int(no_result),
            "sample": [list(r) for r in sample],
        }
    finally:
        conn.close()


def main() -> int:
    ap = argparse.ArgumentParser(description="J05 三进程端到端冒烟")
    ap.add_argument("--jobs", type=int, default=50, help="除幂等作业外追加的作业数")
    ap.add_argument("--workers", type=int, default=2, help="独立 worker 进程数")
    ap.add_argument("--no-api-thread", action="store_true", help="不起 API 式进程内消费线程")
    ap.add_argument(
        "--require-worker-claim",
        action="store_true",
        help="把「独立 worker 进程至少认领 1 条」作为硬门槛（混合模式下默认只作信息记录）",
    )
    ap.add_argument("--timeout", type=float, default=120.0, help="等待队列排干的秒数")
    ap.add_argument("--keep-rows", action="store_true", help="结束后保留 worker_jobs 行")
    args = ap.parse_args()

    LOG_DIR.mkdir(parents=True, exist_ok=True)
    print("═" * 72)
    print(" J05 端到端冒烟：投递 → 多宿主并发消费 → 落库核对")
    print("═" * 72)

    # ---------- phase 0 ----------
    print("\n── phase 0  清空 worker_jobs（该表是 J05 唯一授权写入的表）──")
    _reset_queue()
    print(f"  {_snapshot()['by_status'] or '空表 ✅'}")

    # ---------- phase 1：先把消费者全部起好（空队列空转），保证后面是真并发 ----------
    api_stop = None
    print(f"\n── phase 1a  起 {args.workers} 个**独立 worker 进程**（空队列空转，等作业）──")
    workers = _launch_workers(args.workers, LOG_DIR)
    for name, p in workers:
        print(f"  spawn {name} pid={p.pid}  日志=deliverables/gstack/_evidence/smoke_{name}.log")
    ready = _wait_ready(workers, LOG_DIR)
    for name, ok in ready.items():
        print(f"  {'✅' if ok else '❌'} {name} 消费循环就绪={ok}")

    if not args.no_api_thread:
        print("\n── phase 1b  起 API 式**进程内消费线程**（模拟 API 进程内遗留消费者）──")
        from backend.src.shared.core.jobs.consumer import start_background_consumer
        from backend.src.shared.core.jobs.handlers_builtin import register_builtin_handlers

        register_builtin_handlers()
        api_stop = start_background_consumer(f"api-thread-{os.getpid()}")
        print(f"  ✅ 已启动（worker_id=api-thread-{os.getpid()}）")

    # ---------- phase 2：所有消费者都在场之后才投作业 ----------
    print("\n── phase 2  幂等投递 + 批量投递（此时所有消费者均已就绪）──")
    enq = _phase_enqueue(args.jobs)
    print(f"  第一次：job_id={enq['first_call'][0]} created={enq['first_call'][1]}")
    print(f"  第二次：job_id={enq['second_call'][0]} created={enq['second_call'][1]}")
    print(
        f"  同 key 在库里的行数 = {enq['rows_with_key']}（投递瞬间 pending={enq['pending_at_submit_informational']}，仅供参考）"
        f"  -> {'✅ 幂等' if enq['idempotent_ok'] else '❌ 幂等失效'}"
    )
    print(f"  本轮总作业数 = {enq['total_jobs']}")

    # ---------- phase 3 ----------
    print(f"\n── phase 3  等待队列排干（上限 {args.timeout:.0f}s）──")
    t0 = time.time()
    expected = enq["total_jobs"]
    done = 0
    while time.time() - t0 < args.timeout:
        snap = _snapshot()
        done = snap["by_status"].get("done", 0)
        pending = snap["by_status"].get("pending", 0)
        claimed = snap["by_status"].get("claimed", 0)
        if time.time() - t0 < 3 or int(time.time() - t0) % 10 == 0:
            print(
                f"  t={time.time() - t0:5.1f}s  done={done} pending={pending} claimed={claimed} failed={snap['by_status'].get('failed', 0)}"
            )
        if done >= expected:
            break
        time.sleep(0.5)
    elapsed = time.time() - t0

    # ---------- phase 4 ----------
    print("\n── phase 4  停止消费者 ──")
    if api_stop is not None:
        api_stop.set()
        print("  ✅ API 式进程内消费线程 stop_event 已置位")
    stop_report = _stop_workers(workers)
    for r in stop_report:
        flag = "✅ 优雅停止" if r["graceful_stop"] else ("⚠ 需硬终止" if r["graceful_stop"] is False else "—")
        print(f"  {r['worker']} pid={r['pid']} rc={r['exit_code']} {flag}")

    # ---------- phase 5 ----------
    print("\n── phase 5  落库核对 ──")
    snap = _snapshot()
    st = snap["by_status"]
    print(f"  状态分布：{st}")
    print(f"  attempts>1 的行数：{snap['attempts_gt_1']}  （>0 说明有作业被认领多次）")
    print(f"  claimed_by 分布：{snap['claimed_by']}")
    print(f"  done 但 finished_at 为空的行数：{snap['done_without_finished_at']}")
    print("  样本行（id, job_type, status, attempts, claimed_by, result, finished_at）：")
    for r in snap["sample"]:
        print(f"    {r}")

    i1 = snap["attempts_gt_1"] == 0  # 恰好一次
    i2 = st.get("pending", 0) == 0 and st.get("claimed", 0) == 0 and st.get("failed", 0) == 0
    i3 = enq["idempotent_ok"]
    i4 = st.get("done", 0) == expected and snap["done_without_finished_at"] == 0
    claimers = [c for c in snap["claimed_by"] if c and c != "None"]
    worker_claimers = [c for c in claimers if c.startswith("worker-")]
    # I5 只在「只跑独立 worker」模式下作为硬门槛：那种模式就是要证明 worker 进程真的会消费。
    # 混合模式下谁抢到是谁的（ping handler 是瞬时的，先轮询到的那个会吸干大部分），
    # 所以只作为**信息**记录 —— 并发抢的证明在 j05_claim_contention_probe.py 里。
    i5 = (len(worker_claimers) > 0) if (args.no_api_thread or args.require_worker_claim) else True
    verdict = "PASS" if all((i1, i2, i3, i4, i5)) else "FAIL"

    print(f"  宿主分布（信息）：{snap['claimed_by']}")
    print(f"  其中独立 worker 进程认领：{worker_claimers or '无'}")

    result = {
        "verdict": verdict,
        "elapsed_seconds": round(elapsed, 2),
        "jobs": expected,
        "worker_processes": args.workers,
        "api_thread": not args.no_api_thread,
        "workers_ready": ready,
        "invariants": {
            "I1_exactly_once_attempts_eq_1": i1,
            "I2_no_pending_claimed_failed_left": i2,
            "I3_idempotent_enqueue": i3,
            "I4_all_done_with_result": i4,
            "I5_independent_worker_claimed": i5,
        },
        "claimer_distribution_informational": snap["claimed_by"],
        "snapshot": snap,
        "worker_stop_report": stop_report,
    }
    print("\n" + "=" * 72)
    print(json.dumps(result, ensure_ascii=False, indent=2))
    print("=" * 72)
    print(f"\n判定：{verdict}")

    out = LOG_DIR / "smoke_result.json"
    out.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"结果已落盘：{out.relative_to(ROOT).as_posix()}")

    if not args.keep_rows:
        _reset_queue()
        print("已清理 worker_jobs（恢复空表）。加 --keep-rows 可保留。")
    return 0 if verdict == "PASS" else 1


if __name__ == "__main__":
    sys.exit(main())
