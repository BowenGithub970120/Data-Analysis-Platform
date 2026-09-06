"""
供给端外生变量桥接模块。
从 cattle_*.db 数据库加载出口量/对华出口/屠宰量等供给端数据，
月频化后注入 insight 训练流水线。

数据源：
- cattle_brazil.db:  SECEX 对华/总出口(月) + IBGE 屠宰(季→月均)
- cattle_argentina.db: MAGyP 屠宰/产量(月)
- cattle_uruguay.db:   INAC 屠宰(月) + 对华出口额(月, 千美元)
- cattle_australia.db: MLA 对华牛肉出口(月, kg)（2026-09-06 治理：MLA 已并入此库）
- cattle_new_zealand.db: NZ 周度屠宰(周→月 sum)
- cattle_usa.db:       USDA 牛肉商业产量(月, 百万磅)

列名规范：所有 col_key 必须含国别关键词 (brazil/argentina/uruguay/australia/new_zealand/usa)，
以确保 _exog_utils.py 的 ALL_COUNTRY_KEYWORDS 自动匹配，零跨国外生变量泄漏。
"""

from __future__ import annotations

import logging
import re
import sqlite3
from pathlib import Path
from typing import Any

import pandas as pd

logger = logging.getLogger(__name__)

# ── DB 根路径 ─────────────────────────────────────────────────────────────────
_DB_ROOT = Path(__file__).resolve().parents[3] / "data" / "cattle_global"

# ── 国别标签 ─────────────────────────────────────────────────────────────────
_COUNTRY_LABELS: dict[str, str] = {
    "brazil": "巴西",
    "argentina": "阿根廷",
    "uruguay": "乌拉圭",
    "australia": "澳大利亚",
    "new_zealand": "新西兰",
    "usa": "美国",
}

