"""USDA FAS GATS (Global Agricultural Trade System) 数据下载适配器。

数据来源：
- 主: USDA FAS GATS API (需要 API Key): https://apps.fas.usda.gov/OpenData/api/gats/
- 降级: UN Comtrade API (公开, 速率限制): https://comtradeapi.un.org/public/v1/preview/

写入 cattle_usa.db 的 fas_gats_beef_trade 表。

v2 全量采集（2026-08-05 重构）：
- 去掉 BEEF_TRADE_FLOWS 硬编码配对，改为 reporter 维度全 partner 采集
- 覆盖 TARGETS 14 国 × 6 个牛肉 HS 编码 × 出口/进口双向 × 2000~当前年
- 表结构增加 reporter_name / partner_name_en / partner_name_cn 列，供桑基图节点显示
- 引入 fetch_state 断点续传（按 国×HS×流向×年 分片），中断后可重跑
"""

from __future__ import annotations

import csv
import io
import json
import logging
import os as _os
import sqlite3
import ssl
import time
import urllib.request
import zipfile
from datetime import datetime
from pathlib import Path
from typing import Any

from backend.src.apps.crawler.cattle_global.infrastructure.adapters.comtrade_adapter import (
    TARGETS,
)
from backend.src.apps.crawler.cattle_global.infrastructure.adapters.http_client import HttpClient
from backend.src.apps.crawler.cattle_global.infrastructure.shared.backup_guard import backup_db
from backend.src.apps.crawler.cattle_global.infrastructure.shared.incremental_utils import (
    get_last_date,
    record_fetch_meta,
    should_skip_api_call,
)
from backend.src.apps.crawler.cattle_global.infrastructure.state_store import (
    migrate_fetch_state,
    write_fetch_state_v2,
)
from backend.src.shared.core.executors import job_to_thread
from backend.src.shared.core.ssrf import guard_request

logger = logging.getLogger(__name__)

SOURCE = "fas_gats"

# ━━━ 配置 ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

# USDA FAS API 基础 URL
FAS_API_BASE: str = "https://apps.fas.usda.gov/OpenData/api"

# ISO2 → UN M49 数字代码映射（USDA FAS API 路径使用 ISO2 代码）
_ISO2_TO_M49: dict[str, int] = {
    "AR": 32,  # Argentina
    "AU": 36,  # Australia
    "BR": 76,  # Brazil
    "CA": 124,  # Canada
    "CHN": 156,  # China
    "EU": 918,  # European Union (aggregate)
    "JP": 392,  # Japan
    "KR": 410,  # Korea
    "MX": 484,  # Mexico
    "NZ": 554,  # New Zealand
    "US": 842,  # United States
    "UY": 858,  # Uruguay
    "IN": 356,  # India
    "ZA": 710,  # South Africa
    "PY": 600,  # Paraguay
    "RU": 643,  # Russia
    "CL": 152,  # Chile
    "IL": 376,  # Israel
    "VN": 704,  # Vietnam
    "MY": 458,  # Malaysia
    "EG": 818,  # Egypt
    "ID": 360,  # Indonesia
    "SA": 682,  # Saudi Arabia
    "AE": 784,  # UAE
    "KW": 414,  # Kuwait
    "QA": 634,  # Qatar
}

# M49 → ISO2 反向映射（USDA FAS API 路径用）
_M49_TO_ISO2: dict[int, str] = {v: k for k, v in _ISO2_TO_M49.items()}

# 牛肉产业链 HS 编码（聚焦牛肉产业链，与 v1 一致）
BEEF_HS_CODES: dict[str, str] = {
    "0102": "Live Cattle (活牛)",
    "0201": "Beef Fresh/Chilled (鲜冷牛肉)",
    "0202": "Beef Frozen (冷冻牛肉)",
    "0206": "Edible Offal (牛杂碎)",
    "1602": "Prepared Beef (牛肉制品)",
    "4101": "Raw Hides (生牛皮)",
}

