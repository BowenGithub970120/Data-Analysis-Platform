"""两处 `operation_logs` 建表语句必须产出一致的 schema。

背景（2026-09-24 发现）
-----------------------
`operation_logs` 被**两套仓储独立建表**：

* ``shared/core/logs.py::init_database()``
* ``shared/repositories/logs_repository.py::LogsRepository.init_db()``

而 `CREATE TABLE IF NOT EXISTS` 意味着「**谁先跑谁决定 schema**」。两套 DDL 一旦不同：

* 后跑那方的**索引**会建失败（实测：`idx_operation_logs_user_email` 报
  ``no such column: user_email``，`init_db` 直接抛 RuntimeError）
* 或者它的**查询**报 `no such column`
* 更隐蔽的情况是两边都不报错，但某条查询静默返回错数据

真库之所以长期没炸，是因为历史演进中它已积累了两套列集的**并集**（23 列）——
也就是说这个缺陷在**全新部署（CI / 新机器 / 空库）**上必然暴露。

本测试用「实际建表后比对列集」的方式锁死一致性，不依赖解析源码文本。
"""

from __future__ import annotations

import sqlite3

import backend.src.shared.core.logs as L
import backend.src.shared.repositories.logs_repository as R


def _operation_logs_columns(db_path) -> set[str]:
    conn = sqlite3.connect(db_path)
    try:
        return {r[1] for r in conn.execute("PRAGMA table_info(operation_logs)")}
    finally:
        conn.close()


class TestOperationLogsDdlConsistency:
    def test_repo_init_survives_core_created_table_first(self, tmp_path, monkeypatch):
        """core 先建表时，repository 的 `init_db` 必须能跑通（索引列齐全）。

        修复前这里会抛 `RuntimeError: 初始化日志数据库失败: no such column: user_email`。
        """
        db = tmp_path / "core_first.db"
        monkeypatch.setattr(L, "DB_PATH", db)
        monkeypatch.setattr(R, "DB_PATH", db)
        L.init_database()
        R.LogsRepository().init_db()  # 缺列 → 直接抛错
        cols = _operation_logs_columns(db)
        assert {"user_email", "request_method", "execution_time"} <= cols

    def test_core_init_survives_repo_created_table_first(self, tmp_path, monkeypatch):
        """反向：repository 先建表时，core 侧用的列必须都在。"""
        db = tmp_path / "repo_first.db"
        monkeypatch.setattr(L, "DB_PATH", db)
        monkeypatch.setattr(R, "DB_PATH", db)
        R.LogsRepository().init_db()
        L.init_database()
        cols = _operation_logs_columns(db)
        assert {"timestamp", "user_id", "target_type", "before_data", "status"} <= cols

    def test_both_orderings_produce_identical_columns(self, tmp_path, monkeypatch):
        """两种初始化顺序必须产出**同一套列** —— 「谁先跑都一样」的形式化表达。"""
        db_a = tmp_path / "core_first.db"
        monkeypatch.setattr(L, "DB_PATH", db_a)
        monkeypatch.setattr(R, "DB_PATH", db_a)
        L.init_database()
        R.LogsRepository().init_db()
        cols_core_first = _operation_logs_columns(db_a)

        db_b = tmp_path / "repo_first.db"
        monkeypatch.setattr(L, "DB_PATH", db_b)
        monkeypatch.setattr(R, "DB_PATH", db_b)
        R.LogsRepository().init_db()
        L.init_database()
        cols_repo_first = _operation_logs_columns(db_b)

        assert cols_core_first == cols_repo_first

    def test_matches_live_database_superset(self, tmp_path, monkeypatch):
        """与真库现状对齐的**并集**列都在（防止有人「简化」DDL 把列删掉）。"""
        db = tmp_path / "x.db"
        monkeypatch.setattr(L, "DB_PATH", db)
        monkeypatch.setattr(R, "DB_PATH", db)
        L.init_database()
        cols = _operation_logs_columns(db)
        expected_superset = {
            "id",
            "timestamp",
            "user_id",
            "user_name",
            "operation_type",
            "operation_module",
            "operation_desc",
            "target_type",
            "target_id",
            "before_data",
            "after_data",
            "ip_address",
            "status",
            "error_message",
            "created_at",
            "user_email",
            "request_method",
            "request_url",
            "request_params",
            "response_status",
            "response_message",
            "user_agent",
            "execution_time",
        }
        assert expected_superset <= cols