# ── 特征定义 ─────────────────────────────────────────────────────────────────
# 每项: {db, table, filters, value_col, col_key, country, label, freq, agg, unit_note}
# freq: "monthly" | "quarterly" | "weekly"
# agg: "sum" | "mean" | "ffill" | "quarterly_avg"
_CATTLE_FEATURE_DEFS: list[dict[str, Any]] = [
    # ══════════════ 巴西 ══════════════
    {
        "db": "cattle_brazil.db",
        "table": "secex_trade",
        "filters": {"country_es": "China"},
        "value_col": "weight_kg",
        "col_key": "cattle_brazil_secex_export_to_china_kg",
        "country": "brazil",
        "label": "巴西｜SECEX对华出口重量(kg)",
        "freq": "monthly",
        "agg": "sum",
        "date_mode": "year_month_cols",
    },
    {
        "db": "cattle_brazil.db",
        "table": "secex_trade",
        "filters": {},
        "value_col": "weight_kg",
        "col_key": "cattle_brazil_secex_export_total_kg",
        "country": "brazil",
        "label": "巴西｜SECEX总出口重量(kg)",
        "freq": "monthly",
        "agg": "sum",
        "date_mode": "year_month_cols",
    },
    {
        "db": "cattle_brazil.db",
        "table": "ibge_slaughter_monthly",
        "filters": {
            "territory": "Brasil",
            "variable": "Animais abatidos",
            "inspection_type": "Total do trimestre",
        },
        "value_col": "value",
        "col_key": "cattle_brazil_ibge_slaughter_monthly",
        "country": "brazil",
        "label": "巴西｜IBGE屠宰量(头, 季度÷3月均)",
        "freq": "quarterly",
        "agg": "quarterly_avg",  # 季度总量 / 3 = 月均
        "date_mode": "period_quarterly",
        "unit_note": "季度总量÷3得月均",
    },
    # ══════════════ 阿根廷 ══════════════
    {
        "db": "cattle_argentina.db",
        "table": "magyp_industry_indicators",
        "filters": {},
        "value_col": "TRANSFORMACIÓN / Faena Total País (Cabezas)",
        "col_key": "cattle_argentina_magyp_slaughter_total",
        "country": "argentina",
        "label": "阿根廷｜MAGyP屠宰总量(头)",
        "freq": "monthly",
        "agg": "sum",
        "date_mode": "period_ym_col",
        "cast_numeric": True,
    },
    {
        "db": "cattle_argentina.db",
        "table": "magyp_industry_indicators",
        "filters": {},
        "value_col": "TRANSFORMACIÓN / Producción    (en miles de toneladas res con hueso)",
        "col_key": "cattle_argentina_magyp_production_tons",
        "country": "argentina",
        "label": "阿根廷｜MAGyP产量(千吨)",
        "freq": "monthly",
        "agg": "sum",
        "date_mode": "period_ym_col",
        "cast_numeric": True,
    },
    # ══════════════ 乌拉圭 ══════════════
    {
        "db": "cattle_uruguay.db",
        "table": "inac_faena_bovinos_mensual",
        "filters": {},
        "value_col": "total",
        "col_key": "cattle_uruguay_inac_slaughter_total",
        "country": "uruguay",
        "label": "乌拉圭｜INAC屠宰总量(头)",
        "freq": "monthly",
        "agg": "sum",
        "date_mode": "year_month_cols",
    },
    {
        "db": "cattle_uruguay.db",
        "table": "inac_exportacion_destino",
        "filters": {"pais": "REPÚBLICA POPULAR CHINA"},
        "value_col": "value",
        "col_key": "cattle_uruguay_inac_export_to_china_usd_mil",
        "country": "uruguay",
        "label": "乌拉圭｜INAC对华出口额(千美元)",
        "freq": "monthly",
        "agg": "sum",
        "date_mode": "year_month_cols",
        "unit_note": "千美元, 非重量",
    },
    # ══════════════ 澳大利亚 ══════════════
    # 2026-09-06 治理：MLA 已并入 cattle_australia.db（原 cattle_mla.db 删除）
    {
        "db": "cattle_australia.db",
        "table": "mla_report1_exports",
        "filters": {"country_desc": "China", "meat_type_group_desc": "Beef And Veal"},
        "value_col": "weight_amt",
        "col_key": "cattle_australia_mla_export_to_china_kg",
        "country": "australia",
        "label": "澳大利亚｜MLA对华牛肉出口(kg)",
        "freq": "monthly",
        "agg": "sum",
        "date_mode": "result_date_col",
    },
    # ══════════════ 新西兰 (周频→月聚合) ══════════════
    {
        "db": "cattle_new_zealand.db",
        "table": "nz_weekly_slaughter",
        "filters": {"category": "Main", "type": "Total Beef", "area": "National"},
        "value_col": "thisperiod",
        "col_key": "cattle_new_zealand_weekly_slaughter",
        "country": "new_zealand",
        "label": "新西兰｜周度屠宰量(月求和)",
        "freq": "weekly",
        "agg": "sum",
        "date_mode": "season_week",
        "unit_note": "周度→月sum, season(10月-9月)+week推算日期",
    },
    # ══════════════ 美国 ══════════════
    {
        "db": "cattle_usa.db",
        "table": "usda_meat_stats",
        "filters": {"commodity_desc": "Beef", "attribute_desc": "Commercial production"},
        "value_col": "amount",
        "col_key": "cattle_usa_usda_beef_production",
        "country": "usa",
        "label": "美国｜USDA牛肉商业产量(百万磅)",
        "freq": "monthly",
        "agg": "sum",
        "date_mode": "timeperiod_desc",
        "cast_numeric": True,
        "unit_note": "百万磅 (Million lbs)",
    },
]


# ── 日期解析辅助 ──────────────────────────────────────────────────────────────


def _parse_year_month(date_index: pd.DatetimeIndex, year_col, month_col) -> pd.DatetimeIndex:
    """year + month 列 → DatetimeIndex（月初）"""
    return pd.to_datetime(
        year_col.astype(str) + "-" + month_col.astype(str).str.zfill(2) + "-01",
        errors="coerce",
    )


def _parse_period_ym(date_index_unused: pd.DatetimeIndex, period_col) -> pd.DatetimeIndex:
    """period (YYYY-MM) → DatetimeIndex（月初）"""
    return pd.to_datetime(period_col, errors="coerce")


