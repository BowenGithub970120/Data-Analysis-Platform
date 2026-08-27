"""
后端数据清洗模块 — 从前端 data-cleaner.ts 迁移的 24 条清洗规则。

在数据采集阶段（adapter 下载数据后、写入源 DB 前）执行清洗，
确保进入 SQLite 的数据已经是干净的。

迁移自: src/utils/cattle-global/data-cleaner.ts (867行)
迁移时间: 2026-07-17
"""

from __future__ import annotations

import logging
import re
from datetime import datetime

logger = logging.getLogger(__name__)

# ── 解析错误计数（2026-08-27 数据真实性红线）──
# 清洗层禁止把解析失败静默记为 0.0 假零（假零与真实 0 无法区分，会污染
# 聚合/均值/同比计算）。解析失败应保留原值或置 None，并调用
# _record_parse_error() 记录错误（计数器 + warning 日志）。
parse_error_count: int = 0


def _record_parse_error(column: str, raw_value: object) -> None:
    """记录一次数值解析失败（计数器 + warning 日志），不抛异常。

    Args:
        column: 出错的列名
        raw_value: 原始值（可能无法安全打印，仅用于日志）
    """
    global parse_error_count
    parse_error_count += 1
    logger.warning(
        "data_cleaner parse error #%d: column=%r raw_value=%r — value set to NULL",
        parse_error_count,
        column,
        raw_value,
    )


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 规则 #1: USDA 屠宰表 — 跳过列名被标题行污染的行
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


def clean_usda_slaughter(rows: list[dict]) -> list[dict]:
    """过滤 usda_livestock_slaughter 表中列名被标题行污染的行。"""
    return [
        row
        for row in rows
        if not (
            (row.get("1") is not None and _is_nonnumeric(row.get("1")))
            or (row.get("t") is not None and _is_nonnumeric(row.get("t")))
        )
    ]


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 规则 #2: 新西兰周度屠宰 — TEXT → number
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

_NZ_SLAUGHTER_NUMERIC_COLS = {"thisperiod", "lastperiod", "thiscumulative", "lastcumulative"}


def cast_nz_slaughter_values(rows: list[dict]) -> list[dict]:
    """将新西兰周度屠宰的文本数值列转为数字。"""
    for row in rows:
        for col in _NZ_SLAUGHTER_NUMERIC_COLS:
            if col in row:
                try:
                    row[col] = float(row[col]) if row[col] is not None else None
                except (ValueError, TypeError):
                    _record_parse_error(col, row[col])
                    row[col] = None
    return rows


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 规则 #3: FAO 价格 — TEXT value → number
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


def cast_fao_price_value(rows: list[dict]) -> list[dict]:
    """将 FAO 价格的文本 value 列转为数字。"""
    for row in rows:
        if "value" in row:
            try:
                row["value"] = float(row["value"]) if row["value"] is not None else None
            except (ValueError, TypeError):
                _record_parse_error("value", row["value"])
                row["value"] = None
    return rows


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 规则 #4: 欧盟牛群存栏 — geo/animals 为空时过滤
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


def fix_euro_cattle_herds(rows: list[dict]) -> list[dict]:
    """过滤欧盟牛群存栏中 geo 和 animals 都为空的行，并 cast value 为数字。"""
    result = []
    for row in rows:
        if not row.get("geo") and not row.get("animals"):
            continue
        if row.get("value") is None:
            continue
        try:
            row["value"] = float(row["value"]) if row["value"] is not None else None
        except (ValueError, TypeError):
            _record_parse_error("value", row["value"])
            row["value"] = None
        result.append(row)
    return result


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 规则 #5 + #13: 阿根廷屠宰/magyp — 所有数值列为 TEXT，需 cast
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

_ARG_NON_NUMERIC_COLS = {
    "id",
    "row_hash",
    "crawled_at",
    "period",
    "Mes",
    "Ano",
    "year",
    "month",
    "Periodo",
    "periodo",
    "periodo_es",
    "mes_anio",
}


