"""
测试 backend.src.shared.core.responses — 统一 API 响应格式
"""

from __future__ import annotations

from backend.src.shared.core.responses import (
    ApiCreatedResponse,
    ApiListResponse,
    ApiResponse,
    ResponseStatus,
    bad_request,
    created,
    error,
    forbidden,
    get_response_model,
    list_response,
    not_found,
    rate_limited,
    success,
    unauthorized,
)


class TestResponseStatus:
    def test_enum_values(self):
        assert ResponseStatus.OK.value == "OK"
        assert ResponseStatus.CREATED.value == "CREATED"
        assert ResponseStatus.BAD_REQUEST.value == "BAD_REQUEST"
        assert ResponseStatus.UNAUTHORIZED.value == "UNAUTHORIZED"
        assert ResponseStatus.FORBIDDEN.value == "FORBIDDEN"
        assert ResponseStatus.NOT_FOUND.value == "NOT_FOUND"
        assert ResponseStatus.INTERNAL_ERROR.value == "INTERNAL_ERROR"
        assert ResponseStatus.RATE_LIMITED.value == "RATE_LIMITED"


class TestApiResponse:
    def test_default_initialization(self):
        resp = ApiResponse()
        assert resp.code == 200
        assert resp.status == "OK"
        assert resp.message == "请求成功"
        assert resp.data is None
        assert resp.trace_id is not None
        assert len(resp.trace_id) == 16
        assert isinstance(resp.timestamp, int)
        assert resp.timestamp > 0

    def test_custom_values(self):
        resp = ApiResponse(
            code=201,
            status="CREATED",
            message="创建成功",
            data={"id": 1},
            trace_id="custom-trace-xyz",
        )
        assert resp.code == 201
        assert resp.status == "CREATED"
        assert resp.message == "创建成功"
        assert resp.data == {"id": 1}
        assert resp.trace_id == "custom-trace-xyz"

    def test_to_dict_removes_none(self):
        resp = ApiResponse(data=None)
        result = resp.to_dict()
        assert "data" not in result
        assert result["code"] == 200
        assert result["status"] == "OK"

    def test_to_dict_with_data(self):
        resp = ApiResponse(data={"key": "value"})
        result = resp.to_dict()
        assert result["data"] == {"key": "value"}

    def test_from_dict(self):
        data = {"code": 200, "status": "OK", "message": "ok", "data": [1, 2, 3]}
        resp = ApiResponse.from_dict(data)
        assert resp.code == 200
        assert resp.status == "OK"
        assert resp.data == [1, 2, 3]

    def test_trace_id_auto_generated(self):
        resp1 = ApiResponse()
        resp2 = ApiResponse()
        assert resp1.trace_id != resp2.trace_id


class TestApiListResponse:
    def test_defaults(self):
        resp = ApiListResponse()
        assert resp.code == 200
        assert resp.status == "OK"
        assert resp.data == []
        assert resp.total == 0

    def test_with_data_and_total(self):
        resp = ApiListResponse(data=[1, 2, 3], total=100, message="获取成功")
        assert resp.data == [1, 2, 3]
        assert resp.total == 100
        assert resp.message == "获取成功"

    def test_to_dict_includes_total(self):
        resp = ApiListResponse(data=[1, 2], total=50)
        result = resp.to_dict()
        assert result["data"] == [1, 2]
        assert result["total"] == 50


class TestApiCreatedResponse:
    def test_defaults(self):
        resp = ApiCreatedResponse()
        assert resp.code == 201
        assert resp.status == "CREATED"
        assert resp.message == "创建成功"

    def test_to_dict(self):
        resp = ApiCreatedResponse(data={"id": 42}, message="资源已创建")
        result = resp.to_dict()
        assert result["code"] == 201
        assert result["status"] == "CREATED"
        assert result["message"] == "资源已创建"
        assert result["data"] == {"id": 42}


class TestSuccessFactory:
    def test_default_response(self):
        result = success()
        assert result["code"] == 200
        assert result["status"] == "OK"
        assert result["message"] == "请求成功"
        assert result["trace_id"] is not None

    def test_with_data(self):
        result = success(data={"id": 1, "name": "test"})
        assert result["data"] == {"id": 1, "name": "test"}

    def test_custom_message(self):
        result = success(message="操作成功")
        assert result["message"] == "操作成功"

    def test_custom_code(self):
        result = success(code=204)
        assert result["code"] == 204

    def test_custom_trace_id(self):
        result = success(trace_id="my-trace")
        assert result["trace_id"] == "my-trace"


