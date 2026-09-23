"""Global Cattle 数据完整性扩展回归测试套件（只读断言，直连源 SQLite，绝不写库）。

背景（2026-09-02 端到端审计补盲）：
上轮审计确认以下数据域"几乎无直接数据测试"——采集与消费双空白区，最需守卫：
  - Canada 全源：canada_federal_slaughter_weekly/monthly、cattle_inventory、
    farm_prices、livestock_value_head
  - Australia：aus_slaughter_v2、aus_meat_prod_v2、aus_export_price_idx
  - Brazil 核心：cepea_precos、b3_bgi_futures、b3_beef_stocks、secex_trade、ipea_*（冻结中，只测历史完整性）
  - Europe agridata：agridata_cereal_prices、agridata_dairy_prices、agridata_pigmeat_prices、agridata_sheep_prices
  - climate 指数簇：pdo/qbo/mei/amo/nao/teleconn/nino_sst/nino34_bom/nino_weekly/olr/
    pac_warmpool/tna_tsa/tni/whwp/atl_sst/ea_wr/ao_aao/romi_daily/omi_daily/wb_pink_sheet

本套件提供 5 大类守卫（对齐 test_data_integrity.py 风格）：
  A. 表存在且非空（行数下限）
  B. 时间列存在且最新值不低于下限（新鲜度守卫，宽容避免误报）
  C. 数值列非全 NULL（允许部分 NULL，如 cepea usd_arroba 34%/b3 close 31%）
  D. 数值列非全 0（允许部分 0，如 statcan value 7%）
  E. 全表扫描：核心表不得存在"全 0 或全 NULL"的数值列（防采集器写 0 假成功）

运行方式（工作根 C:\\Users\\Scarcity\\Desktop\\Data-analysis）：
    cd backend
    <python> -m pytest src/apps/crawler/cattle_global/tests/test_data_integrity_extended.py -v
"""

from __future__ import annotations

import sqlite3
from datetime import date
from pathlib import Path
from typing import Any

import pytest

from backend.src.shared.core.config import settings  # noqa: E402

# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 常量 / 表规格
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

TODAY = date.today()

# 时间列最新值下限（宽容，防上游发布节奏 + 采集间隔误报；比"停更半年"更早即触发）
# 格式说明：'YYYY-MM-DD' 表示日期比较；'YYYY-MM' 表示月份前缀比较；'YYYY' 表示年份比较
LOWER_BOUNDS: dict[str, dict[str, str]] = {
    # ── Canada ──
    "canada_federal_slaughter_weekly": {"col": "end_dt", "min": "2026-06-01"},
    "canada_federal_slaughter_monthly": {"col": "month", "min": "2026-05"},
    "farm_prices": {"col": "REF_DATE", "min": "2026-01"},
    "cattle_inventory": {"col": "REF_DATE", "min": "2024"},
    "livestock_value_head": {"col": "REF_DATE", "min": "2023"},
    # ── Australia ──
    "aus_slaughter_v2": {"col": "period_norm", "min": "2026-01"},
    "aus_meat_prod_v2": {"col": "period_norm", "min": "2026-01"},
    "aus_export_price_idx": {"col": "period_norm", "min": "2026-01"},
    # ── Brazil 核心 ──
    "cepea_precos": {"col": "data", "min": "2026-06-01"},
    "b3_bgi_futures": {"col": "refdate", "min": "2026-06-01"},
    "b3_beef_stocks": {"col": "date", "min": "2026-06-01"},
    "secex_trade": {"col": "period", "min": "2026-03"},
    # ipea_* 冻结中：只测历史完整性，不参与新鲜度下限
    # ── Europe agridata ──
    "agridata_cereal_prices": {"col": "begin_date", "min": "2026-05-01"},
    "agridata_dairy_prices": {"col": "begin_date", "min": "2026-05-01"},
    "agridata_pigmeat_prices": {"col": "begin_date", "min": "2026-05-01"},
    "agridata_sheep_prices": {"col": "begin_date", "min": "2026-05-01"},
    # ── climate 指数簇（年月表，年份下限）──
    "pdo": {"col": "year", "min": "2024"},
    "qbo": {"col": "year", "min": "2024"},
    "mei": {"col": "year", "min": "2024"},
    "amo": {"col": "year", "min": "2024"},
    "nao": {"col": "year", "min": "2024"},
    "teleconn": {"col": "year", "min": "2024"},
    "nino_sst": {"col": "year", "min": "2024"},
    "nino34_bom": {"col": "year", "min": "2024"},
    "nino_weekly": {"col": "year", "min": "2024"},
    "olr": {"col": "year", "min": "2024"},
    "pac_warmpool": {"col": "year", "min": "2023"},  # 观察值最新 2025（晚一年）
    "tna_tsa": {"col": "year", "min": "2024"},
    "tni": {"col": "year", "min": "2024"},
    "whwp": {"col": "year", "min": "2024"},
    "atl_sst": {"col": "year", "min": "2024"},
    "ea_wr": {"col": "year", "min": "2024"},
    "ao_aao": {"col": "year", "min": "2024"},
    "romi_daily": {"col": "year", "min": "2024"},
    "omi_daily": {"col": "year", "min": "2024"},
    "wb_pink_sheet": {"col": "date", "min": "2026-01-01"},
}

