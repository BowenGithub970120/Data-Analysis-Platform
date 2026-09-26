"""J05 生死线实验：并发认领唯一性探针（claim_next 是否真的「谁先抢到谁做」）。

## 它在证伪什么

设计文档（``jobs/backend.py`` 模块 docstring、``jobs/store.py`` 第 18-21 行）声称：

    claim_next 在单个 BEGIN IMMEDIATE 事务里完成 SELECT + UPDATE，
    SQLite 单写者锁保证两个消费者（进程内线程 / worker 进程）
    **不可能**认领到同一行。

这是 J05「三进程切换」的**唯一**正确性支点：如果它不成立，API 进程内遗留消费线程
与独立 worker 进程并存 = 同一作业被执行两次，J05 判 No-Go。

## 怎么证伪

用 P 个**独立进程** × T 个线程去抢同一批 K 个 pending 作业，统计每个 job_id
被认领的次数。

- **不变量 A（无双执行）**：每个 job_id 的认领次数恰好 == 1
- **不变量 B（无丢作业）**：被认领的 job_id 集合 == 全部 K 个
- **不变量 C（无锁饥饿）**：``OperationalError: database is locked`` 计数 == 0
  （非正确性失败，是可用性降级 —— 记录但不据此判 Go/No-Go）

## 用法（项目根目录）

    python backend/scripts/j05_claim_contention_probe.py --jobs 60 --procs 8 --threads 2
    python backend/scripts/j05_claim_contention_probe.py --mode thread --jobs 60 --procs 1 --threads 16
    python backend/scripts/j05_claim_contention_probe.py --db data/scheduler/scheduler.db --jobs 20 --procs 4

默认用 ``--scratch`` 造一份 data/_tmp 下的临时库（结构与真库一致），
**不碰生产库**；显式传 ``--db`` 才打真库（worker_jobs 是 J05 唯一授权写入的表）。
"""

from __future__ import annotations

import argparse
import json
import shutil
import sqlite3
import sys
import tempfile
import threading
import time
import uuid
from collections import Counter
from pathlib import Path

sys.dont_write_bytecode = True

_ROOT = Path(__file__).resolve().parents[2]
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))


def _setup_scratch() -> Path:
    """在 data/_tmp/ 下造一份与真库同构的临时库（db_layout_check 豁免该目录）。"""
    from backend.src.shared.core.jobs.store import JOBS_DB_PATH

    tmp_dir = _ROOT / "data" / "_tmp"
    tmp_dir.mkdir(parents=True, exist_ok=True)
    dst = tmp_dir / f"j05_probe_{uuid.uuid4().hex[:8]}.db"
    shutil.copy2(JOBS_DB_PATH, dst)
    # 清干净，只留结构
    conn = sqlite3.connect(dst)
    conn.execute("DELETE FROM worker_jobs")
    conn.commit()
    conn.close()
    return dst


def seed_jobs(db: Path, n: int) -> list[int]:
    from backend.src.shared.core.jobs import store

    ids = []
    for i in range(n):
        jid, created = store.enqueue(
            "ping",
            {"seq": i, "probe": True},
            idempotency_key=f"j05-probe-{uuid.uuid4().hex}",
            db_path=db,
        )
        assert created, "探针 key 带 uuid，不可能幂等命中"
        ids.append(jid)
    return ids


# ---------------------------------------------------------------- workers


def _naive_claim(worker_id: str, db: Path):
    """**负对照**：故意非原子的认领（SELECT 与 UPDATE 分处两个自动提交事务）。

    如果探针在它上面仍然报 HOLD，说明探针没有牙齿（假阳性通过），实验结论不可信。
    """
    conn = sqlite3.connect(db, timeout=30, isolation_level=None)
    try:
        row = conn.execute(
            "SELECT id, job_type, payload, idempotency_key, attempts, max_attempts "
            "FROM worker_jobs WHERE status='pending' ORDER BY priority, created_at LIMIT 1"
        ).fetchone()
        if row is None:
            return None
        time.sleep(0.005)  # 人为拉开 SELECT→UPDATE 窗口，让竞态必现
        now = time.strftime("%Y-%m-%dT%H:%M:%S+00:00", time.gmtime())
        conn.execute(
            "UPDATE worker_jobs SET status='claimed', claimed_by=?, claimed_at=?, "
            "attempts=attempts+1, updated_at=? WHERE id=?",
            (worker_id, now, now, int(row[0])),
        )
        return row
    finally:
        conn.close()


