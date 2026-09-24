"""
单元测试: backend/core/logs.py

覆盖要点：
- safe_json_parse 各种输入
- 数据库连接和初始化
- save_*/get_* 日志函数
- get_log_statistics 统计
- clean_old_logs 清理
"""

import sqlite3
from unittest.mock import MagicMock, patch

from backend.src.shared.core import logs


class TestSafeJsonParse:
    """测试 safe_json_parse 函数"""

    def test_none_input(self):
        """测试 None 输入"""
        from backend.src.shared.core.logs import safe_json_parse

        result = safe_json_parse(None)
        assert result is None

    def test_none_with_default(self):
        """测试 None 输入返回默认值"""
        from backend.src.shared.core.logs import safe_json_parse

        result = safe_json_parse(None, default="default_value")
        assert result == "default_value"

    def test_dict_input(self):
        """测试 dict 输入直接返回"""
        from backend.src.shared.core.logs import safe_json_parse

        data = {"key": "value"}
        result = safe_json_parse(data)
        assert result == data

    def test_list_input(self):
        """测试 list 输入直接返回"""
        from backend.src.shared.core.logs import safe_json_parse

        data = [1, 2, 3]
        result = safe_json_parse(data)
        assert result == data

    def test_valid_json_string(self):
        """测试有效 JSON 字符串"""
        from backend.src.shared.core.logs import safe_json_parse

        result = safe_json_parse('{"key": "value"}')
        assert result == {"key": "value"}

    def test_invalid_json_string(self):
        """测试无效 JSON 字符串返回默认值"""
        from backend.src.shared.core.logs import safe_json_parse

        result = safe_json_parse("not json")
        assert result is None

    def test_invalid_json_string_with_default(self):
        """测试无效 JSON 字符串返回自定义默认值"""
        from backend.src.shared.core.logs import safe_json_parse

        result = safe_json_parse("not json", default={"error": True})
        assert result == {"error": True}


class TestGenerateId:
    """测试 generate_id 函数"""

    def test_returns_string(self):
        """测试返回字符串"""
        from backend.src.shared.core.logs import generate_id

        result = generate_id()
        assert isinstance(result, str)

    def test_returns_uuid_format(self):
        """测试返回 UUID 格式"""
        from backend.src.shared.core.logs import generate_id

        result = generate_id()
        # UUID 格式: 8-4-4-4-12
        parts = result.split("-")
        assert len(parts) == 5
        assert len(parts[0]) == 8
        assert len(parts[1]) == 4
        assert len(parts[2]) == 4
        assert len(parts[3]) == 4
        assert len(parts[4]) == 12

    def test_returns_unique_ids(self):
        """测试生成唯一 ID"""
        from backend.src.shared.core.logs import generate_id

        ids = [generate_id() for _ in range(100)]
        assert len(set(ids)) == 100


class TestGetDbConnection:
    """测试 get_db_connection 函数"""

    def test_creates_connection(self):
        """测试创建连接"""
        with patch("backend.src.shared.core.logs.get_db_path", return_value=":memory:"):
            from backend.src.shared.core.logs import get_db_connection

            conn = get_db_connection()
            assert isinstance(conn, sqlite3.Connection)
            conn.close()

    def test_sets_row_factory(self):
        """测试设置 row_factory"""
        with patch("backend.src.shared.core.logs.get_db_path", return_value=":memory:"):
            from backend.src.shared.core.logs import get_db_connection

            conn = get_db_connection()
            assert conn.row_factory == sqlite3.Row
            conn.close()


class TestInitDatabase:
    """测试数据库初始化 - 通过功能测试间接验证"""

    def test_module_has_init_function(self):
        """测试模块有 init_database 函数"""

        assert hasattr(logs, "init_database")
        assert callable(logs.init_database)

    def test_module_has_save_functions(self):
        """测试模块有所有保存函数"""

        assert hasattr(logs, "save_system_monitor_log")
        assert hasattr(logs, "save_api_access_log")
        assert hasattr(logs, "save_operation_log")
        assert hasattr(logs, "save_error_log")

    def test_module_has_get_functions(self):
        """测试模块有所有获取函数"""

        assert hasattr(logs, "get_system_monitor_logs")
        assert hasattr(logs, "get_api_access_logs")
        assert hasattr(logs, "get_operation_logs")
        assert hasattr(logs, "get_error_logs")
        assert hasattr(logs, "get_log_statistics")


