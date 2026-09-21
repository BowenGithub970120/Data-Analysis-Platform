"""data 模块骨架测试（过渡骨架行为验证，跑通后可随骨架清理）。"""

from __future__ import annotations

from backend.src.apps.data.application.command_handlers import DataCommandHandler
from backend.src.apps.data.application.commands import CreateDataAssetCommand
from backend.src.apps.data.application.queries import GetDataAssetQuery
from backend.src.apps.data.application.query_handlers import DataQueryHandler
from backend.src.apps.data.domain.entities import DataAsset
from backend.src.apps.data.infrastructure.repositories import MemoryDataRepository


class TestDataAssetEntities:
    def test_entity_defaults_active(self):
        entity = DataAsset(name="asset-1")
        assert entity.status == "active"
        assert entity.is_active() is True

    def test_entity_inactive(self):
        entity = DataAsset(name="asset-2", status="inactive")
        assert entity.is_active() is False


class TestDataRepository:
    def test_save_and_get(self):
        repo = MemoryDataRepository()
        repo.save(DataAsset(name="cattle"))
        assert repo.get("cattle").name == "cattle"

    def test_get_missing_returns_none(self):
        repo = MemoryDataRepository()
        assert repo.get("nope") is None


class TestDataHandlers:
    def test_command_handler_create(self):
        repo = MemoryDataRepository()
        handler = DataCommandHandler(repo)
        entity = handler.handle_create(CreateDataAssetCommand(name="beef"))
        assert entity.name == "beef"
        assert repo.get("beef") is not None

    def test_query_handler_get(self):
        repo = MemoryDataRepository()
        repo.save(DataAsset(name="grain"))
        handler = DataQueryHandler(repo)
        got = handler.handle_get(GetDataAssetQuery(name="grain"))
        assert got is not None
        assert got.name == "grain"
