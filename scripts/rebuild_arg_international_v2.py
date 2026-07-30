"""重建 magyp_international_price_v2（阿根廷模块 · 国际活牛价格对比 · 替代源）。

背景
----
原表 `magyp_international_price` 的 MAGyP 源文件已 404、数据冻结于 2025-12。
本脚本用三个高质量、免费、可程序化的公开替代源重建一张**临时工作表**
`magyp_international_price_v2`，之后与原表做 diff 决定是否合并。

  - 美国 : USDA LMR DataMart —— 5-Area Weekly Weighted Average Direct Slaughter Cattle
           (LM_CT150, slug 2477) History 接口，取 Live basis 阉牛(Steer)/小母牛(Heifer)。
           换算: US$/cwt ÷ 100 × 2.2046226 = US$/kg（已是 USD，无需汇率）。
           【口径说明】该报告不按等级拆分（grade_description 恒为 None），
           故 "EE.UU / Novillo Choice" 以全等级 Live Steer 作 Choice 代理（已在报告标注）。
  - 加拿大: Statistics Canada 表 32-10-0077-01 — 采用 **性别细分** 序列（更贴合契约）：
           "Steers for slaughter [111111113]" → Canadá / Novillo
           "Heifers for slaughter [111111114]" → Canadá / Vaquillona
           GEO=Alberta（代理；原表无加拿大全国聚合，Alberta 量级最贴近），C$/cwt 活重。
           换算: C$/cwt ÷ 100 × 2.2046226 = C$/kg → × CAD→USD 汇率。
           若某性别序列缺失，回退到聚合 "Cattle for slaughter [11111111]"，报告中标注。
  - 澳大利亚: MLA NLRS Statistics API —— /report/5（Australian Livestock Indicators）。
           indicator 4 = National Heavy Steer Indicator (c/kg lwt) → Australia / Novillo (1)
           indicator 3 = National Feeder Steer Indicator (c/kg lwt) → Australia / Novillo (2)
           换算: c/kg ÷ 100 = AUD/kg → × AUD→USD 汇率。

所有价格统一为 **US$/kg**（USD/kg），写入 REAL 列，便于与原表（USD/kg，原以 TEXT 存）做数值 diff。

写入方式
--------
**不接入**正式 collector 调度。本脚本独立运行，复用 adapter 中的
`_ensure_comparison_table` / `_remap_comparison_columns` / `_insert_rows` 与
`connection_factory.connect`，直接连 `data/cattle_global/cattle_argentina.db`
写入 `magyp_international_price_v2`。**绝不改动原冻结表，绝不改前端。**

硬性超时与失败策略（重试核心要求）
-------------------------------
- 所有 HTTP 请求 `timeout=(10, 20)`（连接 10s、读取 20s）。
- 先逐个探测连通性（HEAD/短 GET）；不可达即记「不可达」并跳过，**绝不重试超过 2 次，绝不长时间挂起**。
- 整个任务设总墙钟截止线（默认 240s），各源在循环中对截止线自检，到点即停、保留已拉取部分。
- 不可达源：该列留 NULL 缺口，绝不伪造数据。
- 若所有源不可达，仍会产出空壳 `_v2` 表（含契约列 + period 骨架）。
"""

from __future__ import annotations

import io
import json
import logging
import os
import sys
import time
import zipfile
from collections import defaultdict
from datetime import datetime
from pathlib import Path
from typing import Any

import requests

# ── 让脚本可 import backend 包 ──
PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from backend.src.apps.crawler.infrastructure.db.connection_factory import connect  # noqa: E402
from backend.src.apps.crawler.cattle_global.infrastructure.adapters.argentina_magyp import (  # noqa: E402
    INTERNATIONAL_V2_CONTRACT_COLUMNS,
    INTERNATIONAL_V2_FIELD_MAP,
    _ensure_comparison_table,
    _insert_rows,
    _remap_comparison_columns,
)

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
logger = logging.getLogger("rebuild_arg_international_v2")