class TestSaveFunctionsWithMock:
    """使用 Mock 测试保存函数"""

    def test_save_system_monitor_log(self):
        """测试保存系统监控日志"""
        mock_conn = MagicMock()
        mock_cursor = MagicMock()
        mock_conn.cursor.return_value = mock_cursor
        mock_cursor.rowcount = 1

        with patch("backend.src.shared.core.logs.get_db_connection", return_value=mock_conn):
            with patch("backend.src.shared.core.logs.generate_id", return_value="test-uuid"):
                from backend.src.shared.core.logs import save_system_monitor_log

                result = save_system_monitor_log(
                    {
                        "cpu": {"usage": 50.0},
                        "memory": {"percent": 70.0},
                    }
                )

                assert result == "test-uuid"
                mock_cursor.execute.assert_called_once()
                mock_conn.commit.assert_called_once()

    def test_save_api_access_log(self):
        """保存 API 访问日志。

        2026-09-24（ADR-036）后实现有变：`id` 由 `cursor.lastrowid` 提供（原为
        `generate_id()` 生成的 uuid），`path` / `ip` / `ua` 先经字典表解析 ——
        所以这里不再断言「`execute` 只调用一次」，改为断言真正对外可见的契约：
        返回**字符串** id，且写入语句引用字典列而非全文。
        """
        mock_conn = MagicMock()
        mock_cursor = MagicMock()
        mock_conn.cursor.return_value = mock_cursor
        mock_cursor.rowcount = 1
        mock_cursor.lastrowid = 12345
        mock_cursor.execute.return_value.fetchone.return_value = (1,)

        from backend.src.shared.core.logs import _DICT_CACHE, save_api_access_log

        _DICT_CACHE.clear()  # 避免字典缓存让「首次解析才 execute」的断言变得不确定

        with patch("backend.src.shared.core.logs.get_db_connection", return_value=mock_conn):
            result = save_api_access_log(
                {
                    "method": "GET",
                    "path": "/api/test",
                    "status_code": 200,
                }
            )

            assert result == "12345"
            assert isinstance(result, str)
            statements = " ".join(str(call.args[0]) for call in mock_cursor.execute.call_args_list)
            assert "INSERT INTO api_access_logs" in statements
            assert "path_id" in statements

    def test_save_operation_log(self):
        """测试保存操作日志"""
        mock_conn = MagicMock()
        mock_cursor = MagicMock()
        mock_conn.cursor.return_value = mock_cursor
        mock_cursor.rowcount = 1

        with patch("backend.src.shared.core.logs.get_db_connection", return_value=mock_conn):
            with patch("backend.src.shared.core.logs.generate_id", return_value="test-uuid"):
                from backend.src.shared.core.logs import save_operation_log

                result = save_operation_log(
                    {
                        "operation_type": "CREATE",
                        "operation_module": "test",
                    }
                )

                assert result == "test-uuid"
                mock_cursor.execute.assert_called_once()

    def test_save_error_log(self):
        """测试保存错误日志"""
        mock_conn = MagicMock()
        mock_cursor = MagicMock()
        mock_conn.cursor.return_value = mock_cursor
        mock_cursor.rowcount = 1

        with patch("backend.src.shared.core.logs.get_db_connection", return_value=mock_conn):
            with patch("backend.src.shared.core.logs.generate_id", return_value="test-uuid"):
                from backend.src.shared.core.logs import save_error_log

                result = save_error_log(
                    {
                        "level": "ERROR",
                        "error_message": "Test error",
                    }
                )

                assert result == "test-uuid"
                mock_cursor.execute.assert_called_once()


