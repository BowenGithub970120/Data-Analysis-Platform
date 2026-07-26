"""
Unit tests for DictService.

All repository calls are mocked so no database is required.
"""

from __future__ import annotations

from unittest.mock import MagicMock, patch

import pytest

from backend.src.apps.market_data.infrastructure.dict_service import DictService, get_dict_service, init_dict_db


@pytest.fixture()
def mock_repo():
    """Return a MagicMock that replaces DictRepository."""
    return MagicMock()


@pytest.fixture()
def svc(mock_repo):
    """DictService instance with injected mock repository."""
    service = DictService.__new__(DictService)
    service._repo = mock_repo
    return service


# ── DictType ──────────────────────────────────────────────────────────────


class TestListDictTypes:
    def test_returns_paginated_result(self, svc, mock_repo):
        mock_repo.list_dict_types.return_value = ([{"id": "1"}], 1)
        result = svc.list_dict_types(page=1, size=50)
        assert result["total"] == 1
        assert result["current"] == 1
        assert result["size"] == 50
        assert result["records"] == [{"id": "1"}]

    def test_passes_filter_params(self, svc, mock_repo):
        mock_repo.list_dict_types.return_value = ([], 0)
        svc.list_dict_types(name="test", code="T", status="1", page=2, size=10)
        mock_repo.list_dict_types.assert_called_once_with("test", "T", "1", 2, 10)

    def test_empty_result(self, svc, mock_repo):
        mock_repo.list_dict_types.return_value = ([], 0)
        result = svc.list_dict_types()
        assert result["total"] == 0
        assert result["records"] == []


class TestCreateDictType:
    def test_returns_created_id(self, svc, mock_repo):
        mock_repo.create_dict_type.return_value = "abc-123"
        result = svc.create_dict_type({"code": "BEEF"})
        assert result["data"]["id"] == "abc-123"
        assert result["message"] == "创建成功"

    def test_calls_repo_with_data(self, svc, mock_repo):
        mock_repo.create_dict_type.return_value = "x"
        payload = {"code": "TEST", "name": "测试"}
        svc.create_dict_type(payload)
        mock_repo.create_dict_type.assert_called_once_with(payload)


class TestUpdateDictType:
    def test_returns_success_message(self, svc, mock_repo):
        result = svc.update_dict_type("id-1", {"name": "new"})
        assert result["message"] == "更新成功"
        mock_repo.update_dict_type.assert_called_once_with("id-1", {"name": "new"})


class TestDeleteDictType:
    def test_returns_success_message(self, svc, mock_repo):
        result = svc.delete_dict_type("id-1")
        assert result["message"] == "删除成功"
        mock_repo.delete_dict_type.assert_called_once_with("id-1")


# ── DictItem ──────────────────────────────────────────────────────────────


class TestListDictItems:
    def test_returns_paginated_result(self, svc, mock_repo):
        mock_repo.list_dict_items.return_value = ([{"id": "2"}], 1)
        result = svc.list_dict_items(type_id="t1", page=1, size=100)
        assert result["total"] == 1
        assert len(result["records"]) == 1

    def test_default_args(self, svc, mock_repo):
        mock_repo.list_dict_items.return_value = ([], 0)
        svc.list_dict_items()
        mock_repo.list_dict_items.assert_called_once_with(None, None, 1, 100)


class TestCreateDictItem:
    def test_returns_created_id(self, svc, mock_repo):
        mock_repo.create_dict_item.return_value = "item-99"
        result = svc.create_dict_item({"label": "AAA"})
        assert result["data"]["id"] == "item-99"
        assert "创建成功" in result["message"]


class TestUpdateDictItem:
    def test_returns_success(self, svc, mock_repo):
        result = svc.update_dict_item("i1", {"label": "BBB"})
        assert result["message"] == "更新成功"


class TestDeleteDictItem:
    def test_returns_success(self, svc, mock_repo):
        result = svc.delete_dict_item("i1")
        assert result["message"] == "删除成功"


class TestBatchDeleteDictItems:
    def test_returns_count(self, svc, mock_repo):
        mock_repo.batch_delete_dict_items.return_value = 3
        result = svc.batch_delete_dict_items(["a", "b", "c"])
        assert "3" in result["message"]

    def test_empty_ids_returns_early(self, svc, mock_repo):
        result = svc.batch_delete_dict_items([])
        assert result["message"] == "无数据"
        mock_repo.batch_delete_dict_items.assert_not_called()


# ── load_all_dicts / get_all_dicts ────────────────────────────────────────


class TestLoadAllDicts:
    def test_delegates_to_repo(self, svc, mock_repo):
        mock_repo.load_all_dicts.return_value = {"types": [], "items": []}
        result = svc.load_all_dicts()
        assert "types" in result or result == {"types": [], "items": []}

    def test_get_all_dicts(self, svc, mock_repo):
        mock_repo.get_all_dicts.return_value = {"data": []}
        result = svc.get_all_dicts()  # noqa: F841
        mock_repo.get_all_dicts.assert_called_once()


# ── init_db ───────────────────────────────────────────────────────────────


class TestInitDb:
    def test_calls_repo_init_db(self, svc, mock_repo):
        svc.init_db()
        mock_repo.init_db.assert_called_once()


# ── Singleton ─────────────────────────────────────────────────────────────


class TestGetDictService:
    def test_returns_instance(self):
        with patch("backend.src.apps.market_data.infrastructure.dict_service.DictRepository"):
            svc = get_dict_service()
            assert isinstance(svc, DictService)

    def test_singleton_same_instance(self):
        import backend.src.apps.market_data.infrastructure.dict_service as mod

        mod._dict_service = None  # reset
        with patch("backend.src.apps.market_data.infrastructure.dict_service.DictRepository"):
            s1 = get_dict_service()
            s2 = get_dict_service()
            assert s1 is s2
        mod._dict_service = None  # cleanup


# ── init_dict_db ──────────────────────────────────────────────────────────


class TestInitDictDb:
    def test_calls_without_error(self):
        with patch("backend.src.apps.market_data.infrastructure.dict_service.DictRepository") as MockRepo:
            init_dict_db()
            MockRepo.return_value.init_db.assert_called_once()