def cast_arg_slaughter_values(rows: list[dict]) -> list[dict]:
    """将阿根廷屠宰/magyp 表中所有数值列从 TEXT 转为 number。"""
    for row in rows:
        for key in list(row.keys()):
            if key in _ARG_NON_NUMERIC_COLS:
                continue
            val = row[key]
            if val is not None:
                try:
                    row[key] = float(str(val).replace(",", ""))
                except (ValueError, TypeError):
                    _record_parse_error(key, val)
                    row[key] = None
    return rows


# 别名，保持命名一致性
cast_magyp_values = cast_arg_slaughter_values


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 规则 #6: 乌拉圭 INAC 周度屠宰 — 前 4-5 行西班牙语标题行过滤
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


def clean_inac_weekly_slaughter(rows: list[dict]) -> list[dict]:
    """过滤乌拉圭 INAC 周度屠宰中的西班牙语标题行。"""
    return [row for row in rows if re.match(r"^\d{4}-\d{2}-\d{2}", str(row.get("start_date", "")).strip())]


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 规则 #7: 乌拉圭 INAC dressing DCP3 — 前 4 行西班牙语标题
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


def clean_inac_weekly_dressing(rows: list[dict]) -> list[dict]:
    """过滤乌拉圭 INAC dressing DCP3 中的西班牙语标题行。"""
    return [row for row in rows if re.match(r"^\d{4}-\d{2}-\d{2}", str(row.get("start_date", "")).strip())]


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 规则 #8: 巴西 IBGE slaughter — period 字段葡语季度 → 标准格式
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

_IBGE_PERIOD_KEYS = {"period", "trimestre", "Periodo", "TRIMESTRE"}
_IBGE_PERIOD_RE = re.compile(r"^(\d+)[ºª°]?\s*trimestre\s+(\d{4})$", re.IGNORECASE)


def clean_brazil_ibge_period(rows: list[dict]) -> list[dict]:
    """将巴西 IBGE period 字段从 '1º trimestre 1997' 转为 '1997-Q1'。"""
    for row in rows:
        for key in _IBGE_PERIOD_KEYS:
            v = row.get(key)
            if v and isinstance(v, str):
                m = _IBGE_PERIOD_RE.match(v.strip())
                if m:
                    row[key] = f"{m.group(2)}-Q{m.group(1)}"
    return rows


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 规则 #9: 新西兰 livestock — year 字段是 "As at June 30 1994" 文本
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


def clean_nz_livestock_year(rows: list[dict]) -> list[dict]:
    """从新西兰 livestock 的 year 字段提取四位年份数字。"""
    for row in rows:
        if isinstance(row.get("year"), str):
            m = re.search(r"(\d{4})", row["year"])
            if m:
                row["year"] = m.group(1)
    return rows


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 规则 #10: 美国 USDA dairy — 日期分散在多列，拼接为统一 date 列
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

_USDA_DAIRY_QUARTER_MAP = {
    "JAN-MAR": "01",
    "APR-JUN": "04",
    "JUL-SEP": "07",
    "OCT-DEC": "10",
}


def clean_usda_dairy_period(rows: list[dict]) -> list[dict]:
    """将 USDA dairy 表中分散的年/期/时间段拼接为统一 date 列。"""
    for row in rows:
        if row.get("date") or row.get("period_date"):
            continue
        year = str(row.get("year_id", "")).strip()
        if not year:
            continue
        period = str(row.get("period", "")).strip().upper()
        timeperiod_id = str(row.get("timeperiod_id", "")).strip()

        # 月度: timeperiod_id 为 "1"-"12"
        if timeperiod_id and re.match(r"^\d{1,2}$", timeperiod_id):
            m = int(timeperiod_id)
            if 1 <= m <= 12:
                row["date"] = f"{year}-{m:02d}-01"
                continue

        # 季度
        if period in _USDA_DAIRY_QUARTER_MAP:
            row["date"] = f"{year}-{_USDA_DAIRY_QUARTER_MAP[period]}-01"
        elif period == "ANNUAL":
            row["date"] = f"{year}-01-01"
        else:
            row["date"] = f"{year}-01-01"
    return rows


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 规则 #11: 美国 USDA slaughter_* — row_type HTML 残渣过滤
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

