"""韩国 KREI / MAFRA 数据下载适配器。

数据来源：
- 主: KREI (Korea Rural Economic Institute) https://www.krei.re.kr/
- 降级: UN Comtrade

写入 cattle_korea.db。
"""

from __future__ import annotations

import logging
import sqlite3
from pathlib import Path

from backend.src.apps.crawler.cattle_global.infrastructure.shared.incremental_utils import (
    get_last_date,
    record_fetch_meta,
    should_skip_api_call,
)

logger = logging.getLogger(__name__)

_KOREA_HANWOO_DDL: str = """
CREATE TABLE IF NOT EXISTS korea_hanwoo (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    date TEXT NOT NULL,
    category TEXT NOT NULL DEFAULT '',
    grade TEXT NOT NULL DEFAULT '',
    head_count INTEGER DEFAULT 0,
    price_krw_per_kg REAL,
    carcass_weight_kg REAL,
    source TEXT NOT NULL DEFAULT 'FAOSTAT',
    inserted_at TEXT NOT NULL DEFAULT (datetime('now')),
    UNIQUE(date, category, grade, source)
)
"""

_KOREA_IMPORTS_DDL: str = """
CREATE TABLE IF NOT EXISTS korea_imports (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    date TEXT NOT NULL,
    origin TEXT NOT NULL,
    product TEXT NOT NULL DEFAULT 'Beef',
    value_usd REAL,
    quantity_kg REAL,
    inserted_at TEXT NOT NULL DEFAULT (datetime('now')),
    UNIQUE(date, origin, product)
)
"""

_COMTRADE_BASE: str = "https://comtradeapi.un.org/public/v1/preview"

# 2026-08-24 数据治理：UN Comtrade 单年快照（手写 /preview 直连、单年 period）已停用。
# 进口改走规范路径 fetch_comtrade_by_partner（cattle_comtrade.db）
# → materialize_country_imports_from_comtrade，单一真实来源、无二手投影。
# 本开关控制韩国是否拉取 Comtrade 进口数据。
_COMTRADE_SNAPSHOT_ENABLED: bool = True


async def fetch_korea(source_db_path: str, full_refresh: bool = False) -> dict[str, int]:
    from backend.src.apps.crawler.cattle_global.infrastructure.shared.config import _load_env

    _load_env()

    db_path = Path(source_db_path)
    db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(db_path))
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA synchronous=OFF")
    conn.execute("PRAGMA foreign_keys=ON")

    total_inserted, total_skipped, total_errors = 0, 0, 0

    try:
        conn.execute(_KOREA_HANWOO_DDL)
        conn.execute(_KOREA_IMPORTS_DDL)
        conn.commit()

        # ── 数据治理（2026-08-27 数据真实性红线）──
        # 本土源无可写数据路径：_COMTRADE_SNAPSHOT_ENABLED=False 时仅做可达性
        # GET，不产生任何数据行。必须如实报失败，禁止空转假成功
        # （0 行却返回 success=True 会让采集"成功"掩盖"未采集"）。
        if not _COMTRADE_SNAPSHOT_ENABLED:
            logger.warning(
                "Korea KREI: 本土源无数据抽取路径（_COMTRADE_SNAPSHOT_ENABLED=False），0 行"
            )
            return {
                "inserted": 0,
                "skipped": 0,
                "errors": 0,
                "success": False,
                "error_message": "本土源无数据抽取路径（_COMTRADE_SNAPSHOT_ENABLED=False），0 行",
            }

        # ── FAOSTAT QCL 同步已移除（2026-08-24 数据归属规范）──
        # FAOSTAT 为联合国全球数据源，按"国家-本土数据源-表"规范统一由
        # FAOCollector 写入 cattle_fao.db（korea_hanwoo/korea_inventory 已迁移）。
        # 本适配器仅处理韩国本土数据源（KREI 等）。

        # ── 增量检查：12 小时内已获取则整体跳过 ──
        if not full_refresh:
            try:
                if should_skip_api_call(conn, "korea_krei", min_interval_hours=12):
                    logger.info("Korea KREI: skipped due to recent fetch (< 12h)")
                    return {"inserted": 0, "skipped": 1, "errors": 0}
            except Exception as exc:
                logger.debug("Korea KREI: should_skip_api_call error, fallback to full fetch: %s", exc)

        # ── UN Comtrade 进口数据（规范路径，与墨/巴一致）──
        # 复用 comtrade_adapter.fetch_comtrade_by_partner（带重试/代理的规范客户端）
        # 填充权威库 cattle_comtrade.db，再由 materialize 物化进 korea_imports。
        # 旧 _fetch_comtrade_import 以 period=当年(2026) 单年直连 /preview 端点，
        # Comtrade 对未完成年份返回空数据 → korea_imports 永远写不进数；现走年份窗口。
        if _COMTRADE_SNAPSHOT_ENABLED:
            from backend.core.config import settings as _settings
            from backend.src.apps.crawler.cattle_global.infrastructure.adapters.comtrade_adapter import (
                fetch_comtrade_by_partner,
            )
            from backend.src.apps.crawler.cattle_global.infrastructure.shared.comtrade_exports import (
                materialize_country_imports_from_comtrade,
            )
            comtrade_db = _settings.DB_PATHS.get("comtrade")
            if comtrade_db:
                try:
                    await fetch_comtrade_by_partner(str(comtrade_db), year=None, countries=[410])
                except Exception as exc:
                    logger.warning("Korea Comtrade by-partner fetch failed: %s", exc)
                    total_errors += 1
                try:
                    i_ins, i_skp, i_err = materialize_country_imports_from_comtrade(
                        reporter_m49=410,
                        country_conn=conn,
                        comtrade_db_path=str(comtrade_db),
                        table="korea_imports",
                    )
                    total_inserted += i_ins
                    total_skipped += i_skp
                    total_errors += i_err
                except Exception as exc:
                    logger.warning("Korea imports materialize failed: %s", exc)
                    total_errors += 1

        # ── 记录获取元数据 ──
        try:
            _meta_last_date = get_last_date(conn, "korea_imports", "date")
            record_fetch_meta(conn, "korea_krei", last_date=_meta_last_date, row_count=total_inserted)
        except Exception as exc:
            logger.debug("Korea KREI: record_fetch_meta failed: %s", exc)

    finally:
        conn.close()

    logger.info("Korea fetch complete: inserted=%d, skipped=%d, errors=%d", total_inserted, total_skipped, total_errors)
    return {"inserted": total_inserted, "skipped": total_skipped, "errors": total_errors}
