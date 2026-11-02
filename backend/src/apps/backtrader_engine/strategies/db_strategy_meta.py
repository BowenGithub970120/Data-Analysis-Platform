"""策略元数据 DB 查询 helper — 统一真源 quant_strategies"""

from __future__ import annotations

import json
import logging
from typing import Any

logger = logging.getLogger(__name__)


def get_strategy_meta_from_db(strategy_id: str) -> dict[str, Any]:
    """从 quant_strategies 表按 id 取策略元数据（data_profile / params / 等）。

    返回 dict 与原 STRATEGY_REGISTRY.get(strategy_id) 结构兼容，
    无结果时返回 {}，调用方按既有逻辑继续处理。
    """
    if not strategy_id:
        return {}
    try:
        from backend.src.db.engine import SessionLocal
        from backend.src.db.models.strategy import Strategy

        with SessionLocal() as db:
            row = db.query(Strategy).filter(Strategy.id == strategy_id, Strategy.deleted_at.is_(None)).first()
            if row is None:
                return {}
            # params 字段是 JSON 字符串，需要解析
            params_parsed: list[dict[str, Any]] = []
            if row.params:
                try:
                    if isinstance(row.params, str):
                        raw = json.loads(row.params)
                    else:
                        raw = row.params
                    if isinstance(raw, dict):
                        for key, val in raw.items():
                            if isinstance(val, dict) and "default" in val:
                                params_parsed.append(
                                    {
                                        "name": key,
                                        "type": val.get("type", "text"),
                                        "default": val.get("default"),
                                        "min": val.get("min"),
                                        "max": val.get("max"),
                                    }
                                )
                            else:
                                params_parsed.append({"name": key, "default": val})
                except Exception as _e:
                    logger.debug("[strategy_meta] params 解析失败 %s: %s", strategy_id, _e)

            return {
                "data_profile": row.data_profile,
                "requires_special_data": bool(row.requires_special_data),
                "required_columns": None,  # DB 没存，让调用方用 data_profile 推
                "params": params_parsed,
                "category": row.category,
                "asset_scope": row.asset_scope,
            }
    except Exception as e:
        logger.debug("[strategy_meta] DB 查询失败 %s: %s", strategy_id, e)
        return {}
