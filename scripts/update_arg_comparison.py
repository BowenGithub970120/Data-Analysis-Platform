"""续更 magyp_mercosur_price 和 magyp_international_price（原始表，非 _v2）。

背景：原始 MAGyP 跨国对比 Excel 文件已 404，数据冻结于 2025-12。
但各国替代源均可续取，本脚本：
  1. 读取当前每表最大 period
  2. 拉取 > max_period 的新数据
  3. 逐月新增行（INSERT OR REPLACE，row_hash 去重）
  4. 绝不改动 <= max_period 的历史行

数据来源：
  - Argentina           : MAGyP 主工作簿 Precio (Kg Vivo en Dólares)  [USD/kg]
  - Brasil - SP         : cattle_brazil.db.cepea_precos boi gordo (usd_arroba/15)
  - EE.UU ×2            : USDA LMR 2477 History Live Steer/Heifer weighted avg
  - Canadá ×2           : StatsCan 32100077 Alberta Steer/Heifer C$/cwt → USD/kg
  - Australia ×2        : MLA NLRS report/5 Heavy Steer(ind4) / Feeder Steer(ind3)
  - 汇率                 : FRED DEXCAUS (CAD→USD) / DEXUSAL (AUD→USD)
  - Brasil MT/MS / UY/PY : 暂无可达源 → 留 NULL（与原冻结表一致，非新增缺口）

运行：
    python scripts/update_arg_comparison.py              # dry-run: 预览新行
    python scripts/update_arg_comparison.py --commit     # 实际写入
"""

from __future__ import annotations

import argparse
import hashlib
import io
import logging
import sqlite3
import sys
import time
import zipfile
from collections import defaultdict
from datetime import datetime
from pathlib import Path
from typing import Any

import pandas as pd
import requests

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s", datefmt="%H:%M:%S")
logger = logging.getLogger("update_arg_comparison")

# ── 路径 ──
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

ARG_DB = ROOT / "data" / "cattle_global" / "cattle_argentina.db"
BRAZIL_DB = ROOT / "data" / "cattle_global" / "cattle_brazil.db"

TABLE_M = "magyp_mercosur_price"
TABLE_I = "magyp_international_price"

# 前线契约列名（逐字匹配前端 C5/C6 图表 labelMap）
MERCOSUR_COLS = [
    "Argentina",
    "Brasil - SP (San Pablo)",
    "Brasil - MT (Rondonópolis)",
    "Brasil - MS (Três Lagoas)",
    "Uruguay",
    "Paraguay",
]

INTERNATIONAL_COLS = [
    "EE.UU / Novillo Choice",
    "EE.UU / Vaquillona Choice",
    "Canadá / Novillo",
    "Canadá / Vaquillona",
    "Australia / Novillo (1)",
    "Australia / Novillo (2)",
]

# ── 源 URL ──
MAGYP_URL = (
    "https://www.magyp.gob.ar/sitio/areas/ss_ganaderia/archivos/Planilla_indicadores_bovinos_desde_1990_MENSUAL.xlsx"
)
USDA_URL = "https://mpr.datamart.ams.usda.gov/services/v1.1/reports/2477/History"
STATSCAN_URL = "https://www150.statcan.gc.ca/n1/tbl/csv/32100077-eng.zip"
MLA_API = "https://api-mlastatistics.mla.com.au/report/5"
FRED_CAD = "https://fred.stlouisfed.org/graph/fredgraph.csv?id=DEXCAUS"
FRED_AUD = "https://fred.stlouisfed.org/graph/fredgraph.csv?id=DEXUSAL"

HTTP_TIMEOUT = (30, 120)  # 应对 FRED 等慢速 API（Cody 审查 #7）
KG_PER_CWT = 2.2046226 / 100.0  # US$/cwt → US$/kg
CAD_APPROX = 0.73  # 近似汇率（FRED 不可达时）
AUD_APPROX = 0.66

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
    )
}

# ── 表名白名单（防 SQL 注入：SQLite 不支持标识符参数化）──
_ALLOWED_TABLES = frozenset({TABLE_M, TABLE_I})