_USDA_VALID_ROW_TYPES = {"d"}


def clean_usda_slaughter_html_residue(rows: list[dict]) -> list[dict]:
    """过滤 USDA slaughter 表中的 HTML 残渣行（仅保留 row_type='d'）。"""
    return [
        row
        for row in rows
        if str(row.get("row_type", "")).strip() in ("",)
        or str(row.get("row_type", "")).strip() in _USDA_VALID_ROW_TYPES
    ]


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 规则 #12: 加拿大 StatCan — REF_DATE 半年分割
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

_STATCAN_SURVEY_MONTH = {
    "january to june": "01",
    "july to december": "07",
    "at january 1": "01",
    "at july 1": "07",
    "annual": "01",
}


def clean_statcan_survey_date(rows: list[dict]) -> list[dict]:
    """将加拿大 StatCan 的 REF_DATE + Survey_date 拼接为标准 date。"""
    for row in rows:
        if row.get("date"):
            continue
        ref_date = str(row.get("REF_DATE", row.get("ref_date", ""))).strip()
        survey_date = str(row.get("Survey_date", row.get("survey_date", ""))).strip().lower()
        if not ref_date:
            continue
        year_match = re.match(r"^\d{4}", ref_date)
        if not year_match:
            continue
        year = year_match.group(0)
        month = _STATCAN_SURVEY_MONTH.get(survey_date)
        if month:
            row["date"] = f"{year}-{month}-01"
        elif re.match(r"^\d{4}-\d{2}$", ref_date):
            row["date"] = f"{ref_date}-01"
        elif re.match(r"^\d{4}$", ref_date):
            row["date"] = f"{ref_date}-01-01"
    return rows


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 规则 #14: 美国 USDA dairy_cows_state — year/value 文本 cast + date
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


def clean_usda_dairy_cows_state(rows: list[dict]) -> list[dict]:
    """清洗 USDA dairy_cows_state: value cast, year trim, 添加 date。"""
    for row in rows:
        if row.get("value") is not None:
            try:
                row["value"] = float(str(row["value"]).replace(",", ""))
            except (ValueError, TypeError):
                _record_parse_error("value", row["value"])
                row["value"] = None
        if isinstance(row.get("year"), str):
            row["year"] = row["year"].strip()
        if not row.get("date") and row.get("year"):
            row["date"] = f"{row['year']}-01-01"
    return rows


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 规则 #15: 美国 USDA dairy_situation — year + period + timeperiod_id 拼接
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


def clean_usda_dairy_situation(rows: list[dict]) -> list[dict]:
    """清洗 USDA dairy_situation: Value cast, 添加 date。"""
    for row in rows:
        for key in ("Value", "value"):
            if key in row and row[key] is not None:
                try:
                    row[key] = float(str(row[key]).replace(",", ""))
                except (ValueError, TypeError):
                    _record_parse_error(key, row[key])
                    row[key] = None
        if isinstance(row.get("timeperiod_id"), str):
            row["timeperiod_id"] = row["timeperiod_id"].strip()
        if not row.get("date") and row.get("year_id"):
            year = str(row["year_id"]).strip()
            tp = str(row.get("timeperiod_id", "")).strip()
            if re.match(r"^\d{1,2}$", tp):
                m = int(tp)
                if 1 <= m <= 12:
                    row["date"] = f"{year}-{m:02d}-01"
                    continue
            row["date"] = f"{year}-01-01"
    return rows


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 规则 #16: 美国 USDA *_supply / *_herd / *_feeding — text 数值列 cast + date
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


