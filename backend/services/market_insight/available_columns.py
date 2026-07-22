"""
可选目标列获取与统一特征列 schema 构建。
"""

from __future__ import annotations

import logging
import re
import sqlite3
from collections import defaultdict
from pathlib import Path
from typing import Any

logger = logging.getLogger(__name__)

_SOURCE_DISPLAY = {
    "mofcom": "商务部",
    "customs": "海关总署",
    "huiyi": "汇易网",
    "brazil_customs": "巴西海关",
}
_SOURCE_ORDER = ["商务部", "海关总署", "汇易网", "巴西海关"]
_ORDERED_FIELDS_MAP = {
    "mofcom": ["product_category", "metric_name", "caliber"],
    "huiyi": ["metric_name", "region_scope"],
    "brazil_customs": ["metric_name", "region_name"],
}
_REGION_SCOPE_LABELS = {
    "country": "按产地",
    "province": "按省份",
    "product": "按产品",
    "all": "合计",
}
_CUSTOMS_BLOCK_LABELS = {
    "total": "全品类总量指标（8位HS编码）",
    "tradeMode": "分贸易方式进口数量（8位HS编码）",
    "category": "牛及细分牛肉大类月度进口金额（4/6位HS编码）",
    "province": "分省份进口明细",
}


def _normalize_tree_label(value: str) -> str:
    return re.sub(r"[（(][^）)]*[）)]", "", str(value or "")).strip()


def _is_summary_region(region_name: str | None) -> bool:
    value = str(region_name or "").strip()
    return value == "合计" or value == "待确定" or value.startswith("待确定")


def _extract_hs_digits(product: str | None) -> str:
    value = str(product or "").strip()
    matched = re.search(r"[（(](\d{4,8})[）)]", value)
    return matched.group(1) if matched else ""


def _sort_values(values: list[str]) -> list[str]:
    unique = {str(v).strip() for v in values if str(v).strip()}
    return sorted(unique, key=lambda item: (item == "合计", item))


def _make_options(values: list[str], label_map: dict[str, str] | None = None) -> list[dict[str, str]]:
    return [{"value": value, "label": (label_map or {}).get(value, value)} for value in _sort_values(values)]


def _get_preset_available_target_columns() -> list[dict[str, Any]]:
    from .constants import MARKET_INSIGHT_DB_FILE
    from .history_table import METRIC_KEYWORDS, SOURCE_TABLES, _infer_region_scope, _parse_history_field_name

    db_path = MARKET_INSIGHT_DB_FILE
    if not db_path.exists():
        return []

    result: list[dict[str, Any]] = []
    seen: set[str] = set()

    try:
        conn = sqlite3.connect(str(db_path), timeout=30)
    except Exception as e:
        logger.exception("Unexpected error in available_columns")

        logger.exception("Suppressed error in available_columns")
        return []

    try:
        try:
            conn.execute("SELECT 1 FROM market_import_monthly LIMIT 1")
        except sqlite3.OperationalError:
            return []

        for sheet_name, source_code in SOURCE_TABLES.items():
            if sheet_name == "Sheet1":
                continue

            rows = conn.execute(
                "SELECT DISTINCT field_name FROM market_import_monthly "
                "WHERE source = ? AND field_name IS NOT NULL AND field_name != ''",
                [source_code],
            ).fetchall()

            for (field_name,) in rows:
                if not field_name or field_name in seen:
                    continue

                try:
                    parsed = _parse_history_field_name(sheet_name, field_name)
                except ValueError:
                    continue

                metric_name = parsed.get("metric_name", "")
                if metric_name not in METRIC_KEYWORDS:
                    continue

                caliber = parsed.get("caliber", "")
                if "同比" in caliber:
                    continue

                seen.add(field_name)
                product_category = parsed.get("product_category", "")
                region_name = parsed.get("region_name", "合计")
                region_scope = parsed.get("region_scope", "") or _infer_region_scope(region_name)
                display_label = parsed.get("display_label", "") or region_name or ""
                trade_mode = parsed.get("trade_mode", "") or ""

                label_parts = []
                if caliber:
                    label_parts.append(caliber)
                if region_name and region_name != "合计":
                    label_parts.append(region_name)
                col_label = (
                    "（".join(label_parts) + "）"
                    if len(label_parts) > 1
                    else (label_parts[0] if label_parts else metric_name)
                )

                result.append(
                    {
                        "col_key": field_name,
                        "col_label": col_label,
                        "source": sheet_name,
                        "product_category": product_category,
                        "metric_name": metric_name,
                        "caliber": caliber,
                        "region_name": region_name,
                        "region_scope": region_scope,
                        "trade_mode": trade_mode,
                        "display_label": display_label,
                    }
                )
    finally:
        conn.close()

    return result


