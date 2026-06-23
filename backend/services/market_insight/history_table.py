"""
历史行情表：长表架构（SQLite 读写、Excel 结构分析、字段解析、透视、分页查询）

重构说明
────────────
v2: 宽表 → 长表重构
- 上传时解析列名 → 展开为结构化长表行（market_import_monthly）
- 查询用 SQL WHERE + 索引代替 pandas 全量过滤
- API 响应格式不变，前端零改动
- 字典系统可关联（product_category / region_name → dict_items）
"""

from __future__ import annotations

import logging
import sqlite3
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from .config import (
    get_market_insight_runtime_config,
    get_market_insight_source_config,
    set_market_insight_source_config,
)
from .constants import (
    DEFAULT_RUNTIME_CONFIG,
    MARKET_INSIGHT_DB_FILE,
    _json_safe,
)
from .excel_parser import summarize_data_quality
from .result_builder import _build_market_insight_result

logger = logging.getLogger(__name__)

# ── 常量 ─────────────────────────────────────────────────────────────────────
# 数据源 sheet 名称到 source 标识的映射
SOURCE_TABLES = {
    "商务部": "mofcom",
    "汇易网": "huiyi",
    "海关": "customs",
    "巴西海关": "brazil_customs",
    # 兼容模式：单个 Sheet1 视为商务部格式
    "Sheet1": "mofcom",
}

HISTORY_FILTER_LABELS = {
    "sheet_name": "数据源",
    "product_category": "产品分类",
    "metric_name": "指标名称",
    "caliber": "数据口径",
    "region_name": "地区",
    "region_scope": "地区范围",
    "trade_mode": "贸易方式",
}
PIVOT_DIMENSION_LABELS = {
    "region_name": "地区",
    "product_display": "产品",
}
CALIBER_KEYWORDS = {
    "当期值",
    "下月预报",
    "下期预报",
    "当月值",
    "当月值(当月预报)",
    "累计值",
    "去年同比",
}
METRIC_KEYWORDS = {
    "到港数量",
    "装船数量",
    "进口数量",
    "进口金额",
    "进口均价",
    "出口单价",
    "出口数量",
}
REGION_SCOPE_COUNTRIES = {
    "阿根廷",
    "巴西",
    "乌拉圭",
    "澳大利亚",
    "新西兰",
    "美国",
    "加拿大",
    "俄罗斯",
    "白俄罗斯",
    "哈萨克斯坦",
    "南非",
    "玻利维亚",
    "哥伦比亚",
    "墨西哥",
    "巴拉圭",
    "智利",
    "乌兹别克斯坦",
    "乌克兰",
    "土耳其",
    "蒙古",
}
REGION_SCOPE_PROVINCES = {
    "北京",
    "天津",
    "上海",
    "重庆",
    "河北",
    "山西",
    "辽宁",
    "吉林",
    "黑龙江",
    "江苏",
    "浙江",
    "安徽",
    "福建",
    "江西",
    "山东",
    "河南",
    "湖北",
    "湖南",
    "广东",
    "海南",
    "四川",
    "贵州",
    "云南",
    "陕西",
    "甘肃",
    "青海",
    "内蒙古",
    "广西",
    "西藏",
    "宁夏",
    "新疆",
    "北京市",
    "天津市",
    "上海市",
    "重庆市",
    "河北省",
    "山西省",
    "辽宁省",
    "吉林省",
    "黑龙江省",
    "江苏省",
    "浙江省",
    "安徽省",
    "福建省",
    "江西省",
    "山东省",
    "河南省",
    "湖北省",
    "湖南省",
    "广东省",
    "海南省",
    "四川省",
    "贵州省",
    "云南省",
    "陕西省",
    "甘肃省",
    "青海省",
}

# ── 长表 Schema ──────────────────────────────────────────────────────────────
# trade_mode: 海关专用，存放贸易方式（一般贸易/保税监管/海关特殊监管/进料加工/其他/空）。
# region_scope 枚举扩展: 'all' | 'product' | 'country' | 'province' | 'trade_mode' | 'category'
#   - product/category: 总量类（按 8 位/4-6 位产品）
#   - trade_mode: 海关分贸易方式（数据已展开在 product 维度的 trade_mode 列）
#   - province: 分省份
#   - country: 汇易网分国家
#   - all: 合计
_LONG_TABLE_DDL = """
CREATE TABLE IF NOT EXISTS market_import_monthly (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    date        TEXT NOT NULL,
    source      TEXT NOT NULL,
    product_category TEXT,
    metric_name TEXT,
    caliber     TEXT,
    trade_mode  TEXT DEFAULT '',
    region_name TEXT,
    region_scope TEXT DEFAULT '',
    value       REAL,
    unit        TEXT DEFAULT '吨',
    field_name  TEXT DEFAULT '',
    UNIQUE(date, source, product_category, metric_name, caliber, trade_mode, region_name)
);
CREATE INDEX IF NOT EXISTS idx_import_date ON market_import_monthly(date);
CREATE INDEX IF NOT EXISTS idx_import_source ON market_import_monthly(source);
CREATE INDEX IF NOT EXISTS idx_import_region ON market_import_monthly(region_name);
CREATE INDEX IF NOT EXISTS idx_import_product ON market_import_monthly(product_category);
CREATE INDEX IF NOT EXISTS idx_import_metric ON market_import_monthly(metric_name);
CREATE INDEX IF NOT EXISTS idx_import_trade_mode ON market_import_monthly(trade_mode);
CREATE INDEX IF NOT EXISTS idx_import_region_scope ON market_import_monthly(region_scope);
"""

# 长表 ALTER 兼容补丁：旧库不存在 trade_mode / region_scope 索引时补齐
_LONG_TABLE_ALTER_COLUMNS = [
    "ALTER TABLE market_import_monthly ADD COLUMN trade_mode TEXT DEFAULT ''",
]


# ── 日期解析工具 ──────────────────────────────────────────────────────────────
def _normalize_series_dates(series: pd.Series) -> pd.Series:
    numeric_date = pd.to_numeric(series, errors="coerce")
    parsed_date = pd.Series(pd.NaT, index=series.index, dtype="datetime64[ns]")
    excel_serial_mask = numeric_date.notna() & numeric_date.between(20000, 80000)
    unix_seconds_mask = numeric_date.notna() & numeric_date.between(1_000_000_000, 2_000_000_000)
    unix_milliseconds_mask = numeric_date.notna() & numeric_date.between(1_000_000_000_000, 2_000_000_000_000)
    if excel_serial_mask.any():
        parsed_date.loc[excel_serial_mask] = pd.to_datetime(
            numeric_date.loc[excel_serial_mask], unit="D", origin="1899-12-30", errors="coerce"
        )
    if unix_seconds_mask.any():
        parsed_date.loc[unix_seconds_mask] = pd.to_datetime(
            numeric_date.loc[unix_seconds_mask], unit="s", errors="coerce"
        )
    if unix_milliseconds_mask.any():
        parsed_date.loc[unix_milliseconds_mask] = pd.to_datetime(
            numeric_date.loc[unix_milliseconds_mask], unit="ms", errors="coerce"
        )
    remaining_mask = parsed_date.isna()
    if remaining_mask.any():
        text_series = series.loc[remaining_mask].astype(str).str.strip()
        parsed_date.loc[remaining_mask] = pd.to_datetime(text_series, errors="coerce")
    return parsed_date


# ── Excel 结构分析 ────────────────────────────────────────────────────────────
def _read_sheet_raw(excel_path: str | Path, sheet_name: str) -> pd.DataFrame:
    path = Path(excel_path)
    if not path.exists():
        raise FileNotFoundError(f"数据文件不存在：{path}")
    return pd.read_excel(path, sheet_name=sheet_name, header=None)