def cast_usda_text_number(rows: list[dict]) -> list[dict]:
    """清洗 USDA supply/herd/feeding: amount/value cast, 添加 date。"""
    for row in rows:
        for key in ("amount", "value", "Value"):
            if key in row and row[key] is not None:
                try:
                    row[key] = float(str(row[key]).replace(",", ""))
                except (ValueError, TypeError):
                    _record_parse_error(key, row[key])
                    row[key] = None
        if not row.get("date"):
            year = str(row.get("year_id", "")).strip()
            if year:
                month = str(row.get("month_id", "")).strip()
                if month and re.match(r"^\d{1,2}$", month):
                    m = int(month)
                    if 1 <= m <= 12:
                        row["date"] = f"{year}-{m:02d}-01"
                        continue
                row["date"] = f"{year}-01-01"
    return rows


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 规则 #17: 乌拉圭 inac_precios — variacao "16,59%" → 16.59
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

_INAC_PRECIOS_NUMERIC_COLS = {
    "precio_actual",
    "precio_anterior",
    "value",
    "usd_mensual",
    "usd_acumulado",
}


def clean_inac_precios(rows: list[dict]) -> list[dict]:
    """清洗乌拉圭 inac_precios: variacao 百分比文本 + 数值列 cast。"""
    for row in rows:
        for key in ("variacao", "variacion"):
            if key in row and isinstance(row[key], str):
                s = row[key].replace("%", "").replace(" ", "").replace(",", ".")
                try:
                    row[key] = float(s) if s else None
                except ValueError:
                    _record_parse_error(key, row[key])
                    row[key] = None
        for key in _INAC_PRECIOS_NUMERIC_COLS:
            if key in row and isinstance(row[key], str):
                try:
                    row[key] = float(row[key].replace(",", ""))
                except ValueError:
                    pass
    return rows


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 规则 #18: 欧洲 month_period — 英文双月文本转 YYYY-MM
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

_EURO_MONTH_PERIOD = {
    "january": 1,
    "february": 2,
    "march": 3,
    "april": 4,
    "may": 5,
    "june": 6,
    "july": 7,
    "august": 8,
    "september": 9,
    "october": 10,
    "november": 11,
    "december": 12,
}


def clean_euro_month_period(rows: list[dict]) -> list[dict]:
    """将欧洲 month_period 从 'May-June' 转为 YYYY-MM-01。"""
    for row in rows:
        if row.get("date"):
            continue
        mp = str(row.get("month_period", "")).strip().lower()
        year = row.get("year")
        if not mp or not year:
            continue
        first_month = re.split(r"[-\s]", mp, maxsplit=1)[0]
        month = _EURO_MONTH_PERIOD.get(first_month)
        if month:
            row["date"] = f"{year}-{month:02d}-01"
    return rows


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 规则 #19: 欧洲数据 date 列统一
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


def clean_euro_annual_to_date(rows: list[dict]) -> list[dict]:
    """统一欧洲数据表的 date 列。"""
    for row in rows:
        if row.get("date"):
            continue
        if row.get("period") and re.match(r"^\d{4}-\d{2}", str(row["period"])):
            row["date"] = str(row["period"])[:10] + "-01"
        elif row.get("year"):
            row["date"] = f"{row['year']}-01-01"
    return rows


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 规则 #20: NASS Value 千分位清洗 + 完整 date 列构造
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

_NASS_MONTH_MAP = {
    "JAN": 1,
    "FEB": 2,
    "MAR": 3,
    "APR": 4,
    "MAY": 5,
    "JUN": 6,
    "JUL": 7,
    "AUG": 8,
    "SEP": 9,
    "OCT": 10,
    "NOV": 11,
    "DEC": 12,
}
_NASS_QUARTER_MAP = {
    "FIRST OF JAN": 1,
    "FIRST OF FEB": 2,
    "FIRST OF MAR": 3,
    "FIRST OF APR": 4,
    "FIRST OF MAY": 5,
    "FIRST OF JUN": 6,
    "FIRST OF JUL": 7,
    "FIRST OF AUG": 8,
    "FIRST OF SEP": 9,
    "FIRST OF OCT": 10,
    "FIRST OF NOV": 11,
    "FIRST OF DEC": 12,
    "END OF DEC": 12,
    "END OF JUN": 6,
    "END OF MAR": 3,
    "END OF SEP": 9,
}


