"""DictService 单元测试"""

from unittest.mock import patch

import pytest

from backend.src.apps.market_data.infrastructure.dict_service import DictService


@pytest.fixture
def svc():
    with patch("backend.src.apps.market_data.infrastructure.dict_service.DictRepository") as MockRepo:
        mock_repo = MockRepo.return_value
        svc = DictService()
        svc._repo = mock_repo
        yield svc


class TestDictService:
    def test_init_db(self, svc):
        svc.init_db()
        svc._repo.init_db.assert_called_once()

    def test_list_dict_types(self, svc):
        svc._repo.list_dict_types.return_value = ([{"id": "1", "name": "产品分类"}], 1)
        result = svc.list_dict_types(name="产品", page=1, size=50)
        assert result["total"] == 1
        assert result["current"] == 1
        assert len(result["records"]) == 1

    def test_load_all_dicts(self, svc):
        svc._repo.load_all_dicts.return_value = {"types": [], "items": []}
        result = svc.load_all_dicts()
        assert "types" in result

    def test_create_dict_type(self, svc):
        svc._repo.create_dict_type.return_value = "new-id-123"
        result = svc.create_dict_type({"name": "test", "code": "TEST"})
        assert result["data"]["id"] == "new-id-123"
        assert result["message"] == "创建成功"

    def test_update_dict_type(self, svc):
        result = svc.update_dict_type("id-1", {"name": "updated"})
        assert result["message"] == "更新成功"
        svc._repo.update_dict_type.assert_called_once_with("id-1", {"name": "updated"})

    def test_delete_dict_type(self, svc):
        result = svc.delete_dict_type("id-1")
        assert result["message"] == "删除成功"
        svc._repo.delete_dict_type.assert_called_once_with("id-1")

    def test_list_dict_items(self, svc):
        svc._repo.list_dict_items.return_value = ([{"id": "1", "label": "牛肉"}], 1)
        result = svc.list_dict_items(type_id="type-1")
        assert result["total"] == 1

    def test_create_dict_item(self, svc):
        svc._repo.create_dict_item.return_value = "item-id-1"
        result = svc.create_dict_item({"type_code": "PRODUCT_CATEGORY", "label": "牛肉"})
        assert result["data"]["id"] == "item-id-1"

    def test_update_dict_item(self, svc):
        result = svc.update_dict_item("item-1", {"label": "updated"})
        assert result["message"] == "更新成功"

    def test_delete_dict_item(self, svc):
        result = svc.delete_dict_item("item-1")
        assert result["message"] == "删除成功"
