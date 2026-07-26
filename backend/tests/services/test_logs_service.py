"""
Unit tests for LogsService.

All repository calls are mocked so no database is required.
"""

from __future__ import annotations

from unittest.mock import MagicMock, patch

import pytest

from backend.src.apps.monitor.infrastructure.logs_service import LogsService, get_logs_service, init_logs_db


@pytest.fixture()
def mock_repo():
    return MagicMock()


@pytest.fixture()
def svc(mock_repo):
    service = LogsService.__new__(LogsService)
    service._repo = mock_repo
    return service


# ── 操作日志 ──────────────────────────────────────────────────────────────


class TestListOperationLogs:
    def test_returns_paginated(self, svc, mock_repo):
        mock_repo.list_operation_logs.return_value = ([{"id": "1"}], 1)
        result = svc.list_operation_logs(page=1, size=20)
        assert result["total"] == 1
        assert result["current"] == 1

    def test_passes_all_filters(self, svc, mock_repo):
        mock_repo.list_operation_logs.return_value = ([], 0)
        svc.list_operation_logs(
            user_email="u@example.com",
            module="backtest",
            operation_type="create",
            start_time="2025-01-01",
            end_time="2025-12-31",
            page=2,
            size=10,
        )
        mock_repo.list_operation_logs.assert_called_once_with(
            "u@example.com", "backtest", "create", "2025-01-01", "2025-12-31", 2, 10
        )


class TestCreateOperationLog:
    def test_returns_id_and_message(self, svc, mock_repo):
        mock_repo.create_operation_log.return_value = "log-1"
        result = svc.create_operation_log({"action": "read"})
        assert result["data"]["id"] == "log-1"
        assert result["message"] == "日志记录成功"


class TestClearOperationLogs:
    def test_returns_total_cleared(self, svc, mock_repo):
        mock_repo.clear_operation_logs.return_value = (5, 3)
        result = svc.clear_operation_logs()
        assert result["deleted"]["total"] == 8
        assert "8" in result["message"]

    def test_deleted_breakdown(self, svc, mock_repo):
        mock_repo.clear_operation_logs.return_value = (10, 0)
        result = svc.clear_operation_logs()
        assert result["deleted"]["operation_logs"] == 10
        assert result["deleted"]["api_access_logs"] == 0


# ── 系统日志 ──────────────────────────────────────────────────────────────


class TestListSystemLogs:
    def test_returns_paginated(self, svc, mock_repo):
        mock_repo.list_system_logs.return_value = ([], 0)
        result = svc.list_system_logs(log_level="ERROR")
        assert result["total"] == 0

    def test_passes_filters(self, svc, mock_repo):
        mock_repo.list_system_logs.return_value = ([], 0)
        svc.list_system_logs(log_level="WARN", log_type="app", module="gateway", page=3, size=5)
        mock_repo.list_system_logs.assert_called_once_with("WARN", "app", "gateway", None, None, 3, 5)


class TestCreateSystemLog:
    def test_returns_id(self, svc, mock_repo):
        mock_repo.create_system_log.return_value = "slog-9"
        result = svc.create_system_log({"level": "INFO", "msg": "ok"})
        assert result["data"]["id"] == "slog-9"


class TestClearSystemLogs:
    def test_returns_total(self, svc, mock_repo):
        mock_repo.clear_system_logs.return_value = (2, 1, 4)
        result = svc.clear_system_logs()
        assert result["deleted"]["total"] == 7
        assert result["deleted"]["system_logs"] == 2
        assert result["deleted"]["error_logs"] == 1
        assert result["deleted"]["system_monitor_logs"] == 4


class TestVacuum:
    def test_delegates_to_repo(self, svc, mock_repo):
        mock_repo.vacuum.return_value = {"ok": True}
        result = svc.vacuum()
        assert result == {"ok": True}
        mock_repo.vacuum.assert_called_once()


# ── 登录日志 ──────────────────────────────────────────────────────────────