def _worker_body(worker_id: str, db: Path, out_file: Path, barrier=None, *, naive: bool = False) -> None:
    """单个 worker：循环 claim_next 直到抢不到为止，把抢到的 job_id 写自己的文件。"""
    from backend.src.shared.core.jobs import store

    got: list[int] = []
    errors: list[str] = []
    if barrier is not None:
        barrier.wait()
    deadline = time.time() + 60
    while time.time() < deadline:
        try:
            if naive:
                row = _naive_claim(worker_id, db)
                job = None if row is None else type("J", (), {"id": int(row[0])})()
            else:
                job = store.claim_next(worker_id, db_path=db)
        except sqlite3.OperationalError as exc:
            errors.append(f"OperationalError: {exc}")
            time.sleep(0.05)
            continue
        except Exception as exc:  # noqa: BLE001
            errors.append(f"{type(exc).__name__}: {exc}")
            break
        if job is None:
            break
        got.append(job.id)
    out_file.write_text(
        json.dumps({"worker_id": worker_id, "claimed": got, "errors": errors}, ensure_ascii=False),
        encoding="utf-8",
    )


def _run_threads(n_procs: int, n_threads: int, db: Path, out_dir: Path, naive: bool = False) -> list[Path]:
    """线程模式（模拟 API 进程内消费线程）：n_procs 个「逻辑进程」各 n_threads 线程。"""
    barrier = threading.Barrier(n_procs * n_threads)
    out_files = []

    def _group(gid: int):
        for t in range(n_threads):
            wid = f"t{gid}-{t}"
            f = out_dir / f"{wid}.json"
            out_files.append(f)
            threading.Thread(
                target=_worker_body, args=(wid, db, f, barrier), kwargs={"naive": naive}, daemon=True
            ).start()

    # 线程模式忽略 n_procs 的进程语义，只当分组标签用
    for g in range(n_procs):
        _group(g)
    return out_files


def _child_entry(worker_id: str, db: str, out_file: str, naive: bool = False) -> None:
    _worker_body(worker_id, Path(db), Path(out_file), naive=naive)


def _run_processes(n_procs: int, db: Path, out_dir: Path, naive: bool = False) -> list[Path]:
    """进程模式（模拟独立 worker 进程 × N）：真 spawn，真多进程。"""
    import multiprocessing as mp

    ctx = mp.get_context("spawn")
    out_files = []
    procs = []
    for i in range(n_procs):
        wid = f"p{i}"
        f = out_dir / f"{wid}.json"
        out_files.append(f)
        procs.append(ctx.Process(target=_child_entry, args=(wid, str(db), str(f), naive)))
    # 尽量同时起（spawn 启动有抖动，实际竞争靠 60s 死循环 + 同一批作业保证）
    for p in procs:
        p.start()
    for p in procs:
        p.join(timeout=120)
    for p in procs:
        if p.is_alive():
            p.terminate()
    return out_files


# ---------------------------------------------------------------- verdict


