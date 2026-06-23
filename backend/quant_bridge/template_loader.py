from __future__ import annotations

from typing import Any

from .template_registry import build_strategy_manifest


def _filter_items(
    items: list[dict[str, Any]], category: str | None = None, keyword: str | None = None
) -> list[dict[str, Any]]:
    if category:
        items = [item for item in items if item["category"] == category]
    if keyword:
        keyword_lower = keyword.lower()
        items = [
            item
            for item in items
            if keyword_lower in str(item.get("name", "")).lower()
            or keyword_lower in str(item.get("title", "")).lower()
            or keyword_lower in str(item.get("description", "")).lower()
        ]
    return items


def list_migration_strategies(category: str | None = None, keyword: str | None = None) -> list[dict[str, Any]]:
    return _filter_items(build_strategy_manifest(), category=category, keyword=keyword)


def get_migration_strategy(strategy_id: str) -> dict[str, Any] | None:
    for item in build_strategy_manifest():
        if item["id"] == strategy_id:
            return item
    return None


# quant_bridge_router 仍依赖这些旧名称，这里保留兼容导出


def list_templates(category: str | None = None, keyword: str | None = None) -> list[dict[str, Any]]:
    return list_migration_strategies(category=category, keyword=keyword)


def get_template(template_id: str) -> dict[str, Any] | None:
    return get_migration_strategy(template_id)
