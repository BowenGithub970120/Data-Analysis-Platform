"""韩国 KREI / MAFRA 数据下载适配器。

数据来源：
- 主: KREI (Korea Rural Economic Institute) https://www.krei.re.kr/
- 降级: UN Comtrade

写入 cattle_korea.db。
"""

from __future__ import annotations

import json
import logging
import os
import re
import sqlite3
from pathlib import Path
from urllib.parse import urlencode

from backend.src.shared.core.ssrf import guarded_session
from backend.src.apps.crawler.cattle_global.infrastructure.adapters.http_client import (
    request_fallback,
)
from backend.src.apps.crawler.cattle_global.infrastructure.shared.incremental_utils import (
    get_last_date,
    record_fetch_meta,
    should_skip_api_call,
)
from backend.src.apps.crawler.cattle_global.infrastructure.shared.local_slaughter import (
    _iter_local_dir,
    _parse_date,
    _read_local_file,
    _resolve_column,
    _to_float,
    _to_int,
)

logger = logging.getLogger(__name__)

# ━━ 韩国本土源(KOSIS / KAMIS / KAPE「Dabom」) 列识别关键字 ━━
# 重音不敏感，由 _resolve_column 归一；韩英双语关键字兼顾韩国官方 CSV。
_KR_DATE_KW = ["año", "ano", "year", "periodo", "mes", "month", "fecha", "date", "ref_period", "trimestre"]
_KR_CAT_KW = ["categoria", "category", "tipo", "type", "clase", "kind", "품목"]
_KR_GRADE_KW = ["grado", "grade", "calidad", "quality", "등급"]
_KR_HEAD_KW = [
    "cabezas",
    "heads",
    "head",
    "sacrificio",
    "sacrificados",
    "slaughter",
    "bovinos",
    "bovine",
    "animales",
    "마릿수",
    "두수",
]
_KR_PRICE_KW = ["precio", "price", "valor", "가격", "단가"]
_KR_WEIGHT_KW = ["peso", "weight", "carcass", "canal", "kg", "도체중", "carcassa"]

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


async def fetch_korea_hanwoo_local(source_db_path: str) -> tuple[int, int, int]:
    """GATED 本土源抽取：KOSIS / KAMIS / KAPE「Dabom」官方牛数据。

    触发方式（二选一，缺省即干净跳过）：
    - 设 ``KOREA_KREI_DATA_URL=<本地文件绝对路径 .csv/.xlsx>``
    - 或设 ``KOREA_KREI_DATA_DIR=<本地目录>``（目录内首个可解析文件被读取）

    官方 CSV/XLSX 下载后放本地即可真实写入 ``korea_hanwoo``（source='KREI/KOSIS'）。
    未配置时返回 (0,0,0)，由 ``fetch_korea`` 判为 GATED 跳过（不污染 fetch-all）。
    """
    env_url = os.environ.get("KOREA_KREI_DATA_URL", "").strip()
    env_dir = os.environ.get("KOREA_KREI_DATA_DIR", "").strip()
    candidates = [c for c in [env_url] if c]
    if env_dir and os.path.isdir(env_dir):
        candidates.append(env_dir)
    if not candidates:
        logger.info("Korea KREI: 未配置 KOREA_KREI_DATA_URL/DIR，跳过本土源（GATED, 0 行）")
        return 0, 0, 0

    headers: list[str] = []
    rows: list[dict[str, str]] = []
    for c in candidates:
        if os.path.exists(c):
            headers, rows = _iter_local_dir(c) if os.path.isdir(c) else _read_local_file(c)
            if rows:
                break
    if not rows:
        logger.info("Korea KREI: 本地数据无可解析行（GATED, 0 行）")
        return 0, 0, 0

    date_col = _resolve_column(headers, _KR_DATE_KW)
    cat_col = _resolve_column(headers, _KR_CAT_KW)
    grade_col = _resolve_column(headers, _KR_GRADE_KW)
    head_col = _resolve_column(headers, _KR_HEAD_KW)
    price_col = _resolve_column(headers, _KR_PRICE_KW)
    weight_col = _resolve_column(headers, _KR_WEIGHT_KW)
    if not date_col or not head_col:
        logger.warning("Korea KREI: 无法识别日期/头数列（headers=%s），跳过以防臆造", headers[:8])
        return 0, 0, 0

    conn = sqlite3.connect(source_db_path)
    conn.execute(_KOREA_HANWOO_DDL)
    inserted = skipped = errors = 0
    try:
        for rec in rows:
            date_str = _parse_date(rec.get(date_col))
            if not date_str:
                continue
            head_count = _to_int(rec.get(head_col))
            if head_count <= 0:
                continue
            price = _to_float(rec.get(price_col)) if price_col else None
            weight = _to_float(rec.get(weight_col)) if weight_col else None
            category = (rec.get(cat_col) or "").strip() if cat_col else ""
            grade = (rec.get(grade_col) or "").strip() if grade_col else ""
            try:
                conn.execute(
                    "INSERT INTO korea_hanwoo "
                    "(date, category, grade, head_count, price_krw_per_kg, carcass_weight_kg, source) "
                    "VALUES (?, ?, ?, ?, ?, ?, ?) "
                    "ON CONFLICT(date, category, grade, source) DO UPDATE SET "
                    "head_count=excluded.head_count, "
                    "price_krw_per_kg=excluded.price_krw_per_kg, "
                    "carcass_weight_kg=excluded.carcass_weight_kg",
                    (date_str, category, grade, head_count, price, weight, "KREI/KOSIS"),
                )
                inserted += 1
            except sqlite3.IntegrityError:
                skipped += 1
            except Exception as exc:  # noqa: BLE001
                logger.debug("Korea KREI: insert error: %s", exc)
                errors += 1
        conn.commit()
    finally:
        conn.close()
    logger.info("Korea KREI: 本土源真实数据写入 inserted=%d skipped=%d errors=%d", inserted, skipped, errors)
    return inserted, skipped, errors


