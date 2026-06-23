"""
可选目标列获取：从数据库或已上传的 Excel 中提取所有数值列，供前端配置 target_col。
"""

from __future__ import annotations

import logging
import sqlite3
from pathlib import Path
from typing import Any

logger = logging.getLogger(__name__)

# source 代码 → 中文显示名称
_SOURCE_DISPLAY = {
    "mofcom": "商务部",
    "customs": "海关",
    "huiyi": "汇易网",
}


def get_available_target_columns() -> list[dict[str, Any]]:
    """
    返回可作为预测目标的列列表。
    预置模式：从 SQLite 长表动态查询所有数据源（商务部/海关/汇易网）的指标。
    自定义模式：从上传的 Excel 中提取数值列。

    返回结构：[{ col_key, col_label, source }, ...]
    """
    from .config import get_market_insight_config, get_market_insight_source_config
    from .constants import MARKET_INSIGHT_DB_FILE
    from .history_table import METRIC_KEYWORDS, SOURCE_TABLES, _parse_history_field_name

    config = get_market_insight_config()
    data_source_mode = config.get("data_source_mode", "preset")
    # 预置模式：从 SQLite 长表动态查询所有数据源的指标
    if data_source_mode == "preset":
        db_path = MARKET_INSIGHT_DB_FILE
        if not db_path.exists():
            return []

        result: list[dict[str, Any]] = []
        seen: set[str] = set()

        try:
            conn = sqlite3.connect(str(db_path), timeout=30)
        except Exception as _exc:
            logger.exception("Suppressed error in available_columns")
            return []

        try:
            # 检查长表是否存在
            try:
                conn.execute("SELECT 1 FROM market_import_monthly LIMIT 1")
            except sqlite3.OperationalError:
                return []

            # 遍历所有数据源（商务部/海关/汇易网），排除 Sheet1
            for sheet_name, source_code in SOURCE_TABLES.items():
                if sheet_name == "Sheet1":
                    continue

                # 查询该数据源下所有不重复的 field_name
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

                    # 只保留核心数值指标
                    metric_name = parsed.get("metric_name", "")
                    if metric_name not in METRIC_KEYWORDS:
                        continue

                    # 排除同比等派生指标
                    caliber = parsed.get("caliber", "")
                    if "同比" in caliber:
                        continue

                    seen.add(field_name)

                    # 从解析结果提取结构化字段
                    product_category = parsed.get("product_category", "")
                    region_name = parsed.get("region_name", "合计")
                    region_scope = parsed.get("region_scope", "")

                    # 若无 region_scope，通过地区名推断
                    if not region_scope:
                        from .history_table import _infer_region_scope

                        region_scope = _infer_region_scope(region_name)

                    # 构建可读标签：子集不带上层名称，仅口径+非合计地区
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
                            "source": sheet_name,  # 商务部/海关/汇易网
                            "product_category": product_category,
                            "metric_name": metric_name,
                            "caliber": caliber,
                            "region_name": region_name,
                            "region_scope": region_scope,
                        }
                    )
        finally:
            conn.close()

        return result

    # 自定义模式：从 Excel 读取
    source_config = get_market_insight_source_config()
    excel_path = Path(str(source_config.get("excel_path") or ""))
    if not excel_path or not excel_path.exists():
        return []
    try:
        from .excel_parser import build_dataset, pick_columns, read_ifind_raw

        raw = read_ifind_raw(excel_path)
        full_df = build_dataset(raw)
        mapping = pick_columns(full_df)
    except Exception as _exc:
        logger.exception("Suppressed error in available_columns")
        return []

    # 已知列 key → 可读标签（mapping 键名 → 中文标签）
    KEY_LABELS: dict[str, str] = {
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
        # 原始列名必须在 full_df.columns 中（pick_columns 返回的是 Excel 原始列名）
        if original_col not in full_df.columns:
            continue
        series = full_df[original_col].dropna()
        sample_values: list[float] = [round(float(v), 2) for v in series.tail(3).tolist()]
        result.append(
            {
                "col_key": key,
                "col_label": KEY_LABELS.get(key, original_col),
                "source": "商务部",  # 自定义模式默认为商务部 Excel
                "original_col": original_col,
                "sample_values": sample_values,
            }
        )
    return result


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
