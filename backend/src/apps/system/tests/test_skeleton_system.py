"""system 模块骨架测试（过渡骨架行为验证，跑通后可随骨架清理）。"""

from __future__ import annotations

from backend.src.apps.system.application.command_handlers import SystemCommandHandler
from backend.src.apps.system.application.commands import CreateSystemSettingCommand
from backend.src.apps.system.application.queries import GetSystemSettingQuery
from backend.src.apps.system.application.query_handlers import SystemQueryHandler
from backend.src.apps.system.domain.entities import SystemSetting
from backend.src.apps.system.infrastructure.repositories import MemorySystemRepository


class TestSystemSettingEntities:
    def test_entity_defaults_active(self):
        entity = SystemSetting(name="setting-1")
        assert entity.status == "active"
        assert entity.is_active() is True

    def test_entity_inactive(self):
        entity = SystemSetting(name="setting-2", status="inactive")
        assert entity.is_active() is False


class TestSystemRepository:
    def test_save_and_get(self):
        repo = MemorySystemRepository()
        repo.save(SystemSetting(name="theme"))
        assert repo.get("theme").name == "theme"

    def test_get_missing_returns_none(self):
        repo = MemorySystemRepository()
        assert repo.get("nope") is None


class TestSystemHandlers:
    def test_command_handler_create(self):
        repo = MemorySystemRepository()
        handler = SystemCommandHandler(repo)
        entity = handler.handle_create(CreateSystemSettingCommand(name="locale"))
        assert entity.name == "locale"
        assert repo.get("locale") is not None

    def test_query_handler_get(self):
        repo = MemorySystemRepository()
        repo.save(SystemSetting(name="tz"))
        handler = SystemQueryHandler(repo)
        got = handler.handle_get(GetSystemSettingQuery(name="tz"))
        assert got is not None
        assert got.name == "tz"
