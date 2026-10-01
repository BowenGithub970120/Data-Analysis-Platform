"""C11：错误码契约固化测试。

锁死对外错误响应信封的形状，防止回归：
- ``code`` 必须是稳定的 ``ErrorCode`` 枚举字符串（如 ``"1003"``），而非会随文案变化的 message
- 信封固定为 ``{code, message, detail, request_id}``
前端据此按 code 匹配，绝不依赖 message 字符串。
"""

from __future__ import annotations

from fastapi import FastAPI
from fastapi.responses import JSONResponse
from fastapi.testclient import TestClient

from backend.src.shared.core.errors.codes import ErrorCode
from backend.src.shared.core.errors.exceptions import BizError, ErrorResponse
from backend.src.shared.core.errors.handlers import register_error_handlers


def _make_app() -> FastAPI:
    app = FastAPI()

    @app.get("/raise-biz")
    async def _raise() -> JSONResponse:
        raise BizError(ErrorCode.NOT_FOUND, "策略不存在", detail={"resource": "strategy"})

    @app.get("/raise-http")
    async def _raise_http() -> JSONResponse:
        from fastapi import HTTPException

        raise HTTPException(status_code=403, detail="forbidden")

    register_error_handlers(app)
    return app


def test_biz_error_envelope_uses_stable_code():
    client = TestClient(_make_app())
    resp = client.get("/raise-biz")
    assert resp.status_code == 404
    body = resp.json()
    # 关键：code 是枚举值字符串，不是会变的文案
    assert body["code"] == ErrorCode.NOT_FOUND.value == "1003"
    assert body["message"] == "策略不存在"
    assert body["detail"] == {"resource": "strategy"}
    # request_id 必须存在（排障关联）
    assert "request_id" in body and body["request_id"]
    # 信封键固定
    assert set(body.keys()) == {"code", "message", "detail", "request_id"}


def test_error_response_model_is_envelope():
    er = ErrorResponse(code="1003", message="x", detail=None, request_id="r1")
    assert er.model_dump() == {"code": "1003", "message": "x", "detail": None, "request_id": "r1"}


def test_http_exception_maps_to_envelope_with_code():
    client = TestClient(_make_app())
    resp = client.get("/raise-http")
    assert resp.status_code == 403
    body = resp.json()
    assert set(body.keys()) == {"code", "message", "detail", "request_id"}
    assert isinstance(body["code"], str) and body["code"]
