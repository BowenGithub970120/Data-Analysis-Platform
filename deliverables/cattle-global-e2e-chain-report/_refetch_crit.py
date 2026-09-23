"""CLI 直采：重采 2 个 CRIT 表所在源。

- grain_futures: 增量（daily 无门控，从 last_date 续拉）
- canada: full_refresh=True（绕过 monthly:15 门控 + fetch_state.completed 跳过标记）
"""

import asyncio
import logging
import sys

sys.path.insert(0, r"C:\Users\Scarcity\Desktop\Data-analysis")

logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")

from backend.db.engine import SessionLocal  # noqa: E402
from backend.src.apps.crawler.cattle_global.application.handlers import build_service  # noqa: E402


async def fetch_one(service, name: str, full_refresh: bool) -> None:
    print(f"\n{'=' * 70}\n>>> 开始采集 {name} (full_refresh={full_refresh})\n{'=' * 70}", flush=True)
    try:
        task = await service.fetch_source_guarded(name, full_refresh=full_refresh)
        print(
            f"\n[RESULT] {name}: status={task.status.value} rows={task.rows_fetched} error={task.error_message}",
            flush=True,
        )
    except Exception as exc:
        print(f"\n[RESULT] {name}: EXCEPTION {type(exc).__name__}: {exc}", flush=True)


async def main() -> None:
    which = sys.argv[1] if len(sys.argv) > 1 else "all"
    session = SessionLocal()
    try:
        service = build_service(session)
        if which in ("all", "grain_futures"):
            await fetch_one(service, "grain_futures", full_refresh=False)
        if which in ("all", "canada"):
            await fetch_one(service, "canada", full_refresh=True)
    finally:
        session.close()


if __name__ == "__main__":
    asyncio.run(main())
