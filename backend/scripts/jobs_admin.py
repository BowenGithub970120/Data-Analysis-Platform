#!/usr/bin/env python3
"""失败作业管理 CLI（C8）—— 只读查看 + 人工重放。

    # 列出失败作业（默认最近 100 条）
    python backend/scripts/jobs_admin.py list-failed [--limit 50] [--db data/scheduler/scheduler.db]

    # 重放单条
    python backend/scripts/jobs_admin.py replay <job_id> [--operator "zhang.san"] [--db ...]

    # 批量重放全部失败（可选限量）
    python backend/scripts/jobs_admin.py replay-all [--limit 100] [--operator "nightly"] [--db ...]

⚠️ 本脚本只读库 / 重置 failed→pending，不创建 job、不触发执行。重放后由既有
消费者（进程内后台线程或独立 worker 进程）按正常流程重新认领执行。
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from backend.src.shared.core.jobs import store  # noqa: E402


def _default_db() -> str:
    return str(store.JOBS_DB_PATH)


def _cmd_list_failed(args: argparse.Namespace) -> int:
    rows = store.list_failed(limit=args.limit, offset=0, db_path=Path(args.db))
    if not rows:
        print("(no failed jobs)")
        return 0
    print(f"{len(rows)} failed job(s):")
    for j in rows:
        err = (j.error or "").replace("\n", " ")[:80]
        print(
            f"  #{j.id} type={j.job_type} attempts={j.attempts}/{j.max_attempts} "
            f"replays={j.replay_count} updated={j.updated_at}\n      err={err}"
        )
    return 0


def _cmd_replay(args: argparse.Namespace) -> int:
    ok = store.replay_job(args.job_id, operator=args.operator, db_path=Path(args.db))
    if not ok:
        print(f"job #{args.job_id} 不存在或不是 failed 状态，未重放")
        return 1
    print(f"replayed job #{args.job_id} by {args.operator} → pending")
    return 0


def _cmd_replay_all(args: argparse.Namespace) -> int:
    n = store.replay_failed(operator=args.operator, limit=args.limit, db_path=Path(args.db))
    print(f"replayed {n} failed job(s) by {args.operator} → pending")
    return 0


def main() -> int:
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--db", default=_default_db(), help="worker_jobs 库路径")

    parser = argparse.ArgumentParser(description="失败作业管理（C8）", parents=[common])
    sub = parser.add_subparsers(dest="command", required=True)

    p_list = sub.add_parser("list-failed", help="列出失败作业", parents=[common])
    p_list.add_argument("--limit", type=int, default=100)
    p_list.set_defaults(func=_cmd_list_failed)

    p_replay = sub.add_parser("replay", help="重放单条失败作业", parents=[common])
    p_replay.add_argument("job_id", type=int)
    p_replay.add_argument("--operator", default="cli")
    p_replay.set_defaults(func=_cmd_replay)

    p_all = sub.add_parser("replay-all", help="批量重放全部失败作业", parents=[common])
    p_all.add_argument("--limit", type=int, default=None)
    p_all.add_argument("--operator", default="cli")
    p_all.set_defaults(func=_cmd_replay_all)

    args = parser.parse_args()
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