# ━━ KOSIS OpenAPI（韩国统计厅）gated 抓取 ━━
# 真实公开 API，需免费 apiKey（kosis.kr/openapi 申请，자동승인）。
# 端点实测可达（HTTP 200）；鉴权失败返回 {err:"11",errMsg:"유효하지 않은 인증KEY입니다."}。
_KOSIS_BASE = "https://kosis.kr/openapi/Param/statisticsParameterData.do"
_KOSIS_ORG_ID = "101"  # 통계청(KOSTAT)
_KOSIS_DEFAULT_TBL_ID = "DT_1B41"  # 가축(도축)통계（한우 子集需按 CLASS 列过滤）
_KOSIS_DATE_KW = ["PRD_DE", "PRD_DE_T", "TIME", "DATE", "PRD"]
_KOSIS_HEAD_KW = ["DATA_VALUE", "DT_VAL", "VALUE", "DT"]
_KOSIS_CAT_KW = ["C1_COL", "C1", "CLASS1", "ITM_NM"]
_KOSIS_GRADE_KW = ["C2_COL", "C2", "CLASS2"]


def _normalize_period_kosis(prd: object) -> str | None:
    """KOSIS PRD_DE 形如 '2023' / '2023-01' -> ISO 日期(取年初/月初)。"""
    if prd is None:
        return None
    s = str(prd).strip()
    m = re.match(r"^(\d{4})(?:-(\d{1,2}))?", s)
    if not m:
        return None
    y = m.group(1)
    mo = m.group(2) or "01"
    return f"{y}-{int(mo):02d}-01"