def _get_custom_available_target_columns() -> list[dict[str, Any]]:
    from .config import get_market_insight_source_config

    source_config = get_market_insight_source_config()
    excel_path = Path(str(source_config.get("excel_path") or ""))
    if not excel_path or not excel_path.exists():
        return []
    try:
        from .excel_parser import build_dataset, pick_columns, read_ifind_raw

        raw = read_ifind_raw(excel_path)
        full_df = build_dataset(raw)
        mapping = pick_columns(full_df)
    except Exception as e:
        logger.exception("Unexpected error in available_columns")

        logger.exception("Suppressed error in available_columns")
        return []

    key_labels: dict[str, str] = {
        "total_import": "总进口量（当月值）",
        "arrive_actual": "到港数量（当期合计）",
        "arrive_forecast_current": "到港数量（当月预报合计）",
        "arrive_forecast_next": "到港数量（下月预报合计）",
        "arrive_forecast_phase_next": "到港数量（下期预报合计）",
        "import_yoy": "进口数量（当月同比）",
        "frozen_import_total": "冻牛肉进口量（合计当月值）",
        "frozen_import_amount": "冻牛肉进口金额（合计当月值）",
        "frozen_import_price": "冻牛肉进口均价（当月值）",
        "shipment_actual_total": "装船数量（当期合计）",
        "shipment_forecast_current_total": "装船数量（当月预报合计）",
        "shipment_forecast_next_total": "装船数量（下月预报合计）",
        "argentina": "阿根廷（当月值）",
        "brazil": "巴西（当月值）",
        "uruguay": "乌拉圭（当月值）",
        "usa": "美国（当月值）",
        "australia": "澳大利亚（当月值）",
        "new_zealand": "新西兰（当月值）",
    }

    result: list[dict[str, Any]] = []
    for key, original_col in mapping.items():
        if original_col not in full_df.columns:
            continue
        series = full_df[original_col].dropna()
        sample_values: list[float] = [round(float(v), 2) for v in series.tail(3).tolist()]
        result.append(
            {
                "col_key": key,
                "col_label": key_labels.get(key, original_col),
                "source": "商务部",
                "original_col": original_col,
                "sample_values": sample_values,
            }
        )
    return result


def get_available_target_columns() -> list[dict[str, Any]]:
    """
    返回可作为预测目标或特征叶子的扁平列列表。
    """
    from .config import get_market_insight_config

    config = get_market_insight_config()
    data_source_mode = config.get("data_source_mode", "preset")
    if data_source_mode == "preset":
        return _get_preset_available_target_columns()
    return _get_custom_available_target_columns()


def _get_field_value(col: dict[str, Any], field: str) -> str:
    if field == "region_scope":
        return str(col.get("region_scope") or "all")
    return str(col.get(field) or "")


def _get_field_label(field: str, value: str) -> str:
    if field == "region_scope":
        return _REGION_SCOPE_LABELS.get(value, value)
    return value