# 表 -> (source, 最小行数, 数值列清单)
# 数值列用于"非全 NULL / 非全 0"守卫；每表选 1~3 个核心度量列
TABLE_SPECS: dict[str, tuple[str, int, list[str]]] = {
    # ── Canada ──
    "canada_federal_slaughter_weekly": ("canada", 1000, ["head_count"]),
    "canada_federal_slaughter_monthly": ("canada", 500, ["head_count"]),
    "farm_prices": ("canada", 10000, ["value"]),
    "cattle_inventory": ("canada", 10000, ["value"]),
    "livestock_value_head": ("canada", 1000, ["value"]),
    # ── Australia ──
    "aus_slaughter_v2": ("australia", 10000, ["value"]),
    "aus_meat_prod_v2": ("australia", 10000, ["value"]),
    "aus_export_price_idx": ("australia", 500, ["value"]),
    # ── Brazil 核心 ──
    # 注：cepea_precos.brl_cabeca 为全 NULL（88519/88519）——采集器从未填充该列，
    # 属"建库预留未写"字段，不作为核心度量守卫（核心度量 = brl_arroba/usd_arroba/peso_kg）
    "cepea_precos": ("brazil", 10000, ["brl_arroba", "usd_arroba", "peso_kg"]),
    "b3_bgi_futures": ("brazil", 1000, ["close", "settlement_price", "volume"]),
    "b3_beef_stocks": ("brazil", 1000, ["close", "volume", "market_cap"]),
    "secex_trade": ("brazil", 10000, ["value_usd", "weight_kg", "qty_stat"]),
    # ipea 冻结系列（历史完整性）
    "ipea_abate12_abpebo12": ("brazil", 100, ["value"]),
    "ipea_abate12_abpebv12": ("brazil", 100, ["value"]),
    "ipea_abate12_abpeno12": ("brazil", 100, ["value"]),
    "ipea_abate12_abpeva12": ("brazil", 100, ["value"]),
    "ipea_abate12_abqubo12": ("brazil", 100, ["value"]),
    "ipea_abate12_abqubv12": ("brazil", 100, ["value"]),
    "ipea_abate12_abquno12": ("brazil", 100, ["value"]),
    "ipea_abate12_abquva12": ("brazil", 100, ["value"]),
    "ipea_deral12_prbgo12": ("brazil", 100, ["value"]),
    "ipea_ifs12_beefb12": ("brazil", 100, ["value"]),
    # ── Europe agridata ──
    "agridata_cereal_prices": ("agridata", 10000, ["price"]),
    "agridata_dairy_prices": ("agridata", 10000, ["price"]),
    "agridata_pigmeat_prices": ("agridata", 5000, ["price"]),
    "agridata_sheep_prices": ("agridata", 5000, ["price"]),
    # ── climate 指数簇 ──
    "pdo": ("climate", 500, ["value"]),
    "qbo": ("climate", 500, ["qbo_30", "qbo_50"]),
    "mei": ("climate", 300, ["value"]),
    "amo": ("climate", 500, ["value"]),
    "nao": ("climate", 500, ["value"]),
    "teleconn": ("climate", 500, ["pna", "wp", "epnp"]),
    "nino_sst": ("climate", 300, ["nino12_anom", "nino3_anom", "nino34_anom", "nino4_anom"]),
    "nino34_bom": ("climate", 500, ["value"]),
    "nino_weekly": ("climate", 1000, ["nino34_anom"]),
    "olr": ("climate", 300, ["value"]),
    "pac_warmpool": ("climate", 500, ["value"]),
    "tna_tsa": ("climate", 500, ["tna", "tsa"]),
    "tni": ("climate", 500, ["value"]),
    "whwp": ("climate", 500, ["value"]),
    "atl_sst": ("climate", 300, ["natl_anom", "satl_anom", "trop_anom"]),
    "ea_wr": ("climate", 500, ["value"]),
    "ao_aao": ("climate", 500, ["ao", "aao"]),
    "romi_daily": ("climate", 5000, ["romi1", "romi2", "amplitude"]),
    "omi_daily": ("climate", 5000, ["omi1", "omi2", "amplitude"]),
    "wb_pink_sheet": ("climate", 1000, ["value"]),
}

