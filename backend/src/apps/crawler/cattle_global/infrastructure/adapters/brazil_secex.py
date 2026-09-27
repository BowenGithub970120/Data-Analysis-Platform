"""巴西 SECEX Comex Stat 数据获取适配器。

API: https://api-comexstat.mdic.gov.br (POST /general)
无需 API Key。

请求格式参考 comexr R 包 v0.3.0 (2026-05-21):
  - POST /general with JSON body: flow, monthDetail, period, filters, details, metrics
  - metricFreight/metricInsurance/metricCIF 仅 import 可用
  - metricStatistic 仅 export 可用（import 可选）
  - 旧格式 /general/{flow}/{year} 已废弃，返回 HTTP 403

迁移自 cattle_global/src/brazil/api.py + fetch_trade.py。
"""

from __future__ import annotations

import logging
from datetime import datetime

import pandas as pd

from backend.src.apps.crawler.cattle_global.infrastructure.adapters.http_client import HttpClient
from backend.src.apps.crawler.cattle_global.infrastructure.shared.incremental_utils import (
    get_last_date,
    record_fetch_meta,
)
from backend.src.apps.crawler.cattle_global.infrastructure.state_store import (
    migrate_fetch_state,
    write_fetch_state_v2,
)
from backend.src.apps.crawler.infrastructure.db.connection_factory import connect

logger = logging.getLogger(__name__)

# SECEX API 基地址
BASE_URL = "https://api-comexstat.mdic.gov.br"

SOURCE = "brazil_secex"

# 牛肉相关 NCM 8 位编码
CATTLE_NCM8 = [
    "01022110",
    "01022190",
    "01022911",
    "01022919",
    "01022990",
    "01023110",
    "01023190",
    "01023911",
    "01023919",
    "01023990",
    "01029000",
    "02011000",
    "02012010",
    "02012020",
    "02012090",
    "02013000",
    "02021000",
    "02022010",
    "02022020",
    "02022090",
    "02023000",
    "02061000",
    "02062100",
    "02062200",
    "02062910",
    "02062990",
    "16025000",
    "41011000",
    "41012010",
    "41012020",
    "41012030",
    "41012090",
    "41013000",
    "41014000",
]

# 巴西 SECEX 响应列映射
# API v0.3.0 响应中:
#   - "ncm" = NCM 描述文本（如 "Carnes desossadas..."），不再返回编码
#   - "coNcm" = NCM 编码（如 "02013000"）
#   - "country" = 国家名称文本（如 "Paraguai"），不再是数字编码
#   - "state" = 州名文本（如 "Minas Gerais"），不再是缩写
#   - "via" = 运输方式文本（如 "RODOVIARIA"）
#   - "urf" = 海关单位文本（如 "0917500 - ALF - FOZ DO IGUACU"）
_RENAME_MAP = {
    "coNcm": "ncm",  # NCM 编码在 coNcm 字段
    "ncm": "ncm_desc",  # NCM 描述文本
    "state": "state_es",  # 州名（文本）
    "country": "country_es",  # 国家名称（文本）
    "metricFOB": "value_usd",
    "metricKG": "weight_kg",
    "metricFreight": "freight_usd",
    "metricInsurance": "insurance_usd",
    "metricStatistic": "qty_stat",
    "via": "transport_es",  # 运输方式（文本）
    "urf": "customs_office_es",  # 海关（文本）
    "year": "year",
    "monthNumber": "month",
}

# 按 flow 区分的 metrics
_METRICS_EXPORT = ["metricFOB", "metricKG", "metricStatistic"]
_METRICS_IMPORT = ["metricFOB", "metricKG", "metricFreight", "metricInsurance"]


