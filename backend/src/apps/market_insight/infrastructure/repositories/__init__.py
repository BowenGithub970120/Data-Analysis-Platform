"""Market Insight 仓储实现包。"""

from backend.src.apps.market_insight.infrastructure.repositories.forecast_version_repository import (  # noqa: F401
    SqliteForecastVersionRepository,
)

__all__ = [
    "SqliteForecastVersionRepository",
]