def clean_nass_value(rows: list[dict]) -> list[dict]:
    """清洗 NASS Value: 千分位逗号去除 + freq_desc 日期拼接。"""
    for row in rows:
        # Value 去逗号 + cast
        if isinstance(row.get("Value"), str):
            stripped = row["Value"].replace(",", "").strip()
            try:
                row["Value"] = float(stripped) if stripped else None
            except ValueError:
                _record_parse_error("Value", row["Value"])
                row["Value"] = None
        elif row.get("Value") is None:
            row["Value"] = None

        if not row.get("date"):
            year = str(row.get("year", "")).strip()
            if not year:
                continue
            freq = str(row.get("freq_desc", "")).strip().upper()
            ref = str(row.get("reference_period_desc", "")).strip().upper()

            if freq == "ANNUAL" or ref in ("YEAR", "MARKETING YEAR"):
                row["date"] = f"{year}-01-01"
            elif freq == "MONTHLY" and ref in _NASS_MONTH_MAP:
                m = _NASS_MONTH_MAP[ref]
                row["date"] = f"{year}-{m:02d}-01"
            elif freq == "POINT IN TIME" and ref in _NASS_QUARTER_MAP:
                m = _NASS_QUARTER_MAP[ref]
                row["date"] = f"{year}-{m:02d}-01"
            else:
                row["date"] = f"{year}-01-01"
    return rows


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 规则 #21: FAO element 归一化 + date 列
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

_FAO_ELEMENT_MAP = {
    "Producer Price (USD/tonne)": "usd",
    "Producer Price (LCU/tonne)": "lcu",
    "Producer Price (SLC/tonne)": "slc",
    "Producer Price Index (2014-2016 = 100)": "index",
}


def clean_fao_element(rows: list[dict]) -> list[dict]:
    """归一化 FAO element 字段 + value cast + 添加 date。"""
    for row in rows:
        elem = str(row.get("element", "")).strip()
        norm = _FAO_ELEMENT_MAP.get(elem)
        if norm:
            row["normalized_element"] = norm
        if not row.get("date"):
            year = str(row.get("year", "")).strip()
            if year:
                row["date"] = f"{year}-01-01"
        if isinstance(row.get("value"), str):
            try:
                row["value"] = float(row["value"])
            except ValueError:
                _record_parse_error("value", row["value"])
                row["value"] = None
    return rows


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 规则 #22: 乌拉圭 inac_exportacion_evolucion 未来月份占位过滤
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


def clean_inac_exportacion_evolucion(rows: list[dict], now: datetime | None = None) -> list[dict]:
    """过滤乌拉圭 inac_exportacion_evolucion 中的未来月份占位行。

    Args:
        rows: 待清洗的行列表
        now: 可选的时间参考点（用于测试和幂等性），默认使用数据中的最大日期
    """
    if now is None:
        # 使用数据中的最大年份月份作为参考点，确保幂等性
        max_year = 0
        max_month = 0
        for row in rows:
            y = int(row.get("ano", 0) or 0)
            m = int(row.get("mes", 0) or 0)
            if y > max_year or (y == max_year and m > max_month):
                max_year = y
                max_month = m
        now = datetime(max_year, max_month, 1) if max_year > 0 else datetime.utcnow()
    current_year = now.year
    current_month = now.month
    return [
        row
        for row in rows
        if not (
            (
                int(row.get("ano", 0) or 0) > current_year
                or (int(row.get("ano", 0) or 0) == current_year and int(row.get("mes", 0) or 0) > current_month)
            )
            and float(row.get("total_usd_mil", 0) or 0) == 0
        )
    ]


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 规则 #23: Argentina magyp 西语列名映射为英文短名
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

