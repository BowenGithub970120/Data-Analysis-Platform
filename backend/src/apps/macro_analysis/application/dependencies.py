"""依赖注入工厂 — 应用层负责组装所有依赖（Composition Root）"""

from __future__ import annotations

from ..domain.services import MacroAnalysisService
from ..infrastructure.cpi_engine.engine import CPICpiForecast
from ..infrastructure.repositories import MacroSourceRepository
from ..infrastructure.result_cache import ResultCache
from .command_handlers import MacroCommandHandler
from .query_handlers import MacroQueryHandler

# 单例缓存
_repository: MacroSourceRepository | None = None
_service: MacroAnalysisService | None = None


def get_repository() -> MacroSourceRepository:
    global _repository
    if _repository is None:
        _repository = MacroSourceRepository()
    return _repository


def get_service() -> MacroAnalysisService:
    global _service
    if _service is None:
        _service = MacroAnalysisService(
            engine=CPICpiForecast(),
            result_cache=ResultCache(),
        )
    return _service


def create_command_handler(service=None, repository=None):
    svc = service or get_service()
    repo = repository or get_repository()
    return MacroCommandHandler(svc, repo)


def create_query_handler(repository=None):
    repo = repository or get_repository()
    return MacroQueryHandler(repo)
