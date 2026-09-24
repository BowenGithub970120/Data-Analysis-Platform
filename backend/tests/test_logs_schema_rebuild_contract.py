"""``api_access_logs`` 重建后的读写契约（ADR-036）。

锁死三件事
----------
1. **对外字段面**：投影必须与改造前**逐字一致**（名称 + 顺序）—— 这是「上层
   API 与消费者零改动」的前提。字段一旦漂移，`/api/logs/api-access` 的响应结构
   就变了，而且不会有任何测试报错。
2. **往返一致**：写入的 `path` / `user_agent` / `ip_address` 经字典表后必须原样
   读回（含空串、空值、中文、嵌套 JSON）。
3. **字典幂等**：同一个值多次写入只产生一条字典记录；`INSERT OR IGNORE` +
   `UNIQUE(kind, value)` 保证并发/重复下不膨胀。
"""

from __future__ import annotations

import pytest

import backend.src.shared.core.logs as L

#: 改造前的列（顺序即契约）。`SELECT *` 时代的隐式约定，现在显式锁住。
LEGACY_COLUMNS = [
    "id",
    "timestamp",
    "method",
    "path",
    "status_code",
    "response_time",
    "user_id",
    "ip_address",
    "user_agent",
    "request_body",
    "response_body",
    "error_message",
    "created_at",
]


@pytest.fixture
def logs_db(tmp_path, monkeypatch):
    """指向临时库的 logs 模块（绝不碰真库）。"""
    monkeypatch.setattr(L, "DB_PATH", tmp_path / "logs.db")
    L._DICT_CACHE.clear()
    L.init_database()
    yield L
    L._DICT_CACHE.clear()


class TestProjection:
    def test_columns_match_legacy_contract(self, logs_db):
        logs_db.save_api_access_log({"method": "GET", "path": "/x", "status_code": 200})
        rows = logs_db.get_api_access_logs(limit=1)
        assert list(rows[0].keys()) == LEGACY_COLUMNS

    def test_id_is_string(self, logs_db):
        """内部是 INTEGER rowid，对外必须是字符串 —— 维持原返回类型。"""
        saved = logs_db.save_api_access_log({"method": "GET", "path": "/x"})
        assert isinstance(saved, str)
        rows = logs_db.get_api_access_logs(limit=1)
        assert isinstance(rows[0]["id"], str)
        assert rows[0]["id"] == saved


class TestRoundTrip:
    def test_preserves_text_columns(self, logs_db):
        logs_db.save_api_access_log(
            {
                "method": "POST",
                "path": "/api/a/b",
                "status_code": 201,
                "user_agent": "UA-A",
                "ip_address": "10.0.0.1",
                "user_id": "u1",
                "error_message": "boom",
            }
        )
        row = logs_db.get_api_access_logs(limit=1)[0]
        assert row["method"] == "POST"
        assert row["path"] == "/api/a/b"
        assert row["status_code"] == 201
        assert row["user_agent"] == "UA-A"
        assert row["ip_address"] == "10.0.0.1"
        assert row["user_id"] == "u1"
        assert row["error_message"] == "boom"

    def test_chinese_and_nested_json_survive(self, logs_db):
        logs_db.save_api_access_log(
            {
                "method": "POST",
                "path": "/api/中文",
                "user_agent": "浏览器/1.0 中文",
                "request_body": {"问候": "世界", "nested": {"a": [1, 2]}},
                "response_body": {"ok": True},
            }
        )
        row = logs_db.get_api_access_logs(limit=1)[0]
        assert row["path"] == "/api/中文"
        assert row["user_agent"] == "浏览器/1.0 中文"
        # 读出来是解析后的对象（原行为：safe_json_parse）
        assert row["request_body"] == {"问候": "世界", "nested": {"a": [1, 2]}}
        assert row["response_body"] == {"ok": True}

    def test_missing_path_becomes_empty_string_not_null(self, logs_db):
        """path 是 NOT NULL：缺失时占位空串，而不是抛 IntegrityError 丢整条日志。"""
        logs_db.save_api_access_log({"method": "GET", "status_code": 200})
        row = logs_db.get_api_access_logs(limit=1)[0]
        assert row["path"] == ""

    def test_missing_method_does_not_raise(self, logs_db):
        logs_db.save_api_access_log({"path": "/no-method", "status_code": 200})
        row = logs_db.get_api_access_logs(limit=1)[0]
        assert row["method"] == ""

    def test_absent_optional_columns_are_none(self, logs_db):
        logs_db.save_api_access_log({"method": "GET", "path": "/x"})
        row = logs_db.get_api_access_logs(limit=1)[0]
        assert row["user_agent"] is None
        assert row["ip_address"] is None
        assert row["user_id"] is None
        assert row["request_body"] is None

    def test_body_limit_still_applies(self, logs_db):
        """截断逻辑不能因为重建表而失效。"""
        logs_db.save_api_access_log(
            {"method": "POST", "path": "/x", "request_body": "z" * (L.MAX_LOGGED_BODY_CHARS * 3)}
        )
        raw = row_body_len(logs_db)
        assert raw < L.MAX_LOGGED_BODY_CHARS * 2, "超限正文应被截断"


