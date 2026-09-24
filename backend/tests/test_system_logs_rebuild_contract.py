"""``system_logs`` 重建后的读写契约（ADR-036 第二步）。

与 `test_logs_schema_rebuild_contract.py`（api_access_logs）配对。重点锁三件事：

1. **对外字段面**：投影必须与改造前逐字一致 —— `monitor` 日志页零改动的前提。
2. **两条写入路径都要对**：`logs.save_system_log()`（core）与
   `LogsRepository.create_system_log()`（repository）**同时写这一张表**。
   只改一条、漏掉另一条，表现为「某类日志写不进去」—— 且不会有任何报错。
3. **字典隔离**：`log_level` / `log_type` / `module` 共用一张 `log_dict`，
   靠 `kind` 分命名空间；跨 kind 串号会静默污染对方。

⚠️ 两个模块各有**自己的** `DB_PATH`（`logs.py` 与 `logs_repository.py` 分别调
`get_db_path("logs.db")`），所以 fixture 必须**两个都 patch**，否则测试会写真库。
"""

from __future__ import annotations

import pytest

import backend.src.shared.core.logs as L
import backend.src.shared.repositories.logs_repository as R

#: 改造前的列（顺序即契约）。
LEGACY_COLUMNS = [
    "id",
    "log_level",
    "log_type",
    "module",
    "message",
    "stack_trace",
    "request_id",
    "user_id",
    "ip_address",
    "created_at",
]


@pytest.fixture
def dbs(tmp_path, monkeypatch):
    """两张表都指向同一个临时库（**两个模块的 DB_PATH 都要 patch**）。"""
    db = tmp_path / "logs.db"
    monkeypatch.setattr(L, "DB_PATH", db)
    monkeypatch.setattr(R, "DB_PATH", db)
    L._DICT_CACHE.clear()
    L.init_database()
    R.LogsRepository().init_db()
    yield L, R
    L._DICT_CACHE.clear()


def _repo(module) -> object:
    return module.LogsRepository()


class TestProjection:
    def test_columns_match_legacy_contract(self, dbs):
        logs, repo_mod = dbs
        _repo(repo_mod).create_system_log({"log_level": "error", "message": "x"})
        rows, total = _repo(repo_mod).list_system_logs(page=1, page_size=5)
        assert total == 1
        assert list(rows[0].keys()) == LEGACY_COLUMNS

    def test_id_is_string(self, dbs):
        logs, repo_mod = dbs
        saved = _repo(repo_mod).create_system_log({"log_level": "error", "message": "x"})
        assert isinstance(saved, str)
        rows, _ = _repo(repo_mod).list_system_logs(page=1, page_size=5)
        assert isinstance(rows[0]["id"], str)
        assert rows[0]["id"] == saved


class TestBothWritePaths:
    """两条写入路径必须都能往返 —— 漏改一条会静默丢日志。"""

    def test_core_save_system_log_roundtrip(self, dbs):
        logs, repo_mod = dbs
        saved = logs.save_system_log(
            {
                "log_level": "error",
                "log_type": "system",
                "module": "verify-core",
                "message": "来自 core 的写入",
                "stack_trace": "Traceback...",
                "user_id": "u-core",
            }
        )
        rows, _ = _repo(repo_mod).list_system_logs(module="verify-core", page=1, page_size=10)
        assert len(rows) == 1
        row = rows[0]
        assert row["id"] == saved
        assert row["log_level"] == "error"
        assert row["log_type"] == "system"
        assert row["module"] == "verify-core"
        assert row["message"] == "来自 core 的写入"
        assert row["stack_trace"] == "Traceback..."
        assert row["user_id"] == "u-core"

    def test_repository_create_system_log_roundtrip(self, dbs):
        logs, repo_mod = dbs
        saved = _repo(repo_mod).create_system_log(
            {
                "log_level": "warning",
                "log_type": "general",
                "module": "verify-repo",
                "message": "来自 repository 的写入",
                "request_id": "req-1",
                "ip_address": "10.0.0.2",
            }
        )
        rows, _ = _repo(repo_mod).list_system_logs(module="verify-repo", page=1, page_size=10)
        assert len(rows) == 1
        row = rows[0]
        assert row["id"] == saved
        assert row["log_level"] == "warning"
        assert row["message"] == "来自 repository 的写入"
        assert row["request_id"] == "req-1"
        assert row["ip_address"] == "10.0.0.2"

    def test_defaults_preserved(self, dbs):
        """原实现的默认值语义：log_level=info / log_type=general / module=unknown。"""
        logs, repo_mod = dbs
        logs.save_system_log({})
        rows, _ = _repo(repo_mod).list_system_logs(page=1, page_size=5)
        assert rows[0]["log_level"] == "info"
        assert rows[0]["log_type"] == "general"
        assert rows[0]["module"] == "unknown"