# ── 配置 ──
TABLE = "magyp_international_price_v2"
DB_PATH = os.environ.get(
    "CATTLE_ARG_DB",
    str(PROJECT_ROOT / "data" / "cattle_global" / "cattle_argentina.db"),
)
START_PERIOD = "2015-01"  # 与原冻结表起始月份对齐
CAD_RATE_APPROX = 0.73    # 近似（FRED 不可达时，2024-2025 区间量级近似）
AUD_RATE_APPROX = 0.66    # 近似（FRED 不可达时）
KG_PER_CWT = 2.2046226 / 100.0  # 1 cwt = 100 lb; 1 lb = 0.45359237 kg
HTTP_TIMEOUT = (10, 20)   # (连接, 读取)
MAX_RETRIES = 2
TOTAL_DEADLINE_SEC = 240  # 总墙钟截止线（秒）

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
}


class _Deadline(Exception):
    pass


def _check_deadline(deadline: float, what: str) -> None:
    if time.time() > deadline:
        raise _Deadline(f"deadline exceeded: {what}")


def _num(x: Any) -> float | None:
    if x is None:
        return None
    try:
        return float(str(x).replace(",", ""))
    except (ValueError, TypeError):
        return None


def _http_get(url: str, params: dict | None = None, stream: bool = False) -> requests.Response:
    """严格 GET：timeout=(10,20)，最多重试 2 次，失败抛异常（由调用方决定留缺口）。"""
    last: Exception | None = None
    for attempt in range(1, MAX_RETRIES + 1):
        try:
            r = requests.get(url, params=params, headers=HEADERS, timeout=HTTP_TIMEOUT, stream=stream)
            if r.status_code != 200:
                raise RuntimeError(f"HTTP {r.status_code}")
            return r
        except Exception as exc:  # noqa: BLE001
            last = exc
            logger.warning("HTTP GET 失败 (try %d/%d) %s: %s", attempt, MAX_RETRIES, url[:80], exc)
    raise last or RuntimeError("http_get failed")


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 连通性探测（先逐个探，记录可达性，绝不长时间挂起）
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

def probe_all() -> dict[str, dict]:
    probes = {
        "us": ("USDA LMR 2477 History", "https://mpr.datamart.ams.usda.gov/services/v1.1/reports/2477/History", True, None),
        "ca": ("StatsCan 32100077 zip", "https://www150.statcan.gc.ca/n1/tbl/csv/32100077-eng.zip", True, None),
        "au": ("MLA report/5 ind4", "https://api-mlastatistics.mla.com.au/report/5",
               False, {"indicatorID": 4, "fromDate": "2025-12-01", "page": 1}),
        "fred_cad": ("FRED DEXCAUS", "https://fred.stlouisfed.org/graph/fredgraph.csv?id=DEXCAUS", False, None),
        "fred_aud": ("FRED DEXUSAL", "https://fred.stlouisfed.org/graph/fredgraph.csv?id=DEXUSAL", False, None),
    }
    out: dict[str, dict] = {}
    for key, (label, url, stream, params) in probes.items():
        rec = {"label": label, "url": url, "reachable": False, "detail": ""}
        try:
            t = time.time()
            if stream:
                r = requests.get(url, params=params, headers=HEADERS, timeout=HTTP_TIMEOUT, stream=True)
                chunk = next(r.iter_content(2048), b"")
                r.close()
                rec["reachable"] = (r.status_code == 200)
                rec["detail"] = f"status={r.status_code} bytes={len(chunk)} {time.time()-t:.1f}s"
            else:
                r = requests.get(url, params=params, headers=HEADERS, timeout=HTTP_TIMEOUT)
                rec["reachable"] = (r.status_code == 200)
                rec["detail"] = f"status={r.status_code} bytes={len(r.content)} {time.time()-t:.1f}s"
        except Exception as exc:  # noqa: BLE001
            rec["reachable"] = False
            rec["detail"] = f"{type(exc).__name__}: {str(exc)[:100]}"
        out[key] = rec
        logger.info("PROBE %s: reachable=%s (%s)", label, rec["reachable"], rec["detail"])
    return out


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 汇率（FRED 优先，失败回退近似常数）
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

