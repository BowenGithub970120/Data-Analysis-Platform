"""探针：检查 canada / grain_futures 源状态与 checkpoint，为 CLI 直采做准备。"""

import asyncio
import sys

sys.path.insert(0, r"C:\Users\Scarcity\Desktop\Data-analysis")

from backend.db.engine import SessionLocal  # noqa: E402
from backend.src.apps.crawler.cattle_global.application.handlers import build_service  # noqa: E402


async def main() -> None:
    session = SessionLocal()
    try:
        service = build_service(session)
        for name in ["canada", "grain_futures", "climate"]:
            try:
                ds = await service._source_repo.get_by_name(name)  # noqa: SLF001
                if ds is None:
                    print(f"{name}: NOT FOUND in source repo")
                    continue
                print(f"{name}: enabled={ds.enabled} name={ds.name!r} type={getattr(ds, 'source_type', None)}")
            except Exception as exc:
                print(f"{name}: ERROR {type(exc).__name__}: {exc}")
    finally:
        session.close()


if __name__ == "__main__":
    asyncio.run(main())
