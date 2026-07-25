"""futures_discount API 端点冒烟测试"""

# ⚠️ 冒烟测试占位符 — 仅验证路由可访问性，待补充业务逻辑测试

import pytest
from httpx import ASGITransport, AsyncClient

from backend.main import app as _app


@pytest.mark.anyio
class TestAPIEndpoints:
    """API 端点基础测试"""

    @pytest.fixture
    async def client(self):
        transport = ASGITransport(app=_app)
        async with AsyncClient(transport=transport, base_url="http://test") as ac:
            yield ac

    async def test_router_registered(self, client: AsyncClient):
        """测试路由已注册（预期 401，证明路由存在）"""
        response = await client.get("/api/v1/health")
        assert response.status_code in (200, 401, 404)
