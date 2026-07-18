"""Cost-Benefit Handler — wraps domestic beef cost-benefit data queries.

Encapsulates the Excel parsing and config logic previously inlined in the
API route, providing a clean application-layer interface.
"""

from __future__ import annotations

import logging
import threading
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from backend.src.apps.crawler.cattle_global.infrastructure.services.cost_benefit_config import (
    CATEGORY_MAP,
    CATEGORY_NAMES,
)
from backend.src.apps.crawler.cattle_global.infrastructure.services.cost_benefit_parser import (
    CostBenefitParser,
    ParseResult,
)

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class CostBenefitQuery:
    """Query for domestic beef cost-benefit data."""

    excel_path: str = ""


class CostBenefitHandler:
    """Handler for domestic free-range beef cost-benefit data.

    Encapsulates Excel parsing and category config logic.
    Uses a thread-safe singleton cache to avoid re-parsing the Excel on every request.
    """

    _cache: ParseResult | None = None
    _cache_lock: threading.Lock = threading.Lock()

    def __init__(self, excel_path: str = "") -> None:
        """Initialize with optional Excel path override.

        Args:
            excel_path: Path to the Excel file; if empty, uses the default path.
        """
        self._excel_path: Path = Path(
            excel_path
        ) if excel_path else Path(r"C:\Users\Scarcity\Desktop\牛肉-国内.xlsx")

    def _get_parse_result(self) -> ParseResult:
        """Get parse result with thread-safe caching.

        On first call, parses the Excel and caches; subsequent calls return cached.
        """
        if self._cache is not None:
            return self._cache

        with self._cache_lock:
            if self._cache is not None:
                return self._cache

            if not self._excel_path.exists():
                raise FileNotFoundError(f"Excel file not found: {self._excel_path}")

            parser = CostBenefitParser()
            self._cache = parser.parse(self._excel_path)
            logger.info(
                "Cost-benefit data cache initialized: %d rows, %d indicators, %d years",
                len(self._cache.rows),
                self._cache.indicator_count,
                len(self._cache.years),
            )

        return self._cache

    def handle(self, query: CostBenefitQuery | None = None) -> dict[str, Any]:
        """Get domestic free-range beef cost-benefit complete data.

        Args:
            query: Optional CostBenefitQuery (currently unused, reserved for future filtering).

        Returns:
            {
                "success": True,
                "data": {
                    "years": [...],
                    "categories": {...},
                    "data": [...]
                }
            }
        """
        try:
            result = self._get_parse_result()
        except FileNotFoundError as exc:
            return {"success": False, "error": str(exc), "data": None}
        except Exception as exc:
            logger.exception("Failed to parse cost-benefit data")
            return {"success": False, "error": str(exc), "data": None}

        # Build categories map
        categories: dict[str, dict] = {}
        for cat_key, cat_name in CATEGORY_NAMES.items():
            indicators = CATEGORY_MAP.get(cat_key, [])
            categories[cat_key] = {
                "name": cat_name,
                "indicators": [
                    {"name": name, "unit": unit} for name, unit, _col in indicators
                ],
            }

        # Build data list
        data = [
            {
                "year": row.year,
                "category": row.category,
                "indicator": row.indicator_name,
                "value": round(row.value, 2) if row.value is not None else None,
                "unit": row.unit,
            }
            for row in result.rows
        ]

        return {
            "success": True,
            "data": {
                "years": result.years,
                "categories": categories,
                "data": data,
            },
        }