def analyze(out_files: list[Path], expected_ids: list[int]) -> dict:
    claims: list[int] = []
    errors: list[str] = []
    per_worker = {}
    for f in out_files:
        if not f.exists():
            errors.append(f"worker 输出缺失：{f.name}")
            continue
        data = json.loads(f.read_text(encoding="utf-8"))
        per_worker[data["worker_id"]] = len(data["claimed"])
        claims.extend(data["claimed"])
        errors.extend(data["errors"])

    counter = Counter(claims)
    dup = {jid: n for jid, n in counter.items() if n > 1}
    missing = sorted(set(expected_ids) - set(claims))
    extra = sorted(set(claims) - set(expected_ids))

    inv_a = not dup  # 无双执行
    inv_b = not missing and not extra  # 无丢作业 / 无凭空作业
    inv_c = not errors  # 无锁错误
    return {
        "expected_jobs": len(expected_ids),
        "total_claims": len(claims),
        "distinct_claimed": len(counter),
        "duplicated": dup,
        "missing": missing,
        "extra": extra,
        "per_worker": per_worker,
        "errors": errors[:20],
        "error_count": len(errors),
        "invariant_a_no_double_claim": inv_a,
        "invariant_b_no_lost_job": inv_b,
        "invariant_c_no_lock_error": inv_c,
        "VERDICT": "HOLD" if (inv_a and inv_b) else "FALSIFIED",
    }


def main() -> int:
    ap = argparse.ArgumentParser(description="J05 并发认领唯一性探针")
    ap.add_argument("--db", default=None, help="被测库路径；不传则在 data/_tmp 造临时库")
    ap.add_argument("--jobs", type=int, default=60, help="投放作业数 K")
    ap.add_argument("--procs", type=int, default=8, help="并发单元数 P")
    ap.add_argument("--threads", type=int, default=1, help="每个单元内线程数 T（仅 thread 模式）")
    ap.add_argument("--mode", choices=("process", "thread"), default="process")
    ap.add_argument(
        "--control",
        action="store_true",
        help="负对照：改用故意非原子的认领实现（SELECT/UPDATE 分两个事务）。"
        "用于证明探针有牙齿 —— 此模式下**必须**报 FALSIFIED，否则前面的 HOLD 不可信。",
    )
    args = ap.parse_args()

    scratch = None
    if args.db:
        db = Path(args.db)
        if not db.exists():
            print(f"[FATAL] 库不存在：{db}")
            return 2
    else:
        db = _setup_scratch()
        scratch = db

    print(f"[probe] 库 = {db}")
    print(f"[probe] journal_mode = {sqlite3.connect(db).execute('PRAGMA journal_mode').fetchone()[0]}")
    print(f"[probe] mode={args.mode} procs={args.procs} threads={args.threads} jobs={args.jobs}")
    if args.control:
        print("[probe] ⚠ 负对照模式：使用故意非原子的认领实现")

    expected = seed_jobs(db, args.jobs)
    print(f"[probe] 已投放 {len(expected)} 条 pending 作业（id {expected[0]}..{expected[-1]}）")

    out_dir = Path(tempfile.mkdtemp(prefix="j05-probe-"))
    t0 = time.time()
    if args.mode == "process":
        out_files = _run_processes(args.procs, db, out_dir, naive=args.control)
    else:
        out_files = _run_threads(args.procs, args.threads, db, out_dir, naive=args.control)
        # 等所有线程写完
        deadline = time.time() + 60
        while time.time() < deadline and any(not f.exists() for f in out_files):
            time.sleep(0.1)
    elapsed = time.time() - t0

    result = analyze(out_files, expected)
    result["elapsed_seconds"] = round(elapsed, 2)
    result["mode"] = args.mode
    result["control_negative"] = args.control
    result["db"] = str(db)

    print("\n" + "=" * 60)
    print(json.dumps(result, ensure_ascii=False, indent=2))
    print("=" * 60)
    if args.control:
        expect_falsified = result["VERDICT"] == "FALSIFIED"
        print(
            f"\n负对照判定：{result['VERDICT']}（期望 FALSIFIED）-> {'✅ 探针有牙齿' if expect_falsified else '❌ 探针失效，HOLD 结论作废'}"
        )
        if scratch is not None:
            try:
                scratch.unlink()
            except OSError:
                pass
        return 0 if expect_falsified else 1

    print(f"\n判定：{result['VERDICT']}")

    if scratch is not None:
        try:
            scratch.unlink()
        except OSError:
            pass
    return 0 if result["VERDICT"] == "HOLD" else 1


if __name__ == "__main__":
    sys.exit(main())
