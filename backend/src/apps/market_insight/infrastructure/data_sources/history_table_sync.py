"""
上传同步：宽表 → 长表
从 history_table.py 提取，包含 sheet 同步、阿根廷自动计算等逻辑。
"""

from __future__ import annotations

import logging
import sqlite3
from pathlib import Path
from typing import Any

import pandas as pd

from ...application._orchestrator_utils import _normalize_sheet_name
from ...domain.config import set_market_insight_source_config
from ...domain.constants import CONFIG_FILE, MARKET_INSIGHT_DB_FILE

logger = logging.getLogger(__name__)

SOURCE_TABLES = {
    "商务部": "mofcom",
    "汇易网": "huiyi",
    "海关总署": "customs",
    "巴西海关": "brazil_customs",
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


def _get_market_insight_db_path() -> Path:
    return MARKET_INSIGHT_DB_FILE


def _ensure_long_table(conn: sqlite3.Connection) -> None:
    """确保长表 schema 存在，并对旧库做字段/索引补齐。"""
    conn.executescript("""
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
""")
    cols = {row[1] for row in conn.execute("PRAGMA table_info(market_import_monthly)").fetchall()}
    if "trade_mode" not in cols:
        _LONG_TABLE_ALTER_COLUMNS = [
            "ALTER TABLE market_import_monthly ADD COLUMN trade_mode TEXT DEFAULT ''",
        ]
        for stmt in _LONG_TABLE_ALTER_COLUMNS:
            try:
                conn.execute(stmt)
            except sqlite3.OperationalError:
                pass


def _normalize_series_dates(series: pd.Series) -> pd.Series:
    """日期标准化：支持 Excel 序列号、Unix 时间戳、文本日期。"""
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


def _sync_sheet_to_long_table(conn: sqlite3.Connection, excel_path: Path, sheet_name: str) -> int:
    """将单个 sheet 的 Excel 数据解析为长表行并写入 SQLite。"""
    from .history_table_parse import _parse_history_field_name

    raw = _read_sheet_raw(excel_path, sheet_name)
    if raw.empty:
        return 0
    normalized_sheet_name = _normalize_sheet_name(sheet_name)

    header_row_index = _get_header_row_index(raw)
    headers = _build_raw_headers(raw, header_row_index)
    df = raw.iloc[header_row_index + 1 :].copy().reset_index(drop=True)
    df.columns = headers
    first_col = df.columns[0]
    df = df.rename(columns={first_col: "date"})
    df = df.loc[:, ~pd.Index(df.columns).duplicated()].copy()
    source_code = SOURCE_TABLES.get(normalized_sheet_name, "unknown")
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
            parsed = _parse_history_field_name(normalized_sheet_name, col)
        except ValueError:
            continue

        product_category = parsed.get("product_category", "")
        metric_name = parsed.get("metric_name", "")
        caliber = parsed.get("caliber", "")
        trade_mode = parsed.get("trade_mode", "") or ""
        if normalized_sheet_name == "海关总署":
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
                    col,
                )
            )

    if rows_to_insert:
        try:
            conn.executemany(
                """INSERT OR REPLACE INTO market_import_monthly
                (date, source, product_category, metric_name, caliber, trade_mode,
                 region_name, region_scope, value, unit, field_name)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                rows_to_insert,
            )
        except sqlite3.IntegrityError as exc:
            logger.warning(
                "批量 INSERT OR REPLACE 遇到 UNIQUE 约束冲突（共 %d 行），将逐行重试: %s",
                len(rows_to_insert),
                exc,
            )
            conflict_count = 0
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
                    conflict_count += 1
                    logger.warning(
                        "逐行 INSERT 遇到 UNIQUE 约束冲突: field_name=%r, "
                        "date=%s, source=%s, product=%s, metric=%s, "
                        "caliber=%s, trade_mode=%r, region_name=%r, "
                        "value=%s; error: %s",
                        r[10],
                        r[0],
                        r[1],
                        r[2],
                        r[3],
                        r[4],
                        r[5],
                        r[6],
                        r[8],
                        inner_exc,
                    )
            if conflict_count == len(rows_to_insert):
                raise RuntimeError(
                    f"海关总署/商务部同步: 全部 {len(rows_to_insert)} 行均因 UNIQUE 约束冲突而失败"
                ) from exc
    return len(rows_to_insert)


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


def _infer_region_scope(region_name: str) -> str:
    value = str(region_name or "").strip()
    if not value or value == "合计":
        return "all"
    if value in REGION_SCOPE_COUNTRIES:
        return "country"
    if value in REGION_SCOPE_PROVINCES or value.endswith("省") or value.endswith("市"):
        return "province"
    return "country"


def _calculate_argentina_mofcom_beef_shipment(
    conn: sqlite3.Connection,
    source: str = "mofcom",
    product_category: str = "牛肉",
    metric_name: str = "装船数量",
) -> dict[str, Any]:
    """商务部牛肉装船数量：自动计算阿根廷数据。"""
    logger = logging.getLogger(__name__)
    calculated = 0
    skipped: list[dict[str, str]] = []

    query = """
        SELECT date, caliber, region_name, value
        FROM market_import_monthly
        WHERE source = ?
          AND product_category = ?
          AND metric_name = ?
          AND region_scope IN ('all', 'country')
    """
    df = pd.read_sql_query(query, conn, params=(source, product_category, metric_name))

    if df.empty:
        return {"argentina_calculated_rows": 0, "skipped": [{"reason": "无相关数据"}]}

    argentina_exists_mask = df["region_name"] == "阿根廷"
    existing_combos = set(
        zip(df.loc[argentina_exists_mask, "date"], df.loc[argentina_exists_mask, "caliber"], strict=False)
    )

    for date_val, caliber in existing_combos:
        skipped.append({"date": date_val, "caliber": caliber, "reason": "阿根廷数据已存在"})
        logger.info("阿根廷自动计算跳过: date=%s caliber=%s 原因=阿根廷数据已存在", date_val, caliber)

    df_filtered = df[~df.apply(lambda row: (row["date"], row["caliber"]) in existing_combos, axis=1)]

    if df_filtered.empty:
        return {"argentina_calculated_rows": 0, "skipped": skipped}

    grouped = df_filtered.groupby(["date", "caliber"])
    rows_to_insert = []

    for (date_val, caliber), group in grouped:
        total_row = group[group["region_name"] == "合计"]
        if total_row.empty or pd.isna(total_row["value"].iloc[0]):
            skipped.append({"date": date_val, "caliber": caliber, "reason": "合计值不存在"})
            logger.warning("阿根廷自动计算跳过: date=%s caliber=%s 原因=合计值不存在", date_val, caliber)
            continue

        total_value = float(total_row["value"].iloc[0])

        others_df = group[(group["region_name"] != "合计") & (group["region_name"] != "阿根廷")]
        if others_df.empty or others_df["value"].isna().all():
            skipped.append({"date": date_val, "caliber": caliber, "reason": "其他国家数据全为空"})
            logger.warning("阿根廷自动计算跳过: date=%s caliber=%s 原因=其他国家数据全为空", date_val, caliber)
            continue

        others_sum = float(others_df["value"].sum())
        argentina_value = total_value - others_sum

        if argentina_value < 0:
            logger.warning(
                "阿根廷自动计算: date=%s caliber=%s 计算结果为负(%.2f), 已设为 0",
                date_val,
                caliber,
                argentina_value,
            )
            argentina_value = 0.0

        rows_to_insert.append((date_val, source, product_category, metric_name, caliber, argentina_value))
        calculated += 1
        logger.info(
            "阿根廷自动计算成功: date=%s caliber=%s 合计=%.2f 其他国家合计=%.2f 阿根廷=%.2f",
            date_val,
            caliber,
            total_value,
            others_sum,
            argentina_value,
        )

    if rows_to_insert:
        conn.executemany(
            """INSERT INTO market_import_monthly
               (date, source, product_category, metric_name, caliber,
                region_name, region_scope, value, unit, field_name)
               VALUES (?, ?, ?, ?, ?, '阿根廷', 'country', ?, '吨', '阿根廷(自动计算)')""",
            rows_to_insert,
        )

    return {"argentina_calculated_rows": calculated, "skipped": skipped}


def sync_market_insight_excel_to_sqlite(excel_path: str | Path) -> dict[str, Any]:
    """上传 Excel 并同步到长表。"""
    path = Path(excel_path)
    if not path.exists():
        raise FileNotFoundError(f"数据文件不存在：{path}")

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
        for sheet_name in workbook.sheet_names:
            if _normalize_sheet_name(sheet_name) not in SOURCE_TABLES:
                continue
            count = _sync_sheet_to_long_table(conn, stored_path, sheet_name)
            synced_rows[_normalize_sheet_name(sheet_name)] = count
        argentina_result = _calculate_argentina_mofcom_beef_shipment(conn)
        conn.commit()
    config = set_market_insight_source_config(str(stored_path))
    return {
        "excel_path": config["excel_path"],
        "sheet_names": [_normalize_sheet_name(name) for name in workbook.sheet_names],
        "sheet_count": len(workbook.sheet_names),
        "sqlite_path": str(db_path),
        "synced_rows": synced_rows,
        "argentina_calculated": argentina_result,
    }