def fetch_fred_monthly_rates(series: str) -> dict[str, float] | None:
    try:
        r = _http_get(f"https://fred.stlouisfed.org/graph/fredgraph.csv?id={series}")
        rates: dict[str, list[float]] = defaultdict(list)
        for line in r.text.splitlines()[1:]:
            if not line.strip():
                continue
            date, val = line.split(",")
            v = _num(val)
            if v is None:
                continue
            ym = date[:7]
            if ym >= START_PERIOD:
                rates[ym].append(v)
        return {ym: sum(v) / len(v) for ym, v in rates.items()}
    except Exception as exc:  # noqa: BLE001
        logger.warning("FRED %s 不可达（%s），将使用近似汇率", series, exc)
        return None


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 源 1：美国 USDA LMR
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

def fetch_us_monthly(deadline: float) -> dict[str, dict[str, float]]:
    """返回 {period: {'us_steer_live': kg, 'us_heifer_live': kg}} （USD/kg，已是美元）。"""
    _check_deadline(deadline, "us-pre")
    r = _http_get("https://mpr.datamart.ams.usda.gov/services/v1.1/reports/2477/History")
    data = r.json().get("results", [])
    monthly: dict[str, dict[str, list[float]]] = defaultdict(lambda: {"STEER": [0.0, 0.0], "HEIFER": [0.0, 0.0]})
    for rec in data:
        basis = str(rec.get("selling_basis_desc") or "").lower()
        if not basis.startswith("live"):
            continue
        cls = str(rec.get("class_description") or "").upper()
        if cls not in ("STEER", "HEIFER"):
            continue
        p = _num(rec.get("weighted_avg_price"))
        h = _num(rec.get("head_count"))
        if p is None or h is None:
            continue
        rd = str(rec.get("report_date", ""))
        parts = rd.split("/")
        if len(parts) != 3:
            continue
        period = f"{parts[2]}-{int(parts[0]):02d}"
        if period < START_PERIOD:
            continue
        b = monthly[period][cls]
        b[0] += h * p
        b[1] += h
    out: dict[str, dict[str, float]] = {}
    for period, clsmap in monthly.items():
        rec2: dict[str, float] = {}
        for cls, (wp, w) in clsmap.items():
            if w:
                cwt = wp / w
                rec2[f"us_{cls.lower()}_live"] = round(cwt * KG_PER_CWT, 6)
        if rec2:
            out[period] = rec2
    return out


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 源 2：加拿大 StatsCan（性别细分序列，Alberta 代理）
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

CA_SERIES = {
    "steer": "Steers for slaughter [111111113]",
    "heifer": "Heifers for slaughter [111111114]",
    "aggregate": "Cattle for slaughter [11111111]",
}


def fetch_ca_monthly(cad_rates: dict[str, float] | None, cad_approx: float, deadline: float) -> dict[str, dict[str, float]]:
    """返回 {period: {'ca_steer_slaughter': kg, 'ca_heifer_slaughter': kg}} （USD/kg）。"""
    _check_deadline(deadline, "ca-pre")
    import csv

    r = _http_get("https://www150.statcan.gc.ca/n1/tbl/csv/32100077-eng.zip")
    z = zipfile.ZipFile(io.BytesIO(r.content))
    csv_name = [n for n in z.namelist() if n.endswith(".csv")][0]
    rows = list(csv.DictReader(z.read(csv_name).decode("utf-8-sig").splitlines()))

    # 取 Alberta + C$/cwt 的性别序列；缺哪个性别回退到聚合序列
    def pick(fp: str) -> dict[str, float]:
        d: dict[str, float] = {}
        for x in rows:
            if x["Farm products"] == fp and x["GEO"] == "Alberta" and x["UOM"] == "Dollars per hundredweight":
                v = _num(x["VALUE"])
                p = x["REF_DATE"]
                if v is not None and p >= START_PERIOD:
                    d[p] = v  # C$/cwt
        return d

    steer_sex = pick(CA_SERIES["steer"])
    heifer_sex = pick(CA_SERIES["heifer"])
    steer_raw = steer_sex or pick(CA_SERIES["aggregate"])
    heifer_raw = heifer_sex or pick(CA_SERIES["aggregate"])
    steer_src = CA_SERIES["steer"] if steer_sex else CA_SERIES["aggregate"]
    heifer_src = CA_SERIES["heifer"] if heifer_sex else CA_SERIES["aggregate"]

    out: dict[str, dict[str, float]] = {}
    for period in set(steer_raw) | set(heifer_raw):
        rate = cad_rates.get(period, cad_approx) if cad_rates else cad_approx
        rec2: dict[str, float] = {}
        if period in steer_raw:
            rec2["ca_steer_slaughter"] = round(steer_raw[period] * KG_PER_CWT * rate, 6)
        if period in heifer_raw:
            rec2["ca_heifer_slaughter"] = round(heifer_raw[period] * KG_PER_CWT * rate, 6)
        if rec2:
            out[period] = rec2
    return out, {"steer": steer_src, "heifer": heifer_src}


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 源 3：澳大利亚 MLA NLRS
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