class TestFilters:
    def test_filter_by_level_type_module(self, dbs):
        logs, repo_mod = dbs
        repo = _repo(repo_mod)
        repo.create_system_log({"log_level": "error", "log_type": "system", "module": "m-a", "message": "1"})
        repo.create_system_log({"log_level": "warning", "log_type": "general", "module": "m-b", "message": "2"})

        assert repo.list_system_logs(log_level="error", page=1, page_size=10)[1] == 1
        assert repo.list_system_logs(log_level="warning", page=1, page_size=10)[1] == 1
        assert repo.list_system_logs(log_type="system", page=1, page_size=10)[1] == 1
        assert repo.list_system_logs(module="m-a", page=1, page_size=10)[1] == 1
        assert repo.list_system_logs(module="nope", page=1, page_size=10)[1] == 0

    def test_pagination(self, dbs):
        logs, repo_mod = dbs
        repo = _repo(repo_mod)
        for i in range(5):
            repo.create_system_log({"log_level": "info", "message": f"m{i}"})
        page1, total = repo.list_system_logs(page=1, page_size=2)
        page3, _ = repo.list_system_logs(page=3, page_size=2)
        assert total == 5
        assert len(page1) == 2
        assert len(page3) == 1

    def test_clear_system_logs_still_works(self, dbs):
        logs, repo_mod = dbs
        repo = _repo(repo_mod)
        repo.create_system_log({"log_level": "info", "message": "x"})
        repo.clear_system_logs()
        assert repo.list_system_logs(page=1, page_size=5)[1] == 0


class TestDictionary:
    @staticmethod
    def _count(kind: str) -> int:
        conn = L.get_db_connection()
        try:
            return conn.execute("SELECT COUNT(*) FROM log_dict WHERE kind = ?", (kind,)).fetchone()[0]
        finally:
            conn.close()

    def test_repeated_values_reuse_rows(self, dbs):
        _logs, repo_mod = dbs
        repo = _repo(repo_mod)
        for _ in range(4):
            repo.create_system_log({"log_level": "error", "log_type": "system", "module": "m-dup", "message": "x"})
        assert self._count("log_level") == 1
        assert self._count("log_type") == 1
        assert self._count("module") == 1

    def test_kinds_are_isolated(self, dbs):
        """同名值出现在不同 kind 下必须是两条独立字典项（否则查询会跨种类串号）。"""
        _logs, repo_mod = dbs
        repo = _repo(repo_mod)
        repo.create_system_log({"log_level": "api", "module": "api", "message": "x"})
        conn = L.get_db_connection()
        try:
            rows = conn.execute("SELECT kind, id FROM log_dict WHERE value = 'api' ORDER BY kind").fetchall()
        finally:
            conn.close()
        assert len(rows) == 2
        assert {r[0] for r in rows} == {"log_level", "module"}

    def test_nullable_log_type_stays_null(self, dbs):
        logs, repo_mod = dbs
        logs.save_system_log({"log_level": "info", "log_type": None, "message": "x"})
        rows, _ = _repo(repo_mod).list_system_logs(page=1, page_size=5)
        assert rows[0]["log_type"] is None


class TestApiAccessUnaffected:
    """同一张 log_dict 被两张表共用，确认没有互相影响。"""

    def test_api_access_roundtrip_still_works(self, dbs):
        logs, _repo_mod = dbs
        logs.save_api_access_log({"method": "GET", "path": "/api/x", "user_agent": "UA", "status_code": 200})
        row = logs.get_api_access_logs(limit=1)[0]
        assert row["path"] == "/api/x"
        assert row["user_agent"] == "UA"

    def test_generic_dict_columns_available(self, dbs):
        """DICT_KINDS 必须覆盖两张表用到的全部 kind。"""
        assert {"path", "ua", "ip", "log_level", "log_type", "module"} <= set(L.DICT_KINDS)