def _validate_table(table: str) -> None:
    """白名单校验表名，防止 SQL 注入（标识符无法用 ? 参数化）。"""
    if table not in _ALLOWED_TABLES:
        raise ValueError(f"Invalid table name (not whitelisted): {table!r}")


def _connect(db_path: Any) -> sqlite3.Connection:
    """打开带超时与 WAL 的连接，避免并发写入时 SQLITE_BUSY 死锁。

    与 backend connection_factory 的 WAL 设置保持一致，确保多进程/多线程
    同时访问 cattle_argentina.db 时不会无限阻塞。
    """
    conn = sqlite3.connect(str(db_path), timeout=30)
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA busy_timeout=30000")
    conn.execute("PRAGMA foreign_keys=OFF")
    return conn


def _ensure_columns(conn: sqlite3.Connection, table: str) -> None:
    """确保对比表含 run_update 写入所需的 row_hash / crawled_at 列。

    原始表若由 _ensure_table_dynamic 创建（仅含 row_hash，无 crawled_at），
    此处补齐以防 INSERT OR REPLACE 因缺列而失败。
    """
    _validate_table(table)
    existing = {r[1] for r in conn.execute(f'PRAGMA table_info("{table}")')}
    for col in ("row_hash", "crawled_at"):
        if col not in existing:
            conn.execute(f'ALTER TABLE "{table}" ADD COLUMN "{col}" TEXT')
            logger.info("补齐列 %s.%s", table, col)


# ═════════════════════════════════════════════════════════════════════════
# 工具函数
# ═════════════════════════════════════════════════════════════════════════


def _num(x: Any) -> float | None:
    if x is None:
        return None
    try:
        return float(str(x).replace(",", ""))
    except (ValueError, TypeError):
        return None


def http_get(url: str, **kwargs: Any) -> requests.Response:
    last: Exception | None = None
    for attempt in range(1, 4):
        try:
            r = requests.get(url, headers=HEADERS, timeout=HTTP_TIMEOUT, **kwargs)
            if r.status_code != 200:
                raise requests.HTTPError(f"HTTP {r.status_code}")
            return r
        except Exception as exc:
            last = exc
            logger.warning("HTTP retry %d/3: %s — %s", attempt, url[:80], exc)
            if attempt < 3:
                time.sleep(2)
    raise last or RuntimeError("http_get exhausted")


def get_max_period(conn: sqlite3.Connection, table: str) -> str:
    """返回表中最大 period，若表为空则返回 '2014-12'。"""
    _validate_table(table)
    try:
        row = conn.execute(
            f'SELECT period FROM "{table}" WHERE period IS NOT NULL ORDER BY period DESC LIMIT 1'
        ).fetchone()
        return row[0] if row else "2014-12"
    except Exception:
        return "2014-12"


def compute_row_hash(row: dict[str, Any]) -> str:
    stable = str(sorted(row.items()))
    return hashlib.md5(stable.encode("utf-8")).hexdigest()


# ═════════════════════════════════════════════════════════════════════════
# 源 1：Argentina (MAGyP 主工作簿)
# ═════════════════════════════════════════════════════════════════════════


def fetch_argentina(after_period: str) -> dict[str, float]:
    """返回 {period: USD/kg} for periods > after_period。"""
    logger.info("[Argentina] 下载 MAGyP 工作簿...")
    r = http_get(MAGYP_URL)
    raw = pd.read_excel(io.BytesIO(r.content), engine="openpyxl", header=None)

    # 定位表头
    header_row = None
    for i in range(min(15, len(raw))):
        joined = " ".join(str(v) for v in raw.iloc[i] if isinstance(v, str))
        if "Mes" in joined and ("Dólares" in joined or "Dolares" in joined):
            header_row = i
            break
    if header_row is None:
        logger.warning("[Argentina] 找不到价格表头，跳过")
        return {}

    # 复用已解析的 raw，避免二次下载/解析（Cody 审查 #7）
    df = raw.iloc[header_row + 1 :].reset_index(drop=True)
    df.columns = [str(c) for c in raw.iloc[header_row]]

    mes_col = next(
        (c for c in df.columns if "mes" in c.lower() and ("año" in c.lower() or "ano" in c.lower())),
        None,
    ) or next((c for c in df.columns if "año" in c.lower() or "ano" in c.lower() or "mes" in c.lower()), None)

    price_col = next(
        (c for c in df.columns if "dólares" in c.lower() or "dolares" in c.lower()),
        None,
    )

    if not mes_col or not price_col:
        logger.warning("[Argentina] 缺 Mes/Price 列: mes=%s price=%s", mes_col, price_col)
        return {}

    out: dict[str, float] = {}
    for _, row in df.iterrows():
        dt = row[mes_col]
        val = row[price_col]
        if pd.isna(dt) or pd.isna(val):
            continue
        try:
            period = pd.to_datetime(dt).strftime("%Y-%m")
        except Exception:
            continue
        if period > after_period:
            out[period] = float(val)

    logger.info(
        "[Argentina] 新行数: %d (范围 %s..%s)",
        len(out),
        min(out.keys()) if out else "N/A",
        max(out.keys()) if out else "N/A",
    )
    return out