# 需要全表"无全0/全NULL数值列"扫描的核心表（代表各域）
ALL_ZERO_SCAN_TABLES: dict[str, list[str]] = {
    "canada": [
        "canada_federal_slaughter_weekly",
        "canada_federal_slaughter_monthly",
        "cattle_inventory",
        "farm_prices",
        "livestock_value_head",
    ],
    "australia": ["aus_slaughter_v2", "aus_meat_prod_v2", "aus_export_price_idx"],
    "brazil": ["cepea_precos", "b3_bgi_futures", "b3_beef_stocks", "secex_trade"],
    "agridata": [
        "agridata_cereal_prices",
        "agridata_dairy_prices",
        "agridata_pigmeat_prices",
        "agridata_sheep_prices",
    ],
    "climate": [
        "pdo",
        "qbo",
        "mei",
        "amo",
        "nao",
        "teleconn",
        "nino_sst",
        "nino34_bom",
        "nino_weekly",
        "olr",
        "pac_warmpool",
        "tna_tsa",
        "tni",
        "whwp",
        "atl_sst",
        "ea_wr",
        "ao_aao",
        "romi_daily",
        "omi_daily",
        "wb_pink_sheet",
    ],
}

# 已知"全0/全NULL数值列"豁免（2026-09-02 实测，非采集假成功）：
# - cepea_precos.brl_cabeca：建库预留字段，采集器从未填充（核心度量为 brl_arroba/usd_arroba/peso_kg）
# - romi_daily.flag：ROMI 数据标志列，实测全 0（合法占位，不影响 romi1/romi2/amplitude）
# 若未来新增"全0/全NULL数值列"，应在此登记或修复采集器，不得静默通过。
KNOWN_ALL_EMPTY_NUMERIC_COLUMNS: frozenset[tuple[str, str]] = frozenset(
    {
        ("cepea_precos", "brl_cabeca"),
        ("romi_daily", "flag"),
    }
)


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 只读 DB 访问工具
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


def _connect(db_path: Path) -> sqlite3.Connection:
    conn = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True, timeout=30)
    conn.row_factory = sqlite3.Row
    return conn


def _db_path(source: str) -> Path | None:
    p = settings.DB_PATHS.get(source)
    return Path(p) if p is not None else None


def _tables_in(db_path: Path) -> list[str]:
    if db_path is None or not Path(db_path).exists():
        return []
    conn = _connect(Path(db_path))
    try:
        return [
            r[0]
            for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table' ORDER BY name")
            if not r[0].startswith("sqlite_")
        ]
    finally:
        conn.close()


def _row_count(db_path: Path, table: str) -> int:
    conn = _connect(Path(db_path))
    try:
        return int(conn.execute(f'SELECT COUNT(*) FROM "{table}"').fetchone()[0])
    finally:
        conn.close()


def _columns_of(db_path: Path, table: str) -> list[str]:
    conn = _connect(Path(db_path))
    try:
        return [r[1] for r in conn.execute(f'PRAGMA table_info("{table}")')]
    finally:
        conn.close()


def _null_count(db_path: Path, table: str, col: str) -> int:
    conn = _connect(Path(db_path))
    try:
        return int(conn.execute(f'SELECT COUNT(*) FROM "{table}" WHERE "{col}" IS NULL').fetchone()[0])
    finally:
        conn.close()


def _zero_count(db_path: Path, table: str, col: str) -> int:
    conn = _connect(Path(db_path))
    try:
        return int(
            conn.execute(f'SELECT COUNT(*) FROM "{table}" WHERE "{col}" = 0 OR CAST("{col}" AS TEXT)="0"').fetchone()[0]
        )
    finally:
        conn.close()


