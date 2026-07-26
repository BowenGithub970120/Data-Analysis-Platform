"""测试 LogsService 层

覆盖 backend/services/logs_service.py 的所有方法。
"""

import os
import sys
import unittest
from unittest.mock import MagicMock, patch

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))


class TestLogsService(unittest.TestCase):
    """LogsService 测试"""

    def setUp(self):
        """Mock LogsRepository"""
        self.mock_repo = MagicMock()
        with patch("backend.src.apps.monitor.infrastructure.logs_service.LogsRepository", return_value=self.mock_repo):
            from backend.src.apps.monitor.infrastructure.logs_service import LogsService

            self.service = LogsService()

    def test_init_db(self):
        """init_db 调用仓储"""
        self.service.init_db()
        self.mock_repo.init_db.assert_called_once()

    # ── 操作日志 ──────────────────────────────────────────────

    def test_list_operation_logs(self):
        """list_operation_logs 返回分页"""
        self.mock_repo.list_operation_logs.return_value = ([{"id": "log-001"}], 1)
        result = self.service.list_operation_logs(user_email="test@example.com")
        assert result["total"] == 1
        assert len(result["records"]) == 1
        assert result["current"] == 1

    def test_list_operation_logs_empty(self):
        """list_operation_logs 空结果"""
        self.mock_repo.list_operation_logs.return_value = ([], 0)
        result = self.service.list_operation_logs()
        assert result["total"] == 0
        assert result["records"] == []

    def test_create_operation_log(self):
        """create_operation_log"""
        self.mock_repo.create_operation_log.return_value = "log-001"
        result = self.service.create_operation_log({"user": "test", "action": "login"})
        assert result["data"]["id"] == "log-001"
        assert "日志记录成功" in result["message"]

    def test_clear_operation_logs(self):
        """clear_operation_logs 返回删除数量"""
        self.mock_repo.clear_operation_logs.return_value = 5, 3
        result = self.service.clear_operation_logs()
        assert "已清空" in result["message"]
        assert result["deleted"]["operation_logs"] == 5
        assert result["deleted"]["total"] == 8

    # ── 系统日志 ──────────────────────────────────────────────

    def test_list_system_logs(self):
        """list_system_logs"""
        self.mock_repo.list_system_logs.return_value = ([{"level": "INFO"}], 1)
        result = self.service.list_system_logs(log_level="INFO")
        assert result["total"] == 1

    def test_create_system_log(self):
        """create_system_log"""
        self.mock_repo.create_system_log.return_value = "sys-001"
        result = self.service.create_system_log({"level": "ERROR", "msg": "test"})
        assert result["data"]["id"] == "sys-001"

    def test_clear_system_logs(self):
        """clear_system_logs 返回删除数量"""
        self.mock_repo.clear_system_logs.return_value = 2, 1, 3
        result = self.service.clear_system_logs()
        assert result["deleted"]["system_logs"] == 2
        assert result["deleted"]["total"] == 6

    def test_vacuum(self):
        """vacuum 返回结果"""
        self.mock_repo.vacuum.return_value = {"message": "vacuum 完成"}
        result = self.service.vacuum()
        assert "message" in result

    # ── 登录日志 ──────────────────────────────────────────────

    def test_list_login_logs(self):
        """list_login_logs"""
        self.mock_repo.list_login_logs.return_value = ([{"email": "test@example.com"}], 1)
        result = self.service.list_login_logs(user_email="test@example.com")
        assert result["total"] == 1
        assert result["records"][0]["email"] == "test@example.com"

    def test_create_login_log(self):
        """create_login_log"""
        self.mock_repo.create_login_log.return_value = "login-001"
        result = self.service.create_login_log({"email": "test@example.com", "status": "success"})
        assert result["data"]["id"] == "login-001"

    def test_clear_login_logs(self):
        """clear_login_logs"""
        self.mock_repo.clear_login_logs.return_value = 10
        result = self.service.clear_login_logs()
        assert "已清空 10 条" in result["message"]

    # ── 在线用户 ──────────────────────────────────────────────

    def test_list_online_users(self):
        """list_online_users"""
        self.mock_repo.list_online_users.return_value = ([{"session_id": "s-001"}], 1)
        result = self.service.list_online_users()
        assert result["total"] == 1

    def test_upsert_online_user(self):
        """upsert_online_user 返回 None 时"""
        self.mock_repo.upsert_online_user.return_value = None
        result = self.service.upsert_online_user({"user_id": "u-001"}, "192.168.1.1")
        assert result["data"] is None
        assert "在线用户记录成功" in result["message"]

    def test_upsert_online_user_with_result(self):
        """upsert_online_user 返回数据时"""
        self.mock_repo.upsert_online_user.return_value = {"session_id": "s-001", "user_id": "u-001"}
        result = self.service.upsert_online_user({"user_id": "u-001"}, "192.168.1.1")
        assert result["data"]["session_id"] == "s-001"

    def test_update_online_user_status_success(self):
        """update_online_user_status 成功"""
        self.mock_repo.update_online_user_status.return_value = True
        result = self.service.update_online_user_status("s-001", {"status": "offline"})
        assert "状态更新成功" in result["message"]

    def test_update_online_user_status_not_found(self):
        """update_online_user_status session 不存在"""
        self.mock_repo.update_online_user_status.return_value = False
        result = self.service.update_online_user_status("s-001", {"status": "offline"})
        assert "已忽略" in result["message"]

    def test_force_offline_success(self):
        """force_offline 成功"""
        self.mock_repo.force_offline.return_value = True
        success, changes = self.service.force_offline("s-001")
        assert success is True
        assert changes == 1

    def test_force_offline_not_found(self):
        """force_offline 未找到"""
        self.mock_repo.force_offline.return_value = False
        success, changes = self.service.force_offline("nonexistent")
        assert success is False
        assert changes == 0

    def test_cleanup_offline_users(self):
        """cleanup_offline_users"""
        self.mock_repo.cleanup_offline_users.return_value = 3
        result = self.service.cleanup_offline_users()
        assert result["changes"] == 3
        assert "已清理 3 个" in result["message"]


if __name__ == "__main__":
    unittest.main()