async def fetch_korea_hanwoo_kosis(source_db_path: str) -> tuple[int, int, int]:
    """GATED 韩国本土源抓取：KOSIS OpenAPI（한우 도축두수/시세）。

    触发：设 ``KOSIS_API_KEY``（kosis.kr/openapi 免费申请，자동승인）。
    表 ID 与行过滤可配：``KOSIS_HANWOO_TBL_ID``（默认 DT_1B41）、
    ``KOSIS_HANWOO_FILTER``（JSON，如 '{"C1_COL":"한우"}'）、``KOSIS_HANWOO_PRD_SE``（默认 Y）。
    未配置 key 或请求失败 -> 干净返回 (0,0,0)/(0,0,1)，由 fetch_korea 判为 GATED，不臆造。
    """
    try:
        from backend.src.apps.crawler.cattle_global.infrastructure.shared.config import (
            get_api_key,
            get_yfinance_proxy,
        )

        api_key = get_api_key("korea")
    except Exception as exc:  # noqa: BLE001
        logger.info("Korea KOSIS: 未配置 KOSIS_API_KEY，跳过(干净 GATED): %s", exc)
        return 0, 0, 0

    tbl_id = os.environ.get("KOSIS_HANWOO_TBL_ID", _KOSIS_DEFAULT_TBL_ID).strip()
    prd_se = os.environ.get("KOSIS_HANWOO_PRD_SE", "Y").strip()
    row_filter: dict = {}
    flt_raw = os.environ.get("KOSIS_HANWOO_FILTER", "").strip()
    if flt_raw:
        try:
            row_filter = json.loads(flt_raw)
        except Exception:  # noqa: BLE001
            logger.warning("Korea KOSIS: KOSIS_HANWOO_FILTER 解析失败，忽略过滤")

    params = {
        "method": "getList",
        "apiKey": api_key,
        "format": "json",
        "orgId": _KOSIS_ORG_ID,
        "tblId": tbl_id,
        "prdSe": prd_se,
    }
    url = f"{_KOSIS_BASE}?{urlencode(params)}"

    import aiohttp

    proxy = get_yfinance_proxy()
    try:
        async with guarded_session(timeout=aiohttp.ClientTimeout(total=60)) as session:
            async with request_fallback(
                session, "GET", url, proxy_url=proxy, headers={"User-Agent": "Mozilla/5.0"}
            ) as resp:
                text = await resp.text()
    except Exception as exc:  # noqa: BLE001
        logger.warning("Korea KOSIS: 请求失败: %s", exc)
        return 0, 0, 1

    try:
        payload = json.loads(text)
    except Exception:  # noqa: BLE001
        logger.warning("Korea KOSIS: 响应非 JSON: %s", text[:200])
        return 0, 0, 1

    if isinstance(payload, dict) and payload.get("err"):
        logger.warning("Korea KOSIS: API 错误 err=%s msg=%s", payload.get("err"), payload.get("errMsg"))
        return 0, 0, 1
    if not isinstance(payload, list):
        logger.warning("Korea KOSIS: 非预期响应类型 %s", type(payload).__name__)
        return 0, 0, 1

    def _pick(row: dict, kws: list[str]) -> object | None:
        for k in kws:
            if k in row and row[k] not in (None, ""):
                return row[k]
        return None

    inserted = skipped = errors = 0
    conn = sqlite3.connect(source_db_path)
    try:
        conn.execute(_KOREA_HANWOO_DDL)
        conn.commit()
        for row in payload:
            if row_filter and not all(str(row.get(k, "")).strip() == str(v).strip() for k, v in row_filter.items()):
                continue
            date_str = _normalize_period_kosis(_pick(row, _KOSIS_DATE_KW))
            if not date_str:
                continue
            head = _to_float(_pick(row, _KOSIS_HEAD_KW))
            if head is None or head <= 0:
                continue
            category = (str(_pick(row, _KOSIS_CAT_KW) or "")).strip()
            grade = (str(_pick(row, _KOSIS_GRADE_KW) or "")).strip()
            try:
                conn.execute(
                    "INSERT INTO korea_hanwoo "
                    "(date, category, grade, head_count, price_krw_per_kg, "
                    "carcass_weight_kg, source) "
                    "VALUES (?, ?, ?, ?, ?, ?, ?) "
                    "ON CONFLICT(date, category, grade, source) DO UPDATE SET "
                    "head_count=excluded.head_count, "
                    "price_krw_per_kg=excluded.price_krw_per_kg, "
                    "carcass_weight_kg=excluded.carcass_weight_kg, "
                    "inserted_at=datetime('now')",
                    (date_str, category, grade, int(head), None, None, "KOSIS"),
                )
                inserted += 1
            except sqlite3.IntegrityError:
                skipped += 1
            except Exception as exc:  # noqa: BLE001
                logger.debug("Korea KOSIS insert error: %s", exc)
                errors += 1
        conn.commit()
    finally:
        conn.close()

    logger.info(
        "Korea KOSIS 完成: total=%d inserted=%d skipped=%d errors=%d (source='KOSIS')",
        len(payload),
        inserted,
        skipped,
        errors,
    )
    return inserted, skipped, errors


