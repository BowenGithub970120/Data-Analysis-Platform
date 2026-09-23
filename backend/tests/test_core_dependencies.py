"""
Tests for backend/core/dependencies.py
"""

from __future__ import annotations

from unittest.mock import MagicMock

import pytest
from fastapi import HTTPException

from backend.src.shared.core.dependencies import (
    _normalize_user,
    check_sktime_permission,
    extract_request_context,
)


class TestNormalizeUser:
    """_normalize_user 用户信息规范化测试。"""

    def test_id_from_id_field(self):
        user = {"id": "user-123", "roles": ["admin"]}
        result = _normalize_user(user)
        assert result["user_id"] == "user-123"
        assert result["roles"] == ["admin"]

    def test_id_from_sub_field(self):
        user = {"sub": "sub-456", "roles": ["viewer"]}
        result = _normalize_user(user)
        assert result["user_id"] == "sub-456"

    def test_roles_from_app_metadata(self):
        user = {"id": "u1", "app_metadata": {"roles": ["analyst"]}}
        result = _normalize_user(user)
        assert result["roles"] == ["analyst"]

    def test_roles_string_normalized_to_list(self):
        user = {"id": "u1", "roles": "admin"}
        result = _normalize_user(user)
        assert result["roles"] == ["admin"]

    def test_missing_id_raises_401(self):
        user = {}
        with pytest.raises(HTTPException) as exc_info:
            _normalize_user(user)
        assert exc_info.value.status_code == 401

    def test_tenant_id_from_app_metadata(self):
        user = {"id": "u1", "app_metadata": {"tenant_id": "tenant-xyz"}}
        result = _normalize_user(user)
        assert result["tenant_id"] == "tenant-xyz"


class TestCheckSktimePermission:
    """check_sktime_permission 权限检查测试。"""

    @pytest.fixture(autouse=True)
    def disable_skip_auth(self, monkeypatch):
        """强制关闭 dev skip auth，确保测试走真实鉴权分支。"""
        import backend.src.shared.core.dependencies as _deps

        monkeypatch.setattr(_deps, "_SKIP_AUTH_IN_DEV", False)

    def test_public_permission_returns_public_identity(self):
        import asyncio

        dep_fn = check_sktime_permission("sktime:view")

        # public_dependency 是 async def，需 await
        async def run():
            return await dep_fn()

        result = asyncio.run(run())
        assert result["user_id"] == "public-sktime-user"
        assert result["roles"] == ["admin"]

    def test_private_permission_requires_auth(self):
        dep_fn = check_sktime_permission("sktime:train")
        # 不传身份时，Depends(get_sktime_identity) 会失败
        # 我们直接测试 dependency 内部逻辑
        identity = {"user_id": "u1", "tenant_id": None, "roles": ["viewer"]}
        # viewer 角色只有 sktime:view，没有 sktime:train
        with pytest.raises(HTTPException) as exc_info:
            # 直接调用内部 async dependency
            import asyncio

            async def run():
                return await dep_fn(identity)

            asyncio.run(run())
        assert exc_info.value.status_code == 403

    def test_admin_has_all_permissions(self):
        dep_fn = check_sktime_permission("sktime:train")
        identity = {"user_id": "u1", "tenant_id": None, "roles": ["admin"]}

        import asyncio

        async def run():
            return await dep_fn(identity)

        result = asyncio.run(run())
        assert result["user_id"] == "u1"

    def test_analyst_partial_permissions(self):
        dep_fn = check_sktime_permission("sktime:predict")
        identity = {"user_id": "u1", "tenant_id": None, "roles": ["analyst"]}

        import asyncio

        async def run():
            return await dep_fn(identity)

        result = asyncio.run(run())
        assert result["user_id"] == "u1"


class TestExtractRequestContext:
    """extract_request_context 请求上下文提取测试。"""

    def test_extracts_all_fields(self):
        request = MagicMock()
        request.client.host = "192.168.1.1"
        request.headers.get.return_value = "TestAgent/1.0"
        identity = {"user_id": "u1", "tenant_id": "t1"}

        ctx = extract_request_context(request, identity)
        assert ctx["user_id"] == "u1"
        assert ctx["tenant_id"] == "t1"
        assert ctx["ip_address"] == "192.168.1.1"
        assert ctx["user_agent"] == "TestAgent/1.0"

    def test_handles_missing_client(self):
        request = MagicMock()
        request.client = None
        identity = {"user_id": "u1", "tenant_id": None}
        ctx = extract_request_context(request, identity)
        assert ctx["ip_address"] is None

    def test_handles_missing_user_agent(self):
        request = MagicMock()
        request.client.host = "127.0.0.1"
        request.headers.get.return_value = None
        identity = {"user_id": "u1", "tenant_id": None}
        ctx = extract_request_context(request, identity)
        assert ctx["user_agent"] is None
