"""依赖注入工厂"""

from __future__ import annotations

from ..domain.interfaces import IFuturesDiscountRepository, IFuturesDiscountService
from ..domain.services import FuturesDiscountService
from ..infrastructure.repositories import FuturesDiscountRepository
from .command_handlers import FuturesDiscountCommandHandler
from .query_handlers import FuturesDiscountQueryHandler

_repository: FuturesDiscountRepository | None = None
_service: FuturesDiscountService | None = None


def get_repository() -> FuturesDiscountRepository:
    global _repository
    if _repository is None:
        _repository = FuturesDiscountRepository()
    return _repository


def get_service() -> FuturesDiscountService:
    global _service
    if _service is None:
        _service = FuturesDiscountService()
    return _service


def create_command_handler(
    service: IFuturesDiscountService | None = None, repository: IFuturesDiscountRepository | None = None
) -> FuturesDiscountCommandHandler:
    svc = service or get_service()
    repo = repository or get_repository()
    return FuturesDiscountCommandHandler(svc, repo)


def create_query_handler(repository: IFuturesDiscountRepository | None = None) -> FuturesDiscountQueryHandler:
    repo = repository or get_repository()
    return FuturesDiscountQueryHandler(repo)