def _max_value(db_path: Path, table: str, col: str) -> Any:
    conn = _connect(Path(db_path))
    try:
        return conn.execute(f'SELECT MAX("{col}") FROM "{table}"').fetchone()[0]
    finally:
        conn.close()


def _is_fresh_enough(max_val: Any, lower_bound: str) -> bool:
    """比较 MAX(time) 是否 ≥ 下限。支持 YYYY-MM-DD / YYYY-MM / YYYY 三种格式。"""
    s = str(max_val).strip()
    lb = str(lower_bound).strip()
    if not s or s.lower() in ("none", "null", "nan"):
        return False
    # 年份可能存成 float（如 amo 2026.0）
    if s.endswith(".0") and lb.isdigit():
        s = s[:-2]
    if lb.isdigit():  # 年份比较
        try:
            return int(float(s)) >= int(lb)
        except ValueError:
            return False
    if len(lb) == 7:  # YYYY-MM 比较
        return s[:7] >= lb
    return s[:10] >= lb  # 日期比较（YYYY-MM-DD 或更长）


# 预计算哪些表参与新鲜度守卫（ipea 冻结系列不在 LOWER_BOUNDS，不参与）
FRESHNESS_TABLES: dict[str, tuple[str, int, list[str]]] = {
    t: spec for t, spec in TABLE_SPECS.items() if t in LOWER_BOUNDS
}


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# A. 表存在且非空
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


@pytest.mark.parametrize("table", sorted(TABLE_SPECS))
def test_table_exists_and_nonempty(table: str) -> None:
    """每个扩展域核心表必须存在且行数 ≥ 下限（防空转假成功）。"""
    source, min_rows, _value_cols = TABLE_SPECS[table]
    dbp = _db_path(source)
    assert dbp is not None and dbp.exists(), f"{source} 源 DB 缺失 ({dbp})"
    assert table in _tables_in(dbp), f"{source}.{table}: 表缺失（MISSING）"
    cnt = _row_count(dbp, table)
    assert cnt >= min_rows, f"{source}.{table}: 行数 {cnt} < 下限 {min_rows}（疑似采集空转/被清空）"


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# B. 新鲜度下限（宽容）
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


@pytest.mark.parametrize("table", sorted(FRESHNESS_TABLES))
def test_time_column_freshness_floor(table: str) -> None:
    """时间列 MAX 不得低于下限（防停更半年以上未被发现）。

    ipea_* 冻结系列不在此列（历史完整性由 A/C/D 守卫）。
    """
    source, _min_rows, _value_cols = TABLE_SPECS[table]
    dbp = _db_path(source)
    assert dbp is not None and dbp.exists(), f"{source} 源 DB 缺失"
    assert table in _tables_in(dbp), f"{source}.{table}: 表缺失"
    col = LOWER_BOUNDS[table]["col"]
    lb = LOWER_BOUNDS[table]["min"]
    assert col in _columns_of(dbp, table), f"{source}.{table}: 时间列 {col} 缺失"
    mx = _max_value(dbp, table, col)
    assert _is_fresh_enough(mx, lb), f"{source}.{table}: MAX({col})={mx} 早于下限 {lb}（疑似停更）"


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# C. 数值列非全 NULL
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


@pytest.mark.parametrize("table", sorted(TABLE_SPECS))
def test_value_columns_not_all_null(table: str) -> None:
    """核心数值列不得全为 NULL（允许部分 NULL：cepea usd_arroba ~34% / b3 close ~31%）。"""
    source, _min_rows, value_cols = TABLE_SPECS[table]
    dbp = _db_path(source)
    assert dbp is not None and dbp.exists(), f"{source} 源 DB 缺失"
    assert table in _tables_in(dbp), f"{source}.{table}: 表缺失"
    total = _row_count(dbp, table)
    assert total > 0, f"{source}.{table}: 空表"
    for col in value_cols:
        if col not in _columns_of(dbp, table):
            continue
        nulls = _null_count(dbp, table, col)
        assert nulls < total, f"{source}.{table}.{col}: 全 NULL（{nulls}/{total}）——采集未写入有效值"


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# D. 数值列非全 0
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


