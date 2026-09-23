"""
测试 backend.src.shared.core.auth — 鉴权模块
"""

from __future__ import annotations

import os
from unittest.mock import MagicMock, patch

import pytest
from fastapi import HTTPException
from starlette.requests import Request

from backend.src.shared.core.auth import (
    DEFAULT_PUBLIC_PATH_PREFIXES,
    AuthMiddleware,
    _extract_token,
    _extract_token_from_header,
    _is_public_path,
    _validate_token_or_raise,
    get_current_super_user,
    get_current_user,
)

# ── _extract_token ────────────────────────────────────


class TestExtractToken:
    def test_valid_bearer(self):
        cred = MagicMock()
        cred.scheme = "bearer"
        cred.credentials = "my-token-123"
        assert _extract_token(cred) == "my-token-123"

    def test_bearer_uppercase(self):
        cred = MagicMock()
        cred.scheme = "BEARER"
        cred.credentials = "tok"
        assert _extract_token(cred) == "tok"

    def test_non_bearer_scheme(self):
        cred = MagicMock()
        cred.scheme = "basic"
        cred.credentials = "xxx"
        assert _extract_token(cred) is None

    def test_none_credentials(self):
        assert _extract_token(None) is None


class TestExtractTokenFromHeader:
    def test_valid_header(self):
        assert _extract_token_from_header("Bearer abc123") == "abc123"

    def test_no_bearer(self):
        assert _extract_token_from_header("Basic xxx") is None

    def test_empty(self):
        assert _extract_token_from_header("") is None
        assert _extract_token_from_header(None) is None

    def test_malformed(self):
        assert _extract_token_from_header("Bearer") is None
        assert _extract_token_from_header("Bearer ") is None


# ── _is_public_path ──────────────────────────────────


class TestIsPublicPath:
    def test_health_paths(self):
        assert _is_public_path("/health") is True
        assert _is_public_path("/api/monitor/health") is True
        assert _is_public_path("/docs") is True
        assert _is_public_path("/redoc") is True
        assert _is_public_path("/openapi.json") is True

    def test_non_public_path(self):
        assert _is_public_path("/api/admin/secret") is False
        assert _is_public_path("/api/users/create") is False
        assert _is_public_path("/unknown/path") is False

    def test_market_insight_read_paths(self):
        assert _is_public_path("/api/market-insight/source-config") is True
        # P0-2: /report 已从白名单移除，ML 计算端点必须认证
        assert _is_public_path("/api/market-insight/report") is False

    def test_docs_subpath(self):
        assert _is_public_path("/docs/something") is True


class TestLoadPublicPaths:
    def test_default_only(self):
        # _load_public_paths 读取 os.environ.get("AUTH_PUBLIC_PATHS", "")
        # 当环境变量不存在时返回默认列表
        with patch.object(os, "environ", {}):
            # _load_public_paths 内部查询 AUTH_PUBLIC_PATHS
            # 由于 _load_public_paths 在模块加载时已调用，这里测试 _is_public_path 的行为
            for path in ["/health", "/docs", "/api/market-insight/source-config"]:
                assert _is_public_path(path) is True
            assert _is_public_path("/api/admin/secret") is False

    def test_with_extras(self):
        # _load_public_paths 在模块加载时已调用，PUBLIC_PATH_PREFIXES 已固定
        # 这里验证 PUBLIC_PATH_PREFIXES 包含默认项
        from backend.src.shared.core.auth import PUBLIC_PATH_PREFIXES

        assert len(PUBLIC_PATH_PREFIXES) >= len(DEFAULT_PUBLIC_PATH_PREFIXES)
        assert "/health" in PUBLIC_PATH_PREFIXES


# ── _validate_token_or_raise ─────────────────────────