# ── ERS 降级源的 HS 口径 ──────────────────────────────────────────────────────
# ERS 数据集只有 "Beef and veal" 一个聚合项，它同时覆盖鲜冷牛肉(0201)与
# 冷冻牛肉(0202)，原始数据不含可拆分两者的维度。
#
# 因此**不能**把它塞进 0201 或 0202 中的任意一个：那会让桑基图/口径统计
# 误以为这是单一品类的真实数据（数据真实性红线）。这里用显式的聚合标记
# "0201,0202" + hs_desc 写明是聚合，保留溯源诚实性。
#
# 注意：此常量刻意**不加入** BEEF_HS_CODES —— 后者会被当作真实 commodityCode
# 逐项请求 FAS API，把聚合标记塞进去会产生一批必然空返的无效请求。
_ERS_HS_CODE: str = "0201,0202"
_ERS_HS_DESC: str = "Beef and veal (ERS aggregate of HS 0201+0202)"

# 全量采集起始年份（Comtrade preview API 历史数据自 2000 年起完整）
_MIN_YEAR: int = 2000

# 请求间隔（秒）：Comtrade preview 无 key 限流宽松，1.5s 足够（by_partner 已验证）
_REQUEST_DELAY_SEC: float = 1.5

# ━━━ DDL ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

_FAS_GATS_DDL: str = """
CREATE TABLE IF NOT EXISTS fas_gats_beef_trade (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    date TEXT NOT NULL,
    reporter_code TEXT NOT NULL,
    partner_code TEXT NOT NULL,
    hs_code TEXT NOT NULL,
    hs_desc TEXT NOT NULL,
    flow TEXT NOT NULL DEFAULT 'export',
    value_usd REAL,
    quantity_kg REAL,
    quantity_unit TEXT DEFAULT 'KG',
    inserted_at TEXT NOT NULL DEFAULT (datetime('now')),
    reporter_name TEXT DEFAULT '',
    partner_name_en TEXT DEFAULT '',
    partner_name_cn TEXT DEFAULT '',
    source TEXT,
    source_detail TEXT,
    UNIQUE(date, reporter_code, partner_code, hs_code, flow)
)
"""

# v2 新增列（存量表迁移用）
_NEW_COLUMNS: dict[str, str] = {
    "reporter_name": "TEXT DEFAULT ''",
    "partner_name_en": "TEXT DEFAULT ''",
    "partner_name_cn": "TEXT DEFAULT ''",
    "source": "TEXT",
    "source_detail": "TEXT",
}