async def fetch_korea(source_db_path: str, full_refresh: bool = False) -> dict[str, int]:
    """从韩国公开数据源拉取牛产业数据（GATED 本土源 + Comtrade 进口）。

    2026-09-08 重构：补齐「能获得到才纳入」的 gated 脚手架——
    - 本土源(KOSIS/KAMIS/KAPE)经 KOREA_KREI_DATA_URL/DIR 本地文件触发，缺省干净跳过；
    - 进口走 UN Comtrade 规范路径（真实）；
    - 成功判定统一走 evaluate_fetch_success，修复旧版缺失 success 字段的问题。
    """
    from backend.src.apps.crawler.cattle_global.infrastructure.base_collector import (
        evaluate_fetch_success,
    )
    from backend.src.apps.crawler.cattle_global.infrastructure.shared.config import _load_env

    _load_env()

    # ── GATED 判定：本土源(KOSIS OpenAPI / KAMIS/KAPE 本地文件)是否已配置 ──
    _kr_url = os.environ.get("KOREA_KREI_DATA_URL", "").strip()
    _kr_dir = os.environ.get("KOREA_KREI_DATA_DIR", "").strip()
    _kosis_configured = bool(os.environ.get("KOSIS_API_KEY", "").strip())
    _domestic_configured = bool(_kr_url or (_kr_dir and os.path.isdir(_kr_dir)) or _kosis_configured)

    db_path = Path(source_db_path)
    db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(db_path))
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA synchronous=OFF")
    conn.execute("PRAGMA foreign_keys=ON")

    total_inserted, total_skipped, total_errors = 0, 0, 0
    is_first_fetch = False

    try:
        conn.execute(_KOREA_HANWOO_DDL)
        conn.execute(_KOREA_IMPORTS_DDL)
        conn.commit()
        try:
            is_first_fetch = not (
                conn.execute("SELECT EXISTS(SELECT 1 FROM korea_hanwoo LIMIT 1)").fetchone()[0]
                or conn.execute("SELECT EXISTS(SELECT 1 FROM korea_imports LIMIT 1)").fetchone()[0]
            )
        except Exception:
            is_first_fetch = False

        # ── 增量检查：12 小时内已获取则整体跳过 ──
        if not full_refresh:
            try:
                if should_skip_api_call(conn, "korea_krei", min_interval_hours=12):
                    logger.info("Korea KREI: skipped due to recent fetch (< 12h)")
                    return {"inserted": 0, "skipped": 1, "errors": 0, "success": True, "error_message": None}
            except Exception as exc:
                logger.debug("Korea KREI: should_skip_api_call error, fallback to full fetch: %s", exc)

        # ── GATED 本土源（KOSIS OpenAPI 优先 / KAMIS/KAPE 本地文件降级）──
        try:
            # 1) KOSIS OpenAPI（真实源，需 KOSIS_API_KEY）
            if _kosis_configured:
                k_ins, k_skp, k_err = await fetch_korea_hanwoo_kosis(str(db_path))
                total_inserted += k_ins
                total_skipped += k_skp
                # KOSIS 为 gated 源：鉴权/网络错误不计入致命 errors，避免误判整国 fetch 失败
                if k_err:
                    logger.warning("Korea KOSIS: %d 错误（gated，不计入致命 errors）", k_err)
            # 2) 本地 CSV/XLSX 文件（降级/补充，KOREA_KREI_DATA_URL/DIR）
            h_ins, h_skp, h_err = await fetch_korea_hanwoo_local(str(db_path))
            total_inserted += h_ins
            total_skipped += h_skp
            total_errors += h_err
            if (k_ins + h_ins) > 0:
                # 单源保证：真实本土源入库后清除非本源行，避免混合口径
                try:
                    conn.execute(
                        "DELETE FROM korea_hanwoo WHERE source NOT IN (?, ?)",
                        ("KREI/KOSIS", "KOSIS"),
                    )
                    conn.commit()
                except Exception as exc:  # noqa: BLE001
                    logger.debug("Korea KREI: purge non-source rows failed: %s", exc)
        except Exception as exc:  # noqa: BLE001
            logger.debug("Korea KREI: local hanwoo fetch error: %s", exc)

        # ── UN Comtrade 进口数据（规范路径，与墨/巴一致）──
        if _COMTRADE_SNAPSHOT_ENABLED:
            from backend.src.shared.core.config import settings as _settings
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

    # ── GATED 干净跳过：本土源未配置 + 真实写入为 0 + 无错误 ──
    # 此时不应触发 evaluate_fetch_success 的 SILENT-ZERO-GUARD（首次抓取 0 行会被判失败），
    # 而应以 success=True 干净跳过，避免污染 fetch-all 健康检查。
    if not _domestic_configured and total_inserted == 0 and total_errors == 0:
        return {
            "inserted": 0,
            "skipped": total_skipped,
            "errors": 0,
            "success": True,
            "error_message": (
                "GATED: 韩国本土源未配置 KOREA_KREI_DATA_URL/DIR；Comtrade 无新增"
                "（干净跳过，不污染 fetch-all）。配置官方 KOSIS/KAMIS/KAPE 数据后自动生效。"
            ),
        }

    if total_inserted == 0 and total_errors == 0:
        logger.warning(
            "Korea KREI: 本土源(KOSIS/KAMIS/KAPE)返回 0 行——korea_hanwoo 未被更新（未配置 "
            "KOREA_KREI_DATA_URL/DIR 或官方源不可达）。进口数据可能已正常更新。"
        )
    success, helper_msg = evaluate_fetch_success(
        inserted=total_inserted,
        skipped=total_skipped,
        errors=total_errors,
        full_refresh=full_refresh,
        is_first_fetch=is_first_fetch,
        source_name="korea_krei",
    )
    msg = None if success else "本土源未配置 + Comtrade 无记录（如实 0 行，不臆造）"
    return {
        "inserted": total_inserted,
        "skipped": total_skipped,
        "errors": total_errors,
        "success": success,
        "error_message": msg or helper_msg,
    }