def _get_header_row_index(raw: pd.DataFrame) -> int:
    if raw.empty:
        return 0
    best_idx = 0
    best_non_empty = -1
    for idx in range(min(len(raw), 10)):
        non_empty = int(raw.iloc[idx].notna().sum())
        if non_empty > best_non_empty:
            best_non_empty = non_empty
            best_idx = idx
    return best_idx


def _build_raw_headers(raw: pd.DataFrame, header_row_index: int) -> list[str]:
    header_row = raw.iloc[header_row_index].tolist() if len(raw) > header_row_index else []
    headers: list[str] = []
    for idx, value in enumerate(header_row):
        text = str(value).strip() if pd.notna(value) else ""
        headers.append(text or f"col_{idx + 1}")
    return headers


def _infer_segment_role(position: int, values: list[str]) -> str:
    if position == 0:
        return "product_category"
    if any(value in METRIC_KEYWORDS for value in values):
        return "metric_name"
    if any(value in CALIBER_KEYWORDS for value in values):
        return "caliber"
    return "region_name"


def analyze_excel_structure(excel_path: str | Path, sheet_name: str) -> dict[str, Any]:
    raw = _read_sheet_raw(excel_path, sheet_name)
    if raw.empty:
        return {"sheet_name": sheet_name, "header_row_index": 0, "row_count": 0, "column_count": 0, "segments": []}
    header_row_index = _get_header_row_index(raw)
    headers = _build_raw_headers(raw, header_row_index)
    data_rows = raw.iloc[header_row_index + 1 :].copy()
    date_series = (
        _normalize_series_dates(data_rows.iloc[:, 0]).dropna() if raw.shape[1] else pd.Series(dtype="datetime64[ns]")
    )
    segments_by_pos: dict[int, set[str]] = {}
    for col in headers[1:]:
        for pos, part in enumerate([item.strip() for item in str(col).split(":") if item.strip()]):
            segments_by_pos.setdefault(pos, set()).add(part)
    segments = []
    for pos in sorted(segments_by_pos.keys()):
        values = sorted(segments_by_pos[pos])
        role = _infer_segment_role(pos, values)
        segments.append(
            {
                "position": pos,
                "role": role,
                "label": HISTORY_FILTER_LABELS.get(role, role),
                "values": values,
                "count": len(values),
                "filterable": role in {"product_category", "metric_name", "caliber", "region_name"},
            }
        )
    date_range = ""
    if not date_series.empty:
        date_range = f"{date_series.iloc[0].strftime('%Y-%m')} ~ {date_series.iloc[-1].strftime('%Y-%m')}"
    return {
        "sheet_name": sheet_name,
        "header_row_index": header_row_index,
        "row_count": int(len(raw)),
        "column_count": max(len(headers) - 1, 0),
        "data_row_count": int(len(date_series)),
        "date_range": date_range,
        "segments": _json_safe(segments),
    }


# ── 数据源配置 ────────────────────────────────────────────────────────────────
def get_market_insight_source_config_public() -> dict[str, str | None]:
    config = get_market_insight_source_config()
    excel_path = str(config.get("excel_path") or "").strip()
    path_obj = Path(excel_path) if excel_path else None
    return {
        "excel_path": excel_path,
        "last_synced_at": path_obj.stat().st_mtime if path_obj and path_obj.exists() else None,
    }


# ── SQLite 路径 ───────────────────────────────────────────────────────────────
def _get_market_insight_db_path() -> Path:
    return MARKET_INSIGHT_DB_FILE


def _ensure_long_table(conn: sqlite3.Connection) -> None:
    """确保长表 schema 存在，并对旧库做字段/索引补齐。"""
    conn.executescript(_LONG_TABLE_DDL)
    # 旧库兼容：检查 trade_mode 列是否存在，不存在则 ADD COLUMN
    cols = {row[1] for row in conn.execute("PRAGMA table_info(market_import_monthly)").fetchall()}
    if "trade_mode" not in cols:
        for stmt in _LONG_TABLE_ALTER_COLUMNS:
            try:
                conn.execute(stmt)
            except sqlite3.OperationalError:
                pass
    # 旧 UNIQUE 约束不含 trade_mode 时，customs 重同步会因约束重复而失败
    # 这里通过应用层 INSERT OR REPLACE + 预 DELETE 来规避，不再尝试重建表。


# ── 字段解析（上传时用，与查询时共用的解析逻辑）──────────────────────────────
def _normalize_label_text(value: str) -> str:
    return str(value or "").replace("：", ":").replace("（", "(").replace("）", ")").strip()


def _format_customs_product_display(value: str) -> str:
    text = _normalize_label_text(value)
    if "(" in text and text.endswith(")"):
        name, code = text.rsplit("(", 1)
        return f"{name.strip()}（{code[:-1].strip()}）"
    return text


def _strip_customs_product_code(value: str) -> str:
    text = _normalize_label_text(value)
    return text.split("(")[0].strip() if "(" in text else text


def _parse_mofcom_field(field_name: str) -> dict[str, str]:
    parts = [item.strip() for item in _normalize_label_text(field_name).split(":") if item.strip()]
    if len(parts) < 4:
        raise ValueError("商务部字段结构不足 4 段")
    metric_name = parts[1]
    unit = "吨" if "数量" in metric_name else "美元/吨" if "均价" in metric_name else "美元"
    return {
        "source": "mofcom",
        "sheet_name": "商务部",
        "field_name": field_name,
        "product_category": parts[0],
        "metric_name": metric_name,
        "caliber": parts[2],
        "region_name": parts[3],
        "display_label": parts[3],
        "unit": unit,
    }


def _parse_huiyi_field(field_name: str) -> dict[str, str]:
    parts = [item.strip() for item in _normalize_label_text(field_name).split(":") if item.strip()]
    if len(parts) < 3:
        raise ValueError("汇易网字段结构不足 3 段")
    product_category = parts[0] if ("牛" in parts[0] or "肉" in parts[0]) else "冻牛肉"
    metric_name = parts[1]
    if len(parts) >= 4 and parts[3] in CALIBER_KEYWORDS:
        region_name = parts[2]
        caliber = parts[3]
    elif parts[2] in CALIBER_KEYWORDS:
        region_name = "合计"
        caliber = parts[2]
    else:
        region_name = parts[2]
        caliber = "当月值"
    unit = "吨" if "数量" in metric_name else "美元/吨" if "均价" in metric_name else "美元"
    return {
        "source": "huiyi",
        "sheet_name": "汇易网",
        "field_name": field_name,
        "product_category": product_category,
        "metric_name": metric_name,
        "caliber": caliber,
        "region_name": region_name,
        "display_label": region_name,
        "unit": unit,
    }


def _parse_brazil_customs_field(field_name: str) -> dict[str, str]:
    """解析巴西海关字段名，5 段结构：巴西:出口单价:制造业:牛肉:当月值"""
    parts = [item.strip() for item in _normalize_label_text(field_name).split(":") if item.strip()]
    if len(parts) < 5:
        raise ValueError("巴西海关字段结构不足 5 段")
    region_name = parts[0]
    metric_name = parts[1]
    product_category = parts[3]
    caliber = parts[4] if parts[4] in CALIBER_KEYWORDS else "当月值"
    unit = "美元/吨" if "单价" in metric_name else "千吨" if "数量" in metric_name else "吨"
    return {
        "source": "brazil_customs",
        "sheet_name": "巴西海关",
        "field_name": field_name,
        "product_category": product_category,
        "metric_name": metric_name,
        "caliber": caliber,
        "region_name": region_name,
        "display_label": region_name,
        "unit": unit,
    }