class TestListLoginLogs:
    def test_returns_paginated(self, svc, mock_repo):
        mock_repo.list_login_logs.return_value = ([{"id": "ll-1"}], 1)
        result = svc.list_login_logs(page=1, size=20)
        assert result["total"] == 1

    def test_filter_params(self, svc, mock_repo):
        mock_repo.list_login_logs.return_value = ([], 0)
        svc.list_login_logs(user_email="a@b.com", ip_address="127.0.0.1", login_status="success", page=1, size=10)
        mock_repo.list_login_logs.assert_called_once_with("a@b.com", "127.0.0.1", "success", None, None, 1, 10)


class TestCreateLoginLog:
    def test_returns_id(self, svc, mock_repo):
        mock_repo.create_login_log.return_value = "ll-99"
        result = svc.create_login_log({"user_email": "x@y.com"})
        assert result["data"]["id"] == "ll-99"
        assert "登录" in result["message"]


class TestClearLoginLogs:
    def test_returns_count(self, svc, mock_repo):
        mock_repo.clear_login_logs.return_value = 12
        result = svc.clear_login_logs()
        assert "12" in result["message"]


# ── 在线用户 ──────────────────────────────────────────────────────────────


class TestListOnlineUsers:
    def test_returns_paginated(self, svc, mock_repo):
        mock_repo.list_online_users.return_value = ([], 0)
        result = svc.list_online_users()
        assert result["total"] == 0


class TestUpsertOnlineUser:
    def test_returns_result_when_exists(self, svc, mock_repo):
        mock_repo.upsert_online_user.return_value = {"session_id": "s1"}
        result = svc.upsert_online_user({"session_id": "s1"}, "192.168.0.1")
        assert result["data"]["session_id"] == "s1"

    def test_returns_none_data_when_falsy(self, svc, mock_repo):
        mock_repo.upsert_online_user.return_value = None
        result = svc.upsert_online_user({}, None)
        assert result["data"] is None


class TestUpdateOnlineUserStatus:
    def test_returns_success_when_found(self, svc, mock_repo):
        mock_repo.update_online_user_status.return_value = True
        result = svc.update_online_user_status("s1", {"status": "offline"})
        assert result["message"] == "状态更新成功"

    def test_returns_ignored_when_not_found(self, svc, mock_repo):
        mock_repo.update_online_user_status.return_value = False
        result = svc.update_online_user_status("s1", {})
        assert "不存在" in result["message"]


class TestForceOffline:
    def test_returns_true_tuple(self, svc, mock_repo):
        mock_repo.force_offline.return_value = True
        ok, count = svc.force_offline("s1")
        assert ok is True
        assert count == 1

    def test_returns_false_tuple(self, svc, mock_repo):
        mock_repo.force_offline.return_value = False
        ok, count = svc.force_offline("s1")
        assert ok is False
        assert count == 0


class TestCleanupOfflineUsers:
    def test_returns_count(self, svc, mock_repo):
        mock_repo.cleanup_offline_users.return_value = 5
        result = svc.cleanup_offline_users()
        assert result["changes"] == 5
        assert "5" in result["message"]


# ── init_db / singleton ───────────────────────────────────────────────────


class TestInitDb:
    def test_calls_repo_init_db(self, svc, mock_repo):
        svc.init_db()
        mock_repo.init_db.assert_called_once()


class TestGetLogsService:
    def test_returns_instance(self):
        import backend.src.apps.monitor.infrastructure.logs_service as mod

        mod._logs_service = None
        with patch("backend.src.apps.monitor.infrastructure.logs_service.LogsRepository"):
            s = get_logs_service()
            assert isinstance(s, LogsService)
        mod._logs_service = None

    def test_singleton(self):
        import backend.src.apps.monitor.infrastructure.logs_service as mod

        mod._logs_service = None
        with patch("backend.src.apps.monitor.infrastructure.logs_service.LogsRepository"):
            s1 = get_logs_service()
            s2 = get_logs_service()
            assert s1 is s2
        mod._logs_service = None


class TestInitLogsDb:
    def test_calls_without_error(self):
        with patch("backend.src.apps.monitor.infrastructure.logs_service.LogsRepository") as MockRepo:
            init_logs_db()
            MockRepo.return_value.init_db.assert_called_once()