class TestValidateTokenOrRaise:
    def test_no_token_raises_401(self):
        with pytest.raises(HTTPException) as exc:
            _validate_token_or_raise(None)
        assert exc.value.status_code == 401

    @patch("backend.src.shared.core.auth._decode_jwt_payload")
    def test_valid_token(self, mock_decode):
        mock_decode.return_value = {"sub": "user-1", "email": "a@b.com"}
        payload = _validate_token_or_raise("valid-token")
        assert payload["sub"] == "user-1"

    @patch("backend.src.shared.core.auth._decode_jwt_payload")
    def test_invalid_token(self, mock_decode):
        mock_decode.return_value = None
        with pytest.raises(HTTPException) as exc:
            _validate_token_or_raise("bad-token")
        assert exc.value.status_code == 401

    @patch("backend.src.shared.core.auth._decode_jwt_payload")
    def test_payload_missing_sub(self, mock_decode):
        mock_decode.return_value = {"email": "a@b.com"}  # no sub
        with pytest.raises(HTTPException) as exc:
            _validate_token_or_raise("token")
        assert exc.value.status_code == 401


# ── get_current_user ─────────────────────────────────


class TestGetCurrentUser:
    @pytest.mark.asyncio
    async def test_dev_mode_skip_auth(self):
        mock_request = MagicMock()
        mock_request.state = MagicMock()
        # 确保 dev 模式下且为本地请求时跳过鉴权
        with (
            patch("backend.src.shared.core.auth._SKIP_AUTH_IN_DEV", True),
            patch("backend.src.shared.core.auth._is_localhost_request", return_value=True),
        ):
            user = await get_current_user(request=mock_request, credentials=None)
            assert user["sub"] == "dev-user"
            assert user["role"] == "R_SUPER"  # 本地开发注入 R_SUPER 超级管理员

    @pytest.mark.asyncio
    async def test_auth_mode(self):
        with (
            patch("backend.src.shared.core.auth._SKIP_AUTH_IN_DEV", False),
            patch("backend.src.shared.core.auth._validate_token_or_raise") as mock_validate,
        ):
            mock_validate.return_value = {"sub": "user-1", "role": "user"}
            cred = MagicMock()
            cred.scheme = "bearer"
            cred.credentials = "tok"
            mock_request = MagicMock()
            # 确保 request.state 没有 current_user, 走 token 验证路径
            mock_request.state = MagicMock(current_user=False)
            user = await get_current_user(request=mock_request, credentials=cred)
            assert user["sub"] == "user-1"


# ── get_current_super_user ───────────────────────────


class TestGetCurrentSuperUser:
    def test_super_admin_role(self):
        user = {"sub": "admin-1", "role": "super_admin", "app_metadata": {}}
        pytest.mark.asyncio(get_current_super_user(user))
        # sync wrapper for async
        import asyncio

        loop = asyncio.new_event_loop()
        try:
            result_user = loop.run_until_complete(get_current_super_user(user))
            assert result_user["sub"] == "admin-1"
        finally:
            loop.close()

    def test_service_role(self):
        user = {"sub": "svc", "role": "service_role", "app_metadata": {}}
        import asyncio

        loop = asyncio.new_event_loop()
        try:
            result_user = loop.run_until_complete(get_current_super_user(user))
            assert result_user["sub"] == "svc"
        finally:
            loop.close()

    def test_super_role_from_metadata(self):
        user = {"sub": "x", "role": "user", "app_metadata": {"role": "R_SUPER"}}
        import asyncio

        loop = asyncio.new_event_loop()
        try:
            result_user = loop.run_until_complete(get_current_super_user(user))
            assert result_user["sub"] == "x"
        finally:
            loop.close()

    def test_normal_user_denied(self):
        user = {"sub": "user-1", "role": "user", "app_metadata": {}}
        import asyncio

        loop = asyncio.new_event_loop()
        try:
            with pytest.raises(HTTPException) as exc:
                loop.run_until_complete(get_current_super_user(user))
            assert exc.value.status_code == 403
        finally:
            loop.close()

    def test_app_metadata_not_dict(self):
        user = {"sub": "x", "role": "user", "app_metadata": "not-dict"}
        import asyncio

        loop = asyncio.new_event_loop()
        try:
            with pytest.raises(HTTPException) as exc:
                loop.run_until_complete(get_current_super_user(user))
            assert exc.value.status_code == 403
        finally:
            loop.close()