# 海关字段名支持 3 段或 4 段结构：
#   3 段：{产品(可带HS码)}:{指标}:{口径}
#        → region_scope='product'，trade_mode=''，region_name=产品(去码)
#   4 段 A：{产品}:{指标}:{贸易方式}:{口径}
#        → region_scope='product'，trade_mode=贸易方式，region_name=产品(去码)
#   4 段 B：{产品}:{指标}:{省份}:{口径}
#        → region_scope='province'，trade_mode=''，region_name=省份
# 4/6 位大类（牛(0102)/鲜、冷牛肉(0201)/冻牛肉(0202)/鲜、冷带骨牛肉(020120)）走 3 段路径
_CUSTOMS_TRADE_MODES = {
    "一般贸易",
    "保税监管场所进出境货物",
    "海关特殊监管区域物流货物",
    "进料加工贸易",
    "来料加工装配贸易",
    "其他",
    "其他贸易",
}


def _parse_customs_field(field_name: str) -> dict[str, str]:
    """
    解析海关字段名。

    Returns:
        dict 包含 source/product_category/product_display/metric_name/
              caliber/trade_mode/region_name/region_scope/unit/display_label/field_name
    """
    parts = [item.strip() for item in _normalize_label_text(field_name).split(":") if item.strip()]
    if len(parts) < 3:
        raise ValueError("海关字段结构不足 3 段")
    product_category = _format_customs_product_display(parts[0])
    metric_name = parts[1]
    product_display = _strip_customs_product_code(product_category)
    unit = "千克" if metric_name == "进口数量" else "元/吨" if metric_name == "进口均价" else "美元"

    # 4 段结构
    if len(parts) >= 4:
        third = parts[2]
        # 末段通常为 caliber 关键字（当月值/累计值/当月值(当月预报)等）
        last = parts[-1]
        # 情形 A：第三段是贸易方式 → 4 段 trade_mode
        if third in _CUSTOMS_TRADE_MODES:
            trade_mode = third
            caliber = last if last in CALIBER_KEYWORDS else "当月值"
            return {
                "source": "customs",
                "sheet_name": "海关",
                "field_name": field_name,
                "product_category": product_category,
                "product_display": product_display,
                "metric_name": metric_name,
                "caliber": caliber,
                "trade_mode": trade_mode,
                "region_name": product_display,
                "region_scope": "product",
                "display_label": product_display,
                "unit": unit,
            }
        # 情形 B：第三段是省份（以"省/市"结尾或命中省份表）→ 4 段 province
        if third.endswith("省") or third.endswith("市") or third in REGION_SCOPE_PROVINCES:
            caliber = last if last in CALIBER_KEYWORDS else "当月值"
            return {
                "source": "customs",
                "sheet_name": "海关",
                "field_name": field_name,
                "product_category": product_category,
                "product_display": product_display,
                "metric_name": metric_name,
                "caliber": caliber,
                "trade_mode": "",
                "region_name": third,
                "region_scope": "province",
                "display_label": third,
                "unit": unit,
            }
        # 情形 C：第三段是 caliber 关键字（兼容 4 段但不带贸易方式/省份的写法）
        if third in CALIBER_KEYWORDS:
            return {
                "source": "customs",
                "sheet_name": "海关",
                "field_name": field_name,
                "product_category": product_category,
                "product_display": product_display,
                "metric_name": metric_name,
                "caliber": third,
                "trade_mode": "",
                "region_name": product_display,
                "region_scope": "product",
                "display_label": product_display,
                "unit": unit,
            }
        # 其他 4 段：兜底按 product 处理
        caliber = last if last in CALIBER_KEYWORDS else "当月值"
        return {
            "source": "customs",
            "sheet_name": "海关",
            "field_name": field_name,
            "product_category": product_category,
            "product_display": product_display,
            "metric_name": metric_name,
            "caliber": caliber,
            "trade_mode": "",
            "region_name": product_display,
            "region_scope": "product",
            "display_label": product_display,
            "unit": unit,
        }

    # 3 段结构：{产品}:{指标}:{口径} → 总量 / 4-6 位大类
    caliber = parts[2] if parts[2] in CALIBER_KEYWORDS else "当月值"
    return {
        "source": "customs",
        "sheet_name": "海关",
        "field_name": field_name,
        "product_category": product_category,
        "product_display": product_display,
        "metric_name": metric_name,
        "caliber": caliber,
        "trade_mode": "",
        "region_name": product_display,
        "region_scope": "product",
        "display_label": product_display,
        "unit": unit,
    }


def _parse_history_field_name(sheet_name: str, field_name: str) -> dict[str, str]:
    if sheet_name == "商务部":
        return _parse_mofcom_field(field_name)
    if sheet_name == "汇易网":
        return _parse_huiyi_field(field_name)
    if sheet_name == "海关":
        return _parse_customs_field(field_name)
    if sheet_name == "巴西海关":
        return _parse_brazil_customs_field(field_name)
    raise ValueError(f"不支持的数据源：{sheet_name}")


def _infer_region_scope(region_name: str) -> str:
    value = str(region_name or "").strip()
    if not value or value == "合计":
        return "all"
    if value in REGION_SCOPE_COUNTRIES:
        return "country"
    if value in REGION_SCOPE_PROVINCES or value.endswith("省") or value.endswith("市"):
        return "province"
    return "country"


# ── 上传同步：宽表 → 长表 ──────────────────────────────────────────────────────
def _sync_sheet_to_long_table(conn: sqlite3.Connection, excel_path: Path, sheet_name: str) -> int:
    """将单个 sheet 的 Excel 数据解析为长表行并写入 SQLite。"""
    raw = _read_sheet_raw(excel_path, sheet_name)
    if raw.empty:
        return 0

    header_row_index = _get_header_row_index(raw)
    headers = _build_raw_headers(raw, header_row_index)
    df = raw.iloc[header_row_index + 1 :].copy().reset_index(drop=True)
    df.columns = headers
    first_col = df.columns[0]
    df = df.rename(columns={first_col: "date"})
    df = df.loc[:, ~pd.Index(df.columns).duplicated()].copy()
    source_code = SOURCE_TABLES.get(sheet_name, "unknown")
    # 频率归一化策略：
    #   - customs / huiyi: 月度数据 → 归一化为每月 1 号 (YYYY-MM-01)
    #   - mofcom: 日度数据 → 保留日度 (YYYY-MM-DD)，避免月度归一化产生 UNIQUE 冲突
    if source_code in ("customs", "huiyi", "brazil_customs"):
        date_format = "%Y-%m-01"
    else:
        date_format = "%Y-%m-%d"
    df["date"] = _normalize_series_dates(df["date"])
    df = df.dropna(subset=["date"]).copy()
    df["date"] = df["date"].dt.strftime(date_format)
    value_columns = [col for col in df.columns if col != "date"]
    rows_to_insert: list[tuple] = []

    for col in value_columns:
        try:
            parsed = _parse_history_field_name(sheet_name, col)
        except ValueError:
            continue  # 跳过无法解析的列

        product_category = parsed.get("product_category", "")
        metric_name = parsed.get("metric_name", "")
        caliber = parsed.get("caliber", "")
        trade_mode = parsed.get("trade_mode", "") or ""
        # region_name：海关/汇易网 已由 parser 给出；商务部走 region_name 推断
        if sheet_name == "海关":
            region_name = parsed.get("region_name", "") or parsed.get("product_display", "")
            region_scope = parsed.get("region_scope", "product") or "product"
        else:
            region_name = parsed.get("region_name", "")
            region_scope = _infer_region_scope(region_name)
        unit = parsed.get("unit", "吨")

        for _, row in df.iterrows():
            cell_value = row[col]
            if pd.isna(cell_value):
                continue
            numeric_value = pd.to_numeric(cell_value, errors="coerce")
            if pd.isna(numeric_value):
                continue
            rows_to_insert.append(
                (
                    str(row["date"]),
                    source_code,
                    product_category,
                    metric_name,
                    caliber,
                    trade_mode,
                    region_name,
                    region_scope,
                    float(numeric_value),
                    unit,
                    col,  # field_name 原始列名
                )
            )

    if rows_to_insert:
        # 旧 UNIQUE 约束不含 trade_mode 时，先按 (date, source, product_category, metric_name,
        # caliber, region_name) 删掉目标行，再插入新行
        uniq_keys = {(r[0], r[1], r[2], r[3], r[4], r[6]) for r in rows_to_insert}
        for (d, src, pc, mn, cal, rn) in uniq_keys:
            conn.execute(
                """DELETE FROM market_import_monthly
                   WHERE date = ? AND source = ? AND product_category = ?
                     AND metric_name = ? AND caliber = ? AND region_name = ?""",
                (d, src, pc, mn, cal, rn),
            )
        try:
            conn.executemany(
                """INSERT INTO market_import_monthly
                (date, source, product_category, metric_name, caliber, trade_mode,
                 region_name, region_scope, value, unit, field_name)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                rows_to_insert,
            )
        except sqlite3.IntegrityError as exc:
            # 找到冲突的行，定位 field_name
            for r in rows_to_insert:
                try:
                    conn.execute(
                        """INSERT INTO market_import_monthly
                        (date, source, product_category, metric_name, caliber, trade_mode,
                         region_name, region_scope, value, unit, field_name)
                        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                        r,
                    )
                except sqlite3.IntegrityError as inner_exc:
                    raise RuntimeError(
                        f"海关/商务部同步冲突: field_name={r[10]!r}, "
                        f"date={r[0]}, source={r[1]}, product={r[2]}, metric={r[3]}, "
                        f"caliber={r[4]}, trade_mode={r[5]!r}, region_name={r[6]!r}, "
                        f"value={r[8]}; original error: {inner_exc}"
                    ) from inner_exc
            raise exc
    return len(rows_to_insert)