def _build_leaf_nodes(cols: list[dict[str, Any]], parent_label: str = "") -> list[dict[str, Any]]:
    result: list[dict[str, Any]] = []
    parent_norm = _normalize_tree_label(parent_label)
    for col in cols:
        display_label = str(col.get("display_label") or "").strip()
        region_name = str(col.get("region_name") or "").strip()
        label = display_label or region_name or str(col.get("col_label") or col.get("col_key") or "").strip()
        label_norm = _normalize_tree_label(label)
        if parent_norm and label_norm and label_norm == parent_norm and not _is_summary_region(label):
            continue
        result.append({"value": col["col_key"], "label": label})
    return result


def _build_group_tree(
    cols: list[dict[str, Any]],
    fields: list[str],
    source_code: str,
    depth: int = 0,
    parent_label: str = "",
) -> list[dict[str, Any]]:
    if depth >= len(fields):
        return _build_leaf_nodes(cols, parent_label)

    field = fields[depth]
    groups: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for col in cols:
        groups[_get_field_value(col, field)].append(col)

    result: list[dict[str, Any]] = []
    for idx, key in enumerate(_sort_values(list(groups.keys()))):
        label = _get_field_label(field, key)
        children = _build_group_tree(groups[key], fields, source_code, depth + 1, label)
        if depth + 1 >= len(fields) and not children and groups[key]:
            result.append({"value": groups[key][0]["col_key"], "label": label})
            continue
        result.append(
            {
                "value": f"__dyn_{source_code}_{field}_{idx}",
                "label": label,
                "isGroup": True,
                "children": children,
            }
        )
    return result


def _build_ordered_selector_fields(source_code: str, cols: list[dict[str, Any]]) -> list[dict[str, Any]]:
    from .history_table import HISTORY_FILTER_LABELS

    fields = _ORDERED_FIELDS_MAP.get(source_code, [])
    result: list[dict[str, Any]] = []
    for field in fields:
        values = [_get_field_value(col, field) for col in cols]
        label_map = _REGION_SCOPE_LABELS if field == "region_scope" else None
        result.append(
            {
                "field": field,
                "label": HISTORY_FILTER_LABELS.get(field, field),
                "options": _make_options(values, label_map),
            }
        )
    return result


def _build_customs_blocks(cols: list[dict[str, Any]]) -> list[dict[str, Any]]:
    product_cols = [col for col in cols if col.get("region_scope") == "product" and not col.get("trade_mode")]
    trade_mode_cols = [col for col in cols if str(col.get("trade_mode") or "").strip()]
    province_cols = [col for col in cols if col.get("region_scope") == "province"]

    hs8_product_cols = [
        col for col in product_cols if len(_extract_hs_digits(str(col.get("product_category") or ""))) == 8
    ]
    category_cols = [
        col
        for col in product_cols
        if len(_extract_hs_digits(str(col.get("product_category") or ""))) in {4, 6}
        and str(col.get("metric_name") or "") == "进口金额"
    ]

    total_metrics = _make_options([str(col.get("metric_name") or "") for col in hs8_product_cols])
    trade_products = _make_options([str(col.get("product_category") or "") for col in trade_mode_cols])
    trade_modes = _sort_values([str(col.get("trade_mode") or "") for col in trade_mode_cols])
    category_products = _sort_values([str(col.get("product_category") or "") for col in category_cols])
    province_products = _sort_values([str(col.get("product_category") or "") for col in province_cols])

    province_metric_map: dict[str, list[dict[str, str]]] = {}
    for product in province_products:
        metrics = _sort_values(
            [
                str(col.get("metric_name") or "")
                for col in province_cols
                if str(col.get("product_category") or "") == product
            ]
        )
        province_metric_map[product] = _make_options(metrics)

    return [
        {
            "key": "total",
            "label": _CUSTOMS_BLOCK_LABELS["total"],
            "base_filters": {
                "product_category": _sort_values([str(col.get("product_category") or "") for col in hs8_product_cols])
            },
            "fields": [
                {
                    "field": "metric_name",
                    "label": "指标",
                    "control": "select",
                    "options": total_metrics,
                    "default_value": total_metrics[0]["value"] if total_metrics else "",
                }
            ],
        },
        {
            "key": "tradeMode",
            "label": _CUSTOMS_BLOCK_LABELS["tradeMode"],
            "base_filters": {"metric_name": ["进口数量"], "trade_mode": trade_modes},
            "fields": [
                {
                    "field": "product_category",
                    "label": "8位HS产品",
                    "control": "select",
                    "options": trade_products,
                    "default_value": trade_products[0]["value"] if trade_products else "",
                }
            ],
        },
        {
            "key": "category",
            "label": _CUSTOMS_BLOCK_LABELS["category"],
            "base_filters": {"product_category": category_products, "metric_name": ["进口金额"]},
            "fields": [
                {
                    "field": "metric_name",
                    "label": "指标",
                    "control": "static",
                    "static_text": "进口金额（固定）",
                }
            ],
        },
        {
            "key": "province",
            "label": _CUSTOMS_BLOCK_LABELS["province"],
            "base_filters": {"region_scope": ["province"]},
            "fields": [
                {
                    "field": "product_category",
                    "label": "8位HS产品",
                    "control": "select",
                    "options": _make_options(province_products),
                    "default_value": province_products[0] if province_products else "",
                },
                {
                    "field": "metric_name",
                    "label": "指标",
                    "control": "select",
                    "depends_on": "product_category",
                    "option_map": province_metric_map,
                    "default_value": (
                        province_metric_map.get(province_products[0], [{}])[0].get("value", "")
                        if province_products
                        else ""
                    ),
                },
            ],
        },
    ]