def _parse_result_date(date_index_unused: pd.DatetimeIndex, date_col) -> pd.DatetimeIndex:
    """result_date (YYYY-MM-DD) → DatetimeIndex"""
    return pd.to_datetime(date_col, errors="coerce")


def _parse_timeperiod_desc(date_index_unused: pd.DatetimeIndex, tp_col) -> pd.DatetimeIndex:
    """timeperiod_desc (Jan-2025) → DatetimeIndex"""
    return pd.to_datetime(tp_col, format="%b-%Y", errors="coerce")


def _parse_quarterly_period(date_index_unused: pd.DatetimeIndex, period_col) -> pd.DatetimeIndex:
    """period (1º trimestre 2025) → 季度第一个月的 DatetimeIndex"""
    dates = []
    for val in period_col:
        if pd.isna(val):
            dates.append(pd.NaT)
            continue
        val_str = str(val)
        # 匹配: "1º trimestre 2025", "4o trimestre 2024" 等
        m = re.match(r"(\d+)[ºo]\s*trimestre\s*(\d{4})", val_str, re.IGNORECASE)
        if m:
            q = int(m.group(1))
            yr = int(m.group(2))
            month = (q - 1) * 3 + 1
            dates.append(pd.Timestamp(year=yr, month=month, day=1))
        else:
            dates.append(pd.NaT)
    return pd.DatetimeIndex(dates)


def _parse_season_week(date_index_unused: pd.DatetimeIndex, season_col, week_col) -> pd.DatetimeIndex:
    """season (2025-2026) + week (15) → 周日期的 DatetimeIndex

    NZ 屠宰年度: 10月1日 ~ 次年9月30日
    第1周 = 10月第一周
    """
    dates = []
    for s, w in zip(season_col, week_col, strict=False):
        if pd.isna(s) or pd.isna(w):
            dates.append(pd.NaT)
            continue
        s_str = str(s).strip()
        try:
            w_int = int(str(w).strip())
        except (ValueError, TypeError):
            dates.append(pd.NaT)
            continue
        parts = s_str.split("-")
        if len(parts) != 2:
            dates.append(pd.NaT)
            continue
        try:
            start_year = int(parts[0])
        except ValueError:
            dates.append(pd.NaT)
            continue
        # NZ 屠宰年度从10月开始，第1周 = 10月第一周
        # 10月1日 + (week-1)*7 天
        season_start = pd.Timestamp(year=start_year, month=10, day=1)
        dt = season_start + pd.Timedelta(days=(w_int - 1) * 7)
        dates.append(dt)
    return pd.DatetimeIndex(dates)


# ── 单特征加载 ────────────────────────────────────────────────────────────────


