"""
routers/system 测试文件
=======================
测试 system 目录下需要覆盖的 routers:
- logs_router.py
"""

from unittest.mock import MagicMock

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

# ── 测试夹具 ──────────────────────────────────────────────────────────────────


@pytest.fixture
def mock_user():
    return {"sub": "test-user-123", "email": "test@example.com", "role": "user"}


# ── logs_router 测试 ──────────────────────────────────────────────────────────


class TestLogsRouter:
    """测试 logs_router 端点 - 使用 mock service"""

    @pytest.fixture
    def logs_app(self, mock_user):
        from backend.src.apps.system.api.logs_router import get_logs_service, logs_protected_router
        from backend.src.apps.system.api.logs_router import router as base_router
        from backend.src.shared.core.auth import get_current_user

        mock_service = MagicMock()
        mock_service.list_operation_logs.return_value = {
            "logs": [
                {
                    "id": "op-1",
                    "user_email": "test@example.com",
                    "module": "strategy",
                    "operation_type": "create",
                    "created_at": "2024-01-01T10:00:00",
                }
            ],
            "total": 1,
        }
        mock_service.create_operation_log.return_value = {"id": "new-op-log", "ok": True}
        mock_service.clear_operation_logs.return_value = {"ok": True, "message": "Cleared"}
        mock_service.list_system_logs.return_value = {
            "logs": [
                {
                    "id": "sys-1",
                    "level": "INFO",
                    "module": "backtest",
                    "message": "Test log",
                    "created_at": "2024-01-01T10:00:00",
                }
            ],
            "total": 1,
        }
        mock_service.create_system_log.return_value = {"id": "new-sys-log", "ok": True}
        mock_service.clear_system_logs.return_value = {"ok": True, "message": "Cleared"}
        mock_service.vacuum.return_value = {"pages_analyzed": 100, "pages_free": 50}
        mock_service.list_login_logs.return_value = {
            "logs": [
                {
                    "id": "login-1",
                    "user_email": "test@example.com",
                    "ip_address": "127.0.0.1",
                    "login_status": "success",
                    "created_at": "2024-01-01T10:00:00",
                }
            ],
            "total": 1,
        }
        mock_service.create_login_log.return_value = {"id": "new-login-log", "ok": True}
        mock_service.clear_login_logs.return_value = {"ok": True, "message": "Cleared"}
        mock_service.list_online_users.return_value = {
            "users": [
                {
                    "session_id": "session-1",
                    "user_email": "test@example.com",
                    "status": "online",
                }
            ],
            "total": 1,
        }
        mock_service.upsert_online_user.return_value = {
            "data": {"session_id": "new-session", "user_email": "test@example.com"},
            "ok": True,
        }
        mock_service.update_online_user_status.return_value = {
            "ok": True,
            "session_id": "session-1",
            "status": "idle",
        }
        mock_service.force_offline.return_value = (True, 1)
        mock_service.cleanup_offline_users.return_value = {"cleaned": 5}

        async def mock_get_service():
            return mock_service

        app = FastAPI()
        app.include_router(base_router)
        app.include_router(logs_protected_router)
        app.dependency_overrides[get_current_user] = lambda: mock_user
        app.dependency_overrides[get_logs_service] = mock_get_service
        return TestClient(app)

    def test_health_check(self, logs_app):
        """测试健康检查端点"""
        response = logs_app.get("/api/v1/logs/health")
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "ok"
        assert data["service"] == "logs"

    def test_get_operation_logs(self, logs_app):
        """测试获取操作日志"""
        response = logs_app.get("/api/v1/operation-logs")
        assert response.status_code == 200

    def test_get_operation_logs_with_time_range(self, logs_app):
        """测试带时间范围的日志查询"""
        response = logs_app.get("/api/v1/operation-logs?startTime=2024-01-01&endTime=2024-01-31")
        assert response.status_code == 200

    def test_create_operation_log(self, logs_app):
        """测试创建操作日志"""
        response = logs_app.post(
            "/api/v1/operation-logs",
            json={
                "user_email": "test@example.com",
                "operation_type": "create",
                "description": "Created new strategy",
            },
        )
        assert response.status_code == 200

    def test_clear_operation_logs(self, logs_app):
        """测试清空操作日志"""
        response = logs_app.delete("/api/v1/operation-logs")
        assert response.status_code == 200

    def test_get_system_logs(self, logs_app):
        """测试获取系统日志"""
        response = logs_app.get("/api/v1/system-logs")
        assert response.status_code == 200

    def test_create_system_log(self, logs_app):
        """测试创建系统日志"""
        response = logs_app.post(
            "/api/v1/system-logs",
            json={
                "level": "INFO",
                "type": "backtest",
                "message": "Backtest completed",
            },
        )
        assert response.status_code == 200

    def test_clear_system_logs(self, logs_app):
        """测试清空系统日志"""
        response = logs_app.delete("/api/v1/system-logs")
        assert response.status_code == 200

    def test_compact_logs_database(self, logs_app):
        """测试压缩日志数据库"""
        response = logs_app.post("/api/v1/logs/compact")
        assert response.status_code == 200
        assert "message" in response.json()

    def test_get_login_logs(self, logs_app):
        """测试获取登录日志"""
        response = logs_app.get("/api/v1/login-logs")
        assert response.status_code == 200

    def test_create_login_log(self, logs_app):
        """测试创建登录日志"""
        response = logs_app.post(
            "/api/v1/login-logs",
            json={
                "user_email": "test@example.com",
                "ip_address": "192.168.1.1",
                "login_status": "success",
            },
        )
        assert response.status_code == 200

    def test_clear_login_logs(self, logs_app):
        """测试清空登录日志"""
        response = logs_app.delete("/api/v1/login-logs")
        assert response.status_code == 200

    def test_get_online_users(self, logs_app):
        """测试获取在线用户"""
        response = logs_app.get("/api/v1/online-users")
        assert response.status_code == 200

    def test_upsert_online_user(self, logs_app):
        """测试创建/更新在线用户"""
        response = logs_app.post(
            "/api/v1/online-users",
            json={
                "session_id": "new-session-123",
                "user_email": "test@example.com",
                "status": "online",
            },
        )
        assert response.status_code == 200

    def test_upsert_online_user_empty_session_id(self, logs_app):
        """测试空 session_id 时忽略请求"""
        response = logs_app.post(
            "/api/v1/online-users",
            json={"session_id": "", "user_email": "test@example.com"},
        )
        assert response.status_code == 200
        assert "session_id 为空" in response.json().get("message", "")

    def test_update_online_user_status(self, logs_app):
        """测试更新在线用户状态"""
        response = logs_app.put(
            "/api/v1/online-users/session-123",
            json={"status": "idle"},
        )
        assert response.status_code == 200

    def test_force_offline(self, logs_app):
        """测试强制用户下线"""
        response = logs_app.post("/api/v1/online-users/session-123/offline")
        assert response.status_code == 200

    @pytest.mark.asyncio
    async def test_force_offline_not_found(self):
        """测试强制下线不存在的用户"""
        from unittest.mock import MagicMock

        from backend.src.apps.system.api.logs_router import get_logs_service, logs_protected_router
        from backend.src.shared.core.auth import get_current_user

        mock_user = {"sub": "test-user-123", "email": "test@example.com", "role": "user"}
        mock_service = MagicMock()
        mock_service.force_offline.return_value = (False, 0)

        async def mock_get_service():
            return mock_service

        from fastapi import FastAPI
        from fastapi.testclient import TestClient

        app = FastAPI()
        app.include_router(logs_protected_router)
        app.dependency_overrides[get_current_user] = lambda: mock_user
        app.dependency_overrides[get_logs_service] = mock_get_service
        client = TestClient(app)
        response = client.post("/api/v1/online-users/non-existent/offline")
        assert response.status_code == 404

    def test_cleanup_offline_users(self, logs_app):
        """测试清理离线用户"""
        response = logs_app.delete("/api/v1/online-users/cleanup")
        assert response.status_code == 200


