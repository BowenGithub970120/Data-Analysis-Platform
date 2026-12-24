"""
透视构建：长表 → 透视表查询
从 history_table.py 提取，包含级联筛选、透视维度选择、分页查询等逻辑。
"""

from __future__ import annotations

import logging
import sqlite3
from typing import Any

from ...domain.constants import _json_safe

logger = logging.getLogger(__name__)

SOURCE_TABLES = {
    "商务部": "mofcom",
    "汇易网": "huiyi",
    "海关总署": "customs",
    "巴西海关": "brazil_customs",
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
_CUSTOMS_REGION_SCOPES = ["product", "province"]
_CUSTOMS_ORDERED_FIELDS = ["product_category", "metric_name", "region_scope", "trade_mode", "region_name"]


def _get_available_history_sheets() -> list[str]:
    from .history_table_sync import _get_market_insight_db_path

    db_path = _get_market_insight_db_path()
    if not db_path.exists():
        logger.warning("[insight] _get_available_history_sheets: DB 文件不存在 path=%s", db_path)
        return []
    sources: list[str] = []
    try:
        with sqlite3.connect(db_path, timeout=30) as conn:
            table_exists = conn.execute(
                "SELECT 1 FROM sqlite_master WHERE type='table' AND name='market_import_monthly' LIMIT 1"
            ).fetchone()
            if not table_exists:
                logger.warning(
                    "[insight] _get_available_history_sheets: market_import_monthly 表不存在 path=%s", db_path
                )
                return []
            row = conn.execute("SELECT COUNT(*) FROM market_import_monthly").fetchone()
            count = int(row[0]) if row and row[0] is not None else 0
            rows = conn.execute("SELECT DISTINCT source FROM market_import_monthly ORDER BY source").fetchall()
            sources = [row[0] for row in rows]
        if count == 0 or not sources:
            logger.warning("[insight] _get_available_history_sheets: 长表为空 count=%s sources=%s", count, sources)
            return []
    except sqlite3.OperationalError as exc:
        logger.warning("[insight] _get_available_history_sheets: SQLite 异常 path=%s err=%s", db_path, exc)
        return []
    except sqlite3.DatabaseError as exc:
        logger.warning("[insight] _get_available_history_sheets: 数据库异常 path=%s err=%s", db_path, exc)
        return []
    source_to_sheet: dict[str, str] = {}
    for k, v in SOURCE_TABLES.items():
        source_to_sheet[v] = k
    available: list[str] = []
    for source_code in sources:
        sheet_name = source_to_sheet.get(source_code)
        if sheet_name and sheet_name not in available:
            available.append(sheet_name)
    if not available:
        logger.warning(
            "[insight] _get_available_history_sheets: 存在数据但无法映射到 sheet_name sources=%s source_to_sheet=%s",
            sources,
            source_to_sheet,
        )
    return available


def _get_pivot_dimension(sheet_name: str, filters: dict[str, list[str]] | None = None) -> tuple[str, str]:
    filters = filters or {}
    if sheet_name == "海关总署":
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


def _build_history_filter_options_long(
    conn: sqlite3.Connection, source: str, filters: dict[str, list[str]] | None = None
) -> list[dict[str, Any]]:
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

        base_where = "source = ?"
        params: list[Any] = [source]

        for upstream_field in ordered_fields:
            if upstream_field == target_field:
                break
            selected_values = [item for item in filters.get(upstream_field, []) if str(item).strip()]
            if upstream_field == "region_scope":
                if selected_values:
                    placeholders = ",".join("?" for _ in selected_values)
                    if source == "customs":
                        base_where += " AND region_scope IN (" + placeholders + ")"
                    else:
                        base_where += " AND (region_name = '合计' OR region_scope IN (" + placeholders + "))"
                    params.extend(selected_values)
                break
            if selected_values:
                placeholders = ",".join("?" for _ in selected_values)
                base_where += " AND " + upstream_field + " IN (" + placeholders + ")"
                params.extend(selected_values)

        query = (
            "SELECT DISTINCT "
            + target_field
            + " FROM market_import_monthly "
            + "WHERE "
            + base_where
            + " AND "
            + target_field
            + " IS NOT NULL AND "
            + target_field
            + " != '' "
            + "ORDER BY "
            + target_field
        )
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
    from .history_table_parse import _normalize_sheet_name
    from .history_table_sync import _get_market_insight_db_path

    sheet_name = _normalize_sheet_name(sheet_name)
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
        where_parts = ["source = ?"]
        params: list[Any] = [source]

        if keyword:
            kw = f"%{keyword.strip().lower()}%"
            where_parts.append(
                "(LOWER(region_name) LIKE ? OR LOWER(metric_name) LIKE ? OR LOWER(product_category) LIKE ?)"
            )
            params.extend([kw, kw, kw])

        for field in ordered_fields:
            selected_values = [item for item in filters.get(field, []) if str(item).strip()]
            if not selected_values:
                continue
            if field == "region_scope" and source == "huiyi":
                placeholders = ",".join("?" for _ in selected_values)
                where_parts.append("(region_name = '合计' OR region_scope IN (" + placeholders + "))")
                params.extend(selected_values)
            elif field == "region_scope" and source == "customs":
                placeholders = ",".join("?" for _ in selected_values)
                where_parts.append("region_scope IN (" + placeholders + ")")
                params.extend(selected_values)
            else:
                placeholders = ",".join("?" for _ in selected_values)
                where_parts.append(field + " IN (" + placeholders + ")")
                params.extend(selected_values)

        where_clause = " AND ".join(where_parts)

        meta_query = (
            "SELECT DISTINCT product_category, metric_name, caliber, region_name, "
            + "region_scope, unit, field_name, trade_mode "
            + "FROM market_import_monthly WHERE "
            + where_clause
        )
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

        pivot_dimension, pivot_dimension_label = _get_pivot_dimension(target_sheet, filters)
        pivot_col_query = (
            "SELECT DISTINCT "
            + pivot_dimension
            + " FROM market_import_monthly "
            + "WHERE "
            + where_clause
            + " AND "
            + pivot_dimension
            + " IS NOT NULL AND "
            + pivot_dimension
            + " != '' "
            + "ORDER BY "
            + pivot_dimension
        )
        pivot_col_rows = conn.execute(pivot_col_query, params[:]).fetchall()
        pivot_columns: list[dict[str, str]] = [
            {"key": row[0], "label": row[0], "field": pivot_dimension} for row in pivot_col_rows
        ]
        pivot_columns = _sort_pivot_columns(pivot_columns)
        pivot_keys = [col["key"] for col in pivot_columns]

        date_order = "ASC" if sort_order == "asc" else "DESC"
        sort_expr = sort_by if sort_by and sort_by in ("date", "value") else "date"
        count_query = "SELECT COUNT(DISTINCT date) FROM market_import_monthly WHERE " + where_clause
        row = conn.execute(count_query, params[:]).fetchone()
        total = int(row[0]) if row and row[0] is not None else 0

        if limit is not None:
            date_query = (
                "SELECT DISTINCT date FROM market_import_monthly "
                + "WHERE "
                + where_clause
                + " ORDER BY "
                + sort_expr
                + " "
                + date_order
                + " LIMIT ? OFFSET ?"
            )
            date_rows = conn.execute(date_query, params[:] + [limit, offset]).fetchall()
        else:
            date_query = (
                "SELECT DISTINCT date FROM market_import_monthly "
                + "WHERE "
                + where_clause
                + " ORDER BY "
                + sort_expr
                + " "
                + date_order
            )
            date_rows = conn.execute(date_query, params[:]).fetchall()
        dates = [row[0] for row in date_rows]

        pivot_rows: list[dict[str, Any]] = []
        if dates:
            date_placeholders = ",".join("?" for _ in dates)
            pivot_query = (
                "SELECT date, "
                + pivot_dimension
                + ", SUM(value) as value "
                + "FROM market_import_monthly "
                + "WHERE "
                + where_clause
                + " AND date IN ("
                + date_placeholders
                + ") "
                + "GROUP BY date, "
                + pivot_dimension
                + " "
                + "ORDER BY date "
                + date_order
            )
            pivot_data = conn.execute(pivot_query, params[:] + dates).fetchall()

            date_pivot: dict[str, dict[str, float | None]] = {}
            for d in dates:
                month_val = d[:10] if target_sheet == "商务部" else d[:7]
                date_pivot[d] = {"sheet_name": target_sheet, "month": month_val}
                for pk in pivot_keys:
                    date_pivot[d][pk] = None

            for row in pivot_data:
                d, pivot_key, val = row[0], row[1], row[2]
                if d in date_pivot and pivot_key in pivot_keys:
                    if val is not None:
                        date_pivot[d][pivot_key] = float(val)

            for d in dates:
                pivot_rows.append(date_pivot[d])

        filter_options = _build_history_filter_options_long(conn, source, filters)

        note_value = (
            parsed_meta[0]["caliber"]
            if parsed_meta
            else ("当月值" if source in {"huiyi", "customs", "brazil_customs"} else "")
        )
        footer_meta = {
            "unit": _infer_unit_from_meta(parsed_meta, source),
            "frequency": "月度",
        }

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
    from .history_table_parse import _normalize_sheet_name

    sheet_name = _normalize_sheet_name(sheet_name)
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