_ARG_MAGYP_COLUMN_MAP = {
    "TRANSFORMACIÓN / Faena Total País (Cabezas)": "faena_total_cabezas",
    "TRANSFORMACIÓN / % Hembras": "pct_hembras",
    "TRANSFORMACIÓN / Producción    (en miles de toneladas res con hueso)": "produccion_miles_ton",
    "TRANSFORMACIÓN / Producción (en miles de toneladas res con hueso)": "produccion_miles_ton",
    "TRANSFORMACIÓN / Peso promedio Res": "peso_promedio_res",
    "CLASIFICACIÓN POR SEXO Y EDAD / Vaquillonas": "vaquillonas",
    "CLASIFICACIÓN POR SEXO Y EDAD / Vacas": "vacas",
    "CLASIFICACIÓN POR SEXO Y EDAD / MEJ": "mej",
    "CLASIFICACIÓN POR SEXO Y EDAD / Novillitos": "novillitos",
    "CLASIFICACIÓN POR SEXO Y EDAD / Novillos": "novillos",
    "CLASIFICACIÓN POR SEXO Y EDAD / Toros": "toros",
    "TERNERO 160-180 / Precio (KgVivo en Pesos)": "ternero_precio_pesos",
    "TERNERO / Precio (KgVivo en Pesos)": "ternero_precio_pesos",
    "LIVIANO HASTA 390 Kg Vivo / Precio (KgVivo en Pesos)": "liviano_precio_pesos",
    "NOVILLOS / Precio (KgVivo en Pesos)": "novillos_precio_pesos",
    "NOVILLOS / Precio (Kg Vivo en Dólares)": "novillos_precio_usd",
    "MINORISTA / Precio integrado 4 cortes INDEC [$/Kg]": "minorista_precio_indec",
    "MERCADO INTERNO / Consumo Aparente (en miles de toneladas res  c/hueso)": "consumo_aparente_miles_ton",
    "MERCADO INTERNO / Consumo per Capita (Kg./Hab.)": "consumo_per_capita",
    "MERCADO INTERNO / PER CAPITA - PROMEDIO MOVIL\n[kg./hab./año]": "consumo_per_capita_movil",
    "EXPORTACION DE CARNE VACUNA / Volumen                 (en toneladas equivalentes  res con hueso)": "export_volumen_ton",
    "EXPORTACION DE CARNE VACUNA / Volumen (en toneladas equivalentes  res con hueso)": "export_volumen_ton",
    "EXPORTACION DE CARNE VACUNA / Valor                        (en Miles de USD)": "export_valor_miles_usd",
    "EXPORTACION DE CARNE VACUNA / Valor (en Miles de USD)": "export_valor_miles_usd",
    "EXPORTACION DE CARNE VACUNA / Precio (USD/toneladas res c/hueso)": "export_precio_usd_ton",
    "Mes/Año": "mes_anio",
    "Mes y año": "mes_anio",
    "Periodo": "periodo",
    "Periodo_2_es": "periodo_es",
    "Argentina": "argentina",
    "Brasil - SP (San Pablo)": "brasil_sp",
    "Brasil - MT (Rondonópolis)": "brasil_mt",
    "Brasil - MS (Três Lagoas)": "brasil_ms",
    "Uruguay": "uruguay",
    "Paraguay": "paraguay",
    "EE.UU / Novillo Choice": "usa_novillo_choice",
}

_ARG_MAGYP_NON_NUMERIC_NORM = {
    "period",
    "row_hash",
    "crawled_at",
    "year",
    "month",
    "mes_anio",
    "periodo",
    "periodo_es",
}


