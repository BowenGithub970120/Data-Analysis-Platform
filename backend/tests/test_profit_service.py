"""
Tests for backend/services/profit_service.py
=============================================

使用 unittest.mock.patch 隔离 ProfitRepository 依赖。
"""

from __future__ import annotations

from unittest.mock import patch

import pytest

from backend.src.apps.backtest.infrastructure.profit_service import (
    ProfitService,
    get_profit_service,
    init_profit_db,
)


@pytest.fixture
def svc() -> ProfitService:
    return ProfitService()


class TestProfitServiceRecords:
    """ProfitService 业务记录 CRUD 测试。"""

    def test_list_records_empty(self, svc: ProfitService):
        """无记录时返回空。"""
        with patch.object(svc._repo, "list_records", return_value=([], 0)):
            result = svc.list_records("user_001", is_admin=False)
            assert result["success"] is True
            assert result["records"] == []

    def test_list_records_with_data(self, svc: ProfitService):
        """有记录时返回分页结果。"""
        records = [{"id": 1, "userId": "user_001"}]
        with patch.object(svc._repo, "list_records", return_value=(records, 1)):
            result = svc.list_records("user_001", is_admin=False)
            assert result["total"] == 1
            assert len(result["records"]) == 1

    def test_list_records_admin_sees_all(self, svc: ProfitService):
        """管理员可查看所有记录。"""
        with patch.object(svc._repo, "list_records", return_value=([], 0)) as mock_list:
            svc.list_records("admin_001", is_admin=True, keyword="牛肉")
            mock_list.assert_called_once_with("admin_001", True, "牛肉", 1, 20)

    def test_create_record(self, svc: ProfitService):
        """创建业务记录。"""
        with patch.object(svc._repo, "create_record", return_value=42):
            result = svc.create_record("user_001", "u@test.com", "张三", {"牛肉": 100})
            assert result["success"] is True
            assert result["data"]["id"] == 42

    def test_update_record_owner(self, svc: ProfitService):
        """记录所有者可更新。"""
        with patch.object(svc._repo, "update_record"):
            result = svc.update_record(
                record_id=1, record_user_id="user_001", user_id="user_001", is_admin=False, business_data={}
            )
            assert result["success"] is True

    def test_update_record_admin(self, svc: ProfitService):
        """管理员可更新他人记录。"""
        with patch.object(svc._repo, "update_record"):
            result = svc.update_record(
                record_id=1, record_user_id="user_001", user_id="admin_001", is_admin=True, business_data={}
            )
            assert result["success"] is True

    def test_update_record_forbidden(self, svc: ProfitService):
        """非所有者且非管理员无权更新。"""
        result = svc.update_record(
            record_id=1, record_user_id="user_001", user_id="user_002", is_admin=False, business_data={}
        )
        assert result["error"] == "无权限操作他人记录"
        assert result["code"] == 403

    def test_delete_record_owner(self, svc: ProfitService):
        """所有者可删除。"""
        with patch.object(svc._repo, "delete_record"):
            result = svc.delete_record(record_id=1, record_user_id="user_001", user_id="user_001", is_admin=False)
            assert result["success"] is True

    def test_delete_record_forbidden(self, svc: ProfitService):
        """非所有者无权删除。"""
        result = svc.delete_record(record_id=1, record_user_id="user_001", user_id="user_002", is_admin=False)
        assert result["error"] == "无权限操作他人记录"
        assert result["code"] == 403


class TestProfitServiceDrafts:
    """ProfitService 草稿操作测试。"""

    def test_get_draft(self, svc: ProfitService):
        """获取草稿。"""
        with patch.object(svc._repo, "get_draft", return_value={"step": 2}):
            result = svc.get_draft("user_001")
            assert "data" in result
            assert result["data"]["step"] == 2

    def test_get_draft_empty(self, svc: ProfitService):
        """无草稿时返回 None 数据。"""
        with patch.object(svc._repo, "get_draft", return_value=None):
            result = svc.get_draft("user_001")
            assert result["data"] is None

    def test_save_draft(self, svc: ProfitService):
        """保存草稿。"""
        with patch.object(svc._repo, "save_draft"):
            result = svc.save_draft("user_001", "u@test.com", {"牛肉": 10}, current_step=1)
            assert result["success"] is True

    def test_delete_draft(self, svc: ProfitService):
        """删除草稿。"""
        with patch.object(svc._repo, "delete_draft"):
            result = svc.delete_draft("user_001")
            assert result["success"] is True


class TestProfitServiceSingleton:
    """单例测试。"""

    def test_singleton(self):
        """多次调用返回同一实例。"""
        import backend.src.apps.backtest.infrastructure.profit_service as mod

        mod._profit_service = None
        try:
            svc1 = get_profit_service()
            svc2 = get_profit_service()
            assert svc1 is svc2
        finally:
            mod._profit_service = None

    def test_init_db_standalone(self):
        """init_profit_db 独立函数。"""
        with patch("backend.src.apps.backtest.infrastructure.profit_service.ProfitRepository") as MockRepo:
            init_profit_db()
            MockRepo.return_value.init_db.assert_called_once()