# ═════════════════════════════════════════════════════════════════════════
# 源 2：Brasil - SP (CEPEA cattle_brazil.db)
# ═════════════════════════════════════════════════════════════════════════


def fetch_brazil_sp(after_period: str) -> dict[str, float]:
    """返回 {period: USD/kg} for periods > after_period。"""
    logger.info("[Brazil-SP] 读取 CEPEA boi gordo (cattle_brazil.db)...")
    if not BRAZIL_DB.exists():
        logger.warning("[Brazil-SP] cattle_brazil.db 不存在")
        return {}
    conn = _connect(BRAZIL_DB)
    try:
        cur = conn.execute(
            """
            SELECT substr(data, 1, 7) AS ym, AVG(usd_arroba) AS avg_usd
            FROM cepea_precos
            WHERE indicador = 'Boi Gordo CEPEA/ESALQ'
              AND usd_arroba IS NOT NULL
              AND substr(data, 1, 7) > ?
            GROUP BY ym
        """,
            (after_period,),
        )
        out: dict[str, float] = {}
        for ym, avg_usd in cur.fetchall():
            if ym and avg_usd is not None:
                out[ym] = round(float(avg_usd) / 15.0, 6)
        logger.info(
            "[Brazil-SP] 新行数: %d (范围 %s..%s)",
            len(out),
            min(out.keys()) if out else "N/A",
            max(out.keys()) if out else "N/A",
        )
        return out
    finally:
        conn.close()


# ═════════════════════════════════════════════════════════════════════════
# 源 3：美国 USDA LMR
# ═════════════════════════════════════════════════════════════════════════


def fetch_us(after_period: str) -> dict[str, dict[str, float]]:
    """返回 {period: {'EE.UU / Novillo Choice': kg, 'EE.UU / Vaquillona Choice': kg}}。"""
    logger.info("[US] 拉取 USDA LMR 2477 History...")
    try:
        r = http_get(USDA_URL)
    except Exception as e:
        logger.warning("[US] USDA 不可达: %s", e)
        return {}

    data = r.json().get("results", [])
    monthly: dict[str, dict[str, list[float]]] = defaultdict(lambda: {"Steer": [0.0, 0.0], "Heifer": [0.0, 0.0]})
    for rec in data:
        basis = str(rec.get("selling_basis_desc") or "").lower()
        if not basis.startswith("live"):
            continue
        cls = str(rec.get("class_description") or "").title()
        if cls not in ("Steer", "Heifer"):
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
        if period <= after_period:
            continue
        b = monthly[period][cls]
        b[0] += h * p
        b[1] += h

    out: dict[str, dict[str, float]] = {}
    for period, clsmap in monthly.items():
        rec2: dict[str, float] = {}
        if clsmap["Steer"][1]:
            rec2["EE.UU / Novillo Choice"] = round((clsmap["Steer"][0] / clsmap["Steer"][1]) * KG_PER_CWT, 6)
        if clsmap["Heifer"][1]:
            rec2["EE.UU / Vaquillona Choice"] = round((clsmap["Heifer"][0] / clsmap["Heifer"][1]) * KG_PER_CWT, 6)
        if rec2:
            out[period] = rec2
    logger.info(
        "[US] 新行数: %d (范围 %s..%s)", len(out), min(out.keys()) if out else "N/A", max(out.keys()) if out else "N/A"
    )
    return out