class TestCreatedFactory:
    def test_default_response(self):
        result = created()
        assert result["code"] == 201
        assert result["status"] == "CREATED"
        assert result["message"] == "创建成功"

    def test_with_data(self):
        result = created(data={"id": 99})
        assert result["data"] == {"id": 99}


class TestListResponseFactory:
    def test_basic(self):
        result = list_response(data=[1, 2, 3], total=100)
        assert result["data"] == [1, 2, 3]
        assert result["total"] == 100
        assert result["message"] == "获取成功"

    def test_custom_message(self):
        result = list_response(data=["a"], total=1, message="列表获取完成")
        assert result["message"] == "列表获取完成"

    def test_empty_list(self):
        result = list_response(data=[], total=0)
        assert result["data"] == []
        assert result["total"] == 0


class TestErrorFactory:
    def test_default_error(self):
        result = error()
        assert result["code"] == 500
        assert result["status"] == "INTERNAL_ERROR"
        assert result["message"] == "服务器内部错误"

    def test_not_found_error(self):
        result = error(code=404, message="资源不存在")
        assert result["code"] == 404
        assert result["status"] == "NOT_FOUND"

    def test_bad_request_error(self):
        result = error(code=400, message="参数错误")
        assert result["code"] == 400
        assert result["status"] == "BAD_REQUEST"

    def test_unauthorized_error(self):
        result = error(code=401, message="未授权")
        assert result["code"] == 401
        assert result["status"] == "UNAUTHORIZED"

    def test_forbidden_error(self):
        result = error(code=403)
        assert result["code"] == 403
        assert result["status"] == "FORBIDDEN"

    def test_rate_limited_error(self):
        result = error(code=429)
        assert result["code"] == 429
        assert result["status"] == "RATE_LIMITED"

    def test_unknown_code_uses_internal_error(self):
        result = error(code=418, message="I'm a teapot")
        assert result["status"] == "INTERNAL_ERROR"

    def test_custom_status_override(self):
        result = error(code=400, status="CUSTOM_ERROR")
        assert result["status"] == "CUSTOM_ERROR"


class TestConvenienceFunctions:
    def test_bad_request(self):
        result = bad_request("字段缺失")
        assert result["code"] == 400
        assert result["status"] == "BAD_REQUEST"
        assert result["message"] == "字段缺失"

    def test_bad_request_default_message(self):
        result = bad_request()
        assert result["message"] == "请求参数错误"

    def test_unauthorized(self):
        result = unauthorized("令牌过期")
        assert result["code"] == 401
        assert result["status"] == "UNAUTHORIZED"
        assert result["message"] == "令牌过期"

    def test_forbidden(self):
        result = forbidden("权限不足")
        assert result["code"] == 403
        assert result["status"] == "FORBIDDEN"
        assert result["message"] == "权限不足"

    def test_not_found(self):
        result = not_found("用户不存在")
        assert result["code"] == 404
        assert result["status"] == "NOT_FOUND"
        assert result["message"] == "用户不存在"

    def test_rate_limited(self):
        result = rate_limited()
        assert result["code"] == 429
        assert result["status"] == "RATE_LIMITED"

    def test_convenience_functions_trace_id(self):
        result = bad_request(trace_id="trace-001")
        assert result["trace_id"] == "trace-001"


class TestGetResponseModel:
    def test_returns_pydantic_model_class(self):
        from pydantic import BaseModel

        class TestSchema(BaseModel):
            name: str

        Model = get_response_model(TestSchema)
        assert hasattr(Model, "model_fields")
        assert "data" in Model.model_fields
        assert "code" in Model.model_fields

    def test_model_can_instantiate(self):
        from pydantic import BaseModel

        class TestSchema(BaseModel):
            name: str

        Model = get_response_model(TestSchema)
        instance = Model(data=TestSchema(name="test"))
        assert instance.data.name == "test"
        assert instance.code == 200