def _load_single_feature(defn: dict[str, Any], date_index: pd.DatetimeIndex) -> pd.Series:
    """加载单个供给端特征，对齐到 date_index。"""
    db_path = _DB_ROOT / defn["db"]
    if not db_path.exists():
        logger.warning("DB 不存在: %s，跳过 %s", db_path, defn["col_key"])
        return pd.Series(index=date_index, dtype=float, name=defn["col_key"])

    try:
        conn = sqlite3.connect(str(db_path), timeout=30)
    except Exception:
        logger.exception("DB 连接失败: %s", db_path)
        return pd.Series(index=date_index, dtype=float, name=defn["col_key"])

    try:
        table = defn["table"]
        # 构建 WHERE 子句
        filters = defn.get("filters", {})
        where_clauses = []
        params: list[Any] = []
        for k, v in filters.items():
            where_clauses.append(f'"{k}" = ?')
            params.append(v)
        where_sql = ("WHERE " + " AND ".join(where_clauses)) if where_clauses else ""

        query = f'SELECT * FROM "{table}" {where_sql}'
        df = pd.read_sql_query(query, conn, params=params)
    finally:
        conn.close()

    if df.empty:
        logger.info("特征 %s 无数据（表 %s）", defn["col_key"], table)
        return pd.Series(index=date_index, dtype=float, name=defn["col_key"])

    value_col = defn["value_col"]
    cast_numeric = defn.get("cast_numeric", False)

    if cast_numeric:
        df[value_col] = pd.to_numeric(df[value_col], errors="coerce")
    else:
        df[value_col] = pd.to_numeric(df[value_col], errors="coerce")

    # 日期解析
    date_mode = defn["date_mode"]
    if date_mode == "year_month_cols":
        df["_date"] = _parse_year_month(date_index, df["year"], df["month"])
    elif date_mode == "period_ym_col":
        df["_date"] = _parse_period_ym(date_index, df["period"])
    elif date_mode == "result_date_col":
        df["_date"] = _parse_result_date(date_index, df["result_date"])
    elif date_mode == "timeperiod_desc":
        df["_date"] = _parse_timeperiod_desc(date_index, df["timeperiod_desc"])
    elif date_mode == "period_quarterly":
        df["_date"] = _parse_quarterly_period(date_index, df["period"])
    elif date_mode == "season_week":
        df["_date"] = _parse_season_week(date_index, df["season"], df["week"])
    else:
        logger.warning("未知 date_mode: %s", date_mode)
        return pd.Series(index=date_index, dtype=float, name=defn["col_key"])

    df = df.dropna(subset=["_date"]).sort_values("_date").reset_index(drop=True)

    freq = defn["freq"]
    agg = defn["agg"]

    if freq == "weekly":
        # 周频 → 月频：先按周 sum，再 resample 到月
        weekly = df.groupby("_date")[value_col].sum().sort_index()
        monthly = weekly.resample("M").sum(min_count=1)
    elif freq == "quarterly":
        if agg == "quarterly_avg":
            # 季度总量 → 除以3 → 月均
            qtrly = df.groupby("_date")[value_col].sum().sort_index()
            # 季度第一天 → 月末，然后除以3
            monthly = qtrly.resample("M").ffill() / 3.0
        else:
            monthly = df.groupby("_date")[value_col].sum().sort_index().resample("M").ffill()
    else:
        # 月频
        monthly = df.groupby("_date")[value_col].agg(agg if agg != "quarterly_avg" else "sum").sort_index()

    # 转换到月初时间戳（对齐 date_index 格式）
    monthly.index = monthly.index.to_period("M").to_timestamp()

    # 对齐到 date_index
    series = monthly.reindex(date_index)
    series.name = defn["col_key"]
    return series


# ── 公共接口 ──────────────────────────────────────────────────────────────────


def load_cattle_supply_features(date_index: pd.DatetimeIndex) -> dict[str, pd.Series]:
    """加载全部供给端外生特征，对齐到 date_index。

    Args:
        date_index: 月频日期索引（月初时间戳）

    Returns:
        {col_key: pd.Series} — 10个供给端特征列
    """
    result: dict[str, pd.Series] = {}
    success = 0
    for defn in _CATTLE_FEATURE_DEFS:
        try:
            series = _load_single_feature(defn, date_index)
            if series.notna().any():
                success += 1
            result[defn["col_key"]] = series
        except Exception:
            logger.exception("加载特征失败: %s", defn["col_key"])
            result[defn["col_key"]] = pd.Series(index=date_index, dtype=float, name=defn["col_key"])

    logger.info("供给端特征加载完成: %d/%d 列有数据", success, len(_CATTLE_FEATURE_DEFS))
    return result


def get_cattle_feature_columns() -> list[dict[str, Any]]:
    """返回供给端特征列的元数据（供 training_feature_plan 注册）。

    每项: {col_key, col_label, source, country_key, training_rule, unit_note?}
    """
    columns: list[dict[str, Any]] = []
    for defn in _CATTLE_FEATURE_DEFS:
        country_key = defn["country"]
        country_label = _COUNTRY_LABELS.get(country_key, country_key)
        freq_desc = {
            "monthly": "月频",
            "quarterly": "季频→月均",
            "weekly": "周频→月求和",
        }.get(defn["freq"], defn["freq"])

        meta: dict[str, Any] = {
            "col_key": defn["col_key"],
            "col_label": defn["label"],
            "source": "供给端",
            "country_key": country_key,
            "training_rule": f"cattle供给端 {country_label} {defn['label'].split('｜')[-1] if '｜' in defn['label'] else defn['label']} ({freq_desc})",
        }
        if defn.get("unit_note"):
            meta["unit_note"] = defn["unit_note"]
        columns.append(meta)

    return columns
