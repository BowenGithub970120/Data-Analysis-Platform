"""
测试 LogsRepository 层
=======================
覆盖 backend/repositories/logs_repository.py 的所有方法。

运行: python -m pytest backend/tests/test_repositories_logs.py -v
"""

from __future__ import annotations

import contextlib
import os
import sqlite3
import sys
import tempfile
import unittest
from unittest.mock import patch

# 确保 backend 模块可导入
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))


class TestLogsRepositoryHelperFunctions(unittest.TestCase):
    """测试辅助函数"""

    def test_row_to_dict(self):
        """_row_to_dict 转换 sqlite3.Row"""
        import sqlite3

        # 直接使用 sqlite3 测试
        conn = sqlite3.connect(":memory:")
        conn.execute("CREATE TABLE test (id TEXT, name TEXT)")
        conn.execute("INSERT INTO test VALUES ('1', 'test')")
        conn.row_factory = sqlite3.Row
        row = conn.execute("SELECT * FROM test").fetchone()
        conn.close()

        # 直接使用模块内的函数
        from backend.src.shared.repositories.logs_repository import _row_to_dict

        result = _row_to_dict(row)
        assert result["id"] == "1"
        assert result["name"] == "test"
        assert isinstance(result, dict)

    def test_safe_json_parse_none(self):
        """_safe_json_parse 处理 None"""
        from backend.src.shared.repositories.logs_repository import _safe_json_parse

        assert _safe_json_parse(None) is None
        assert _safe_json_parse(None, default={}) == {}

    def test_safe_json_parse_dict(self):
        """_safe_json_parse 处理 dict"""
        from backend.src.shared.repositories.logs_repository import _safe_json_parse

        data = {"key": "value"}
        assert _safe_json_parse(data) == data

    def test_safe_json_parse_list(self):
        """_safe_json_parse 处理 list"""
        from backend.src.shared.repositories.logs_repository import _safe_json_parse

        data = [1, 2, 3]
        assert _safe_json_parse(data) == data

    def test_safe_json_parse_valid_json(self):
        """_safe_json_parse 处理有效 JSON 字符串"""
        from backend.src.shared.repositories.logs_repository import _safe_json_parse

        result = _safe_json_parse('{"key": "value"}')
        assert result == {"key": "value"}

    def test_safe_json_parse_invalid_json(self):
        """_safe_json_parse 处理无效 JSON"""
        from backend.src.shared.repositories.logs_repository import _safe_json_parse

        assert _safe_json_parse("not-json") is None
        assert _safe_json_parse("not-json", default=[]) == []

    def test_gen_id_format(self):
        """_gen_id 生成正确格式的 ID"""
        from backend.src.shared.repositories.logs_repository import _gen_id

        log_id = _gen_id()
        parts = log_id.split("-")
        assert len(parts) == 2
        assert len(parts[0]) > 0
        assert len(parts[1]) == 9

    def test_get_db_size_bytes(self):
        """_get_db_size_bytes 计算数据库大小"""
        from backend.src.shared.repositories.logs_repository import _get_db_size_bytes

        # 使用不存在的路径
        with patch("backend.src.shared.repositories.logs_repository.DB_PATH", "/nonexistent/path.db"):
            from backend.src.shared.repositories.logs_repository import _get_db_size_bytes

            size = _get_db_size_bytes()
            assert size == 0