def _has_other_countries(
    conn: sqlite3.Connection,
    date_val: str,
    caliber: str,
    source: str = "mofcom",
    product_category: str = "牛肉",
    metric_name: str = "装船数量",
) -> bool:
    """检查是否存在非合计、非阿根廷的国家数据行。"""
    row = conn.execute(
        """SELECT COUNT(*) FROM market_import_monthly
           WHERE source = ?
             AND product_category = ?
             AND metric_name = ?
             AND caliber = ?
             AND date = ?
             AND region_scope = 'country'
             AND region_name != '合计'
             AND region_name != '阿根廷'""",
        (source, product_category, metric_name, caliber, date_val),
    ).fetchone()
    return row is not None and row[0] > 0


def _calculate_argentina_mofcom_beef_shipment(
    conn: sqlite3.Connection,
    source: str = "mofcom",
    product_category: str = "牛肉",
    metric_name: str = "装船数量",
) -> dict[str, Any]:
    """商务部牛肉装船数量：自动计算阿根廷数据。

    对每个 (date, caliber) 组合，阿根廷 = 合计 - SUM(非合计非阿根廷国家)。
    如果阿根廷行已存在则跳过；不存在则计算并 INSERT。

    Returns:
        {"argentina_calculated_rows": int, "skipped": list[dict]}
    """
    logger = logging.getLogger(__name__)
    calculated = 0
    skipped: list[dict[str, str]] = []

    # Step 1: 找到所有需要处理的 (date, caliber) 组合
    combos = conn.execute(
        """SELECT DISTINCT date, caliber
           FROM market_import_monthly
           WHERE source = ?
             AND product_category = ?
             AND metric_name = ?
           ORDER BY date, caliber""",
        (source, product_category, metric_name),
    ).fetchall()

    for date_val, caliber in combos:
        # Step 0: 检查阿根廷行是否已存在，存在则跳过
        argentina_exists = conn.execute(
            """SELECT 1 FROM market_import_monthly
               WHERE source = ? AND product_category = ?
                 AND metric_name = ? AND caliber = ? AND date = ?
                 AND region_name = '阿根廷'""",
            (source, product_category, metric_name, caliber, date_val),
        ).fetchone()

        if argentina_exists is not None:
            skipped.append({"date": date_val, "caliber": caliber, "reason": "阿根廷数据已存在"})
            logger.info("阿根廷自动计算跳过: date=%s caliber=%s 原因=阿根廷数据已存在", date_val, caliber)
            continue

        # Step 2a: 获取合计值
        total_row = conn.execute(
            """SELECT value FROM market_import_monthly
               WHERE source = ?
                 AND product_category = ?
                 AND metric_name = ?
                 AND caliber = ?
                 AND date = ?
                 AND region_name = '合计'""",
            (source, product_category, metric_name, caliber, date_val),
        ).fetchone()

        if total_row is None or total_row[0] is None:
            skipped.append({"date": date_val, "caliber": caliber, "reason": "合计值不存在"})
            logger.warning("阿根廷自动计算跳过: date=%s caliber=%s 原因=合计值不存在", date_val, caliber)
            continue

        total_value = float(total_row[0])

        # Step 2b: 计算非合计、非阿根廷国家的 value 之和
        others_row = conn.execute(
            """SELECT COALESCE(SUM(value), 0) AS others_sum
               FROM market_import_monthly
               WHERE source = ?
                 AND product_category = ?
                 AND metric_name = ?
                 AND caliber = ?
                 AND date = ?
                 AND region_scope = 'country'
                 AND region_name != '合计'
                 AND region_name != '阿根廷'
                 AND value IS NOT NULL""",
            (source, product_category, metric_name, caliber, date_val),
        ).fetchone()

        if (
            others_row is None
            or others_row[0] is None
            or (
                isinstance(others_row[0], (int, float))
                and others_row[0] == 0
                and not _has_other_countries(
                    conn,
                    date_val,
                    caliber,
                    source=source,
                    product_category=product_category,
                    metric_name=metric_name,
                )
            )
        ):
            skipped.append({"date": date_val, "caliber": caliber, "reason": "其他国家数据全为空"})
            logger.warning("阿根廷自动计算跳过: date=%s caliber=%s 原因=其他国家数据全为空", date_val, caliber)
            continue

        # 如果 SUM 为 0 但实际上有数据（值为0），也算有数据
        others_sum = float(others_row[0])

        # Step 2c: 计算阿根廷值
        argentina_value = total_value - others_sum
        if argentina_value < 0:
            logger.warning(
                "阿根廷自动计算: date=%s caliber=%s 计算结果为负(%.2f), 已设为 0",
                date_val,
                caliber,
                argentina_value,
            )
            argentina_value = 0.0

        # Step 2d: 写入阿根廷行（已确认不存在，用普通 INSERT）
        conn.execute(
            """INSERT INTO market_import_monthly
               (date, source, product_category, metric_name, caliber,
                region_name, region_scope, value, unit, field_name)
               VALUES (?, ?, ?, ?, ?, '阿根廷', 'country', ?, '吨', '阿根廷(自动计算)')""",
            (date_val, source, product_category, metric_name, caliber, argentina_value),
        )
        calculated += 1
        logger.info(
            "阿根廷自动计算成功: date=%s caliber=%s 合计=%.2f 其他国家合计=%.2f 阿根廷=%.2f",
            date_val,
            caliber,
            total_value,
            others_sum,
            argentina_value,
        )

    return {"argentina_calculated_rows": calculated, "skipped": skipped}


