"""契约 harness 自证测试：证明 ``assert_contract_response`` 真能抓住 schema 漂移。

为什么需要这个文件
------------------
"契约测试能抓漂移"不能只是声明 —— 如果断言helper 本身写错（比如把
``missing`` 算反、或对非 dict body 直接放行），试点全绿也是假象。
这里用一个合成 FastAPI app（零外部依赖）做正反对照：

  · 期望与实际一致 → 通过；
  · 期望里掺一个不存在的键 → AssertionError（这就是"抓漂移"的实证）；
  · 状态码/类型不符 → AssertionError。
"""

from __future__ import annotations

import pytest
from fastapi import FastAPI

from backend.src.shared.testing.api_contract import (
    assert_contract_response,
    open_contract_client,
)

_probe_app = FastAPI()


@_probe_app.get("/_contract_probe/items")
async def _items():
    return {"code": 0, "data": [{"id": 1}], "message": "ok"}


@_probe_app.get("/_contract_probe/gone")
async def _gone():
    return {"detail": "not found"}


@pytest.fixture
async def probe_client():
    """合成 app 的契约客户端（无中间件，专测 harness 自身的断言逻辑）。"""
    async with open_contract_client(app=_probe_app) as client:
        yield client


class TestHarnessCatchesDrift:
    @pytest.mark.anyio
    async def test_matching_contract_passes(self, probe_client):
        resp = await probe_client.get("/_contract_probe/items")
        body = assert_contract_response(resp, allowed=(200,), required_keys=["code", "data", "message"])
        assert body["code"] == 0

    @pytest.mark.anyio
    async def test_missing_key_raises(self, probe_client):
        """核心实证：响应缺键时断言必须失败（否则契约测试形同虚设）。"""
        resp = await probe_client.get("/_contract_probe/items")
        with pytest.raises(AssertionError, match="缺少键"):
            assert_contract_response(resp, allowed=(200,), required_keys=["code", "not_a_real_key"])

    @pytest.mark.anyio
    async def test_wrong_status_raises(self, probe_client):
        resp = await probe_client.get("/_contract_probe/items")
        with pytest.raises(AssertionError, match="状态码"):
            assert_contract_response(resp, allowed=(404,))

    @pytest.mark.anyio
    async def test_wrong_type_raises(self, probe_client):
        resp = await probe_client.get("/_contract_probe/items")
        with pytest.raises(AssertionError, match="类型"):
            assert_contract_response(resp, allowed=(200,), expect_type=list)

    @pytest.mark.anyio
    async def test_type_match_passes(self, probe_client):
        resp = await probe_client.get("/_contract_probe/items")
        assert_contract_response(resp, allowed=(200,), expect_type=dict)

    @pytest.mark.anyio
    async def test_dev_bypass_reaches_handler(self, probe_client):
        """合成 app 无鉴权中间件；真 app 的 bypass 由 monitor 试点测试验证。"""
        resp = await probe_client.get("/_contract_probe/items")
        assert resp.status_code == 200
        assert resp.json()["message"] == "ok"


class TestOpenContractClientRestoresFlag:
    def test_flag_restored_after_context(self):
        """上下文退出后 _SKIP_AUTH_IN_DEV 必须还原（不污染后续测试）。"""
        import asyncio

        from backend.src.shared.core import auth as auth_module

        before = auth_module._SKIP_AUTH_IN_DEV

        async def _run():
            async with open_contract_client(app=_probe_app) as client:
                assert auth_module._SKIP_AUTH_IN_DEV is True
                resp = await client.get("/_contract_probe/items")
                assert resp.status_code == 200

        asyncio.run(_run())
        assert auth_module._SKIP_AUTH_IN_DEV is before
