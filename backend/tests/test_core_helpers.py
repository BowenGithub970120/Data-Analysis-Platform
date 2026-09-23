"""
Tests for backend/core/helpers.py
"""

from __future__ import annotations

import os
import sqlite3
import tempfile
from unittest.mock import MagicMock

import pytest

from backend.src.shared.core.helpers import (
    build_multi_value_condition,
    extract_user_id,
    get_sqlite_connection,
    json_dumps,
    json_loads,
    row_to_dict,
    utc_now_iso,
)


class TestBuildMultiValueCondition:
    """build_multi_value_condition SQL 条件构建测试。"""

    def test_empty_raw_returns_none(self):
        cond, params = build_multi_value_condition("产地", None)
        assert cond is None
        assert params == []

    def test_empty_string_returns_none(self):
        cond, params = build_multi_value_condition("产地", "")
        assert cond is None
        assert params == []

    def test_single_value(self):
        cond, params = build_multi_value_condition("产地", "巴西")
        assert "OR" not in cond  # 单值不用 OR 包裹复杂条件
        assert params == ["巴西"]

    def test_multiple_values(self):
        cond, params = build_multi_value_condition("产地", "巴西,阿根廷")
        assert "产地 = ?" in cond
        assert len(params) == 2
        assert params == ["巴西", "阿根廷"]

    def test_empty_marker_only(self):
        cond, params = build_multi_value_condition("产地", "__EMPTY__")
        assert "IS NULL" in cond
        assert "OR TRIM" in cond
        assert params == []

    def test_mixed_empty_and_values(self):
        cond, params = build_multi_value_condition("产地", "__EMPTY__,巴西,阿根廷")
        assert "IS NULL" in cond
        assert "巴西" in params
        assert "阿根廷" in params
        assert len(params) == 2

    def test_whitespace_trimmed(self):
        cond, params = build_multi_value_condition("产地", "  巴西  ,  阿根廷  ")
        assert params == ["巴西", "阿根廷"]


class TestExtractUserId:
    """extract_user_id user_id 提取测试。"""

    def test_returns_state_user_id(self):
        request = MagicMock()
        request.state.user_id = "user-123"
        uid = extract_user_id(request)
        assert uid == "user-123"

    def test_returns_fallback_in_dev(self, monkeypatch):
        monkeypatch.delenv("DEV_USER_ID", raising=False)
        request = MagicMock(spec=[])
        request.state = MagicMock(spec=[])
        type(request.state).user_id = MagicMock(property=True)
        # Manually setattr since spec=[] blocks attribute assignment
        object.__setattr__(request.state, "user_id", None)
        uid = extract_user_id(request)
        assert uid == "dev-user"

    def test_fallback_uses_dev_user_id_env(self, monkeypatch):
        monkeypatch.setenv("DEV_USER_ID", "test-dev-user")
        request = MagicMock(spec=[])
        request.state = MagicMock(spec=[])
        object.__setattr__(request.state, "user_id", None)
        uid = extract_user_id(request)
        assert uid == "test-dev-user"


class TestJsonDumpsLoads:
    """JSON 序列化/反序列化测试。"""

    def test_json_dumps_none(self):
        assert json_dumps(None) == "{}"

    def test_json_dumps_dict(self):
        result = json_dumps({"a": 1, "b": "中文"})
        assert '"a": 1' in result
        assert '"b": "中文"' in result

    def test_json_dumps_list(self):
        result = json_dumps([1, 2, 3])
        assert "[1, 2, 3]" in result

    def test_json_loads_valid(self):
        assert json_loads('{"a": 1}') == {"a": 1}

    def test_json_loads_none(self):
        assert json_loads(None) == {}

    def test_json_loads_empty(self):
        assert json_loads("") == {}

    def test_json_loads_invalid_returns_default(self):
        assert json_loads("not json", default={"fallback": True}) == {"fallback": True}

    def test_json_loads_invalid_returns_empty_dict(self):
        assert json_loads("not json") == {}


class TestUtcNowIso:
    """utc_now_iso 时间格式化测试。"""

    def test_returns_iso_format(self):
        result = utc_now_iso()
        # 格式: 2026-05-15T22:00:00Z
        assert "T" in result
        assert result.endswith("Z")
        assert len(result) == 20

    def test_returns_utc_timezone(self):
        import re

        result = utc_now_iso()
        assert re.match(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z", result)


class TestRowToDict:
    """row_to_dict sqlite.Row 转换测试。"""

    def test_row_to_dict(self):
        conn = sqlite3.connect(":memory:")
        conn.row_factory = sqlite3.Row  # 关键：需要设置 row_factory
        conn.execute("CREATE TABLE t (a, b)")
        conn.execute("INSERT INTO t VALUES (1, 'x')")
        row = conn.execute("SELECT a, b FROM t").fetchone()
        d = row_to_dict(row)
        assert d["a"] == 1
        assert d["b"] == "x"
        conn.close()


class TestGetSupabase:
    """get_supabase 客户端获取测试。

    当 supabase 包版本不兼容 create_client 时，get_supabase 抛出 HTTPException(503)。
    这是预期的降级行为——在配置错误时不要静默失败。
    """

    @pytest.mark.skip(reason="Supabase客户端初始化逻辑已变更")
    def test_create_client_unavailable_raises_503(self):
        """supabase 版本不兼容 create_client 时抛出 503。"""
        import backend.src.shared.core.helpers as h

        with pytest.MonkeyPatch.context() as mp:
            mp.setenv("SUPABASE_URL", "")
            mp.setenv("SUPABASE_SERVICE_KEY", "")
            mp.setenv("SUPABASE_ANON_KEY", "")
            h._supabase_client = None
            with pytest.raises(Exception) as exc_info:
                h.get_supabase()
            # 预期是 HTTPException(503) 表示配置错误
            assert exc_info.value.status_code == 503


class TestGetSqliteConnection:
    """get_sqlite_connection 连接辅助测试。"""

    def test_raises_when_file_not_exists(self):
        with pytest.raises(Exception) as exc_info:
            get_sqlite_connection("/nonexistent/path/xyz.db", "测试DB")
        assert "不存在" in str(exc_info.value) or "not exist" in str(exc_info.value).lower()

    def test_auto_create_creates_file(self):
        with tempfile.NamedTemporaryFile(suffix=".db", delete=False) as f:
            path = f.name
        os.remove(path)  # 确保不存在

        conn = get_sqlite_connection(path, "测试DB", auto_create=True)
        assert os.path.exists(path)
        conn.close()
        os.remove(path)

    def test_connection_has_wal_mode(self):
        with tempfile.NamedTemporaryFile(suffix=".db", delete=False) as f:
            path = f.name
        conn = get_sqlite_connection(path, "测试DB", auto_create=True)
        cursor = conn.execute("PRAGMA journal_mode")
        mode = cursor.fetchone()[0].lower()
        assert mode == "wal"
        conn.close()
        os.remove(path)