def sync_market_insight_excel_to_sqlite(excel_path: str | Path) -> dict[str, Any]:
    """上传 Excel 并同步到长表。"""
    path = Path(excel_path)
    if not path.exists():
        raise FileNotFoundError(f"数据文件不存在：{path}")
    from .constants import CONFIG_FILE

    storage_dir = CONFIG_FILE.parent / "market_insight_uploads"
    storage_dir.mkdir(parents=True, exist_ok=True)
    stored_path = storage_dir / "market_insight_source.xlsx"
    stored_path.write_bytes(path.read_bytes())
    workbook = pd.ExcelFile(stored_path)
    synced_rows: dict[str, int] = {}
    db_path = _get_market_insight_db_path()
    db_path.parent.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(db_path, timeout=30) as conn:
        _ensure_long_table(conn)
        # 追加模式：不删旧数据，靠 INSERT OR REPLACE + UNIQUE 约束实现 upsert
        # 新数据插入，已有 (date,source,product_category,metric_name,caliber,region_name) 更新
        # 逐 sheet 解析并写入长表
        for sheet_name in workbook.sheet_names:
            if sheet_name not in SOURCE_TABLES:
                continue
            count = _sync_sheet_to_long_table(conn, stored_path, sheet_name)
            synced_rows[sheet_name] = count
        # ★ 阿根廷自动计算（所有 sheet 同步完成后、commit 前）
        argentina_result = _calculate_argentina_mofcom_beef_shipment(conn)
        conn.commit()
    config = set_market_insight_source_config(str(stored_path))
    return {
        "excel_path": config["excel_path"],
        "sheet_names": workbook.sheet_names,
        "sheet_count": len(workbook.sheet_names),
        "sqlite_path": str(db_path),
        "synced_rows": synced_rows,
        "argentina_calculated": argentina_result,
    }


# ── 查询辅助 ──────────────────────────────────────────────────────────────────
def _get_available_history_sheets() -> list[str]:
    """从长表中查询已有的数据源。

    修复：原实现只在 OperationalError 时静默返回 []，导致上层抛出
    "预置模式：SQLite 中无历史数据" 时无法定位根因（DB 不存在？表不存在？
    数据被删除？）。现在所有早退路径都打印 WARN 日志，便于排查。
    """
    db_path = _get_market_insight_db_path()
    if not db_path.exists():
        logger.warning(
            "[insight] _get_available_history_sheets: DB 文件不存在 path=%s",
            db_path,
        )
        return []
    sources: list[str] = []
    try:
        with sqlite3.connect(db_path, timeout=30) as conn:
            # 额外检查：表是否存在
            table_exists = conn.execute(
                "SELECT 1 FROM sqlite_master WHERE type='table' AND name='market_import_monthly' LIMIT 1"
            ).fetchone()
            if not table_exists:
                logger.warning(
                    "[insight] _get_available_history_sheets: market_import_monthly 表不存在 path=%s",
                    db_path,
                )
                return []
            count = conn.execute("SELECT COUNT(*) FROM market_import_monthly").fetchone()[0]
            rows = conn.execute(
                "SELECT DISTINCT source FROM market_import_monthly ORDER BY source"
            ).fetchall()
            sources = [row[0] for row in rows]
        if count == 0 or not sources:
            logger.warning(
                "[insight] _get_available_history_sheets: 长表为空 count=%s sources=%s",
                count,
                sources,
            )
            return []
    except sqlite3.OperationalError as exc:
        logger.warning(
            "[insight] _get_available_history_sheets: SQLite 异常 path=%s err=%s",
            db_path,
            exc,
        )
        return []
    except sqlite3.DatabaseError as exc:
        logger.warning(
            "[insight] _get_available_history_sheets: 数据库异常 path=%s err=%s",
            db_path,
            exc,
        )
        return []
    # 反向映射：source → sheet_name，优先选择非 Sheet1 的正式名称
    source_to_sheet: dict[str, str] = {}
    for k, v in SOURCE_TABLES.items():
        if v not in source_to_sheet or k != "Sheet1":
            source_to_sheet[v] = k
    available: list[str] = []
    # 优先返回真正的 Sheet 名称
    for source_code in sources:
        sheet_name = source_to_sheet.get(source_code)
        if sheet_name and sheet_name not in available:
            available.append(sheet_name)
    if not available:
        logger.warning(
            "[insight] _get_available_history_sheets: 存在数据但无法映射到 sheet_name "
            "sources=%s source_to_sheet=%s",
            sources,
            source_to_sheet,
        )
    return available


def _get_default_filter_selection(sheet_name: str, field: str, options: list[str]) -> list[str]:
    if not options:
        return []
    preferred_map = {
        "商务部": {"product_category": "牛肉", "metric_name": "到港数量", "caliber": "当期值"},
        "汇易网": {"metric_name": "进口数量", "region_scope": "country"},
        "海关": {"metric_name": "进口数量"},
        "巴西海关": {"metric_name": "出口数量"},
    }
    preferred = preferred_map.get(sheet_name, {}).get(field)
    return [preferred] if preferred and preferred in options else [options[0]]


def _infer_unit_from_meta(field_meta: list[dict[str, str]], source: str) -> str:
    if not field_meta:
        return "吨"
    metric_names = {str(item.get("metric_name") or "").strip() for item in field_meta}
    if "进口金额" in metric_names:
        return "美元"
    if "进口均价" in metric_names:
        return "美元/吨"
    if source == "customs" and "进口数量" in metric_names:
        return "千克"
    if source == "brazil_customs":
        if "出口单价" in metric_names:
            return "美元/吨"
        if "出口数量" in metric_names:
            return "千吨"
    return "吨"


def _pick_exact_history_column(
    columns: list[str], metric_name: str, region_name: str | None = None, caliber: str = "当月值"
) -> str | None:
    matches: list[str] = []
    for col in columns:
        try:
            parsed = _parse_huiyi_field(col)
        except ValueError:
            continue
        if parsed.get("metric_name") != metric_name:
            continue
        if parsed.get("caliber") != caliber:
            continue
        if region_name is not None and parsed.get("region_name") != region_name:
            continue
        matches.append(col)
    return matches[0] if matches else None


# ── 透视构建 ──────────────────────────────────────────────────────────────────
def _get_pivot_dimension(
    sheet_name: str, filters: dict[str, list[str]] | None = None
) -> tuple[str, str]:
    """
    根据数据源和筛选条件动态决定 pivot 维度。

    海关:
      - region_scope='province' → pivot=region_name(省份)
      - trade_mode 非空         → pivot=trade_mode
      - 默认（8位/4-6位总量）    → pivot=region_name(产品)
    其他数据源：按 region_name 分组
    """
    filters = filters or {}
    if sheet_name == "海关":
        scope_values = [str(v).strip() for v in filters.get("region_scope", []) if str(v).strip()]
        if "province" in scope_values:
            return "region_name", PIVOT_DIMENSION_LABELS.get("region_name", "区域")
        trade_modes = [str(v).strip() for v in filters.get("trade_mode", []) if str(v).strip()]
        if trade_modes:
            return "trade_mode", "贸易方式"
        return "region_name", PIVOT_DIMENSION_LABELS.get("product_display", "产品")
    if sheet_name == "巴西海关":
        return "metric_name", "指标名称"
    return "region_name", PIVOT_DIMENSION_LABELS.get("region_name", "区域")


def _sort_pivot_columns(columns: list[dict[str, str]]) -> list[dict[str, str]]:
    total_columns = [item for item in columns if item.get("key") == "合计"]
    normal_columns = [item for item in columns if item.get("key") != "合计"]
    return normal_columns + total_columns


# 海关 region_scope 取值
_CUSTOMS_REGION_SCOPES = ["product", "province"]
# 海关筛选项级联顺序：产品 → 指标 → region_scope（决定 pivot 维度） → trade_mode（在 product 维度下做次级切分） → region_name（仅分省份用）
_CUSTOMS_ORDERED_FIELDS = ["product_category", "metric_name", "region_scope", "trade_mode", "region_name"]


