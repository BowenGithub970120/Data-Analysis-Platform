"""
Tests for backend/core/safe_api.py
"""

import pytest
from fastapi import HTTPException

from backend.src.shared.core.safe_api import safe_api_call


class TestSafeApiCall:
    """safe_api_call 行为测试"""

    def test_success_returns_value(self):
        """正常执行时返回函数返回值"""
        result = safe_api_call(lambda: 42)
        assert result == 42

    def test_success_returns_dict(self):
        """返回字典类型"""
        result = safe_api_call(lambda: {"key": "value"})
        assert result == {"key": "value"}

    def test_reraise_http_exception(self):
        """HTTPException 重新抛出（不包装）"""
        exc = HTTPException(status_code=404, detail="Not found")

        def raise_404():
            raise exc

        with pytest.raises(HTTPException) as record:
            safe_api_call(raise_404)
        assert record.value.status_code == 404
        assert record.value.detail == "Not found"

    def test_generic_exception_returns_500(self):
        """通用异常被捕获并抛出 HTTPException（不泄露内部错误）"""

        def fail():
            raise RuntimeError("internal error")

        with pytest.raises(HTTPException) as record:
            safe_api_call(fail, error_msg="服务暂时不可用", status_code=503)
        assert record.value.status_code == 503
        assert record.value.detail == "服务暂时不可用"
        # 不泄露内部错误
        assert "internal error" not in record.value.detail

    def test_custom_error_msg(self):
        """自定义错误消息"""

        def fail():
            raise ValueError("bad input")

        with pytest.raises(HTTPException) as record:
            safe_api_call(fail, error_msg="参数校验失败")
        assert record.value.detail == "参数校验失败"

    def test_reraise_multiple_types(self):
        """指定多个 reraise 类型"""
        exc = HTTPException(status_code=401, detail="Unauthorized")

        def raise_unauthorized():
            raise exc

        with pytest.raises(HTTPException):
            safe_api_call(raise_unauthorized, reraise=(HTTPException, ValueError))
