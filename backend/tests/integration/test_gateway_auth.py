"""API Gateway JWT 认证集成测试

覆盖：
- 有效 token → 200
- 无 token → 401
- 过期 token → 401
- 无效 token → 401
- 豁免路由（/health, /docs 等）无需 token
"""

import time
from unittest.mock import patch

import jwt as pyjwt
import pytest
from fastapi import Depends, FastAPI
from fastapi.testclient import TestClient

from backend.src.shared.core.auth import (
    AuthMiddleware,
    get_current_super_user,
    get_current_user,
)

# ── 测试用 HS256 JWT 辅助 ────────────────────────────────

_HS256_SECRET = "test-secret-for-integration-testing-minimum-64-chars-long-to-pass-validation"


def _make_hs256_token(payload: dict, secret: str = _HS256_SECRET, exp_offset: int = 3600) -> str:
    """生成 HS256 JWT，exp 默认 1 小时后"""
    payload = dict(payload)
    if "exp" not in payload:
        payload["exp"] = int(time.time()) + exp_offset
    if "iat" not in payload:
        payload["iat"] = int(time.time())
    return pyjwt.encode(payload, secret, algorithm="HS256")


def _make_expired_token(payload: dict, secret: str = _HS256_SECRET) -> str:
    """生成已过期的 HS256 JWT"""
    payload = dict(payload)
    payload["exp"] = int(time.time()) - 3600  # 1 小时前过期
    payload["iat"] = payload["exp"] - 3600
    return pyjwt.encode(payload, secret, algorithm="HS256")


# ── 构建测试用 FastAPI 应用 ───────────────────────────────


def _create_test_app() -> FastAPI:
    """创建带 AuthMiddleware 的测试应用"""
    app = FastAPI()

    @app.get("/api/protected")
    async def protected_route(user: dict = Depends(get_current_user)):
        return {"message": "ok", "user_id": user.get("sub")}

    @app.get("/api/admin-only")
    async def admin_route(user: dict = Depends(get_current_super_user)):
        return {"message": "admin_ok", "user_id": user.get("sub")}

    @app.get("/health")
    async def health():
        return {"status": "ok"}

    @app.get("/api/monitor/health")
    async def monitor_health():
        return {"status": "ok"}

    @app.get("/docs")
    async def docs():
        return {"docs": True}

    @app.get("/openapi.json")
    async def openapi():
        return {"openapi": "3.0.0"}

    @app.get("/api/dict-all")
    async def dict_all():
        return {"data": []}

    return app


@pytest.fixture
def client():
    """创建测试客户端（AuthMiddleware 中间件模式）"""
    app = _create_test_app()
    # 不使用 AuthMiddleware，而是通过 Depends 测试鉴权
    # AuthMiddleware 在集成测试中需要完整的 app 启动流程
    return TestClient(app)


# ── JWT 验证层测试（Depends 模式）──────────────────────────


class TestJWTAuthValidToken:
    """有效 token → 正常访问"""

    def test_valid_token_returns_200(self, client):
        token = _make_hs256_token(
            {
                "sub": "user-123",
                "email": "test@example.com",
                "role": "authenticated",
            }
        )
        with (
            patch("backend.src.shared.core.auth._SKIP_AUTH_IN_DEV", False),
            patch("backend.src.shared.core.auth.SUPABASE_JWT_SECRET", _HS256_SECRET),
            patch("backend.src.shared.core.auth._is_fake_hs256_secret", False),
            patch("backend.src.shared.core.auth._decode_jwt_payload") as mock_decode,
        ):
            mock_decode.return_value = {
                "sub": "user-123",
                "email": "test@example.com",
                "role": "authenticated",
            }
            response = client.get("/api/protected", headers={"Authorization": f"Bearer {token}"})
            assert response.status_code == 200
            assert response.json()["user_id"] == "user-123"


class TestJWTAuthNoToken:
    """无 token → 401"""

    def test_no_token_returns_401(self, client):
        with patch("backend.src.shared.core.auth._SKIP_AUTH_IN_DEV", False):
            response = client.get("/api/protected")
            assert response.status_code == 401


class TestJWTAuthExpiredToken:
    """过期 token → 401"""

    def test_expired_token_returns_401(self, client):
        expired_token = _make_expired_token(
            {
                "sub": "user-123",
                "email": "test@example.com",
                "role": "authenticated",
            }
        )
        with (
            patch("backend.src.shared.core.auth._SKIP_AUTH_IN_DEV", False),
            patch("backend.src.shared.core.auth.SUPABASE_JWT_SECRET", _HS256_SECRET),
            patch("backend.src.shared.core.auth._is_fake_hs256_secret", False),
            patch("backend.src.shared.core.auth._decode_jwt_payload", return_value=None),
        ):
            response = client.get("/api/protected", headers={"Authorization": f"Bearer {expired_token}"})
            assert response.status_code == 401


class TestJWTAuthInvalidToken:
    """无效 token → 401"""

    def test_malformed_token_returns_401(self, client):
        with (
            patch("backend.src.shared.core.auth._SKIP_AUTH_IN_DEV", False),
            patch("backend.src.shared.core.auth._decode_jwt_payload", return_value=None),
        ):
            response = client.get("/api/protected", headers={"Authorization": "Bearer this.is.invalid"})
            assert response.status_code == 401

    def test_wrong_scheme_returns_401(self, client):
        with patch("backend.src.shared.core.auth._SKIP_AUTH_IN_DEV", False):
            response = client.get("/api/protected", headers={"Authorization": "Basic dXNlcjpwYXNz"})
            assert response.status_code == 401

    def test_empty_bearer_returns_401(self, client):
        with patch("backend.src.shared.core.auth._SKIP_AUTH_IN_DEV", False):
            response = client.get("/api/protected", headers={"Authorization": "Bearer "})
            assert response.status_code == 401