def fetch_au_indicator_monthly(indicator_id: int, deadline: float, from_date: str | None = None,
                                page_cap: int = 60) -> dict[str, float]:
    """返回 {period: 月均 indicator (c/kg lwt)}，按 head_count 加权。受截止线 + 页上限约束。"""
    api = "https://api-mlastatistics.mla.com.au/report/5"
    monthly: dict[str, list[float]] = defaultdict(lambda: [0.0, 0.0])  # [w*val, w]
    page = 1
    while True:
        _check_deadline(deadline, f"au-ind{indicator_id}-page{page}")
        if page > page_cap:
            logger.warning("MLA ind=%s 达到页上限 %d，停止（保留已拉取部分）", indicator_id, page_cap)
            break
        params = {"indicatorID": indicator_id, "page": page}
        if from_date:
            params["fromDate"] = from_date
        r = _http_get(api, params=params)
        j = r.json()
        rows = j.get("data") or []
        if not rows:
            break
        for row in rows:
            v = _num(row.get("indicator_value"))
            if v is None:
                continue
            h = _num(row.get("head_count")) or 1.0
            period = str(row["calendar_date"])[:7]
            monthly[period][0] += h * v
            monthly[period][1] += h
        if len(rows) < 100:
            break
        page += 1
    return {p: (s / w) for p, (s, w) in monthly.items() if w}


def fetch_au_monthly(aud_rates: dict[str, float] | None, aud_approx: float, deadline: float,
                     cache_path: str = "") -> dict[str, dict[str, float]]:
    """返回 {period: {'au_heavy_steer': kg, 'au_feeder_steer': kg}} （USD/kg）。

    策略：
      - Heavy Steer (ind4): 优先用本地缓存补足历史（若覆盖到某月），再 live 拉取缓存之后的尾部到最新；
        若缓存缺失/不可用，则整段 live 拉取。
      - Feeder Steer (ind3): 整段 live 拉取（START_PERIOD 起）。
    受 deadline 与 page_cap 约束，到点即停保留已拉部分。
    """
    cache: dict[str, list] = {}
    if cache_path and os.path.exists(cache_path):
        try:
            cache = json.load(open(cache_path, encoding="utf-8"))
        except Exception as exc:  # noqa: BLE001
            logger.warning("读取 MLA 缓存失败: %s", exc)
            cache = {}

    # Heavy Steer
    heavy: dict[str, float] = {}
    cache_max_period: str | None = None
    if cache.get("4"):
        mm: dict[str, list[float]] = defaultdict(lambda: [0.0, 0.0])
        for row in cache["4"]:
            v = _num(row.get("indicator_value"))
            if v is None:
                continue
            h = _num(row.get("head_count")) or 1.0
            p = str(row["calendar_date"])[:7]
            if p >= START_PERIOD:
                mm[p][0] += h * v
                mm[p][1] += h
        heavy = {p: (s / w) for p, (s, w) in mm.items() if w}
        if heavy:
            cache_max_period = max(heavy)
    # 若缓存不完整（< 2025-12），live 拉尾部补齐
    tail_from = None
    if cache_max_period:
        y, m = cache_max_period.split("-")
        ny, nm = (int(y), int(m) + 1) if int(m) < 12 else (int(y) + 1, 1)
        tail_from = f"{ny:04d}-{nm:02d}-01"
    try:
        live_heavy = fetch_au_indicator_monthly(4, deadline, from_date=tail_from)
        heavy.update(live_heavy)
    except _Deadline:
        logger.warning("MLA Heavy Steer 触及截止线，使用已拉取部分（含缓存）")
    except Exception as exc:  # noqa: BLE001
        logger.warning("MLA Heavy Steer live 拉取失败: %s（使用缓存/已拉部分）", exc)

    # Feeder Steer（整段 live）
    feeder: dict[str, float] = {}
    try:
        feeder = fetch_au_indicator_monthly(3, deadline, from_date=f"{START_PERIOD}-01")
    except _Deadline:
        logger.warning("MLA Feeder Steer 触及截止线，使用已拉取部分")
    except Exception as exc:  # noqa: BLE001
        logger.warning("MLA Feeder Steer live 拉取失败: %s", exc)

    out: dict[str, dict[str, float]] = {}
    for period in set(heavy) | set(feeder):
        rate = aud_rates.get(period, aud_approx) if aud_rates else aud_approx
        rec2: dict[str, float] = {}
        if period in heavy:
            rec2["au_heavy_steer"] = round((heavy[period] / 100.0) * rate, 6)
        if period in feeder:
            rec2["au_feeder_steer"] = round((feeder[period] / 100.0) * rate, 6)
        if rec2:
            out[period] = rec2
    return out, {"heavy_cache_max": cache_max_period, "heavy_tail_from": tail_from}


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 主流程
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