# ── AuthMiddleware ───────────────────────────────────


class TestAuthMiddleware:
    @pytest.mark.asyncio
    async def test_dev_mode_skip_auth(self):
        with (
            patch("backend.src.shared.core.auth._SKIP_AUTH_IN_DEV", True),
            patch("backend.src.shared.core.auth._is_localhost_request", return_value=True),
        ):
            mw = AuthMiddleware(MagicMock())
            request = MagicMock(spec=Request)
            request.url.path = "/api/admin/secret"
            request.method = "GET"
            call_next = AsyncMock(return_value=MagicMock())
            await mw.dispatch(request, call_next)
            assert call_next.called

    @pytest.mark.asyncio
    async def test_options_preflight_passes(self):
        with patch("backend.src.shared.core.auth._SKIP_AUTH_IN_DEV", False):
            mw = AuthMiddleware(MagicMock())
            request = MagicMock(spec=Request)
            request.url.path = "/api/something"
            request.method = "OPTIONS"
            call_next = AsyncMock(return_value=MagicMock())
            await mw.dispatch(request, call_next)
            assert call_next.called

    @pytest.mark.asyncio
    async def test_non_api_path_passes(self):
        with patch("backend.src.shared.core.auth._SKIP_AUTH_IN_DEV", False):
            mw = AuthMiddleware(MagicMock())
            request = MagicMock(spec=Request)
            request.url.path = "/static/app.js"
            request.method = "GET"
            call_next = AsyncMock(return_value=MagicMock())
            await mw.dispatch(request, call_next)
            assert call_next.called

    @pytest.mark.asyncio
    async def test_public_path_passes(self):
        with patch("backend.src.shared.core.auth._SKIP_AUTH_IN_DEV", False):
            mw = AuthMiddleware(MagicMock())
            request = MagicMock(spec=Request)
            request.url.path = "/health"
            request.method = "GET"
            call_next = AsyncMock(return_value=MagicMock())
            await mw.dispatch(request, call_next)
            assert call_next.called

    @pytest.mark.asyncio
    @patch("backend.src.shared.core.auth._validate_token_or_raise")
    async def test_protected_path_validates(self, mock_validate):
        with patch("backend.src.shared.core.auth._SKIP_AUTH_IN_DEV", False):
            mock_validate.return_value = {"sub": "user-1"}
            mw = AuthMiddleware(MagicMock())
            request = MagicMock(spec=Request)
            request.url.path = "/api/admin/config"
            request.method = "GET"
            request.headers = {"Authorization": "Bearer tok"}
            call_next = AsyncMock(return_value=MagicMock())
            await mw.dispatch(request, call_next)
            assert request.state.user_id == "user-1"

    @pytest.mark.asyncio
    @patch("backend.src.shared.core.auth._validate_token_or_raise")
    async def test_protected_path_no_token(self, mock_validate):
        with patch("backend.src.shared.core.auth._SKIP_AUTH_IN_DEV", False):
            mock_validate.side_effect = HTTPException(status_code=401, detail="no token")
            mw = AuthMiddleware(MagicMock())
            request = MagicMock(spec=Request)
            request.url.path = "/api/admin/config"
            request.method = "GET"
            request.headers = {}
            call_next = MagicMock()
            # AuthMiddleware dispatch 会 catch HTTPException 并转为 JSON 响应
            response = await mw.dispatch(request, call_next)
            assert response.status_code == 401


# ── 辅助 ────────────────────────────────────────────


class AsyncMock(MagicMock):
    async def __call__(self, *args, **kwargs):
        return super().__call__(*args, **kwargs)