# ── 历史表分页查询（长表版）──────────────────────────────────────────────────
def _build_history_filter_options_long(
    conn: sqlite3.Connection, source: str, filters: dict[str, list[str]] | None = None
) -> list[dict[str, Any]]:
    """从长表中构建级联筛选选项（SQL 查询）。"""
    filters = filters or {}
    if source == "customs":
        ordered_fields = _CUSTOMS_ORDERED_FIELDS
    else:
        ordered_fields = {
            "mofcom": ["product_category", "metric_name", "caliber"],
            "huiyi": ["metric_name", "region_scope"],
            "brazil_customs": ["metric_name", "region_name"],
        }.get(source, [])
    results: list[dict[str, Any]] = []
    for target_field in ordered_fields:
        if target_field == "region_scope":
            if source == "customs":
                # 海关：固定 3 档（product/province/country 不适用）
                results.append(
                    {
                        "field": target_field,
                        "label": HISTORY_FILTER_LABELS[target_field],
                        "options": _CUSTOMS_REGION_SCOPES,
                    }
                )
            else:
                results.append(
                    {
                        "field": target_field,
                        "label": HISTORY_FILTER_LABELS[target_field],
                        "options": ["country", "province"],
                    }
                )
            continue

        # 构建基础查询：同一个 source
        base_where = "source = ?"
        params: list[Any] = [source]

        # 级联：上游筛选条件
        for upstream_field in ordered_fields:
            if upstream_field == target_field:
                break
            selected_values = [item for item in filters.get(upstream_field, []) if str(item).strip()]
            if upstream_field == "region_scope":
                if selected_values:
                    placeholders = ",".join("?" for _ in selected_values)
                    if source == "customs":
                        base_where += f" AND region_scope IN ({placeholders})"
                    else:
                        base_where += f" AND (region_name = '合计' OR region_scope IN ({placeholders}))"
                    params.extend(selected_values)
                break
            if selected_values:
                placeholders = ",".join("?" for _ in selected_values)
                base_where += f" AND {upstream_field} IN ({placeholders})"
                params.extend(selected_values)

        query = f"SELECT DISTINCT {target_field} FROM market_import_monthly WHERE {base_where} AND {target_field} IS NOT NULL AND {target_field} != '' ORDER BY {target_field}"
        rows = conn.execute(query, params).fetchall()
        options = [row[0] for row in rows]
        results.append({"field": target_field, "label": HISTORY_FILTER_LABELS[target_field], "options": options})
    return _json_safe(results)


def _build_history_sheet_payload(
    sheet_name: str | None = None,
    limit: int | None = None,
    offset: int = 0,
    keyword: str | None = None,
    filters: dict[str, list[str]] | None = None,
    sort_by: str | None = None,
    sort_order: str = "desc",
) -> tuple[
    list[dict[str, Any]],
    list[dict[str, Any]],
    int,
    list[dict[str, Any]],
    str,
    dict[str, str],
    list[dict[str, str]],
    list[dict[str, str]],
    dict[str, Any],
]:
    """长表版历史数据查询。"""
    filters = filters or {}
    available_sheets = _get_available_history_sheets()
    target_sheet = sheet_name if sheet_name in available_sheets else (available_sheets[0] if available_sheets else None)
    if not target_sheet:
        empty_pivot = {"field": "region_name", "label": PIVOT_DIMENSION_LABELS["region_name"], "columns": []}
        return [], [], 0, [], "", {"unit": "吨", "frequency": "月度"}, [], [], empty_pivot

    source = SOURCE_TABLES.get(target_sheet, "mofcom")
    db_path = _get_market_insight_db_path()
    if not db_path.exists():
        empty_pivot = {"field": "region_name", "label": PIVOT_DIMENSION_LABELS["region_name"], "columns": []}
        return [], [], 0, [], "", {"unit": "吨", "frequency": "月度"}, [], [], empty_pivot

    if source == "customs":
        ordered_fields = _CUSTOMS_ORDERED_FIELDS
    else:
        ordered_fields = {
            "mofcom": ["product_category", "metric_name", "caliber"],
            "huiyi": ["metric_name", "region_scope"],
            "brazil_customs": ["metric_name", "region_name"],
        }.get(source, [])

    with sqlite3.connect(db_path, timeout=30) as conn:
        # ── 构建 WHERE 子句 ──
        where_parts = ["source = ?"]
        params: list[Any] = [source]

        if keyword:
            kw = f"%{keyword.strip().lower()}%"
            where_parts.append(
                "(LOWER(region_name) LIKE ? OR LOWER(metric_name) LIKE ? OR LOWER(product_category) LIKE ?)"
            )
            params.extend([kw, kw, kw])

        # 筛选条件
        for field in ordered_fields:
            selected_values = [item for item in filters.get(field, []) if str(item).strip()]
            if not selected_values:
                continue
            if field == "region_scope" and source == "huiyi":
                placeholders = ",".join("?" for _ in selected_values)
                where_parts.append(f"(region_name = '合计' OR region_scope IN ({placeholders}))")
                params.extend(selected_values)
            elif field == "region_scope" and source == "customs":
                placeholders = ",".join("?" for _ in selected_values)
                where_parts.append(f"region_scope IN ({placeholders})")
                params.extend(selected_values)
            else:
                placeholders = ",".join("?" for _ in selected_values)
                where_parts.append(f"{field} IN ({placeholders})")
                params.extend(selected_values)

        where_clause = " AND ".join(where_parts)

        # ── 获取 field_meta（用于构建筛选选项和透视）──
        meta_query = f"SELECT DISTINCT product_category, metric_name, caliber, region_name, region_scope, unit, field_name, trade_mode FROM market_import_monthly WHERE {where_clause}"
        meta_rows = conn.execute(meta_query, params[:]).fetchall()
        parsed_meta: list[dict[str, str]] = []
        validation_issues: list[dict[str, str]] = []
        for row in meta_rows:
            parsed_meta.append(
                {
                    "sheet_name": target_sheet,
                    "field_name": row[6] if len(row) > 6 else "",
                    "product_category": row[0] or "",
                    "metric_name": row[1] or "",
                    "caliber": row[2] or "",
                    "region_name": row[3] or "",
                    "region_scope": row[4] or "",
                    "unit": row[5] or "吨",
                    "trade_mode": row[7] if len(row) > 7 else "",
                    "display_label": row[3] or "",
                    "frequency": "月度",
                }
            )

        # ── 获取透视数据 ──
        pivot_dimension, pivot_dimension_label = _get_pivot_dimension(target_sheet, filters)
        # 获取透视列
        pivot_col_query = f"SELECT DISTINCT {pivot_dimension} FROM market_import_monthly WHERE {where_clause} AND {pivot_dimension} IS NOT NULL AND {pivot_dimension} != '' ORDER BY {pivot_dimension}"
        pivot_col_rows = conn.execute(pivot_col_query, params[:]).fetchall()
        pivot_columns: list[dict[str, str]] = [
            {"key": row[0], "label": row[0], "field": pivot_dimension} for row in pivot_col_rows
        ]
        pivot_columns = _sort_pivot_columns(pivot_columns)
        pivot_keys = [col["key"] for col in pivot_columns]

        # ── 获取分页的 date 列表 ──
        date_order = "ASC" if sort_order == "asc" else "DESC"
        sort_expr = sort_by if sort_by and sort_by in ("date", "value") else "date"
        count_query = f"SELECT COUNT(DISTINCT date) FROM market_import_monthly WHERE {where_clause}"
        total = conn.execute(count_query, params[:]).fetchone()[0]

        if limit is not None:
            date_query = f"SELECT DISTINCT date FROM market_import_monthly WHERE {where_clause} ORDER BY {sort_expr} {date_order} LIMIT ? OFFSET ?"
            date_rows = conn.execute(date_query, params[:] + [limit, offset]).fetchall()
        else:
            date_query = f"SELECT DISTINCT date FROM market_import_monthly WHERE {where_clause} ORDER BY {sort_expr} {date_order}"
            date_rows = conn.execute(date_query, params[:]).fetchall()
        dates = [row[0] for row in date_rows]

        # ── 构建透视行 ──
        pivot_rows: list[dict[str, Any]] = []
        if dates:
            date_placeholders = ",".join("?" for _ in dates)
            pivot_query = f"""SELECT date, {pivot_dimension}, SUM(value) as value
                FROM market_import_monthly
                WHERE {where_clause} AND date IN ({date_placeholders})
                GROUP BY date, {pivot_dimension}
                ORDER BY date {date_order}"""
            pivot_data = conn.execute(pivot_query, params[:] + dates).fetchall()

            # 按日期分组
            date_pivot: dict[str, dict[str, float | None]] = {}
            for d in dates:
                date_pivot[d] = {"sheet_name": target_sheet, "month": d[:7]}  # YYYY-MM
                for pk in pivot_keys:
                    date_pivot[d][pk] = None

            for row in pivot_data:
                d, pivot_key, val = row[0], row[1], row[2]
                if d in date_pivot and pivot_key in pivot_keys:
                    if val is not None:
                        date_pivot[d][pivot_key] = float(val)

            # 按日期顺序输出
            for d in dates:
                pivot_rows.append(date_pivot[d])

        # ── 构建筛选选项 ──
        filter_options = _build_history_filter_options_long(conn, source, filters)

        # ── 计算 footer_meta ──
        note_value = parsed_meta[0]["caliber"] if parsed_meta else ("当月值" if source in {"huiyi", "customs", "brazil_customs"} else "")
        footer_meta = {
            "unit": _infer_unit_from_meta(parsed_meta, source),
            "frequency": "月度",
        }

        # ── history_rows（兼容旧格式，与 pivot_rows 相同数据但不同排列）──
        history_rows = pivot_rows

    return (
        _json_safe(history_rows),
        _json_safe(parsed_meta),
        total,
        filter_options,
        note_value,
        footer_meta,
        _json_safe(validation_issues),
        _json_safe(pivot_rows),
        {"field": pivot_dimension, "label": pivot_dimension_label, "columns": pivot_columns},
    )


