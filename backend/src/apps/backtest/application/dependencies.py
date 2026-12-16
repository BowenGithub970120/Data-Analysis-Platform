"""依赖注入工厂 —— application 层统一构造 Repository / Service / Handler 实例

API 层只从这里 ``Depends`` 拿 handler，不再直接 import infrastructure / domain / db。
"""

from functools import lru_cache

from fastapi import Depends
from sqlalchemy.orm import Session

from backend.src.db import get_db as _get_db

from ..domain.services import BacktestService
from ..infrastructure.comparison_repository import ComparisonRepository, get_comparison_repository
from ..infrastructure.experiment_service import ExperimentService
from ..infrastructure.regime_service import RegimeService
from ..infrastructure.repositories import SQLAlchemyBacktestRepository
from .command_handlers import BacktestCommandHandler
from .comparison_handler import ComparisonHandler
from .experiment_handler import ExperimentHandler
from .query_handlers import BacktestQueryHandler
from .regime_handler import RegimeHandler

# ── Backtest core 依赖 ────────────────────────────────────────────────


@lru_cache(maxsize=1)
def _get_backtest_service() -> BacktestService:
    return BacktestService()


def get_backtest_query_handler(
    db: Session = Depends(_get_db),
) -> BacktestQueryHandler:
    """构造 query handler 并注入已绑定 db session 的 repository。"""
    repo = SQLAlchemyBacktestRepository(db=db)
    return BacktestQueryHandler(repository=repo)


def get_backtest_command_handler(
    db: Session = Depends(_get_db),
) -> BacktestCommandHandler:
    """构造 command handler 并注入 repository + service。"""
    repo = SQLAlchemyBacktestRepository(db=db)
    return BacktestCommandHandler(repository=repo, backtest_service=_get_backtest_service())


# ── Comparison 依赖 ──────────────────────────────────────────────────


def get_comparison_handler(
    db: Session = Depends(_get_db),
) -> ComparisonHandler:
    """构造 comparison handler 并绑定 db session + repository。"""
    repo: ComparisonRepository = get_comparison_repository()
    return ComparisonHandler(repository=repo, db=db)


# ── Experiment 依赖 ──────────────────────────────────────────────────


@lru_cache(maxsize=1)
def _get_experiment_service() -> ExperimentService:
    return ExperimentService()


def get_experiment_handler() -> ExperimentHandler:
    """构造 experiment handler（service 为无状态单例）。"""
    return ExperimentHandler(service=_get_experiment_service())


# ── Regime 依赖 ──────────────────────────────────────────────────────


@lru_cache(maxsize=1)
def _get_regime_service() -> RegimeService:
    return RegimeService()


def get_regime_handler() -> RegimeHandler:
    """构造 regime handler（service 为无状态单例）。"""
    return RegimeHandler(service=_get_regime_service())
