"""Balance Sheet Handler — wraps GlobalPsdRepository and balance_sheet data sources.

Provides a clean application-layer interface for the /balance-sheet endpoints,
removing direct infrastructure imports from the API route.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import Any

from backend.src.apps.crawler.cattle_global.infrastructure.db.global_psd_db import (
    get_db_path,
    init_schema,
)
from backend.src.apps.crawler.cattle_global.infrastructure.db.global_psd_repository import (
    GlobalPsdRepository,
)
from backend.src.apps.crawler.cattle_global.infrastructure.services.balance_sheet.data_source import (
    build_raw_balance_sheet_from_db,
)

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class BalanceSheetCountryQuery:
    """Query to list available balance-sheet countries."""


@dataclass(frozen=True)
class BalanceSheetDataQuery:
    """Query to fetch a single country's raw PS&D data."""

    country_code: str


class BalanceSheetHandler:
    """Handler for global balance-sheet (PS&D) queries.

    Delegates to GlobalPsdRepository (infrastructure) for data access.
    """

    def __init__(self, repo: GlobalPsdRepository | None = None) -> None:
        """Initialize with optional repository injection.

        Args:
            repo: GlobalPsdRepository instance; if None, creates a default one.
        """
        self._repo = repo or GlobalPsdRepository()

    def handle_list_countries(self) -> dict[str, Any]:
        """List 10 target countries (non-China, USDA FAS PS&D coverage).

        Returns:
            {"success": True, "data": CountryListResponse, ...}
        """
        init_schema()
        countries = self._repo.list_countries()
        return {
            "success": True,
            "data": {
                "countries": [
                    {
                        "code": c["iso_code"],
                        "name": c["name_zh"],
                        "nameEn": c["name_en"],
                        "region": c["region"],
                        "isEU": bool(c["is_eu"]),
                    }
                    for c in countries
                ],
                "dbPath": str(get_db_path()),
                "total": len(countries),
            },
        }

    def handle_get_country(self, country_code: str) -> dict[str, Any]:
        """Fetch raw PS&D data for a single country (no derived indicators).

        Args:
            country_code: ISO 2-letter country code (e.g. 'US', 'BR')

        Returns:
            {"success": True, "data": CountryBalanceSheet, ...}

        Raises:
            ValueError: if country_code is not in the target list
        """
        iso = country_code.upper()
        init_schema()

        # 1. Validate country
        countries = {c["iso_code"]: c for c in self._repo.list_countries()}
        if iso not in countries:
            available = sorted(countries.keys())
            raise ValueError(
                f"Country '{country_code}' not in target list. Available: {available}"
            )
        country_meta = countries[iso]

        # 2. Get commodity metadata
        commodities = self._repo.list_commodities()
        if not commodities:
            raise ValueError("No commodities in DB (run admin pull first)")
        commodity = commodities[0]

        # 3. Read beef raw records (0111000)
        raw_records = build_raw_balance_sheet_from_db(iso)
        years = sorted({r.year for r in raw_records}, reverse=True)

        # 4. Read cattle raw records (0011000)
        from backend.src.apps.crawler.cattle_global.infrastructure.services.balance_sheet.cattle_data_source import (
            build_cattle_balance_sheet_from_db,
        )

        cattle_records = build_cattle_balance_sheet_from_db(iso)

        return {
            "success": True,
            "data": {
                "country": {
                    "code": country_meta["iso_code"],
                    "name": country_meta["name_zh"],
                    "nameEn": country_meta["name_en"],
                    "region": country_meta["region"],
                    "isEU": bool(country_meta["is_eu"]),
                },
                "years": years,
                "beef": [r.to_dict() for r in raw_records],
                "cattle": [r.to_dict() for r in cattle_records],
                "commodity": commodity,
                "source": "USDA FAS PS&D (stored in SQLite, computed on frontend)",
                "dbPath": str(get_db_path()),
                "note": "",
            },
        }