def get_market_insight_history_table(
    sheet_name: str | None = None,
    page: int = 1,
    page_size: int = 20,
    keyword: str | None = None,
    filters: dict[str, list[str]] | None = None,
    sort_by: str | None = None,
    sort_order: str = "desc",
) -> dict[str, Any]:
    available_sheets = _get_available_history_sheets()
    if not available_sheets:
        raise FileNotFoundError("数据不存在，请先上传 Excel 文件进行同步")
    target_sheet = sheet_name if sheet_name in available_sheets else available_sheets[0]
    offset = (max(int(page), 1) - 1) * max(int(page_size), 1)
    rows, meta, total, filter_options, note_value, footer_meta, validation_issues, pivot_rows, pivot_config = (
        _build_history_sheet_payload(
            sheet_name=target_sheet,
            limit=max(int(page_size), 1),
            offset=offset,
            keyword=keyword,
            filters=filters,
            sort_by=sort_by,
            sort_order=sort_order,
        )
    )
    return _json_safe(
        {
            "sheet_name": target_sheet,
            "sheet_options": available_sheets,
            "rows": rows,
            "field_meta": meta,
            "filter_options": filter_options,
            "note_label": "数据口径",
            "note_value": note_value,
            "footer_meta": footer_meta,
            "validation_issues": validation_issues,
            "pivot_rows": pivot_rows,
            "pivot_config": pivot_config,
            "pagination": {"current": max(int(page), 1), "size": max(int(page_size), 1), "total": total},
        }
    )