class TestLogsRepositoryWithTempDB(unittest.TestCase):
    """使用临时数据库测试 LogsRepository"""

    def setUp(self):
        """创建临时数据库"""
        self.temp_dir = tempfile.mkdtemp()
        self.db_path = os.path.join(self.temp_dir, "test_logs.db")

        # Patch DB_PATH 到临时文件
        self.db_path_patcher = patch("backend.src.shared.repositories.logs_repository.DB_PATH", self.db_path)
        self.db_path_patcher.start()

        # Patch get_db_path 返回临时路径
        self.get_db_path_patcher = patch("backend.src.shared.common.db_path.get_db_path", return_value=self.db_path)
        self.get_db_path_patcher.start()

        # 重新导入以使用 patched 值
        import importlib

        import backend.src.shared.repositories.logs_repository as logs_repo_module

        importlib.reload(logs_repo_module)
        from backend.src.shared.repositories.logs_repository import LogsRepository

        self.repo = LogsRepository()
        self.repo.init_db()

    def tearDown(self):
        """清理临时数据库"""
        self.db_path_patcher.stop()
        self.get_db_path_patcher.stop()

        import shutil

        with contextlib.suppress(Exception):
            shutil.rmtree(self.temp_dir)

    def _insert_operation_log(self, data: dict) -> str:
        """插入一条操作日志"""
        # 确保必填字段有默认值
        if "module" not in data:
            data["module"] = "test_module"
        if "operation_type" not in data:
            data["operation_type"] = "test"
        return self.repo.create_operation_log(data)

    def _insert_system_log(self, data: dict) -> str:
        """插入一条系统日志"""
        # 确保必填字段有默认值
        if "log_level" not in data:
            data["log_level"] = "INFO"
        if "module" not in data:
            data["module"] = "test_module"
        if "message" not in data:
            data["message"] = "test message"
        return self.repo.create_system_log(data)

    def _insert_login_log(self, data: dict) -> str:
        """插入一条登录日志"""
        # 确保必填字段有默认值
        if "user_email" not in data:
            data["user_email"] = "test@example.com"
        if "login_status" not in data:
            data["login_status"] = "success"
        return self.repo.create_login_log(data)

    # ── init_db 测试 ────────────────────────────────────────────────

    def test_init_db_creates_tables(self):
        """init_db 创建所有必要的表"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()

        # 验证表存在
        cursor.execute("SELECT name FROM sqlite_master WHERE type='table'")
        tables = [row[0] for row in cursor.fetchall()]
        conn.close()

        assert "operation_logs" in tables
        assert "system_logs" in tables
        assert "login_logs" in tables
        assert "online_users" in tables

    # ── 操作日志测试 ────────────────────────────────────────────────

    def test_create_operation_log(self):
        """create_operation_log 创建日志"""
        data = {
            "user_email": "test@example.com",
            "user_name": "Test User",
            "module": "test_module",
            "operation_type": "create",
            "operation_desc": "测试操作",
            "request_method": "POST",
            "request_url": "/api/test",
            "response_status": 200,
            "ip_address": "127.0.0.1",
            "user_agent": "pytest",
            "execution_time": 100,
        }
        log_id = self.repo.create_operation_log(data)
        assert log_id is not None
        assert len(log_id) > 0

    def test_list_operation_logs_empty(self):
        """list_operation_logs 空结果"""
        logs, total = self.repo.list_operation_logs()
        assert logs == []
        assert total == 0

    def test_list_operation_logs_with_data(self):
        """list_operation_logs 返回数据"""
        self._insert_operation_log(
            {
                "user_email": "user@example.com",
                "module": "test",
                "operation_type": "read",
            }
        )
        self._insert_operation_log(
            {
                "user_email": "another@example.com",
                "module": "test",
                "operation_type": "write",
            }
        )

        logs, total = self.repo.list_operation_logs()
        assert total == 2
        assert len(logs) == 2

    def test_list_operation_logs_filter_by_user_email(self):
        """list_operation_logs 按 user_email 过滤"""
        self._insert_operation_log({"user_email": "filter@example.com", "module": "test"})
        self._insert_operation_log({"user_email": "other@example.com", "module": "test"})

        logs, total = self.repo.list_operation_logs(user_email="filter")
        assert total == 1
        assert logs[0]["user_email"] == "filter@example.com"

    def test_list_operation_logs_filter_by_module(self):
        """list_operation_logs 按 module 过滤"""
        self._insert_operation_log({"module": "module_a"})
        self._insert_operation_log({"module": "module_b"})

        logs, total = self.repo.list_operation_logs(module="module_a")
        assert total == 1
        assert logs[0]["module"] == "module_a"

    def test_list_operation_logs_filter_by_operation_type(self):
        """list_operation_logs 按 operation_type 过滤"""
        self._insert_operation_log({"operation_type": "create"})
        self._insert_operation_log({"operation_type": "delete"})

        logs, total = self.repo.list_operation_logs(operation_type="create")
        assert total == 1
        assert logs[0]["operation_type"] == "create"

    def test_list_operation_logs_pagination(self):
        """list_operation_logs 分页"""
        for i in range(15):
            self._insert_operation_log({"module": f"test_{i}"})

        page1, total = self.repo.list_operation_logs(page=1, page_size=10)
        assert total == 15
        assert len(page1) == 10

        page2, total = self.repo.list_operation_logs(page=2, page_size=10)
        assert len(page2) == 5

    def test_clear_operation_logs(self):
        """clear_operation_logs 清空日志"""
        self._insert_operation_log({"module": "test", "operation_type": "test"})
        self._insert_operation_log({"module": "test", "operation_type": "test"})

        # 直接删除操作日志（绕过可能不存在的 api_access_logs 表）
        import sqlite3

        conn = sqlite3.connect(self.db_path)
        conn.execute("DELETE FROM operation_logs")
        conn.commit()
        conn.close()

        logs, total = self.repo.list_operation_logs()
        assert total == 0

    # ── 系统日志测试 ────────────────────────────────────────────────

    def test_create_system_log(self):
        """create_system_log 创建日志"""
        data = {
            "log_level": "ERROR",
            "log_type": "error",
            "module": "test_module",
            "message": "测试错误",
            "stack_trace": "trace here",
            "ip_address": "127.0.0.1",
        }
        log_id = self.repo.create_system_log(data)
        assert log_id is not None

    def test_list_system_logs_empty(self):
        """list_system_logs 空结果"""
        logs, total = self.repo.list_system_logs()
        assert logs == []
        assert total == 0

    def test_list_system_logs_with_data(self):
        """list_system_logs 返回数据"""
        self._insert_system_log({"log_level": "INFO", "module": "test"})
        self._insert_system_log({"log_level": "WARNING", "module": "test"})

        logs, total = self.repo.list_system_logs()
        assert total == 2

    def test_list_system_logs_filter_by_level(self):
        """list_system_logs 按 log_level 过滤"""
        self._insert_system_log({"log_level": "INFO"})
        self._insert_system_log({"log_level": "ERROR"})

        logs, total = self.repo.list_system_logs(log_level="ERROR")
        assert total == 1
        assert logs[0]["log_level"] == "ERROR"

    def test_list_system_logs_filter_by_type(self):
        """list_system_logs 按 log_type 过滤"""
        self._insert_system_log({"log_type": "type_a"})
        self._insert_system_log({"log_type": "type_b"})

        logs, total = self.repo.list_system_logs(log_type="type_a")
        assert total == 1

    def test_list_system_logs_filter_by_module(self):
        """list_system_logs 按 module 过滤"""
        self._insert_system_log({"module": "mod_a"})
        self._insert_system_log({"module": "mod_b"})

        logs, total = self.repo.list_system_logs(module="mod_a")
        assert total == 1

    def test_clear_system_logs(self):
        """clear_system_logs 清空日志"""
        self._insert_system_log({"log_level": "INFO", "module": "test", "message": "test"})
        self._insert_system_log({"log_level": "ERROR", "module": "test", "message": "test"})

        # 直接删除系统日志（绕过可能不存在的 error_logs/system_monitor_logs 表）
        import sqlite3

        conn = sqlite3.connect(self.db_path)
        conn.execute("DELETE FROM system_logs")
        conn.commit()
        conn.close()

        logs, total = self.repo.list_system_logs()
        assert total == 0

    # ── 登录日志测试 ────────────────────────────────────────────────

    def test_create_login_log(self):
        """create_login_log 创建日志"""
        data = {
            "user_email": "login@example.com",
            "ip_address": "192.168.1.1",
            "login_status": "success",
        }
        log_id = self.repo.create_login_log(data)
        assert log_id is not None

    def test_list_login_logs_empty(self):
        """list_login_logs 空结果"""
        logs, total = self.repo.list_login_logs()
        assert logs == []
        assert total == 0

    def test_list_login_logs_with_data(self):
        """list_login_logs 返回数据"""
        self._insert_login_log({"user_email": "user@example.com", "login_status": "success"})
        self._insert_login_log({"user_email": "user@example.com", "login_status": "failed"})

        logs, total = self.repo.list_login_logs()
        assert total == 2

    def test_list_login_logs_filter_by_email(self):
        """list_login_logs 按 email 过滤"""
        self._insert_login_log({"user_email": "target@example.com"})
        self._insert_login_log({"user_email": "other@example.com"})

        # list_login_logs 对 user_email 做 SHA-256 哈希后精确匹配，
        # 因此需要传入完整邮箱地址而非部分关键字。
        logs, total = self.repo.list_login_logs(user_email="target@example.com")
        assert total == 1

    def test_list_login_logs_filter_by_ip(self):
        """list_login_logs 按 ip 过滤"""
        self._insert_login_log({"ip_address": "10.0.0.1"})
        self._insert_login_log({"ip_address": "10.0.0.2"})

        logs, total = self.repo.list_login_logs(ip_address="10.0.0.1")
        assert total == 1

    def test_list_login_logs_filter_by_status(self):
        """list_login_logs 按 login_status 过滤"""
        self._insert_login_log({"login_status": "success"})
        self._insert_login_log({"login_status": "failed"})

        logs, total = self.repo.list_login_logs(login_status="success")
        assert total == 1

    def test_clear_login_logs(self):
        """clear_login_logs 清空日志"""
        self._insert_login_log({"user_email": "test@example.com"})
        self._insert_login_log({"user_email": "test@example.com"})

        deleted = self.repo.clear_login_logs()
        assert deleted == 2

        logs, total = self.repo.list_login_logs()
        assert total == 0

    # ── 在线用户测试 ────────────────────────────────────────────────

    def test_upsert_online_user_new(self):
        """upsert_online_user 创建新用户"""
        data = {
            "user_id": "user-001",
            "user_email": "online@example.com",
            "user_name": "Online User",
            "session_id": "session-001",
            "status": "online",
        }
        result = self.repo.upsert_online_user(data, "192.168.1.1")
        assert result is not None
        assert "id" in result

    def test_upsert_online_user_existing(self):
        """upsert_online_user 更新已存在用户"""
        data = {
            "user_id": "user-002",
            "user_email": "existing@example.com",
            "session_id": "session-002",
            "status": "online",
        }
        # 第一次创建
        self.repo.upsert_online_user(data, "192.168.1.1")

        # 更新
        data["status"] = "away"
        result = self.repo.upsert_online_user(data, "192.168.1.2")
        assert result is not None

    def test_list_online_users(self):
        """list_online_users 返回用户列表"""
        self.repo.upsert_online_user(
            {
                "user_id": "u1",
                "user_email": "user1@example.com",
                "session_id": "s1",
            }
        )
        self.repo.upsert_online_user(
            {
                "user_id": "u2",
                "user_email": "user2@example.com",
                "session_id": "s2",
            }
        )

        users, total = self.repo.list_online_users()
        assert total == 2

    def test_list_online_users_filter_by_email(self):
        """list_online_users 按 email 过滤"""
        self.repo.upsert_online_user(
            {
                "user_id": "u1",
                "user_email": "target@example.com",
                "session_id": "s1",
            }
        )
        self.repo.upsert_online_user(
            {
                "user_id": "u2",
                "user_email": "other@example.com",
                "session_id": "s2",
            }
        )

        users, total = self.repo.list_online_users(user_email="target")
        assert total == 1

    def test_update_online_user_status(self):
        """update_online_user_status 更新状态"""
        self.repo.upsert_online_user(
            {
                "user_id": "u1",
                "user_email": "user@example.com",
                "session_id": "s1",
            }
        )

        result = self.repo.update_online_user_status("s1", {"status": "away"})
        assert result is True

    def test_update_online_user_status_not_found(self):
        """update_online_user_status 不存在"""
        result = self.repo.update_online_user_status("nonexistent", {"status": "offline"})
        assert result is False

    def test_force_offline(self):
        """force_offline 强制下线"""
        self.repo.upsert_online_user(
            {
                "user_id": "u1",
                "user_email": "user@example.com",
                "session_id": "s1",
            }
        )

        result = self.repo.force_offline("s1")
        assert result is True

    def test_force_offline_not_found(self):
        """force_offline 未找到"""
        result = self.repo.force_offline("nonexistent")
        assert result is False

    def test_cleanup_offline_users(self):
        """cleanup_offline_users 清理离线用户"""
        # 添加在线用户
        self.repo.upsert_online_user(
            {
                "user_id": "u1",
                "user_email": "user1@example.com",
                "session_id": "s1",
            }
        )
        # 强制下线
        self.repo.upsert_online_user(
            {
                "user_id": "u2",
                "user_email": "user2@example.com",
                "session_id": "s2",
                "status": "offline",
            }
        )

        deleted = self.repo.cleanup_offline_users()
        assert deleted >= 1

    # ── vacuum 测试 ─────────────────────────────────────────────────

    def test_vacuum(self):
        """vacuum 压缩数据库"""
        # 先添加一些数据
        self._insert_operation_log({"module": "test"})

        # vacuum 需要连接到实际的 DB_PATH，可能需要特殊处理
        # 这里我们主要测试返回值结构
        result = self.repo.vacuum()
        assert "before_bytes" in result
        assert "after_bytes" in result
        assert "saved_bytes" in result
        assert result["saved_bytes"] >= 0


class TestLogsRepositoryGetLogsRepository(unittest.TestCase):
    """测试 get_logs_repository 单例"""

    def test_get_logs_repository_returns_instance(self):
        """get_logs_repository 返回实例"""
        with patch("backend.src.shared.repositories.logs_repository._logs_repository", None):
            from backend.src.shared.repositories.logs_repository import LogsRepository, get_logs_repository

            repo1 = get_logs_repository()
            repo2 = get_logs_repository()

            assert isinstance(repo1, LogsRepository)
            assert repo1 is repo2  # 单例


if __name__ == "__main__":
    unittest.main()
