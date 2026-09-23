"""Cold Storage Handler — wraps NASS Cold Storage data queries.

Encapsulates the SQLite query logic previously inlined in the API route,
providing a clean application-layer interface.
"""

from __future__ import annotations

import logging
import sqlite3
from dataclasses import dataclass
from typing import Any

from backend.src.shared.core.config import settings

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class ColdStorageQuery:
    """Query parameters for NASS Cold Storage data."""

    start: str | None = None
    end: str | None = None
    commodity: str | None = None


class ColdStorageHandler:
    """Handler for NASS Cold Storage frozen meat inventory queries.

    Encapsulates SQLite query logic for the nass_cold_storage table.
    """

    def __init__(self, db_path: str = "") -> None:
        """Initialize with optional DB path override.

        Args:
            db_path: SQLite DB path; if empty, uses settings.DB_PATHS['usa'].
        """
        self._db_path = db_path or settings.DB_PATHS.get("usa", "")

    def _get_connection(self) -> sqlite3.Connection:
        """Create a short-lived SQLite connection."""
        conn = sqlite3.connect(str(self._db_path), timeout=30)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA journal_mode = WAL")
        return conn

    def handle(self, query: ColdStorageQuery) -> dict[str, Any]:
        """Query USDA NASS Cold Storage monthly frozen meat inventory data.

        Returns data grouped by commodity type with monthly inventory series.

        Args:
            query: ColdStorageQuery with optional start/end year and commodity filter.

        Returns:
            {"success": True, "data": [...], "series": {...}, "commodities": [...], "total": int}
        """
        conn = self._get_connection()
        try:
            cur = conn.cursor()

            # Check table existence
            cur.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='nass_cold_storage'")
            if cur.fetchone() is None:
                return {
                    "success": True,
                    "data": [],
                    "series": {},
                    "commodities": [],
                    "total": 0,
                }

            where_clauses: list[str] = []
            params: list[Any] = []

            if query.start:
                where_clauses.append("year >= ?")
                params.append(int(query.start))
            if query.end:
                where_clauses.append("year <= ?")
                params.append(int(query.end))
            if query.commodity:
                where_clauses.append("commodity_desc = ?")
                params.append(query.commodity)

            where_sql = " AND ".join(where_clauses) if where_clauses else "1=1"

            cur.execute(
                f"""
                SELECT
                    year,
                    period_type,
                    period_desc,
                    commodity_desc,
                    short_desc,
                    statisticcat_desc,
                    unit_desc,
                    value,
                    state_name,
                    state_alpha,
                    reference_period_desc
                FROM nass_cold_storage
                WHERE {where_sql}
                ORDER BY year, period_desc, commodity_desc
                """,
                params,
            )
            rows = cur.fetchall()

            data: list[dict[str, Any]] = []
            for row in rows:
                data.append(
                    {
                        "year": int(row["year"]),
                        "period_type": row["period_type"] or "MONTHLY",
                        "period_desc": row["period_desc"] or "",
                        "commodity_desc": row["commodity_desc"] or "",
                        "short_desc": row["short_desc"] or "",
                        "statisticcat_desc": row["statisticcat_desc"] or "STORAGE",
                        "unit_desc": row["unit_desc"] or "",
                        "value": float(row["value"] or 0),
                        "state_name": row["state_name"] or "US TOTAL",
                        "state_alpha": row["state_alpha"] or "US",
                        "reference_period_desc": row["reference_period_desc"] or "",
                    }
                )

            # Group by commodity_desc
            series_map: dict[str, list[dict[str, Any]]] = {}
            commodities: set[str] = set()
            for item in data:
                comm = item["commodity_desc"]
                commodities.add(comm)
                if comm not in series_map:
                    series_map[comm] = []
                # Build date string YYYY-MM (period_desc like "JAN", "FEB")
                month_map: dict[str, str] = {
                    "JAN": "01",
                    "FEB": "02",
                    "MAR": "03",
                    "APR": "04",
                    "MAY": "05",
                    "JUN": "06",
                    "JUL": "07",
                    "AUG": "08",
                    "SEP": "09",
                    "OCT": "10",
                    "NOV": "11",
                    "DEC": "12",
                }
                pd = item["period_desc"].upper()[:3]
                month = month_map.get(pd, "01")
                date_str = f"{item['year']}-{month}"
                series_map[comm].append(
                    {
                        "date": date_str,
                        "value": item["value"],
                        "unit": item["unit_desc"],
                    }
                )

            return {
                "success": True,
                "data": data,
                "series": {comm: series_map[comm] for comm in sorted(commodities)},
                "commodities": sorted(commodities),
                "total": len(data),
            }

        except sqlite3.OperationalError as exc:
            logger.warning("Failed to query nass_cold_storage: %s", exc)
            return {
                "success": True,
                "data": [],
                "series": {},
                "commodities": [],
                "total": 0,
            }
        finally:
            conn.close()