# ── SQLite 路径下的预测计算入口（长表版）──────────────────────────────────────
def _calculate_market_insight_from_sqlite(
    horizon: int,
    model_mode: str,
    history_window: int,
    target_month: str | None,
    backcast_targets: list[str] | None,
    seasonal_period: int,
    seasonal_model: str,
    selected_feature_columns: list[str] | None = None,
    enabled_models: list[str] | None = None,
) -> dict[str, Any]:
    """从长表读取数据构建预测模型。"""
    db_path = _get_market_insight_db_path()
    if not db_path.exists():
        raise ValueError("SQLite 数据库不存在")

    with sqlite3.connect(db_path, timeout=30) as conn:
        # 检查长表是否有数据
        count = conn.execute("SELECT COUNT(*) FROM market_import_monthly").fetchone()[0]
        if count == 0:
            raise ValueError("SQLite 数据不足，无法生成行情分析结果")

        # 构建月度 DataFrame
        # 1. 汇易网 - 总进口量（合计）
        total_import_rows = conn.execute(
            """SELECT date, value FROM market_import_monthly
            WHERE source = 'huiyi' AND metric_name = '进口数量'
            AND region_name = '合计' AND caliber = '当月值'
            ORDER BY date"""
        ).fetchall()
        # 如果没找到当月值，尝试不限 caliber
        if not total_import_rows:
            total_import_rows = conn.execute(
                """SELECT date, value FROM market_import_monthly
                WHERE source = 'huiyi' AND metric_name = '进口数量'
                AND region_name = '合计'
                ORDER BY date"""
            ).fetchall()

        # 2. 商务部 - 到港数量（合计，当期值）
        arrive_rows = conn.execute(
            """SELECT date, value FROM market_import_monthly
            WHERE source = 'mofcom' AND metric_name = '到港数量'
            AND region_name = '合计' AND caliber = '当期值'
            ORDER BY date"""
        ).fetchall()
        if not arrive_rows:
            arrive_rows = conn.execute(
                """SELECT date, value FROM market_import_monthly
                WHERE source = 'mofcom' AND metric_name = '到港数量'
                AND caliber = '当期值'
                ORDER BY date"""
            ).fetchall()

        if not total_import_rows:
            raise ValueError("SQLite 数据中缺少行情分析所需字段映射（汇易网总进口量）")

        # 构建 monthly_df
        monthly_df = pd.DataFrame(total_import_rows, columns=["date", "total_import"])
        monthly_df["date"] = pd.to_datetime(monthly_df["date"], errors="coerce")

        # 合并到港数据
        if arrive_rows:
            arrive_df = pd.DataFrame(arrive_rows, columns=["date", "arrive_actual"])
            arrive_df["date"] = pd.to_datetime(arrive_df["date"], errors="coerce")
            monthly_df = monthly_df.merge(arrive_df, on="date", how="left")
        else:
            monthly_df["arrive_actual"] = np.nan

        # 3. 各国进口量（动态从数据库获取所有非合计地区）
        country_rows_raw = conn.execute(
            """SELECT DISTINCT region_name FROM market_import_monthly
            WHERE source = 'huiyi' AND metric_name = '进口数量'
            AND region_name IS NOT NULL AND region_name != '合计'
            ORDER BY region_name"""
        ).fetchall()
        # 优先使用 COUNTRY_LABELS 映射，未知国家用拼音/原名作为 key
        from .constants import COUNTRY_LABELS

        _reverse_country = {v: k for k, v in COUNTRY_LABELS.items() if k != "total_import"}
        country_map: dict[str, str] = {}
        for (region_name,) in country_rows_raw:
            key = _reverse_country.get(region_name, region_name.lower().replace(" ", "_"))
            country_map[key] = region_name
        for country_key, country_name in country_map.items():
            country_rows = conn.execute(
                """SELECT date, value FROM market_import_monthly
                WHERE source = 'huiyi' AND metric_name = '进口数量'
                AND region_name = ? AND caliber = '当月值'
                ORDER BY date""",
                [country_name],
            ).fetchall()
            if not country_rows:
                country_rows = conn.execute(
                    """SELECT date, value FROM market_import_monthly
                    WHERE source = 'huiyi' AND metric_name = '进口数量'
                    AND region_name = ?
                    ORDER BY date""",
                    [country_name],
                ).fetchall()
            if country_rows:
                cdf = pd.DataFrame(country_rows, columns=["date", country_key])
                cdf["date"] = pd.to_datetime(cdf["date"], errors="coerce")
                monthly_df = monthly_df.merge(cdf, on="date", how="left")
            else:
                monthly_df[country_key] = np.nan

    monthly_df = monthly_df.dropna(subset=["date"]).sort_values("date").reset_index(drop=True)

    # ── 特征列过滤：只保留目标列 + 用户选中的特征列 ──────────────────
    target_col = get_market_insight_runtime_config().get("target_col", "total_import")
    if selected_feature_columns:
        keep_cols = ["date", target_col] + [c for c in selected_feature_columns if c in monthly_df.columns]
        # 保留必要的计算列
        for extra in ("year_month", "country_sum", "other_countries", "shipment_gap", "arrive_gap", "month_num"):
            if extra in monthly_df.columns:
                keep_cols.append(extra)
        monthly_df = monthly_df[[c for c in keep_cols if c in monthly_df.columns]]

    runtime_config = get_market_insight_runtime_config()
    available_target_months = monthly_df["date"].dropna().dt.strftime("%Y-%m").tolist()
    next_target_month = (
        (monthly_df["date"].dropna().max() + pd.offsets.MonthEnd(1)).strftime("%Y-%m")
        if not monthly_df["date"].dropna().empty
        else None
    )
    max_horizon = max(runtime_config.get("available_horizons", DEFAULT_RUNTIME_CONFIG["available_horizons"]))

    def _is_valid_target_month(month_text: str) -> bool:
        if month_text in available_target_months:
            return True
        if next_target_month and month_text == next_target_month:
            return True
        latest_period = (
            monthly_df["date"].dropna().max().to_period("M") if not monthly_df["date"].dropna().empty else None
        )
        target_period = pd.Period(month_text, freq="M") if month_text else None
        if latest_period is None or target_period is None:
            return False
        return latest_period - 12 <= target_period <= latest_period + max_horizon

    if target_month and not _is_valid_target_month(target_month):
        raise ValueError(f"目标月份不在可选范围内：{target_month}")
    monthly_df["year_month"] = monthly_df["date"].dt.to_period("M")
    monthly_df["country_sum"] = monthly_df[["brazil", "argentina", "uruguay", "usa", "australia", "new_zealand"]].sum(
        axis=1, min_count=1
    )
    monthly_df["other_countries"] = monthly_df["total_import"] - monthly_df["country_sum"]
    monthly_df.loc[monthly_df["other_countries"] < 0, "other_countries"] = 0
    monthly_df["shipment_gap"] = np.nan
    monthly_df["arrive_gap"] = np.nan
    monthly_df["month_num"] = monthly_df["date"].dt.month
    # used_columns：构建预测用到的列名
    # used_columns：目标列 + 用户选中的特征列（即 monthly_df 中除 date/year_month 等辅助列外的所有列）
    used_columns = [target_col] + [
        c
        for c in monthly_df.columns
        if c not in ("date", "year_month", "country_sum", "other_countries", "shipment_gap", "arrive_gap", "month_num")
    ]
    # unused_columns：长表中非 used 的 field_name
    unused_columns: list[str] = []
    ranked_unused = pd.DataFrame(columns=["field_name", "relevance_score", "data_quality"])
    quality = summarize_data_quality(monthly_df.assign(is_month_end=True), monthly_df)
    source_config = get_market_insight_source_config()
    runtime_config["seasonal_period"] = seasonal_period
    runtime_config["seasonal_model"] = seasonal_model
    return _build_market_insight_result(
        monthly_df=monthly_df,
        used_columns=used_columns,
        unused_columns=unused_columns,
        ranked_unused=ranked_unused,
        history_window=history_window,
        horizon=horizon,
        model_mode=model_mode,
        target_month=target_month,
        backcast_targets=backcast_targets,
        seasonal_period=seasonal_period,
        seasonal_model=seasonal_model,
        source_config=source_config,
        quality=quality,
        enabled_models=enabled_models,
    )


# ── 兼容函数：长表 → 宽表 DataFrame ────────────────────────────────────────
def _read_history_table_from_sqlite(sheet_name: str) -> pd.DataFrame:
    """
    从长表 market_import_monthly 读取指定数据源，透视回宽表格式。

    兼容旧接口：返回 DataFrame，列为 field_name（原始列名），行为日期。
    供 market_insight_factor_service.py 的因子分析使用。
    """
    source = SOURCE_TABLES.get(sheet_name)
    if not source:
        raise ValueError(f"不支持的数据源：{sheet_name}")

    db_path = _get_market_insight_db_path()
    if not db_path.exists():
        raise FileNotFoundError(f"SQLite 数据库不存在：{db_path}")

    with sqlite3.connect(db_path, timeout=30) as conn:
        try:
            # 检查长表是否存在
            conn.execute("SELECT 1 FROM market_import_monthly LIMIT 1")
        except sqlite3.OperationalError:
            return pd.DataFrame()

        rows = conn.execute(
            """SELECT date, field_name, value
            FROM market_import_monthly
            WHERE source = ? AND field_name IS NOT NULL AND field_name != ''
            ORDER BY date""",
            [source],
        ).fetchall()

    if not rows:
        return pd.DataFrame()

    # 构建宽表：date × field_name（先去重避免 pivot 失败）
    long_df = pd.DataFrame(rows, columns=["date", "field_name", "value"])
    long_df = long_df.drop_duplicates(subset=["date", "field_name"], keep="last")
    wide_df = long_df.pivot(index="date", columns="field_name", values="value").reset_index()
    wide_df.columns.name = None
    wide_df = wide_df.sort_values("date").reset_index(drop=True)
    return wide_df


def get_brazil_export_timeseries() -> dict[str, Any]:
    """返回巴西海关出口数量和出口单价的月度时间序列，供前端双轴折线图使用。

    Returns:
        {"dates": [...], "quantity": [...], "price": [...], "unit_quantity": "千吨", "unit_price": "美元/吨"}
    """
    db_path = _get_market_insight_db_path()
    if not db_path.exists():
        return {"dates": [], "quantity": [], "price": [], "unit_quantity": "千吨", "unit_price": "美元/吨"}

    with sqlite3.connect(db_path, timeout=30) as conn:
        rows = conn.execute(
            """SELECT date, metric_name, value, unit
            FROM market_import_monthly
            WHERE source = 'brazil_customs'
            ORDER BY date""",
        ).fetchall()

    if not rows:
        return {"dates": [], "quantity": [], "price": [], "unit_quantity": "千吨", "unit_price": "美元/吨"}

    # 按 metric_name 分组
    quantity_map: dict[str, float] = {}
    price_map: dict[str, float] = {}
    unit_quantity = "千吨"
    unit_price = "美元/吨"
    for date, metric, value, unit in rows:
        if metric == "出口数量":
            quantity_map[date] = value
            if unit:
                unit_quantity = unit
        elif metric == "出口单价":
            price_map[date] = value
            if unit:
                unit_price = unit

    # 取两个序列日期的并集
    all_dates = sorted(set(quantity_map.keys()) | set(price_map.keys()))
    dates_fmt = [d[:7] if len(d) >= 7 else d for d in all_dates]  # YYYY-MM
    quantity = [quantity_map.get(d, None) for d in all_dates]
    price = [price_map.get(d, None) for d in all_dates]

    return {
        "dates": dates_fmt,
        "quantity": quantity,
        "price": price,
        "unit_quantity": unit_quantity,
        "unit_price": unit_price,
    }
