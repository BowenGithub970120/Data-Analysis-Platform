"""USDA Market Price Handler — wraps USDAMarketPriceDB queries.

Provides a clean application-layer interface for the /prices endpoints,
removing direct infrastructure imports from the API route.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import Any

from backend.src.apps.crawler.cattle_global.db.usda_market_price_db import (
    USDAMarketPriceDB,
)

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class USDAMarketPriceQuery:
    """Query parameters for USDA market prices."""

    start_year: int
    end_year: int
    report_types: list[str] | None = None


class USDAMarketPriceHandler:
    """Handler for USDA AMS LMPRS market price queries.

    Delegates to USDAMarketPriceDB (infrastructure) for data access,
    and wraps Pydantic model construction.
    """

    def __init__(self, db: USDAMarketPriceDB | None = None) -> None:
        """Initialize with optional DB injection.

        Args:
            db: USDAMarketPriceDB instance; if None, creates a default one.
        """
        self._db = db or USDAMarketPriceDB()

    def handle_get_years(self) -> dict[str, Any]:
        """Return all years that have data in usda_lmprs_prices (ascending)."""
        return {"success": True, "data": self._db.get_available_years()}

    def handle_get_report_types(self) -> dict[str, Any]:
        """Return all available report_type values (deduplicated, sorted)."""
        return {"success": True, "data": self._db.get_report_types()}

    def handle_get_prices(self, query: USDAMarketPriceQuery) -> dict[str, Any]:
        """Query USDA market prices for a given year range.

        Automatically performs $/cwt → CNY/kg unit conversion.

        Args:
            query: USDAMarketPriceQuery with start_year, end_year, optional report_types.

        Returns:
            {"success": True, "data": USDAMarketPriceResponse}
        """
        from backend.src.apps.crawler.cattle_global.models.usda_market_price import (
            USDAMarketPriceItem,
            USDAMarketPriceResponse,
        )

        prices = self._db.get_prices(
            query.start_year, query.end_year, query.report_types
        )
        all_types = self._db.get_report_types()

        return {
            "success": True,
            "data": USDAMarketPriceResponse(
                year_range={"start": query.start_year, "end": query.end_year},
                prices=[USDAMarketPriceItem(**p) for p in prices],
                report_types=all_types,
            ),
        }