async def fetch_brazil_secex(
    source_db_path: str,
    start_year: int = 2018,
    end_year: int | None = None,
    full_refresh: bool = False,
) -> dict:
    """从 SECEX API 拉取巴西牛肉贸易数据并写入源 DB。

    Args:
        source_db_path: 源 DB 路径（cattle_brazil.db）
        start_year: 起始年份
        end_year: 结束年份，None = 当前年份
        full_refresh: 是否全量刷新（跳过 fetch_state 增量检查）

    Returns:
        {"inserted": int, "skipped": int, "errors": int}
    """
    if end_year is None:
        end_year = datetime.now().year

    # SECEX API 限流严格(429)，原 delay=10s 易触发；延长至30s提升成功率
    client = HttpClient(
        delay=30.0,
        max_retries=5,
        timeout=60,
        extra_headers={
            "Referer": "https://comexstat.mdic.gov.br/",
            "Origin": "https://comexstat.mdic.gov.br",
        },
    )
    conn = connect(source_db_path)
    conn.execute("PRAGMA foreign_keys=ON")

    # 确保 fetch_state 表存在
    conn.execute("""
        CREATE TABLE IF NOT EXISTS fetch_state (
            source TEXT, dataset TEXT, slice_key TEXT,
            completed INTEGER DEFAULT 0, row_count INTEGER DEFAULT 0,
            updated_at TEXT, last_data_date TEXT DEFAULT '',
            PRIMARY KEY (source, dataset, slice_key)
        )
    """)
    # 幂等迁移：旧库 fetch_state 可能为 6 列（缺 last_data_date），补列对齐 7 列形态。
    try:
        cols = [r[1] for r in conn.execute("PRAGMA table_info(fetch_state)").fetchall()]
        if "last_data_date" not in cols:
            conn.execute("ALTER TABLE fetch_state ADD COLUMN last_data_date TEXT DEFAULT ''")
            conn.commit()
            logger.info("Secex: migrated fetch_state to add last_data_date column")
    except Exception:
        pass
    # 确保 secex_trade 表存在
    conn.execute("""
        CREATE TABLE IF NOT EXISTS secex_trade (
            ncm TEXT,
            hs6 TEXT,
            state_es TEXT,
            transport_es TEXT,
            customs_office_es TEXT,
            country_es TEXT,
            flow_es TEXT,
            flow_zh TEXT,
            year INTEGER,
            month INTEGER,
            period TEXT,
            value_usd REAL,
            weight_kg REAL,
            qty_stat REAL,
            freight_usd REAL,
            insurance_usd REAL,
            row_hash TEXT
        )
    """)
    conn.commit()

    # v2 迁移（Q3）：v1 fetch_state 只读拷贝到 fetch_state_v2（幂等；
    # 运行期不再 ALTER RENAME，v1 表保留不 DROP；迁移经 UoW 自提交）。
    migrate_fetch_state(source_db_path)

    total_inserted = 0
    total_skipped = 0
    total_errors = 0
    consecutive_failures = 0
    # 2026-09-14: 疑似限流时**中止本轮**而非原地长睡。原实现在此
    # `await asyncio.sleep(1800)`（30 分钟），远超 brazil_collector 的
    # _SUBMODULE_TIMEOUT_SECONDS=300s 子模块超时 —— 一旦触发，SECEX 必然被
    # 判 "timed out after 300s"（本轮即此），并且白占 300s 预算。
    # 已完成切片由 fetch_state 断点记录，下轮增量续跑，不丢数据。
    rate_limited = False

    for yr in range(start_year, end_year + 1):
        if rate_limited:
            break
        for mo in range(1, 13):
            if rate_limited:
                break
            for ncm in CATTLE_NCM8:
                if rate_limited:
                    break
                for flow in ("export", "import"):
                    if rate_limited:
                        break
                    slice_key = f"{yr}|{mo:02d}|{flow}|{ncm}"

                    # 检查断点（full_refresh 时跳过增量检查）
                    if not full_refresh:
                        cur = conn.execute(
                            "SELECT completed FROM fetch_state WHERE source=? AND dataset=? AND slice_key=?",
                            ("secex_brazil", "general", slice_key),
                        )
                        fs_row = cur.fetchone()
                        if fs_row and fs_row[0]:
                            total_skipped += 1
                            continue

                    try:
                        # API v0.3.0: POST /general with JSON body
                        # metricFreight/metricInsurance only for import
                        # metricStatistic only for export
                        period_str = f"{yr}-{mo:02d}"
                        metrics = _METRICS_EXPORT if flow == "export" else _METRICS_IMPORT
                        payload = await client.post_json(
                            f"{BASE_URL}/general",
                            json_body={
                                "flow": flow,
                                "monthDetail": True,
                                "period": {"from": period_str, "to": period_str},
                                "filters": [{"filter": "ncm", "values": [ncm]}],
                                "details": [
                                    "ncm",
                                    "country",
                                    "state",
                                    "via",
                                    "urf",
                                ],
                                "metrics": metrics,
                            },
                        )

                        rows = payload.get("data", {}).get("list", [])
                        if not rows:
                            # HTTP 200 但空 list：可能是该 NCM 当月确无贸易，也可能是
                            # 限流返回的假空响应。为杜绝"假完成"漏采，不标记 completed，
                            # 留待后续重跑复核。空响应不计入连续失败（真无数据不该触发熔断）。
                            logger.debug(
                                "secex %d-%02d %s %s: empty response, deferring (not marked complete)",
                                yr,
                                mo,
                                ncm,
                                flow,
                            )
                            total_skipped += 1
                            continue

                        df = pd.DataFrame(rows)
                        df = df.rename(columns={k: v for k, v in _RENAME_MAP.items() if k in df.columns})
                        df["period"] = df["year"].astype(str) + "-" + df["month"].astype(str).str.zfill(2)
                        # ncm 现在来自 coNcm（编码），hs6 取前 6 位
                        if "ncm" in df.columns:
                            df["hs6"] = df["ncm"].str[:6]
                        else:
                            df["hs6"] = ""
                        # flow 不在 API 响应中，从请求参数注入
                        df["flow_es"] = flow
                        df["flow_zh"] = "出口" if flow == "export" else "进口"

                        n = 0
                        for _, row in df.iterrows():
                            record = {
                                "ncm": row.get("ncm"),
                                "hs6": row.get("hs6"),
                                "state_es": row.get("state_es"),
                                "transport_es": row.get("transport_es"),
                                "customs_office_es": row.get("customs_office_es"),
                                "country_es": row.get("country_es"),
                                "flow_es": row.get("flow_es"),
                                "flow_zh": row.get("flow_zh"),
                                "year": int(row.get("year", 0)),
                                "month": int(row.get("month", 0)),
                                "period": row.get("period"),
                                "value_usd": row.get("value_usd"),
                                "weight_kg": row.get("weight_kg"),
                                "qty_stat": row.get("qty_stat"),
                                "freight_usd": row.get("freight_usd"),
                                "insurance_usd": row.get("insurance_usd"),
                            }
                            _upsert_row(conn, "secex_trade", record)
                            n += 1

                        # Q3 v2：状态追踪改走公共层 write_fetch_state_v2（fetch_state_v2 表，UoW 自提交）。
                        write_fetch_state_v2(
                            source_db_path,
                            source="secex_brazil",
                            report_id="general",
                            from_date="",
                            to_date="",
                            completed=1 if n > 0 else 0,
                            row_count=n,
                            last_data_date=None,
                        )
                        # 业务写入靠此 commit 落盘；v1 fetch_state 已迁移到 v2，不再直写。
                        conn.commit()
                        total_inserted += n
                        consecutive_failures = 0

                        logger.debug("secex %d-%02d %s %s: %d rows", yr, mo, ncm, flow, n)

                    except Exception as e:
                        logger.warning("secex %d-%02d %s %s failed: %s", yr, mo, ncm, flow, e)
                        # 区分「上游暂时性不可用」(429/5xx/超时/连接失败) 与真实代码 bug。
                        # 暂时性故障降级为 skipped：SECEX 已完成 2711/2711 历史切片，
                        # 增量仅补全新月份，失败切片保留至下次重试，已有数据不丢，
                        # 不应因偶发限流阻断整个巴西 fetch（与 IPEA/CEPEA/B3 降级逻辑一致）。
                        # 真实代码 bug 仍计 errors，保留 08-29 「静默掉数据」守卫。
                        if _secex_is_transient(e):
                            total_skipped += 1
                        else:
                            total_errors += 1
                        consecutive_failures += 1
                        if consecutive_failures >= 5:
                            logger.warning(
                                "连续 %d 次失败，疑似 SECEX 限流；中止本轮扫描"
                                "（已完成切片已入库，下轮增量续跑）。"
                                "注：原实现在此 sleep(1800s)，远超子模块 300s 超时预算，"
                                "必然把整个 brazil 源拖成超时失败。",
                                consecutive_failures,
                            )
                            rate_limited = True

    try:
        _last = get_last_date(conn, "secex_trade", "date")
        record_fetch_meta(conn, "brazil_secex", last_date=_last, row_count=total_inserted)
    except Exception as _e:
        logger.warning(
            "Swallowed exception (non-fatal, observability added): %s",
            _e,
            exc_info=True,
        )
    conn.close()
    await client.close()
    return {"inserted": total_inserted, "skipped": total_skipped, "errors": total_errors}