class TestGetFunctionsWithMock:
    """使用 Mock 测试获取函数"""

    def test_get_system_monitor_logs_empty(self):
        """测试获取空系统监控日志"""
        mock_conn = MagicMock()
        mock_cursor = MagicMock()
        mock_cursor.fetchall.return_value = []
        mock_conn.cursor.return_value = mock_cursor

        with patch("backend.src.shared.core.logs.get_db_connection", return_value=mock_conn):
            from backend.src.shared.core.logs import get_system_monitor_logs

            result = get_system_monitor_logs()
            assert result == []

    def test_get_system_monitor_logs_with_data(self):
        """测试获取有数据的系统监控日志"""
        mock_conn = MagicMock()
        mock_cursor = MagicMock()
        mock_cursor.fetchall.return_value = [{"id": "1", "timestamp": "2024-01-01", "details": '{"cpu": 50}'}]
        mock_conn.cursor.return_value = mock_cursor

        with patch("backend.src.shared.core.logs.get_db_connection", return_value=mock_conn):
            from backend.src.shared.core.logs import get_system_monitor_logs

            result = get_system_monitor_logs()
            assert len(result) == 1
            assert result[0]["id"] == "1"

    def test_get_api_access_logs_filter_by_user(self):
        """测试按 user_id 过滤"""
        mock_conn = MagicMock()
        mock_cursor = MagicMock()
        mock_cursor.fetchall.return_value = [{"id": "1", "user_id": "user1"}]
        mock_conn.cursor.return_value = mock_cursor

        with patch("backend.src.shared.core.logs.get_db_connection", return_value=mock_conn):
            from backend.src.shared.core.logs import get_api_access_logs

            result = get_api_access_logs(user_id="user1")
            assert len(result) == 1

    def test_get_operation_logs_filter_by_type(self):
        """测试按操作类型过滤"""
        mock_conn = MagicMock()
        mock_cursor = MagicMock()
        mock_cursor.fetchall.return_value = [{"id": "1", "operation_type": "CREATE"}]
        mock_conn.cursor.return_value = mock_cursor

        with patch("backend.src.shared.core.logs.get_db_connection", return_value=mock_conn):
            from backend.src.shared.core.logs import get_operation_logs

            result = get_operation_logs(operation_type="CREATE")
            assert len(result) == 1

    def test_get_error_logs_filter_by_level(self):
        """测试按 level 过滤"""
        mock_conn = MagicMock()
        mock_cursor = MagicMock()
        mock_cursor.fetchall.return_value = [{"id": "1", "level": "ERROR"}]
        mock_conn.cursor.return_value = mock_cursor

        with patch("backend.src.shared.core.logs.get_db_connection", return_value=mock_conn):
            from backend.src.shared.core.logs import get_error_logs

            result = get_error_logs(level="ERROR")
            assert len(result) == 1


class TestLogStatisticsWithMock:
    """测试日志统计"""

    def test_statistics_with_api_errors(self):
        """测试有 API 错误的统计"""
        mock_conn = MagicMock()
        mock_cursor = MagicMock()

        # 返回有数据的值
        mock_cursor.fetchone.side_effect = [
            (100, 5),  # api: 100 total, 5 errors
            (50, 2),  # operations: 50 total, 2 failed
            (20,),  # monitor_total
        ]
        mock_cursor.fetchall.side_effect = [
            [("ERROR", 3), ("WARNING", 2)],  # error by level
        ]
        mock_conn.cursor.return_value = mock_cursor

        with patch("backend.src.shared.core.logs.get_db_connection", return_value=mock_conn):
            from backend.src.shared.core.logs import get_log_statistics

            result = get_log_statistics(days=7)
            assert result["api_access"]["total"] == 100
            assert result["api_access"]["errors"] == 5
            assert result["api_access"]["success_rate"] == 95.0
            assert result["errors"]["total"] == 5


class TestCleanOldLogsWithMock:
    """测试日志清理"""

    def test_clean_returns_counts(self):
        """测试清理返回删除数量"""
        mock_conn = MagicMock()
        mock_cursor = MagicMock()
        mock_cursor.rowcount = 10
        mock_conn.cursor.return_value = mock_cursor

        with patch("backend.src.shared.core.logs.get_db_connection", return_value=mock_conn):
            from backend.src.shared.core.logs import clean_old_logs

            result = clean_old_logs(days=30)
            assert "system_monitor" in result
            assert "api_access" in result
            assert "operations" in result
            assert "errors" in result
            assert "total" in result