def _build_customs_feature_tree(cols: list[dict[str, Any]]) -> list[dict[str, Any]]:
    product_cols = [col for col in cols if col.get("region_scope") == "product" and not col.get("trade_mode")]
    trade_mode_cols = [col for col in cols if str(col.get("trade_mode") or "").strip()]
    province_cols = [col for col in cols if col.get("region_scope") == "province"]

    hs8_cols = [col for col in product_cols if len(_extract_hs_digits(str(col.get("product_category") or ""))) == 8]
    category_cols = [
        col
        for col in product_cols
        if len(_extract_hs_digits(str(col.get("product_category") or ""))) in {4, 6}
        and str(col.get("metric_name") or "") == "进口金额"
    ]

    return [
        {
            "value": "__customs_total",
            "label": _CUSTOMS_BLOCK_LABELS["total"],
            "isGroup": True,
            "children": _build_group_tree(hs8_cols, ["metric_name", "product_category"], "customs_total"),
        },
        {
            "value": "__customs_trade_mode",
            "label": _CUSTOMS_BLOCK_LABELS["tradeMode"],
            "isGroup": True,
            "children": _build_group_tree(trade_mode_cols, ["product_category", "trade_mode"], "customs_trade_mode"),
        },
        {
            "value": "__customs_category",
            "label": _CUSTOMS_BLOCK_LABELS["category"],
            "isGroup": True,
            "children": _build_group_tree(category_cols, ["product_category"], "customs_category"),
        },
        {
            "value": "__customs_province",
            "label": _CUSTOMS_BLOCK_LABELS["province"],
            "isGroup": True,
            "children": _build_group_tree(
                province_cols, ["product_category", "metric_name", "region_name"], "customs_province"
            ),
        },
    ]