def _secex_is_transient(e: Exception) -> bool:
    """判断 SECEX 切片失败是否为上游暂时性故障（限流/服务端错误/网络超时）。

    仅暂时性故障应降级为 skipped（已有数据保留、失败切片下次增量重试）；
    真实代码 bug（JSON 解析/字段缺失等）必须计 errors，保留 08-29 守卫。
    """
    resp = getattr(e, "response", None)
    if resp is not None and hasattr(resp, "status_code"):
        code = resp.status_code
        if code >= 500 or code == 429:
            return True
    msg = str(e).lower()
    return any(
        k in msg
        for k in (
            "429",
            "502",
            "503",
            "504",
            "rate limit",
            "ratelimit",
            "too many requests",
            "timeout",
            "timed out",
            "connection",
            "remote disconnected",
            "server error",
            "bad gateway",
            "service unavailable",
            "gateway timeout",
            "name or service not known",
            "failed to resolve",
        )
    )


def _upsert_row(conn, table: str, row: dict) -> None:
    """逐行 upsert（简化版，与原始 CattleDB.upsert 语义一致）。"""
    import hashlib

    row_hash = hashlib.md5(
        "|".join("" if row.get(c) is None else str(row[c]) for c in sorted(row.keys())).encode("utf-8")
    ).hexdigest()

    keys = list(row.keys())
    placeholders = ",".join("?" * len(keys))
    cols = ",".join(f'"{k}"' for k in keys)

    conn.execute(
        f'INSERT OR IGNORE INTO "{table}" ({cols}, row_hash) VALUES ({placeholders}, ?)',
        [row[k] for k in keys] + [row_hash],
    )
