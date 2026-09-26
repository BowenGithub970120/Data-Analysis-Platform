"""cattle_global 采集独立入口（E02a 造壳）。

用法（项目根目录）::

    python -m backend.src.apps.crawler.cattle_global                     # 全量采集一轮
    python -m backend.src.apps.crawler.cattle_global --sources wasde,ams_lmr
    python -m backend.src.apps.crawler.cattle_global --full-refresh
    python -m backend.src.apps.crawler.cattle_global --dry-run           # 只列数据源

**为什么要有它**（排期表 E02a）：此前采集只能通过 API ``POST /fetch-all`` 触发 ——
"采集"和"API 进程"物理上不可分离。本入口把同一套 ``FetchAllHandler`` 编排
（与 API 严格同源，不另写一份）暴露成 ``python -m`` 命令，使：

- E02b（调度器改 subprocess 调用本入口）有了调用目标；
- 采集可以独立调试/重跑，不必起整个 API；
- 三进程拆分（J 线）多一条"采集进程"的候选形态。

与 API 的关系：**同一 handler、同一 JobManager 并发互斥** —— 本入口与 API 的
fetch-all 同时跑会被 ``is_any_running(kind="fetch_all")`` 409 拦住，不会双跑。
"""

from __future__ import annotations

import argparse
import asyncio
import sys

sys.dont_write_bytecode = True

# 路径锚点纪律（ADR-033）：本入口只支持 `python -m backend.src.apps.crawler.cattle_global`
# 从仓库根目录启动 —— 此时项目根已在 sys.path，**不得**用 __file__ 自算路径
# （architecture_gate 会拦；仓库/数据目录定位一律走 shared.core.paths）。


def main() -> int:
    ap = argparse.ArgumentParser(description="cattle_global 采集（独立进程，E02a）")
    ap.add_argument("--sources", default="", help="逗号分隔的数据源子集（空=全部）")
    ap.add_argument("--full-refresh", action="store_true", help="全量刷新（忽略 checkpoint）")
    ap.add_argument("--dry-run", action="store_true", help="只列数据源，不采集")
    args = ap.parse_args()

    from backend.src.apps.crawler.cattle_global.application.handlers import (
        FetchAllHandler,
        GetAllStatusHandler,
        GetAllStatusQuery,
        build_service,
    )

    source_names = [s.strip() for s in args.sources.split(",") if s.strip()] or None

    # Session 与 API 同源（engine.SessionLocal，get_db 用的同一工厂）
    from backend.src.db.engine import SessionLocal

    session = SessionLocal()
    try:
        service = build_service(session, ws_broadcast_fn=None)  # 独立进程无 WS，进度走日志
        if args.dry_run:
            status = asyncio.run(GetAllStatusHandler(service).handle(GetAllStatusQuery()))
            sources = status.get("sources") or status
            print("数据源清单：")
            if isinstance(sources, dict):
                for name, info in sorted(sources.items()):
                    print(f"  {name:32s} {info}")
            else:
                print(sources)
            return 0

        handler = FetchAllHandler(service)

        async def _run() -> dict:
            job_id, total = await handler.handle_async(
                ws_broadcast_fn=None,
                full_refresh=args.full_refresh,
                source_names=source_names,
            )
            print(f"已启动采集 job_id={job_id}（{total} 个数据源）", flush=True)
            # 阻塞等待完成（独立进程的意义就是把这一轮跑完）
            from backend.src.apps.crawler.cattle_global.application.job_manager import (
                get_job_manager,
            )

            jm = get_job_manager()
            while True:
                await asyncio.sleep(3)
                job = await jm.get_job(job_id)
                if job is None:
                    print("job 丢失（异常）")
                    return {"status": "lost"}
                if job.status in ("completed", "failed", "stopped"):
                    print(
                        f"采集结束：status={job.status} 成功={job.succeeded} "
                        f"失败={job.failed} 跳过={job.completed - job.succeeded - job.failed}"
                    )
                    return {"status": job.status, "succeeded": job.succeeded, "failed": job.failed}

        result = asyncio.run(_run())
        return 0 if result.get("status") == "completed" else 1
    finally:
        session.close()


if __name__ == "__main__":
    sys.exit(main())
