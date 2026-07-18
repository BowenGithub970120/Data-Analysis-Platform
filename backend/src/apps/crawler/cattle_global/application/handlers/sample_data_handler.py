"""Sample Data Handler — wraps sample query logic for 4-country sampling.

Encapsulates the SqlDataQueryRepository usage previously inlined in the API
route, providing a clean application-layer interface.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import Any

from sqlalchemy.orm import Session

from backend.src.apps.crawler.cattle_global.infrastructure.repositories import (
    SqlDataQueryRepository,
)

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class SampleDataQuery:
    """Query parameters for a sample data request."""

    source_name: str = ""
    table_name: str = ""
    filters: dict[str, Any] | None = None
    top_n: int = 200
    note: str = ""


class SampleDataHandler:
    """Handler for 4-country sample data queries.

    Encapsulates SqlDataQueryRepository usage for sampling endpoints.
    """

    def __init__(self, session: Session) -> None:
        """Initialize with a DB session.

        Args:
            session: SQLAlchemy ORM session.
        """
        self._session = session

    async def handle(self, query: SampleDataQuery) -> dict[str, Any]:
        """Execute a unified sample query with filters and TopN.

        Args:
            query: SampleDataQuery with source, table, filters, and pagination.

        Returns:
            {
                "data": [...],
                "total": int,
                "sampleNote": str
            }
        """
        repo = SqlDataQueryRepository(session=self._session)
        try:
            result = await repo.query_table(
                source_name=query.source_name,
                table_name=query.table_name,
                filters=query.filters or None,
                page=1,
                page_size=query.top_n,
            )
            rows = result.get("rows", [])
            return {
                "data": rows,
                "total": result.get("total", 0),
                "sampleNote": query.note,
            }
        except Exception as exc:
            logger.exception(
                "Sample query failed: %s/%s", query.source_name, query.table_name
            )
            return {
                "data": [],
                "total": 0,
                "sampleNote": query.note,
                "error": str(exc),
            }