def row_body_len(logs_db) -> int:
    conn = logs_db.get_db_connection()
    try:
        return conn.execute("SELECT LENGTH(request_body) FROM api_access_logs").fetchone()[0]
    finally:
        conn.close()


class TestDictionary:
    @staticmethod
    def _count(kind: str) -> int:
        conn = L.get_db_connection()
        try:
            return conn.execute("SELECT COUNT(*) FROM log_dict WHERE kind = ?", (kind,)).fetchone()[0]
        finally:
            conn.close()

    def test_repeated_value_reuses_single_row(self, logs_db):
        for _ in range(5):
            logs_db.save_api_access_log({"method": "GET", "path": "/same", "user_agent": "UA-S"})
        assert self._count("path") == 1
        assert self._count("ua") == 1

    def test_distinct_values_get_distinct_ids(self, logs_db):
        for i in range(3):
            logs_db.save_api_access_log({"method": "GET", "path": f"/p{i}"})
        assert self._count("path") == 3

    def test_null_stays_null_and_creates_no_dict_row(self, logs_db):
        logs_db.save_api_access_log({"method": "GET", "path": "/x"})  # 无 ua / ip
        assert self._count("ua") == 0
        assert self._count("ip") == 0

    def test_resolve_is_idempotent_across_cache_clear(self, logs_db):
        """清掉进程内缓存后，仍必须解析到同一个 id（靠 UNIQUE 约束而非缓存）。"""
        logs_db.save_api_access_log({"method": "GET", "path": "/cache-test"})
        conn = logs_db.get_db_connection()
        try:
            first = logs_db.resolve_dict_id(conn.cursor(), "path", "/cache-test")
        finally:
            conn.close()
        L._DICT_CACHE.clear()
        conn = logs_db.get_db_connection()
        try:
            second = logs_db.resolve_dict_id(conn.cursor(), "path", "/cache-test")
        finally:
            conn.close()
        assert first == second


class TestFiltersAndLegacyPaths:
    def test_path_like_filter(self, logs_db):
        logs_db.save_api_access_log({"method": "GET", "path": "/api/market-insight/x"})
        logs_db.save_api_access_log({"method": "GET", "path": "/api/other"})
        assert len(logs_db.get_api_access_logs(path="market-insight")) == 1
        assert len(logs_db.get_api_access_logs(path="api")) == 2
        assert len(logs_db.get_api_access_logs(path="nope")) == 0

    def test_method_and_status_filters(self, logs_db):
        logs_db.save_api_access_log({"method": "GET", "path": "/a", "status_code": 200})
        logs_db.save_api_access_log({"method": "POST", "path": "/b", "status_code": 500})
        assert len(logs_db.get_api_access_logs(method="POST")) == 1
        assert len(logs_db.get_api_access_logs(status_code=500)) == 1

    def test_user_filter(self, logs_db):
        logs_db.save_api_access_log({"method": "GET", "path": "/a", "user_id": "u-a"})
        logs_db.save_api_access_log({"method": "GET", "path": "/b", "user_id": "u-b"})
        assert [r["user_id"] for r in logs_db.get_api_access_logs(user_id="u-a")] == ["u-a"]

    def test_statistics_still_counts_api_access(self, logs_db):
        """`get_log_statistics` 未改（用 timestamp），但重建后必须仍然工作。"""
        logs_db.save_api_access_log({"method": "GET", "path": "/ok", "status_code": 200})
        logs_db.save_api_access_log({"method": "GET", "path": "/bad", "status_code": 500})
        stats = logs_db.get_log_statistics(days=1)
        assert stats["api_access"]["total"] == 2
        assert stats["api_access"]["errors"] == 1

    def test_clean_old_logs_still_targets_api_access(self, logs_db):
        logs_db.save_api_access_log({"method": "GET", "path": "/today", "status_code": 200})
        deleted = logs_db.clean_old_logs(days=30)
        assert "api_access" in deleted
        assert len(logs_db.get_api_access_logs(limit=10)) == 1  # 今天的不该被清