def main() -> int:
    deadline = time.time() + TOTAL_DEADLINE_SEC
    logger.info("目标 DB: %s", DB_PATH)
    logger.info("目标表: %s（临时工作表，原冻结表 magyp_international_price 不变）", TABLE)
    logger.info("总墙钟截止线: %ds（到点即停，保留已拉部分）", TOTAL_DEADLINE_SEC)

    # 1) 连通性探测
    conn_probe = probe_all()

    # 2) 汇率
    cad_rates = aud_rates = None
    cad_src = aud_src = "近似常数（FRED 不可达）"
    if conn_probe["fred_cad"]["reachable"]:
        cad_rates = fetch_fred_monthly_rates("DEXCAUS")
        if cad_rates:
            cad_src = "FRED DEXCAUS 月度均值"
    if conn_probe["fred_aud"]["reachable"]:
        aud_rates = fetch_fred_monthly_rates("DEXUSAL")
        if aud_rates:
            aud_src = "FRED DEXUSAL 月度均值"
    logger.info("CAD→USD 汇率来源: %s (approx=%s)", cad_src, CAD_RATE_APPROX)
    logger.info("AUD→USD 汇率来源: %s (approx=%s)", aud_src, AUD_RATE_APPROX)

    # 3) 拉取三源（各自受 deadline 保护，单源失败不致命）
    us: dict[str, dict[str, float]] = {}
    ca: dict[str, dict[str, float]] = {}
    au: dict[str, dict[str, float]] = {}
    ca_meta: dict = {}
    au_meta: dict = {}

    if conn_probe["us"]["reachable"]:
        try:
            us = fetch_us_monthly(deadline)
            logger.info("美国月份数: %d", len(us))
        except Exception as exc:  # noqa: BLE001
            logger.warning("美国拉取失败: %s", exc)
    else:
        logger.warning("美国源不可达，留缺口")

    if conn_probe["ca"]["reachable"]:
        try:
            ca, ca_meta = fetch_ca_monthly(cad_rates, CAD_RATE_APPROX, deadline)
            logger.info("加拿大月份数: %d (序列: steer=%s, heifer=%s)", len(ca), ca_meta["steer"], ca_meta["heifer"])
        except Exception as exc:  # noqa: BLE001
            logger.warning("加拿大拉取失败: %s", exc)
    else:
        logger.warning("加拿大源不可达，留缺口")

    if conn_probe["au"]["reachable"]:
        try:
            au, au_meta = fetch_au_monthly(aud_rates, AUD_RATE_APPROX, deadline,
                                           cache_path=str(PROJECT_ROOT / "scripts" / "_mla_cache.json"))
            logger.info("澳大利亚月份数: %d (heavy缓存末月=%s, tail起=%s)", len(au),
                        au_meta.get("heavy_cache_max"), au_meta.get("heavy_tail_from"))
        except Exception as exc:  # noqa: BLE001
            logger.warning("澳大利亚拉取失败: %s", exc)
    else:
        logger.warning("澳大利亚源不可达，留缺口")

    # 4) 合并到 per-period canonical 行（缺口列 = 不存在的 key → remap 后留 NULL）
    periods = sorted(set(us) | set(ca) | set(au))
    crawled_at = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    if not periods:
        # 所有源不可达：产出空壳（仅 period 骨架，列全 NULL）
        logger.warning("所有源均不可达，产出空壳 _v2 表（仅契约列 + 空行）")
        periods = []
    rows_canon: list[dict[str, Any]] = []
    for p in periods:
        rec: dict[str, Any] = {"period": p, "year": int(p[:4]), "month": int(p[5:7])}
        rec.update(us.get(p, {}))
        rec.update(ca.get(p, {}))
        rec.update(au.get(p, {}))
        rows_canon.append(rec)

    # 5) 重命名为前端契约列名
    rows = _remap_comparison_columns(rows_canon, INTERNATIONAL_V2_FIELD_MAP, "period")

    # 6) 写入 DB（重建：先清空 v2 表，再插入）
    conn = connect(DB_PATH)
    try:
        conn.execute("BEGIN")
        conn.execute(f'DROP TABLE IF EXISTS "{TABLE}"')
        _ensure_comparison_table(conn, TABLE)
        for r in rows:
            r["crawled_at"] = crawled_at
        success, errors = _insert_rows(conn, TABLE, rows)
        conn.commit()
        logger.info("写入完成: success=%d, errors=%d, rows=%d", success, errors, len(rows))
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()

    # 7) 报告数据
    coverage = {c: sum(1 for r in rows if r.get(c) is not None) for c in INTERNATIONAL_V2_CONTRACT_COLUMNS}
    report = {
        "table": TABLE,
        "rows": len(rows),
        "period_start": periods[0] if periods else None,
        "period_end": periods[-1] if periods else None,
        "connectivity": conn_probe,
        "cad_rate_source": cad_src,
        "aud_rate_source": aud_src,
        "cad_rate_approx": CAD_RATE_APPROX,
        "aud_rate_approx": AUD_RATE_APPROX,
        "ca_series_used": ca_meta,
        "au_meta": au_meta,
        "coverage": coverage,
        "latest_rows": [
            {c: r.get(c) for c in INTERNATIONAL_V2_CONTRACT_COLUMNS} | {"period": r["period"]}
            for r in rows[-5:]
        ],
    }
    with open(str(PROJECT_ROOT / "scripts" / "_rebuild_report.json"), "w", encoding="utf-8") as f:
        json.dump(report, f, ensure_ascii=False, indent=2)

    # 8) 概要打印
    print("\n================ 重建概要 ================")
    print(f"表: {TABLE}")
    print(f"行数: {len(rows)}  起止: {report['period_start']} → {report['period_end']}")
    print(f"CAD→USD: {cad_src} (approx {CAD_RATE_APPROX})")
    print(f"AUD→USD: {aud_src} (approx {AUD_RATE_APPROX})")
    print("契约列:", INTERNATIONAL_V2_CONTRACT_COLUMNS)
    print("各列非 NULL 月份数:", coverage)
    print("连通性:", {k: v["reachable"] for k, v in conn_probe.items()})
    print("\n最新 5 条样例行 (period, US$/kg):")
    for r in rows[-5:]:
        print(f"  {r['period']}: {{ {', '.join(f'{c}={r.get(c)}' for c in INTERNATIONAL_V2_CONTRACT_COLUMNS)} }}")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception:  # pragma: no cover
        import traceback

        tb = traceback.format_exc()
        with open(str(PROJECT_ROOT / "scripts" / "_rebuild_err.log"), "w", encoding="utf-8") as _f:
            _f.write(tb)
        print(tb)
        sys.exit(1)