# ═════════════════════════════════════════════════════════════════════════
# 源 4：加拿大 StatsCan
# ═════════════════════════════════════════════════════════════════════════


def fetch_fred_rates(series: str, after: str) -> dict[str, float] | None:
    try:
        r = http_get(f"https://fred.stlouisfed.org/graph/fredgraph.csv?id={series}")
        rates: dict[str, list[float]] = defaultdict(list)
        for line in r.text.splitlines()[1:]:
            if not line.strip():
                continue
            date_s, val_s = line.split(",")
            v = _num(val_s)
            if v is None:
                continue
            ym = date_s[:7]
            if ym > after:
                rates[ym].append(v)
        return {ym: sum(v) / len(v) for ym, v in rates.items()}
    except Exception as exc:
        logger.warning("[FRED %s] 不可达: %s", series, exc)
        return None


def fetch_canada(after_period: str, cad_rates: dict[str, float] | None) -> dict[str, dict[str, float]]:
    """返回 {period: {'Canadá / Novillo': kg, 'Canadá / Vaquillona': kg}}。"""
    logger.info("[Canada] 拉取 StatsCan 32100077...")
    try:
        r = http_get(STATSCAN_URL)
    except Exception as e:
        logger.warning("[Canada] StatsCan 不可达: %s", e)
        return {}

    import csv

    z = zipfile.ZipFile(io.BytesIO(r.content))
    csv_name = [n for n in z.namelist() if n.endswith(".csv")][0]
    rows = list(csv.DictReader(z.read(csv_name).decode("utf-8-sig").splitlines()))

    def pick_ca(fp: str) -> dict[str, float]:
        d: dict[str, float] = {}
        for x in rows:
            if x["Farm products"] == fp and x["GEO"] == "Alberta" and x["UOM"] == "Dollars per hundredweight":
                v = _num(x["VALUE"])
                p = x["REF_DATE"]
                if v is not None and p > after_period:
                    d[p] = v
        return d

    steer_raw = pick_ca("Steers for slaughter [111111113]") or pick_ca("Cattle for slaughter [11111111]")
    heifer_raw = pick_ca("Heifers for slaughter [111111114]") or pick_ca("Cattle for slaughter [11111111]")

    out: dict[str, dict[str, float]] = {}
    for period in set(steer_raw) | set(heifer_raw):
        rate = (cad_rates or {}).get(period, CAD_APPROX)
        rec2: dict[str, float] = {}
        if period in steer_raw:
            rec2["Canadá / Novillo"] = round(steer_raw[period] * KG_PER_CWT * rate, 6)
        if period in heifer_raw:
            rec2["Canadá / Vaquillona"] = round(heifer_raw[period] * KG_PER_CWT * rate, 6)
        if rec2:
            out[period] = rec2
    logger.info(
        "[Canada] 新行数: %d (范围 %s..%s)",
        len(out),
        min(out.keys()) if out else "N/A",
        max(out.keys()) if out else "N/A",
    )
    return out


# ═════════════════════════════════════════════════════════════════════════
# 源 5：澳大利亚 MLA
# ═════════════════════════════════════════════════════════════════════════


def fetch_au_indicator(indicator_id: int, from_date: str) -> dict[str, float]:
    monthly: dict[str, list[float]] = defaultdict(lambda: [0.0, 0.0])
    page = 1
    while True:
        params = {"indicatorID": indicator_id, "fromDate": from_date, "page": page}
        r = http_get(MLA_API, params=params)
        j = r.json()
        d_rows = j.get("data") or []
        if not d_rows:
            break
        for row in d_rows:
            v = _num(row.get("indicator_value"))
            if v is None:
                continue
            h = _num(row.get("head_count")) or 1.0
            period = str(row["calendar_date"])[:7]
            monthly[period][0] += h * v
            monthly[period][1] += h
        if len(d_rows) < 100:
            break
        page += 1
        if page > 60:
            break
    return {p: s / w for p, (s, w) in monthly.items() if w}