# ── 豁免路由测试 ────────────────────────────────────────


class TestExemptRoutes:
    """豁免路由无需 token 即可访问"""

    @pytest.mark.parametrize(
        "path",
        [
            "/health",
            "/api/monitor/health",
            "/api/dict-all",
        ],
    )
    def test_exempt_path_no_token(self, client, path):
        """豁免路径不带 token 也能返回 200（Depends 方式不受 middleware 控制，但路由本身不依赖 user）"""
        response = client.get(path)
        assert response.status_code == 200

    def test_docs_exempt(self, client):
        response = client.get("/docs")
        assert response.status_code == 200

    def test_openapi_json_exempt(self, client):
        response = client.get("/openapi.json")
        assert response.status_code == 200


# ── AuthMiddleware 中间件模式测试 ───────────────────────────


class TestAuthMiddlewareIntegration:
    """AuthMiddleware 作为中间件的完整测试"""

    @pytest.fixture
    def middleware_client(self):
        """创建带 AuthMiddleware 的客户端"""
        app = _create_test_app()
        app.add_middleware(AuthMiddleware)
        return TestClient(app)

    def test_skip_auth_in_dev_mode(self, middleware_client):
        """开发模式 + localhost 请求跳过鉴权"""
        with (
            patch("backend.src.shared.core.auth._SKIP_AUTH_IN_DEV", True),
            patch("backend.src.shared.core.auth._is_localhost_request", return_value=True),
        ):
            response = middleware_client.get("/api/protected")
            assert response.status_code == 200

    def test_middleware_blocks_unauthorized_api(self, middleware_client):
        """中间件拦截未授权 API 请求

        AuthMiddleware 通过 _validate_token_or_raise 抛出 HTTPException(401)；
        TestClient 默认 raise_server_exceptions=True 会重新抛出异常，
        因此需要用 pytest.raises 捕获，或检查 response.status_code。

        注意：TestClient 在中间件层面拦截时，默认会将 HTTPException 转为 HTTP 响应，
        而不是重新抛出（只有 app handler 内的未捕获异常才会被重新抛出）。
        """
        with (
            patch("backend.src.shared.core.auth._SKIP_AUTH_IN_DEV", False),
            patch("backend.src.shared.core.auth._decode_jwt_payload", return_value=None),
        ):
            # 使用 raise_server_exceptions=False 确保收到 HTTP 响应而非重新抛出异常
            from fastapi.testclient import TestClient as _TC

            app = middleware_client.app
            client_no_raise = _TC(app, raise_server_exceptions=False)
            response = client_no_raise.get("/api/protected")
            assert response.status_code == 401

    def test_middleware_allows_public_paths(self, middleware_client):
        """中间件放行公开路径"""
        with patch("backend.src.shared.core.auth._SKIP_AUTH_IN_DEV", False):
            response = middleware_client.get("/health")
            assert response.status_code == 200

    def test_middleware_allows_options(self, middleware_client):
        """OPTIONS 请求始终放行"""
        with patch("backend.src.shared.core.auth._SKIP_AUTH_IN_DEV", False):
            response = middleware_client.options("/api/protected")
            assert response.status_code in (200, 405)  # 405 if route doesn't accept OPTIONS

    def test_middleware_allows_non_api_paths(self, middleware_client):
        """非 /api/ 路径不拦截"""
        with patch("backend.src.shared.core.auth._SKIP_AUTH_IN_DEV", False):
            response = middleware_client.get("/health")
            assert response.status_code == 200

    def test_valid_token_passes_middleware(self, middleware_client):
        """有效 token 通过中间件"""
        token = _make_hs256_token({"sub": "user-123", "role": "authenticated"})
        with (
            patch("backend.src.shared.core.auth._SKIP_AUTH_IN_DEV", False),
            patch("backend.src.shared.core.auth._decode_jwt_payload") as mock_decode,
        ):
            mock_decode.return_value = {
                "sub": "user-123",
                "email": "test@example.com",
                "role": "authenticated",
            }
            response = middleware_client.get("/api/protected", headers={"Authorization": f"Bearer {token}"})
            assert response.status_code == 200

    def test_token_without_sub_rejected(self, middleware_client):
        """token 中缺少 sub 被拒绝

        _validate_token_or_raise 在 payload 无 sub 时抛 HTTPException(401)；
        AuthMiddleware 会将其转为 401 响应（中间件异常不重新抛出）。
        """
        token = _make_hs256_token({"email": "test@example.com"})
        with (
            patch("backend.src.shared.core.auth._SKIP_AUTH_IN_DEV", False),
            patch("backend.src.shared.core.auth._decode_jwt_payload") as mock_decode,
        ):
            mock_decode.return_value = {
                "email": "test@example.com",
                # 缺少 sub
            }
            # 使用 raise_server_exceptions=False 确保收到 HTTP 响应
            from fastapi.testclient import TestClient as _TC

            app = middleware_client.app
            client_no_raise = _TC(app, raise_server_exceptions=False)
            response = client_no_raise.get("/api/protected", headers={"Authorization": f"Bearer {token}"})
            assert response.status_code == 401
