"""ERS Feed Grains Handler — wraps USDA ERS Feed Grains Yearbook data queries.

Encapsulates the SQLite query logic previously inlined in the API route,
providing a clean application-layer interface.
"""

from __future__ import annotations

import logging
import sqlite3
from dataclasses import dataclass
from typing import Any

from backend.core.config import settings

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class ERSFeedGrainsQuery:
    """Query parameters for USDA ERS Feed Grains data."""

    commodity: str | None = None
    metric: str | None = None
    start_year: int | None = None
    end_year: int | None = None


class ERSFeedGrainsHandler:
    """Handler for USDA ERS Feed Grains Yearbook data queries.

    Encapsulates SQLite query logic for the ers_feed_grains table.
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

    def handle(self, query: ERSFeedGrainsQuery) -> dict[str, Any]:
        """Query USDA ERS Feed Grains Yearbook data.

        Returns corn, soybeans, wheat etc. feed grain data (Feed Use,
        Production, Stocks).

        Args:
            query: ERSFeedGrainsQuery with optional commodity, metric, and year filters.

        Returns:
            {"success": True, "data": [...], "series": {...}, "commodities": [...],
             "metrics": [...], "total": int}
        """
        conn = self._get_connection()
        try:
            cur = conn.cursor()

            # Check table existence
            cur.execute(
                "SELECT name FROM sqlite_master WHERE type='table' AND name='ers_feed_grains'"
            )
            if cur.fetchone() is None:
                return {
                    "success": True,
                    "data": [],
                    "series": {},
                    "commodities": [],
                    "metrics": [],
                    "total": 0,
                }

            where_clauses: list[str] = []
            params: list[Any] = []

            if query.commodity:
                where_clauses.append("commodity = ?")
                params.append(query.commodity)
            if query.metric:
                where_clauses.append("metric LIKE ?")
                params.append(f"%{query.metric}%")
            if query.start_year is not None:
                where_clauses.append("year >= ?")
                params.append(query.start_year)
            if query.end_year is not None:
                where_clauses.append("year <= ?")
                params.append(query.end_year)

            where_sql = " AND ".join(where_clauses) if where_clauses else "1=1"

            cur.execute(
                f"""
                SELECT id, commodity, metric, unit, year, value, source_url, fetched_at
                FROM ers_feed_grains
                WHERE {where_sql}
                ORDER BY commodity, metric, year
                """,
                params,
            )
            rows = cur.fetchall()

            data: list[dict[str, Any]] = []
            for row in rows:
                data.append(
                    {
                        "id": row["id"],
                        "commodity": row["commodity"] or "",
                        "metric": row["metric"] or "",
                        "unit": row["unit"] or "",
                        "year": int(row["year"]),
                        "value": float(row["value"] or 0),
                        "source_url": row["source_url"] or "",
                        "fetched_at": row["fetched_at"] or "",
                    }
                )

            # Group by commodity + metric
            series_map: dict[str, list[dict[str, Any]]] = {}
            commodities: set[str] = set()
            metrics: set[str] = set()
            for item in data:
                comm = item["commodity"]
                met = item["metric"]
                commodities.add(comm)
                metrics.add(met)
                key = f"{comm} - {met}"
                if key not in series_map:
                    series_map[key] = []
                series_map[key].append(
                    {
                        "year": item["year"],
                        "value": item["value"],
                        "unit": item["unit"],
                    }
                )

            return {
                "success": True,
                "data": data,
                "series": series_map,
                "commodities": sorted(commodities),
                "metrics": sorted(metrics),
                "total": len(data),
            }

        except sqlite3.OperationalError as exc:
            logger.warning("Failed to query ers_feed_grains: %s", exc)
            return {
                "success": True,
                "data": [],
                "series": {},
                "commodities": [],
                "metrics": [],
                "total": 0,
            }
        finally:
            conn.close()