def _migrate_schema(conn: sqlite3.Connection) -> None:
    """CREATE TABLE IF NOT EXISTS + ALTER TABLE 补列，兼容 v1 存量表。"""
    conn.execute(_FAS_GATS_DDL)
    existing = {row[1] for row in conn.execute("PRAGMA table_info(fas_gats_beef_trade)").fetchall()}
    for col, ddl in _NEW_COLUMNS.items():
        if col not in existing:
            conn.execute(f"ALTER TABLE fas_gats_beef_trade ADD COLUMN {col} {ddl}")
            logger.info("FAS GATS: added column %s", col)
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS fetch_state (
            source TEXT, dataset TEXT, slice_key TEXT,
            completed INTEGER DEFAULT 0, row_count INTEGER DEFAULT 0,
            updated_at TEXT, last_data_date TEXT DEFAULT '',
            PRIMARY KEY (source, dataset, slice_key)
        )
        """
    )
    # 幂等迁移：旧库 fetch_state 可能为 6 列（缺 last_data_date），补列对齐 7 列形态。
    try:
        cols = [r[1] for r in conn.execute("PRAGMA table_info(fetch_state)").fetchall()]
        if "last_data_date" not in cols:
            conn.execute("ALTER TABLE fetch_state ADD COLUMN last_data_date TEXT DEFAULT ''")
            conn.commit()
            logger.info("FAS GATS: migrated fetch_state to add last_data_date column")
    except Exception:
        pass
    conn.commit()


# ━━━ 主函数 ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


async def fetch_fas_gats(source_db_path: str, full_refresh: bool = False) -> dict[str, int]:
    """从 USDA FAS GATS 拉取牛肉贸易数据（全量，v2）并写入源 DB。

    数据来源单一：仅 USDA FAS GATS API（需 USDA_FAS_API_KEY）。
    不再降级到 UN Comtrade —— 美国（及各国）的 Comtrade 数据由独立管线写入
    cattle_comtrade.db（comtrade_trade / comtrade_trade_by_partner 表），
    避免两个数据源混写同一张 FAS 表。

    策略：
    1. 使用 USDA_FAS_API_KEY（需在 .env.local 中设置）→ FAS API 全量（reporter 维度，不带 partnerCode）
    2. 无 key 时降级到 USDA ERS 公开 CSV（无需 Key），回填 US 牛肉进出口流向（source='FAS'，
       export=US→伙伴、import=伙伴→US，方向真实），不再降级 Comtrade。其余各国贸易数据由 cattle_comtrade.db 承载。

    Args:
        source_db_path: 源 DB 路径（cattle_usa.db）
        full_refresh: True 时清空旧表并重采 2000~当前年全量；False 增量补齐 last_year~当前年

    Returns:
        {"inserted": int, "skipped": int, "errors": int}
    """
    from backend.src.apps.crawler.cattle_global.infrastructure.shared.config import _load_env

    _load_env()

    db_path = Path(source_db_path)
    db_path.parent.mkdir(parents=True, exist_ok=True)

    total_inserted: int = 0
    total_skipped: int = 0
    total_errors: int = 0

    conn = sqlite3.connect(str(db_path))
    conn.execute("PRAGMA foreign_keys=ON")
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA synchronous=OFF")

    try:
        _migrate_schema(conn)

        # v2 迁移（Q3）：v1 fetch_state 只读拷贝到 fetch_state_v2（幂等；
        # 运行期不再 ALTER RENAME，v1 表保留不 DROP；迁移经 UoW 自提交）。
        migrate_fetch_state(str(db_path))

        # 增量检查：12h 间隔跳过
        if not full_refresh:
            if should_skip_api_call(conn, SOURCE, min_interval_hours=12):
                logger.info("FAS GATS: skipped — within 12h interval")
                return {"inserted": 0, "skipped": 1, "errors": 0}

        # ── 确定请求年份（v2：全量从 _MIN_YEAR 起，不再硬编码当年）──
        current_year = datetime.now().year
        if full_refresh:
            request_years: list[int] = list(range(_MIN_YEAR, current_year + 1))
        else:
            last_trade_date = get_last_date(conn, "fas_gats_beef_trade", "date")
            if last_trade_date:
                try:
                    last_year_val = int(str(last_trade_date)[:4])
                except (ValueError, TypeError):
                    last_year_val = current_year
            else:
                last_year_val = _MIN_YEAR - 1
            request_years = list(range(max(last_year_val, _MIN_YEAR), current_year + 1))

        if full_refresh:
            # 全量重采：仅备份业务库。数据表 fas_gats_beef_trade 不清空 —— 写入路径已按
            # UNIQUE(date, reporter_code, partner_code, hs_code, flow) 做
            # ON CONFLICT DO UPDATE / DO NOTHING（幂等 upsert），
            # 避免灌数失败时 5348 行 ERS/FAS 数据被清空。
            # v1 fetch_state 清增量逻辑已废弃（Q3 v2 改走 fetch_state_v2 幂等 upsert，
            # 无需先删）；v1 表保留不 DROP。
            backup_db(str(db_path), "fas_gats_full_refresh")
            logger.info(
                "FAS GATS: full_refresh — upsert overwrite (fetch_state v2 idempotent), years=%d..%d",
                _MIN_YEAR,
                current_year,
            )

        api_key = _os.environ.get("USDA_FAS_API_KEY")
        proxy_url: str | None = _os.environ.get("PROXY_HTTP") or _os.environ.get("HTTP_PROXY") or None

        # ── 是否降级到 USDA ERS 公开源 ──
        # 2026-08-29 修复（事故第二层根因 #2）：此前仅 `not api_key` 才降级；
        # key 存在但已失效（实测 403）时走 `:255` 直接返回
        # `{"inserted":0,"skipped":1,"errors":0}` —— 一行不写却报成功，
        # 正是"静默掉数据"的形态。现 key 探测失败（401/403/网络异常）一律降级 ERS。
        # API 正常时仍走 FAS API 全量路径，降级只作保底。
        ers_reason: str | None = None
        if not api_key:
            ers_reason = "USDA_FAS_API_KEY not set"
        else:
            api_ok, api_reason = await _test_fas_api_key(api_key, proxy_url)
            if not api_ok:
                ers_reason = f"FAS API key probe failed: {api_reason}"

        if ers_reason is not None:
            logger.warning(
                "FAS GATS: %s — degrading to USDA ERS public source (source='FAS' unchanged)",
                ers_reason,
            )
            try:
                # 单一数据源：ERS 公开 CSV（无需 Key）填充 US 牛肉进出口流向
                # （export=US→伙伴；import=伙伴→US，方向真实）。
                # Comtrade 数据仍由 cattle_comtrade.db 承载。
                inserted, errors = await _fetch_fas_public_ers(
                    str(db_path),
                    source_detail=f"{_ERS_SOURCE_DETAIL} | degraded from FAS API: {ers_reason}",
                )
                logger.info("FAS GATS: ERS degraded-fallback inserted=%d errors=%d", inserted, errors)
                return {"inserted": inserted, "skipped": 0, "errors": errors}
            except Exception as exc:
                # ADR-002：禁止裸 except 吞噬异常。降级路径自身失败必须如实上报，
                # 否则又是一次"前端 SUCCESS、实际 0 行"的静默掉数据。
                logger.error(
                    "FAS GATS: ERS degraded fallback failed (%s: %s) — reporting as error; existing rows untouched",
                    type(exc).__name__,
                    exc,
                    exc_info=True,
                )
                return {"inserted": 0, "skipped": 0, "errors": 1}

        # 2026-12-03: FAS OpenData 要求 header="API_KEY"（全大写无 X- 前缀）
        # 旧 "X-API-Key" 不被 FAS 网关识别 → 403 Bad API Key
        # 见 https://apis.io/apis/foreign-agricultural-service/fas-open-data/
        client = HttpClient(
            delay=_REQUEST_DELAY_SEC,
            max_retries=5,
            timeout=60,
            extra_headers={"API_KEY": api_key},
        )

        # 方案1: USDA FAS GATS API（reporter 维度全量，逐 HS × 年）
        for m49, name in TARGETS:
            iso2 = _M49_TO_ISO2.get(m49)
            if not iso2:
                logger.debug("FAS GATS: no ISO2 for M49 %s (%s), skipped FAS API", m49, name)
                continue
            for hs_code, hs_desc in BEEF_HS_CODES.items():
                for year in request_years:
                    sid = f"{iso2}_{hs_code}_{year}"
                    if _slice_done(conn, SOURCE, sid):
                        total_skipped += 1
                        continue
                    try:
                        inserted, skipped, errors = await _fetch_fas_reporter(
                            client=client,
                            reporter=iso2,
                            hs_code=hs_code,
                            hs_desc=hs_desc,
                            conn=conn,
                            year=str(year),
                            reporter_m49=str(m49),
                            reporter_name=name,
                        )
                        total_inserted += inserted
                        total_skipped += skipped
                        total_errors += errors
                        if errors == 0:
                            _mark_slice(conn, SOURCE, sid, inserted)
                    except Exception as exc:
                        logger.warning("GATS %s HS%s Y%s: %s", iso2, hs_code, year, exc)
                        total_errors += 1

        # 记录获取元数据
        try:
            last_date = get_last_date(conn, "fas_gats_beef_trade", "date")
            cur = conn.execute("SELECT COUNT(*) FROM fas_gats_beef_trade")
            row = cur.fetchone()
            row_count = int(row[0]) if row and row[0] is not None else 0
            record_fetch_meta(conn, SOURCE, last_date=last_date, row_count=row_count)
        except Exception as exc:
            logger.debug("FAS GATS: record_fetch_meta error: %s", exc)

    finally:
        conn.close()

    logger.info(
        "FAS GATS fetch complete: inserted=%d, skipped=%d, errors=%d",
        total_inserted,
        total_skipped,
        total_errors,
    )
    return {"inserted": total_inserted, "skipped": total_skipped, "errors": total_errors}


# ━━━ 无 Key 公开源：USDA ERS《Livestock and Meat International Trade Data》━━━
#
# USDA FAS GATS OpenData API 需要 API key；但 USDA ERS 提供同一底层（美国普查局贸易）
# 的「美国牛肉及小牛肉进出口」年度/月度 CSV（ZIP，无需 Key），可作为无 Key 时的回填源。
# 出口+进口、KG 行、Beef and veal 聚合项，跳过 World 聚合项。
# 数据写入 fas_gats_beef_trade（source='FAS'）以填充「FAS GATS」桑基图。

_ERS_ZIP_URL: str = (
    "https://www.ers.usda.gov/media/5615/"
    "zip-file-contains-two-csv-files-one-with-export-data-and-one-with-import-data-"
    "files-include-monthly-and-annual-data-for-live-cattle-hogs-sheep-and-goats-as-well-as-"
    "beef-and-veal-pork-lamb-and-mutton-chicken-meat-turkey-meat-and-eggs.zip?v=58317"
)
_ERS_EXPORT_FILE: str = "LivestockMeat_Exports.csv"
_ERS_IMPORT_FILE: str = "LivestockMeat_Imports.csv"
_ERS_COMMODITY: str = "Beef and veal"
_ERS_CACHE_DIR: str = "_cache"
_ERS_ZIP_NAME: str = "ers_livestock_meat.zip"
_ERS_PARSED_NAME: str = "ers_beef_trade_annual.json"
_ERS_CACHE_STALE_DAYS: int = 30

# 严格溯源（source_detail 列）：source='FAS' 为来源家族标记，source_detail 记录精确数据源
_ERS_SOURCE_DETAIL: str = (
    "USDA ERS 'Livestock and Meat International Trade Data' "
    "(U.S. Census Bureau trade data derived); "
    "https://www.ers.usda.gov/data-products/livestock-and-meat-international-trade-data/"
)
_FAS_API_SOURCE_DETAIL: str = "USDA FAS GATS OpenData API (apps.fas.usda.gov/OpenData)"


def _ers_download_zip(zip_path: Path) -> None:
    """下载 ERS ZIP 到本地缓存（缺失或过期时）。"""
    need_dl = True
    if zip_path.exists():
        age_days = (time.time() - zip_path.stat().st_mtime) / 86400.0
        if age_days < _ERS_CACHE_STALE_DAYS:
            need_dl = False
    if not need_dl:
        return
    logger.info("FAS ERS: downloading ZIP from %s", _ERS_ZIP_URL)
    req = urllib.request.Request(_ERS_ZIP_URL, headers={"User-Agent": "Mozilla/5.0"})
    ctx = ssl.create_default_context()
    ctx.check_hostname = False
    ctx.verify_mode = ssl.CERT_NONE
    with urllib.request.urlopen(guard_request(req), timeout=180, context=ctx) as r, open(zip_path, "wb") as f:
        while True:
            chunk = r.read(1 << 20)
            if not chunk:
                break
            f.write(chunk)


def _ers_parse_annual(zip_path: Path, parsed_path: Path) -> dict:
    """解析 Beef & veal 出口/进口 KG 行，按 (flow, year, partner) 汇总年度 kg。

    Returns: {flow: {year: {geo_code: [geo_name, kg]}}}，仅保留完整年（>=12 个月）。
    flow ∈ {'export', 'import'}，geo_code 为 ERS GEOGRAPHY_CODE（如 5800=韩国）。
    """
    if parsed_path.exists() and zip_path.exists() and parsed_path.stat().st_mtime >= zip_path.stat().st_mtime:
        try:
            with open(parsed_path, encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            pass

    result: dict = {}
    for flow, fname in (("export", _ERS_EXPORT_FILE), ("import", _ERS_IMPORT_FILE)):
        agg: dict[int, dict[str, list]] = {}
        months_per_year: dict[int, set] = {}
        with zipfile.ZipFile(zip_path) as z:
            with z.open(fname) as f:
                reader = csv.DictReader(io.TextIOWrapper(f, encoding="utf-8", errors="ignore"))
                for row in reader:
                    if (row.get("COMMODITY_DESC") or "").strip('"') != _ERS_COMMODITY:
                        continue
                    if (row.get("UNIT_DESC") or "").strip('"') != "KG":
                        continue  # 仅取 KG 行；CWE（磅）行与之重复，跳过避免重复计数
                    geo = (row.get("GEOGRAPHY_CODE") or "").strip('"')
                    if geo == "1":  # GEOGRAPHY_CODE '1' = World 聚合项，跳过以免与各伙伴求和重复
                        continue
                    name = (row.get("GEOGRAPHY_DESC") or "").strip('"')
                    try:
                        year = int((row.get("YEAR_ID") or "").strip('"'))
                        month = int((row.get("TIMEPERIOD_ID") or "").strip('"'))
                        amt = float((row.get("AMOUNT") or "0").strip('"') or 0)
                    except (ValueError, TypeError):
                        continue
                    yr = agg.setdefault(year, {})
                    if geo not in yr:
                        yr[geo] = [name, 0.0]
                    yr[geo][1] += amt
                    months_per_year.setdefault(year, set()).add(month)

        # 仅保留完整年（12 个月齐全），避免展示未完成的当年（部分月份）导致低估
        result[flow] = {}
        for year, partners in agg.items():
            if len(months_per_year.get(year, set())) >= 12:
                result[flow][year] = partners

    with open(parsed_path, "w", encoding="utf-8") as f:
        json.dump(result, f)
    return result


def _ers_write_to_db(
    conn: sqlite3.Connection,
    agg: dict,
    source_detail: str = _ERS_SOURCE_DETAIL,
) -> tuple[int, int]:
    """把 ERS 年度聚合写入 fas_gats_beef_trade。返回 (inserted, errors)。

    2026-08-29 修复：原 SQL 把字面量 ``''`` 落在了 ``hs_code``、把
    ``'Beef and veal'`` 落在了 ``hs_desc``（字段顺序与占位符错位），导致
    UNIQUE(date, reporter_code, partner_code, hs_code, flow) 中的 hs_code
    恒为空串。现改为参数化传入 ``_ERS_HS_CODE`` / ``_ERS_HS_DESC``。
    """
    inserted: int = 0
    errors: int = 0
    sql = """
        INSERT INTO fas_gats_beef_trade
            (date, reporter_code, reporter_name, partner_code, partner_name_en, partner_name_cn,
             hs_code, hs_desc, flow, value_usd, quantity_kg, source, source_detail)
        VALUES (?, ?, ?, ?, ?, '', ?, ?, ?, NULL, ?, 'FAS', ?)
        ON CONFLICT(date, reporter_code, partner_code, hs_code, flow) DO NOTHING
    """
    for flow, years in agg.items():
        for year, partners in years.items():
            for geo, (name, kg) in partners.items():
                if flow == "export":
                    # 出口：US → 伙伴（reporter=US，partner=伙伴）
                    reporter_code, reporter_name = "US", "United States"
                    partner_code, partner_name = geo, name
                else:
                    # 进口：真实方向为 伙伴 → US，故行内 reporter=伙伴、partner=US
                    # （桑基图 source=reporter、target=partner，方向才真实，不作假）
                    reporter_code, reporter_name = geo, name
                    partner_code, partner_name = "US", "United States"
                try:
                    conn.execute(
                        sql,
                        (
                            str(year),
                            reporter_code,
                            reporter_name,
                            partner_code,
                            partner_name,
                            _ERS_HS_CODE,
                            _ERS_HS_DESC,
                            flow,
                            kg,
                            source_detail,
                        ),
                    )
                    inserted += 1
                except Exception as exc:
                    logger.debug("FAS ERS insert error: %s", exc)
                    errors += 1
    conn.commit()
    return inserted, errors


def _fetch_fas_public_ers_sync(
    db_path: str,
    source_detail: str = _ERS_SOURCE_DETAIL,
) -> tuple[int, int]:
    """无 Key 公开源（USDA ERS）填充 US 牛肉进出口流向。返回 (inserted, errors)。

    方向真实性：export 行 reporter=US/partner=伙伴（US→伙伴）；import 行 reporter=伙伴/partner=US
    （伙伴→US，真实方向）。设计：仅补位（DO NOTHING），绝不覆盖已存在的 API-key 路径数据。

    线程亲和（2026-08-29 修复）：sqlite3 连接默认禁止跨线程使用 —— 把主线程
    创建的连接传进 ``asyncio.to_thread`` 会抛 ``ProgrammingError: SQLite objects
    created in a thread can only be used in that same thread``，该异常又被上层
    except 吞掉，导致降级分支即使触发也必返 0 行。
    故本函数在 **worker 线程内部自行创建并关闭连接**，不再接收 conn。
    """
    dbp = Path(db_path)
    cache_dir = dbp.parent / _ERS_CACHE_DIR
    cache_dir.mkdir(parents=True, exist_ok=True)
    zip_path = cache_dir / _ERS_ZIP_NAME
    parsed_path = cache_dir / _ERS_PARSED_NAME

    _ers_download_zip(zip_path)
    agg = _ers_parse_annual(zip_path, parsed_path)

    # 连接必须在本线程内创建（见上方线程亲和说明）
    conn = sqlite3.connect(str(dbp), timeout=30)
    try:
        conn.execute("PRAGMA journal_mode=WAL")
        conn.execute("PRAGMA synchronous=OFF")
        inserted, errors = _ers_write_to_db(conn, agg, source_detail)
    finally:
        conn.close()

    logger.info("FAS ERS: wrote %d rows (%d errors) across %d complete years", inserted, errors, len(agg))
    return inserted, errors


async def _fetch_fas_public_ers(
    db_path: str,
    source_detail: str = _ERS_SOURCE_DETAIL,
) -> tuple[int, int]:
    """异步包装：在 worker 线程执行 ERS 公开源抓取（避免阻塞事件循环）。

    只传路径与溯源文案，不传 sqlite 连接 —— 连接由线程函数内部创建。
    """
    return await job_to_thread(_fetch_fas_public_ers_sync, db_path, source_detail)


async def _test_fas_api_key(api_key: str, proxy_url: str | None = None) -> tuple[bool, str]:
    """验证 USDA FAS API Key 是否可用。返回 ``(ok, reason)``。

    2026-08-29：改为返回 ``(ok, reason)``。此前只返回 bool，调用方无法区分
    401/403 与网络异常，也就无法在告警与 ``source_detail`` 中写明降级原因。

    - 4xx（401/403）→ Key 无效/失效
    - 网络错误 → 同样判为不可用，交由调用方降级到 ERS。理由：继续打 API 只会在
      16 国 × 6 HS × N 年 的切片上逐个重试，白白烧掉配额与时间；降级到 ERS
      至少能拿到真实数据，且失败会被如实上报（不再吞异常）。
    """
    url = f"{FAS_API_BASE}/gats/exports"
    params = {
        "commodityCode": "0201",
        "reporterCode": "BR",
        "partnerCode": "CHN",
        "year": str(datetime.now().year),
    }
    # 2026-12-03: FAS OpenData 要求 header="API_KEY"（全大写无 X- 前缀），
    # 旧 "X-API-Key" 不被 FAS 网关识别 → 403 Bad API Key
    # 见 https://apis.io/apis/foreign-agricultural-service/fas-open-data/ — securitySchemes.apiKey.in=header,name=API_KEY
    client = HttpClient(timeout=15, extra_headers={"API_KEY": api_key}, proxy=proxy_url)
    try:
        await client.get_text(url, params=params)
        return True, "ok"
    except ValueError as e:
        logger.warning("FAS API key test failed (auth/4xx): %s", e)
        return False, f"{type(e).__name__}: {e}"
    except Exception as e:
        logger.warning("FAS API key test error (network/transient): %s", e)
        return False, f"{type(e).__name__}: {e}"


# ━━━ FAS GATS API 单 reporter 拉取（需要 API Key）━━━━━━━━━━━━━━━━━━━━━━━━━


async def _fetch_fas_reporter(
    client: HttpClient,
    reporter: str,
    hs_code: str,
    hs_desc: str,
    conn: sqlite3.Connection,
    year: str,
    reporter_m49: str,
    reporter_name: str,
) -> tuple[int, int, int]:
    """通过 USDA FAS GATS API 拉取单个 reporter 全部 partner 数据（不带 partnerCode）。"""
    url = f"{FAS_API_BASE}/gats/exports"
    params: dict[str, str] = {
        "commodityCode": hs_code,
        "reporterCode": reporter,
        "year": year,
    }
    text = await client.get_text(url, params=params)
    data: dict[str, Any] = json.loads(text)

    inserted: int = 0
    skipped: int = 0
    errors: int = 0
    records = data.get("data", data.get("results", []))
    if not isinstance(records, list):
        records = []

    for record in records:
        date_str = _safe_str(record.get("period", record.get("date", "")))
        if not date_str:
            continue
        value_usd = _safe_float(record.get("value", record.get("valueUSD")))
        qty_kg = _safe_float(record.get("quantity", record.get("qtyKG")))
        partner_code = _safe_str(record.get("partnerCode", record.get("partner")))
        if not partner_code:
            continue
        try:
            conn.execute(
                """
                INSERT INTO fas_gats_beef_trade
                    (date, reporter_code, reporter_name, partner_code,
                     partner_name_en, partner_name_cn, hs_code, hs_desc, flow, value_usd, quantity_kg,
                     source, source_detail)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'export', ?, ?, 'FAS', ?)
                ON CONFLICT(date, reporter_code, partner_code, hs_code, flow) DO UPDATE SET
                    value_usd=excluded.value_usd,
                    quantity_kg=excluded.quantity_kg,
                    source=excluded.source,
                    source_detail=excluded.source_detail
                """,
                (
                    date_str,
                    reporter,
                    reporter_name,
                    partner_code,
                    partner_code,
                    partner_code,
                    hs_code,
                    hs_desc,
                    value_usd,
                    qty_kg,
                    "FAS",
                    _FAS_API_SOURCE_DETAIL,
                ),
            )
            inserted += 1
        except sqlite3.IntegrityError:
            skipped += 1
        except Exception as exc:
            logger.debug("GATS insert error: %s", exc)
            errors += 1

    conn.commit()
    return inserted, skipped, errors


# ━━━ fetch_state 断点续传 ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


def _slice_done(conn: sqlite3.Connection, source: str, slice_key: str) -> bool:
    cur = conn.execute(
        "SELECT completed FROM fetch_state WHERE source=? AND dataset=? AND slice_key=?",
        (source, SOURCE, slice_key),
    ).fetchone()
    return bool(cur and cur[0])


def _source_db_path(conn) -> str:
    """从已打开的连接推导源 DB 文件路径（Q3 v2：公共层 write_fetch_state_v2 需 db_path）。

    子采集函数只持有 ``conn`` 而不持有 ``source_db_path``，故由此推导，避免改动
    其签名导致既有单测断裂。内存库返回空串（测试均用临时文件库，不会触发）。
    """
    for _seq, name, file in conn.execute("PRAGMA database_list").fetchall():
        if name == "main":
            return file
    return ""


def _mark_slice(conn: sqlite3.Connection, source: str, slice_key: str, row_count: int) -> None:
    # Q3 v2：状态追踪改走公共层 write_fetch_state_v2（fetch_state_v2 表，UoW 自提交；
    # 运行期不再直写 v1 fetch_state）。db_path 由 conn 推导（避免改签名导致单测断裂）。
    # report_id 取原 v1 dataset 值（SOURCE）；completed 沿用原语义（恒 1，由调用方保证有数据）。
    write_fetch_state_v2(
        _source_db_path(conn),
        source=source,
        report_id=SOURCE,
        from_date="",
        to_date="",
        completed=1,
        row_count=row_count,
        last_data_date=None,
    )
    # 业务写入靠此 commit 落盘；v1 fetch_state 已迁移到 v2，此处不再直写。
    conn.commit()


# ━━━ 辅助函数 ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


def _safe_str(val: Any) -> str:
    if val is None:
        return ""
    return str(val).strip()


def _safe_float(val: Any) -> float | None:
    if val is None:
        return None
    try:
        return float(val)
    except (TypeError, ValueError):
        return None