def clean_arg_magyp_columns(rows: list[dict]) -> list[dict]:
    """将阿根廷 magyp 表的西语长列名映射为 normalized_* 英文短名。"""
    for row in rows:
        for es_name, en_name in _ARG_MAGYP_COLUMN_MAP.items():
            if es_name in row:
                row[f"normalized_{en_name}"] = row[es_name]
                if en_name not in _ARG_MAGYP_NON_NUMERIC_NORM:
                    val = row[es_name]
                    if val is not None:
                        try:
                            row[f"normalized_{en_name}"] = float(str(val).replace(",", ""))
                        except (ValueError, TypeError):
                            _record_parse_error(f"normalized_{en_name}", val)
                            row[f"normalized_{en_name}"] = None
    return rows


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 通用清洗调度表 — 按 (source_db, table_name) 映射清洗函数
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

CLEANING_RULES: list[tuple[str, str, callable]] = [
    # USA
    ("usa", "usda_livestock_slaughter", clean_usda_slaughter),
    ("usa", "usda_dairy_annual", clean_usda_dairy_period),
    ("usa", "usda_dairy_milk_prod", clean_usda_dairy_period),
    ("usa", "usda_dairy_milk_supply", clean_usda_dairy_period),
    ("usa", "usda_dairy_product_supply", clean_usda_dairy_period),
    ("usa", "usda_dairy_situation", clean_usda_dairy_situation),
    ("usa", "usda_meat_stats", clean_usda_dairy_period),
    ("usa", "usda_meat_supply", clean_usda_dairy_period),
    ("usa", "usda_livestock_prices", clean_usda_dairy_period),
    ("usa", "usda_wholesale_prices", clean_usda_dairy_period),
    ("usa", "usda_slaughter_cattle_commercial", clean_usda_slaughter_html_residue),
    ("usa", "usda_slaughter_cattle_fi", clean_usda_slaughter_html_residue),
    ("usa", "usda_slaughter_calves_commercial", clean_usda_slaughter_html_residue),
    ("usa", "usda_slaughter_avg_dressed_weight", clean_usda_slaughter_html_residue),
    ("usa", "usda_slaughter_avg_live_weight", clean_usda_slaughter_html_residue),
    ("usa", "usda_slaughter_pct_change", clean_usda_slaughter_html_residue),
    ("usa", "usda_slaughter_red_meat_comm", clean_usda_slaughter_html_residue),
    ("usa", "usda_slaughter_red_meat_prod", clean_usda_slaughter_html_residue),
    ("usa", "usda_slaughter_red_meat_prod_state", clean_usda_slaughter_html_residue),
    ("usa", "usda_slaughter_hogs_fi", clean_usda_slaughter_html_residue),
    ("usa", "usda_slaughter_sheep_fi", clean_usda_slaughter_html_residue),
    ("usa", "usda_cattle_all_inventory", clean_usda_slaughter_html_residue),
    ("usa", "usda_cattle_calf_crop", clean_usda_slaughter_html_residue),
    ("usa", "usda_cattle_cows", clean_usda_slaughter_html_residue),
    ("usa", "usda_cattle_heifers", clean_usda_slaughter_html_residue),
    ("usa", "usda_cattle_inshipments", clean_usda_slaughter_html_residue),
    ("usa", "usda_cattle_inventory", clean_usda_slaughter_html_residue),
    ("usa", "usda_cattle_marketings", clean_usda_slaughter_html_residue),
    ("usa", "usda_cattle_operations", clean_usda_slaughter_html_residue),
    ("usa", "usda_cattle_steers", clean_usda_slaughter_html_residue),
    ("usa", "usda_dairy_cows_state", clean_usda_dairy_cows_state),
    ("usa", "usda_feeder_supply", cast_usda_text_number),
    ("usa", "usda_heifers_herd", cast_usda_text_number),
    ("usa", "usda_cattle_feeding", cast_usda_text_number),
    ("usa", "nass_cattle_data", clean_nass_value),
    # New Zealand
    ("new_zealand", "nz_weekly_slaughter", cast_nz_slaughter_values),
    ("new_zealand", "nz_livestock", clean_nz_livestock_year),
    # FAO
    ("fao", "fao_prices", cast_fao_price_value),
    ("fao", "fao_prices", clean_fao_element),
    # Argentina
    ("argentina", "magyp_cattle_slaughter", cast_arg_slaughter_values),
    ("argentina", "magyp_industry_indicators", clean_arg_magyp_columns),
    ("argentina", "magyp_cattle_price", clean_arg_magyp_columns),
    ("argentina", "magyp_monthly_summary", clean_arg_magyp_columns),
    # NOTE: magyp_mercosur_price / magyp_international_price are FROZEN snapshots
    # (ADR-002: MAGyP namespace = Argentina official data only; the source comparison
    # Excel is 404-deleted and, by governance decision, data stops at 2025-12 — this is
    # intentional, NOT a bug or missing fetch). Intentionally NOT registered for cleaning:
    # clean_arg_magyp_columns would add duplicate normalized_* columns that the frontend
    # renders as extra series. Restored to _TABLES on 2026-07-30; left uncleaned by design.
    # Uruguay
    ("uruguay", "inac_weekly_slaughter_bovinos", clean_inac_weekly_slaughter),
    ("uruguay", "inac_weekly_slaughter_ovinos", clean_inac_weekly_slaughter),
    ("uruguay", "inac_weekly_dressing_dcp3_bdd", clean_inac_weekly_dressing),
    ("uruguay", "inac_precios", clean_inac_precios),
    ("uruguay", "inac_exportacion_evolucion", clean_inac_exportacion_evolucion),
    # Brazil
    ("brazil", "ibge_slaughter_monthly", clean_brazil_ibge_period),
    ("brazil", "ibge_slaughter_state", clean_brazil_ibge_period),
    # Canada
    ("canada", "statcan_cattle_inventory", clean_statcan_survey_date),
    ("canada", "statcan_cattle_supply_disp", clean_statcan_survey_date),
    ("canada", "statcan_livestock_value_per_head", clean_statcan_survey_date),
    ("canada", "statcan_hog_carcass_grades", clean_statcan_survey_date),
    ("canada", "statcan_sheep_supply_disp", clean_statcan_survey_date),
    ("canada", "statcan_hog_stats", clean_statcan_survey_date),
    ("canada", "statcan_farm_product_prices", clean_statcan_survey_date),
    ("canada", "statcan_crop_acreage", clean_statcan_survey_date),
    ("canada", "statcan_seed_crush", clean_statcan_survey_date),
    # Europe
    ("europe", "euro_slaughter", clean_euro_month_period),
    ("europe", "euro_meat_prod", clean_euro_annual_to_date),
    ("europe", "euro_milk", clean_euro_annual_to_date),
    ("europe", "euro_cattle_herds_v2", clean_euro_annual_to_date),
    # P1 修复：补注册 euro_cattle_herds_v2 的 fix_euro_cattle_herds 规则
    ("europe", "euro_cattle_herds_v2", fix_euro_cattle_herds),
    # P1 修复：补注册 inac_weekly_dressing_dcp3_bdd 的 clean_inac_weekly_dressing 规则
    ("uruguay", "inac_weekly_dressing_dcp3_bdd", clean_inac_weekly_dressing),
]


def apply_cleaning(source_db: str, table_name: str, rows: list[dict]) -> list[dict]:
    """根据 (source_db, table_name) 查找并应用清洗规则。"""
    for rule_source, rule_table, cleaner in CLEANING_RULES:
        if rule_source == source_db and rule_table == table_name:
            rows = cleaner(rows)
    return rows


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 辅助函数
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


def _is_nonnumeric(val) -> bool:
    """检查值是否为非数字（字符串无法解析为数字）。"""
    if val is None:
        return False
    try:
        float(str(val))
        return False
    except (ValueError, TypeError):
        return True