@pytest.mark.parametrize("table", sorted(TABLE_SPECS))
def test_value_columns_not_all_zero(table: str) -> None:
    """核心数值列不得全为 0（允许部分 0：statcan value ~7% / aus_slaughter ~7%）。"""
    source, _min_rows, value_cols = TABLE_SPECS[table]
    dbp = _db_path(source)
    assert dbp is not None and dbp.exists(), f"{source} 源 DB 缺失"
    assert table in _tables_in(dbp), f"{source}.{table}: 表缺失"
    total = _row_count(dbp, table)
    assert total > 0, f"{source}.{table}: 空表"
    for col in value_cols:
        if col not in _columns_of(dbp, table):
            continue
        zeros = _zero_count(dbp, table, col)
        assert zeros < total, f"{source}.{table}.{col}: 全 0（{zeros}/{total}）——疑似写 0 假成功"


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# E. 全表扫描：无全 0 / 全 NULL 数值列
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


@pytest.mark.parametrize("table", sorted({t for tabs in ALL_ZERO_SCAN_TABLES.values() for t in tabs}))
def test_no_all_zero_or_null_numeric_column(table: str) -> None:
    """核心表不得存在"全 0 或全 NULL"的数值列（REAL/INTEGER 类型）。

    防采集器建表后只写 0 / 不写值（假成功）；维度列/文本列/时间列不在扫描范围。
    """
    source = next(src for src, tabs in ALL_ZERO_SCAN_TABLES.items() if table in tabs)
    dbp = _db_path(source)
    assert dbp is not None and dbp.exists(), f"{source} 源 DB 缺失"
    assert table in _tables_in(dbp), f"{source}.{table}: 表缺失"
    conn = _connect(dbp)
    try:
        numeric_cols: list[str] = []
        for r in conn.execute(f'PRAGMA table_info("{table}")'):
            # PRAGMA table_info 行: (cid, name, type, notnull, dflt_value, pk)
            decl = (r[2] or "").upper()
            if decl.startswith(("REAL", "INT", "NUMERIC", "FLOAT", "DOUBLE")):
                numeric_cols.append(r[1])
        # 允许列: id / 计数列 / 状态码除外，但 id 是 INTEGER —— 需排除主键与时间列
        id_cols = {r[1] for r in conn.execute(f'PRAGMA table_info("{table}")') if r[5] == 1}
        time_cols = {v["col"] for k, v in LOWER_BOUNDS.items() if k == table}
        numeric_cols = [c for c in numeric_cols if c not in id_cols and c not in time_cols]
        bad: list[str] = []
        total = _row_count(dbp, table)
        for col in numeric_cols:
            nulls = int(conn.execute(f'SELECT COUNT(*) FROM "{table}" WHERE "{col}" IS NULL').fetchone()[0])
            zeros = int(
                conn.execute(
                    f'SELECT COUNT(*) FROM "{table}" WHERE "{col}" = 0 OR CAST("{col}" AS TEXT)="0"'
                ).fetchone()[0]
            )
            if nulls == total or zeros == total:
                if (table, col) not in KNOWN_ALL_EMPTY_NUMERIC_COLUMNS:
                    bad.append(f"{col}(null={nulls},zero={zeros})")
    finally:
        conn.close()
    assert not bad, f"{source}.{table}: 存在全 0/全 NULL 数值列 {bad}——疑似采集假成功"


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# F. 域级汇总：每个数据域至少一张核心表新鲜（防整个域空转）
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


@pytest.mark.parametrize(
    "domain,core_table",
    [
        ("canada", "canada_federal_slaughter_weekly"),
        ("australia", "aus_slaughter_v2"),
        ("brazil", "cepea_precos"),
        ("agridata", "agridata_cereal_prices"),
        ("climate", "nino_sst"),
    ],
)
def test_domain_has_fresh_core_table(domain: str, core_table: str) -> None:
    """每个扩展域的核心锚表必须存在、非空且新鲜（域级健康哨兵）。"""
    assert core_table in LOWER_BOUNDS, f"{core_table} 未配置新鲜度下限"
    source, min_rows, _value_cols = TABLE_SPECS[core_table]
    dbp = _db_path(source)
    assert dbp is not None and dbp.exists(), f"{domain}: 源 DB 缺失"
    assert core_table in _tables_in(dbp), f"{domain}.{core_table}: 表缺失"
    cnt = _row_count(dbp, core_table)
    assert cnt >= min_rows, f"{domain}.{core_table}: 行数 {cnt} < {min_rows}"
    col = LOWER_BOUNDS[core_table]["col"]
    lb = LOWER_BOUNDS[core_table]["min"]
    mx = _max_value(dbp, core_table, col)
    assert _is_fresh_enough(mx, lb), f"{domain}.{core_table}: MAX({col})={mx} 早于 {lb}"