def get_feature_column_schema() -> dict[str, Any]:
    from .config import get_market_insight_config

    config = get_market_insight_config()
    data_source_mode = config.get("data_source_mode", "preset")
    if data_source_mode != "preset":
        return {"data_source_mode": data_source_mode, "sources": [], "feature_tree": []}

    columns = get_available_target_columns()
    source_map: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for col in columns:
        source_map[str(col.get("source") or "商务部")].append(col)

    sources: list[dict[str, Any]] = []
    feature_tree: list[dict[str, Any]] = []

    for source_name in _SOURCE_ORDER:
        source_cols = source_map.get(source_name, [])
        if not source_cols:
            continue
        source_code = next((k for k, v in _SOURCE_DISPLAY.items() if v == source_name), source_name)
        if source_code == "customs":
            source_feature_tree = _build_customs_feature_tree(source_cols)
            source_schema = {
                "sheet_name": source_name,
                "source_code": source_code,
                "selector_mode": "customs_blocks",
                "customs_blocks": _build_customs_blocks(source_cols),
                "feature_tree": source_feature_tree,
            }
        else:
            source_feature_tree = _build_group_tree(source_cols, _ORDERED_FIELDS_MAP.get(source_code, []), source_code)
            source_schema = {
                "sheet_name": source_name,
                "source_code": source_code,
                "selector_mode": "ordered_fields",
                "selector_fields": _build_ordered_selector_fields(source_code, source_cols),
                "feature_tree": source_feature_tree,
            }
        sources.append(source_schema)
        feature_tree.append(
            {
                "value": f"__ds_{source_name}",
                "label": source_name,
                "isDataSource": True,
                "children": source_feature_tree,
            }
        )

    return {"data_source_mode": data_source_mode, "sources": sources, "feature_tree": feature_tree}


# ── col_key → 结构化字段映射（供因子分析/翻译使用）───────────────
def get_col_key_to_field_map() -> dict[str, dict[str, str]]:
    """
    返回 col_key 到结构化字段的映射，供因子分析结果翻译等场景使用。

    Returns:
        dict[col_key, {
            "source": str,        # 数据源标识（mofcom/huiyi/customs）
            "metric_name": str,   # 指标中文名（进口数量/到港数量/…）
            "caliber": str,       # 数据口径（当月值/当期合计/…）
            "region_name": str,  # 地区名（巴西/阿根廷/… 或 "合计"）
            "region_scope": str,  # 地区范围
        }]
    """
    # 字段定义表：每项 (metric, caliber, region, scope)
    KEY_FIELDS: dict[str, tuple[str, str, str, str]] = {
        # ── 总量指标 ──
        "total_import": ("进口数量", "当月值", "合计", ""),
        "import_yoy": ("进口数量", "去年同比", "合计", ""),
        "frozen_import_total": ("冻牛肉进口量", "合计当月值", "合计", ""),
        "frozen_import_amount": ("冻牛肉进口金额", "合计当月值", "合计", ""),
        "frozen_import_price": ("冻牛肉进口均价", "当月值", "合计", ""),
        # ── 到港指标 ──
        "arrive_actual": ("到港数量", "当期合计", "合计", ""),
        "arrive_forecast_current": ("到港数量", "当月预报合计", "合计", ""),
        "arrive_forecast_next": ("到港数量", "下月预报合计", "合计", ""),
        "arrive_forecast_phase_next": ("到港数量", "下期预报合计", "合计", ""),
        # ── 装船指标 ──
        "shipment_actual_total": ("装船数量", "当期合计", "合计", ""),
        "shipment_forecast_current_total": ("装船数量", "当月预报合计", "总计", ""),
        "shipment_forecast_next_total": ("装船数量", "下月预报总计", "合计", ""),
        # ── 国别序列 ──
        "argentina": ("进口数量", "当月值", "阿根廷", ""),
        "brazil": ("进口数量", "当月值", "巴西", ""),
        "uruguay": ("进口数量", "当月值", "乌拉圭", ""),
        "usa": ("进口数量", "当月值", "美国", ""),
        "australia": ("进口数量", "当月值", "澳大利亚", ""),
        "new_zealand": ("进口数量", "当月值", "新西兰", ""),
    }

    result: dict[str, dict[str, str]] = {}
    for key, (metric, caliber, region, scope) in KEY_FIELDS.items():
        result[key] = {
            "source": "mofcom",
            "metric_name": metric,
            "caliber": caliber,
            "region_name": region,
            "region_scope": scope,
        }
    return result