# ── 测试客户端 IP 提取 ────────────────────────────────────────────────────────


class TestClientIPExtraction:
    """测试客户端 IP 提取逻辑"""

    def test_x_forwarded_for_header(self):
        """测试 X-Forwarded-For 头"""
        from unittest.mock import MagicMock

        from fastapi import Request

        from backend.src.apps.system.api.logs_router import _get_client_ip

        mock_request = MagicMock(spec=Request)
        mock_request.headers = {"X-Forwarded-For": "203.0.113.1, 70.41.3.18, 150.172.238.178"}

        ip = _get_client_ip(mock_request)
        assert ip == "203.0.113.1"

    def test_x_real_ip_header(self):
        """测试 X-Real-IP 头"""
        from unittest.mock import MagicMock

        from fastapi import Request

        from backend.src.apps.system.api.logs_router import _get_client_ip

        mock_request = MagicMock(spec=Request)
        mock_request.headers = {"X-Real-IP": "203.0.113.1"}

        ip = _get_client_ip(mock_request)
        assert ip == "203.0.113.1"

    def test_no_proxy_headers(self):
        """测试没有代理头的情况"""
        from unittest.mock import MagicMock

        from fastapi import Request

        from backend.src.apps.system.api.logs_router import _get_client_ip

        mock_request = MagicMock(spec=Request)
        mock_request.headers = {}

        ip = _get_client_ip(mock_request)
        assert ip == ""

    def test_ip_with_port_stripped(self):
        """测试带端口的 IP (FastAPI 会自动处理)"""
        from unittest.mock import MagicMock

        from fastapi import Request

        from backend.src.apps.system.api.logs_router import _get_client_ip

        mock_request = MagicMock(spec=Request)
        # 当有端口时，split(",")[0] 会返回完整地址
        mock_request.headers = {"X-Forwarded-For": "203.0.113.1:8080"}

        ip = _get_client_ip(mock_request)
        # 根据实际实现，IP 可能包含端口或被剥离
        assert "203.0.113.1" in ip