def fetch_australia(after_period: str, aud_rates: dict[str, float] | None) -> dict[str, dict[str, float]]:
    """返回 {period: {'Australia / Novillo (1)': kg, 'Australia / Novillo (2)': kg}}。"""
    logger.info("[Australia] 拉取 MLA NLRS...")

    from_date = f"{after_period}-01" if after_period > "2000" else "2015-01-01"

    heavy = feeder = {}
    try:
        heavy = fetch_au_indicator(4, from_date)
    except Exception as e:
        logger.warning("[Australia] Heavy Steer (ind4) 拉取失败: %s", e)

    try:
        feeder = fetch_au_indicator(3, from_date)
    except Exception as e:
        logger.warning("[Australia] Feeder Steer (ind3) 拉取失败: %s", e)

    out: dict[str, dict[str, float]] = {}
    for period in set(heavy) | set(feeder):
        if period <= after_period:
            continue
        rate = (aud_rates or {}).get(period, AUD_APPROX)
        rec2: dict[str, float] = {}
        if period in heavy:
            rec2["Australia / Novillo (1)"] = round((heavy[period] / 100.0) * rate, 6)
        if period in feeder:
            rec2["Australia / Novillo (2)"] = round((feeder[period] / 100.0) * rate, 6)
        if rec2:
            out[period] = rec2
    logger.info(
        "[Australia] 新行数: %d (范围 %s..%s)",
        len(out),
        min(out.keys()) if out else "N/A",
        max(out.keys()) if out else "N/A",
    )
    return out


# ═════════════════════════════════════════════════════════════════════════
# 写入
# ═════════════════════════════════════════════════════════════════════════


