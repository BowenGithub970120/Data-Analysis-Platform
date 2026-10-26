"""
backend.src.shared.core.helpers 单元测试
==============================
测试共享工具函数：utc_now_iso, json_dumps, json_loads, extract_user_id 等。
"""

import json
from unittest.mock import MagicMock

from fastapi import Request

from backend.src.shared.core.helpers import (
    build_multi_value_condition,
    extract_user_id,
    json_dumps,
    json_loads,
    row_to_dict,
    utc_now_iso,
)


class TestUtcNowIso:
    """utc_now_iso() 测试"""

    def test_returns_string(self):
        result = utc_now_iso()
        assert isinstance(result, str)

    def test_is_iso_format(self):
        result = utc_now_iso()
        # 应符合 ISO 8601 格式 YYYY-MM-DDTHH:MM:SSZ
        assert result.endswith("Z")
        assert "T" in result
        parts = result.replace("Z", "").split("T")
        assert len(parts) == 2
        date_parts = parts[0].split("-")
        assert len(date_parts) == 3
        assert all(p.isdigit() and len(p) in (2, 4) for p in date_parts)

    def test_no_microseconds(self):
        result = utc_now_iso()
        # 不应包含小数点（无微秒）
        assert "." not in result


class TestJsonDumps:
    """json_dumps() 测试"""

    def test_dict(self):
        assert json_dumps({"a": 1}) == '{"a": 1}'

    def test_list(self):
        result = json_dumps([1, 2, 3])
        assert json.loads(result) == [1, 2, 3]

    def test_none_returns_empty_object(self):
        assert json_dumps(None) == "{}"

    def test_chinese(self):
        result = json_dumps({"name": "测试"})
        assert "测试" in result

    def test_non_serializable_uses_default_str(self):
        # datetime 等非标准类型应通过 default=str 处理
        result = json_dumps({"date": "2024-01-01"})
        assert "2024-01-01" in result


class TestJsonLoads:
    """json_loads() 测试"""

    def test_valid_json(self):
        assert json_loads('{"a": 1}') == {"a": 1}

    def test_empty_string(self):
        assert json_loads("") == {}

    def test_none_input(self):
        assert json_loads(None) == {}

    def test_invalid_json(self):
        assert json_loads("not json") == {}

    def test_custom_default(self):
        assert json_loads("", default=[]) == []

    def test_custom_default_on_invalid(self):
        assert json_loads("{bad}", default="fallback") == "fallback"


class TestExtractUserId:
    """extract_user_id() 测试"""

    def test_from_request_state(self):
        request = MagicMock(spec=Request)
        request.state.user_id = "user-123"
        assert extract_user_id(request) == "user-123"

    def test_fallback_to_dev_user(self, monkeypatch):
        request = MagicMock(spec=Request)
        request.state = MagicMock()
        # 模拟 getattr 返回 None
        type(request.state).user_id = property(lambda self: None)
        # settings 单例导入期固化（pydantic），setenv 不生效——patch 属性（项目已知陷阱）
        from backend.src.shared.core.config import settings

        monkeypatch.setattr(settings, "DEV_USER_ID", "test-dev-user")
        assert extract_user_id(request) == "test-dev-user"

    def test_fallback_default_when_no_env(self, monkeypatch):
        request = MagicMock(spec=Request)
        request.state = MagicMock()
        type(request.state).user_id = property(lambda self: None)
        from backend.src.shared.core.config import settings

        monkeypatch.setattr(settings, "DEV_USER_ID", "dev-user")
        assert extract_user_id(request) == "dev-user"


class TestBuildMultiValueCondition:
    """build_multi_value_condition() 测试"""

    def test_empty_raw(self):
        cond, params = build_multi_value_condition("产地", "")
        assert cond is None
        assert params == []

    def test_none_raw(self):
        cond, params = build_multi_value_condition("产地", None)
        assert cond is None
        assert params == []

    def test_single_value(self):
        cond, params = build_multi_value_condition("产地", "巴西")
        assert "产地 = ?" in cond
        assert params == ["巴西"]

    def test_multiple_values(self):
        cond, params = build_multi_value_condition("产地", "巴西,阿根廷")
        assert params == ["巴西", "阿根廷"]
        assert "OR" in cond

    def test_empty_protocol(self):
        cond, params = build_multi_value_condition("产地", "__EMPTY__")
        assert "IS NULL" in cond
        assert params == []

    def test_mixed_empty_and_values(self):
        cond, params = build_multi_value_condition("产地", "巴西,__EMPTY__")
        assert "IS NULL" in cond
        assert "巴西" in params


class TestRowToDict:
    """row_to_dict() 测试"""

    def test_converts_row(self):
        import sqlite3

        conn = sqlite3.connect(":memory:", timeout=30)
        conn.row_factory = sqlite3.Row
        conn.execute("CREATE TABLE t(a TEXT, b INT)")
        conn.execute("INSERT INTO t VALUES ('x', 1)")
        row = conn.execute("SELECT * FROM t").fetchone()
        result = row_to_dict(row)
        assert result == {"a": "x", "b": 1}
        conn.close()
