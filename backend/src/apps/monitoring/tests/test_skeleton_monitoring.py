"""monitoring 模块骨架测试（过渡骨架行为验证，跑通后可随骨架清理）。"""

from __future__ import annotations

from backend.src.apps.monitoring.application.command_handlers import (
    AlertWatchCommandHandler,
)
from backend.src.apps.monitoring.application.commands import CreateAlertWatchCommand
from backend.src.apps.monitoring.application.queries import GetAlertWatchQuery
from backend.src.apps.monitoring.application.query_handlers import AlertWatchQueryHandler
from backend.src.apps.monitoring.domain.entities import AlertWatch
from backend.src.apps.monitoring.infrastructure.repositories import (
    MemoryAlertWatchRepository,
)


class TestAlertWatchEntities:
    def test_entity_defaults_active(self):
        entity = AlertWatch(name="sla-1")
        assert entity.status == "active"
        assert entity.is_active() is True
        assert entity.updated_at is not None

    def test_entity_inactive(self):
        entity = AlertWatch(name="sla-2", status="inactive")
        assert entity.is_active() is False


class TestAlertWatchRepository:
    def test_save_and_get(self):
        repo = MemoryAlertWatchRepository()
        repo.save(AlertWatch(name="rule-a"))
        got = repo.get("rule-a")
        assert got is not None
        assert got.name == "rule-a"

    def test_get_missing_returns_none(self):
        repo = MemoryAlertWatchRepository()
        assert repo.get("nope") is None


class TestAlertWatchHandlers:
    def test_command_handler_create(self):
        repo = MemoryAlertWatchRepository()
        handler = AlertWatchCommandHandler(repo)
        entity = handler.handle_create(CreateAlertWatchCommand(name="rule-b"))
        assert entity.name == "rule-b"
        assert repo.get("rule-b") is not None

    def test_query_handler_get(self):
        repo = MemoryAlertWatchRepository()
        repo.save(AlertWatch(name="rule-c"))
        handler = AlertWatchQueryHandler(repo)
        got = handler.handle_get(GetAlertWatchQuery(name="rule-c"))
        assert got is not None
        assert got.name == "rule-c"