def insert_rows(conn: sqlite3.Connection, table: str, rows: list[dict[str, Any]]) -> int:
    """INSERT OR REPLACE by row_hash。返回成功行数。"""
    _validate_table(table)
    success = 0
    for row in rows:
        row["crawled_at"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        row["row_hash"] = compute_row_hash(row)
        cols = list(row.keys())
        quoted = ", ".join(f'"{c}"' for c in cols)
        placeholders = ", ".join("?" for _ in cols)
        values = tuple(row.get(c) for c in cols)
        try:
            conn.execute(
                f'INSERT OR REPLACE INTO "{table}" ({quoted}) VALUES ({placeholders})',
                values,
            )
            success += 1
        except Exception as e:
            logger.error("插入失败 %s: %s", row.get("period"), e)
    return success


# ═════════════════════════════════════════════════════════════════════════
# 程序化入口（供 collector 通过 asyncio.to_thread 调用）
# ═════════════════════════════════════════════════════════════════════════


def run_update(
    db_path: str | None = None,
    commit: bool = True,
    log: bool = True,
) -> dict[str, Any]:
    """增量续更跨国对比价格表 — 程序化调用入口。

    供 ArgentinaCollector._fetch_external() 通过 asyncio.to_thread() 调用。
    与 main() 共享辅助函数，但不做 argparse / dry-run 预览输出。

    Args:
        db_path:  可选覆盖 DB 路径（默认使用模块常量 ARG_DB）
        commit:   是否实际写入 DB（False=仅返回统计，不写盘）
        log:      是否输出 INFO 日志

    Returns:
        {"mercosur_new": int, "intl_new": int,
         "mercosur_max": str, "intl_max": str, "committed": bool}
    """
    db = Path(db_path) if db_path else ARG_DB
    if not db.exists():
        logger.error("未找到数据库: %s", db)
        return {"error": f"DB not found: {db}", "mercosur_new": 0, "intl_new": 0}

    conn = _connect(db)

    try:
        # 确保所需列存在（防御性，避免缺 crawled_at 导致写入失败 — Cody 审查 #3）
        _ensure_columns(conn, TABLE_M)
        _ensure_columns(conn, TABLE_I)

        # ── 1. 读取当前最大 period ──
        max_m = get_max_period(conn, TABLE_M)
        max_i = get_max_period(conn, TABLE_I)
        if log:
            logger.info("当前状态: %s max=%s, %s max=%s", TABLE_M, max_m, TABLE_I, max_i)

        current_ym = datetime.now().strftime("%Y-%m")
        if max_m >= current_ym and max_i >= current_ym:
            if log:
                logger.info("数据已是最新，无需续更")
            return {
                "mercosur_new": 0,
                "intl_new": 0,
                "up_to_date": True,
                "mercosur_max": max_m,
                "intl_max": max_i,
                "committed": False,
            }

        # ── 2. 拉取新数据 ──
        ar_data = fetch_argentina(max_m)
        br_sp_data = fetch_brazil_sp(max_m)

        cad_rates = fetch_fred_rates("DEXCAUS", max_i)
        aud_rates = fetch_fred_rates("DEXUSAL", max_i)
        us_data = fetch_us(max_i)
        ca_data = fetch_canada(max_i, cad_rates)
        au_data = fetch_australia(max_i, aud_rates)

        # ── 3. 组装行 ──
        mercosur_periods = sorted(set(list(ar_data.keys()) + list(br_sp_data.keys())))
        intl_periods = sorted(set().union(*(set(d.keys()) for d in [us_data, ca_data, au_data] if d)))

        mercosur_rows: list[dict[str, Any]] = []
        for p in mercosur_periods:
            y, m = p.split("-")
            mercosur_rows.append(
                {
                    "period": p,
                    "year": int(y),
                    "month": int(m),
                    "Mes y año": f"{p}-01 00:00:00",
                    "Argentina": ar_data.get(p),
                    "Brasil - SP (San Pablo)": br_sp_data.get(p),
                    "Brasil - MT (Rondonópolis)": None,
                    "Brasil - MS (Três Lagoas)": None,
                    "Uruguay": None,
                    "Paraguay": None,
                }
            )

        intl_rows: list[dict[str, Any]] = []
        for p in intl_periods:
            y, m = p.split("-")
            row: dict[str, Any] = {"period": p, "year": int(y), "month": int(m), "Mes y año": f"{p}-01 00:00:00"}
            for src in [us_data, ca_data, au_data]:
                for col, val in src.get(p, {}).items():
                    row[col] = val
            intl_rows.append(row)

        result: dict[str, Any] = {
            "mercosur_new": len(mercosur_rows),
            "intl_new": len(intl_rows),
            "mercosur_max_before": max_m,
            "intl_max_before": max_i,
        }

        # ── 4. 写入 ──
        if not commit:
            result["committed"] = False
            return result

        conn.execute("BEGIN")
        try:
            n_m = insert_rows(conn, TABLE_M, mercosur_rows) if mercosur_rows else 0
            n_i = insert_rows(conn, TABLE_I, intl_rows) if intl_rows else 0
            conn.commit()

            new_max_m = get_max_period(conn, TABLE_M)
            new_max_i = get_max_period(conn, TABLE_I)
            result.update(
                {
                    "mercosur_inserted": n_m,
                    "intl_inserted": n_i,
                    "mercosur_max": new_max_m,
                    "intl_max": new_max_i,
                    "committed": True,
                }
            )
            if log:
                logger.info("续更完成: %s +%d→%s, %s +%d→%s", TABLE_M, n_m, new_max_m, TABLE_I, n_i, new_max_i)
        except Exception:
            conn.rollback()
            raise

        return result
    finally:
        conn.close()


# ═════════════════════════════════════════════════════════════════════════
# CLI 主流程
# ═════════════════════════════════════════════════════════════════════════


def main() -> int:
    parser = argparse.ArgumentParser(description="续更阿根廷跨国对比价格表")
    parser.add_argument("--commit", action="store_true", help="实际写入 DB（默认 dry-run 仅预览）")
    args = parser.parse_args()

    if not ARG_DB.exists():
        logger.error("未找到数据库: %s", ARG_DB)
        return 1

    conn = _connect(ARG_DB)

    # ── 1. 读取当前最大 period ──
    max_mercosur = get_max_period(conn, TABLE_M)
    max_intl = get_max_period(conn, TABLE_I)
    logger.info("当前状态: %s max=%s, %s max=%s", TABLE_M, max_mercosur, TABLE_I, max_intl)

    if max_mercosur >= datetime.now().strftime("%Y-%m") and max_intl >= datetime.now().strftime("%Y-%m"):
        logger.info("数据已是最新，无需续更")
        conn.close()
        return 0

    # ── 2. 拉取新数据 ──
    # Mercosur 组
    ar_data = fetch_argentina(max_mercosur)
    br_sp_data = fetch_brazil_sp(max_mercosur)

    # International 组（先拉汇率）
    cad_rates = fetch_fred_rates("DEXCAUS", max_intl)
    aud_rates = fetch_fred_rates("DEXUSAL", max_intl)
    logger.info("CAD 汇率: %s (新月份=%d)", "FRED" if cad_rates else "近似常数", len(cad_rates or {}))
    logger.info("AUD 汇率: %s (新月份=%d)", "FRED" if aud_rates else "近似常数", len(aud_rates or {}))

    us_data = fetch_us(max_intl)
    ca_data = fetch_canada(max_intl, cad_rates)
    au_data = fetch_australia(max_intl, aud_rates)

    # ── 3. 组装行 ──
    mercosur_periods = sorted(set(list(ar_data.keys()) + list(br_sp_data.keys())))
    intl_periods = sorted(set().union(*(set(d.keys()) for d in [us_data, ca_data, au_data] if d)))

    mercosur_rows: list[dict[str, Any]] = []
    for p in mercosur_periods:
        y, m = p.split("-")
        row = {
            "period": p,
            "year": int(y),
            "month": int(m),
            "Mes y año": f"{p}-01 00:00:00",
            "Argentina": ar_data.get(p),
            "Brasil - SP (San Pablo)": br_sp_data.get(p),
            "Brasil - MT (Rondonópolis)": None,
            "Brasil - MS (Três Lagoas)": None,
            "Uruguay": None,
            "Paraguay": None,
        }
        mercosur_rows.append(row)

    intl_rows: list[dict[str, Any]] = []
    for p in intl_periods:
        y, m = p.split("-")
        row: dict[str, Any] = {"period": p, "year": int(y), "month": int(m), "Mes y año": f"{p}-01 00:00:00"}
        for src in [us_data, ca_data, au_data]:
            for col, val in src.get(p, {}).items():
                row[col] = val
        intl_rows.append(row)

    # ── 4. 预览 ──
    print(f"\n{'═' * 60}")
    print(f"  续更预览 {'(DRY-RUN — 不会写入)' if not args.commit else '(COMMIT — 将写入 DB)'}")
    print(f"{'═' * 60}")
    print(f"\n  [{TABLE_M}] 新增 {len(mercosur_rows)} 行:")
    if mercosur_rows:
        print(f"    范围: {mercosur_rows[0]['period']}..{mercosur_rows[-1]['period']}")
    for r in mercosur_rows[-5:]:
        vals = {c: r.get(c) for c in MERCOSUR_COLS if r.get(c) is not None}
        print(f"    {r['period']}: {vals}")

    print(f"\n  [{TABLE_I}] 新增 {len(intl_rows)} 行:")
    if intl_rows:
        print(f"    范围: {intl_rows[0]['period']}..{intl_rows[-1]['period']}")
    for r in intl_rows[-5:]:
        vals = {c: r.get(c) for c in INTERNATIONAL_COLS if r.get(c) is not None}
        print(f"    {r['period']}: {vals}")

    # ── 5. 写入 ──
    if not args.commit:
        print("\n  [dry-run] 跳过写入。加 --commit 执行实际写入。")
        conn.close()
        return 0

    conn.execute("BEGIN")
    try:
        if mercosur_rows:
            n = insert_rows(conn, TABLE_M, mercosur_rows)
            logger.info("[commit] %s: 写入 %d/%d 行", TABLE_M, n, len(mercosur_rows))
        if intl_rows:
            n = insert_rows(conn, TABLE_I, intl_rows)
            logger.info("[commit] %s: 写入 %d/%d 行", TABLE_I, n, len(intl_rows))
        conn.commit()

        # 验证
        new_max_m = get_max_period(conn, TABLE_M)
        new_max_i = get_max_period(conn, TABLE_I)
        cnt_m = conn.execute(f'SELECT COUNT(*) FROM "{TABLE_M}"').fetchone()[0]
        cnt_i = conn.execute(f'SELECT COUNT(*) FROM "{TABLE_I}"').fetchone()[0]
        logger.info("验证: %s max=%s rows=%d", TABLE_M, new_max_m, cnt_m)
        logger.info("验证: %s max=%s rows=%d", TABLE_I, new_max_i, cnt_i)
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
