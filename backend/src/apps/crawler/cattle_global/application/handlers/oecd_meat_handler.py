"""OECD Meat Handler — encapsulates OECD fetch service construction.

Wraps the domain service + FetchSourceHandler pattern behind a clean
application-layer interface, so the API route does not import infrastructure directly.
"""

from __future__ import annotations

import logging
from typing import Any

from sqlalchemy.orm import Session

from backend.src.apps.crawler.cattle_global.application.commands import (
    FetchSourceCommand,
)
from backend.src.apps.crawler.cattle_global.application.handlers import (
    FetchSourceHandler,
)
from backend.src.apps.crawler.cattle_global.domain.services import CattleGlobalDomainService
from backend.src.apps.crawler.cattle_global.infrastructure.repositories import (
    SqlCrawlCheckpointRepository,
    SqlDataQueryRepository,
    SqlDataSourceRepository,
    SqlFetchTaskRepository,
)

logger = logging.getLogger(__name__)


class OecdMeatHandler:
    """Handler for OECD meat consumption data fetch operations.

    Encapsulates the domain service construction and fetch triggering
    previously inlined in the API route.
    """

    def _build_service(self, session: Session) -> CattleGlobalDomainService:
        """Build CattleGlobalDomainService for OECD fetch operations."""
        source_repo = SqlDataSourceRepository(session)
        task_repo = SqlFetchTaskRepository(session)
        checkpoint_repo = SqlCrawlCheckpointRepository(session)
        query_repo = SqlDataQueryRepository(session=session)
        return CattleGlobalDomainService(
            session=session,
            source_repo=source_repo,
            task_repo=task_repo,
            checkpoint_repo=checkpoint_repo,
            query_repo=query_repo,
        )

    async def handle_fetch(self, session: Session) -> dict[str, Any]:
        """Trigger OECD MEAT_CONSUMP data collection.

        Args:
            session: SQLAlchemy ORM session.

        Returns:
            {"success": bool, "rows_fetched": int, "error": str | None}
        """
        service = self._build_service(session)
        handler = FetchSourceHandler(service)
        result = await handler.handle(
            FetchSourceCommand(source_name="oecd", full_refresh=True)
        )
        return result
