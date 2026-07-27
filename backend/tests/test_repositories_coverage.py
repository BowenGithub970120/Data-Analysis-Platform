"""Repository 层单元测试 — 6 个 Repository 的 CRUD 业务逻辑验证

测试策略：
- DictRepository / BreakEvenRepository / LogsRepository / ProfitRepository:
  使用 @patch mock _db_conn() 返回的 sqlite3 连接，验证 SQL 执行和事务提交
- AlertRepository:
  使用 @patch mock SessionLocal() 返回的 SQLAlchemy Session，验证 ORM 操作
- StrategyRepository:
  直接传入 MagicMock 作为 db Session，验证查询链和方法调用
"""

import json
from unittest.mock import MagicMock, patch

# ── 辅助函数 ────────────────────────────────────────────────────────────────


def _make_mock_sqlite_conn():
    """创建模拟 sqlite3 连接。

    同时支持 conn.execute() 和 conn.cursor() 两种使用模式。
    返回 (conn, cursor) 元组，测试中可按需配置 cursor 的返回值。
    """
    conn = MagicMock()
    cursor = MagicMock()
    conn.execute.return_value = cursor
    conn.cursor.return_value = cursor
    conn.executescript.return_value = None
    return conn, cursor


def _make_mock_sa_session():
    """创建模拟 SQLAlchemy Session（支持链式查询）。

    返回 (session, query_chain) 元组。query_chain 支持
    filter().order_by().offset().limit().all() 链式调用。
    """
    session = MagicMock()
    query_chain = MagicMock()
    session.query.return_value = query_chain
    # 链式调用返回自身
    query_chain.filter.return_value = query_chain
    query_chain.order_by.return_value = query_chain
    query_chain.offset.return_value = query_chain
    query_chain.limit.return_value = query_chain
    return session, query_chain


# ── DictRepository 测试 ──────────────────────────────────────────────────────


class TestDictRepository:
    """DictRepository CRUD 测试 — 字典类型与字典项的数据访问层"""

    @patch("backend.repositories.dict_repository._db_conn")
    def test_init_db_creates_tables(self, mock_db_conn):
        """init_db 应执行建表脚本并提交事务"""
        from backend.repositories.dict_repository import DictRepository

        mock_conn, mock_cursor = _make_mock_sqlite_conn()
        # COUNT(*) = 0 → 走预置数据初始化路径（不触发增量补充的 fetchone 逻辑）
        mock_cursor.fetchone.return_value = [0]
        mock_cursor.fetchall.return_value = []
        mock_db_conn.return_value = mock_conn

        repo = DictRepository()
        repo.init_db()

        mock_conn.executescript.assert_called_once()
        mock_conn.commit.assert_called()
        mock_conn.close.assert_called_once()

    @patch("backend.repositories.dict_repository._db_conn")
    def test_list_dict_types_returns_paginated_results(self, mock_db_conn):
        """list_dict_types 应返回 (列表, 总数) 元组"""
        from backend.repositories.dict_repository import DictRepository

        mock_row = {"id": "t1", "name": "状态", "code": "status", "status": "1"}
        mock_conn, mock_cursor = _make_mock_sqlite_conn()
        mock_cursor.fetchone.return_value = [10]
        mock_cursor.fetchall.return_value = [mock_row]
        mock_db_conn.return_value = mock_conn

        repo = DictRepository()
        result, total = repo.list_dict_types(page=1, page_size=10)

        assert total == 10
        assert len(result) == 1
        assert result[0]["code"] == "status"
        assert mock_conn.execute.call_count >= 2  # COUNT + SELECT
        mock_conn.close.assert_called_once()

    @patch("backend.repositories.dict_repository._db_conn")
    def test_list_dict_types_with_name_filter(self, mock_db_conn):
        """list_dict_types 应将 name 过滤条件加入 SQL"""
        from backend.repositories.dict_repository import DictRepository

        mock_conn, mock_cursor = _make_mock_sqlite_conn()
        mock_cursor.fetchone.return_value = [0]
        mock_cursor.fetchall.return_value = []
        mock_db_conn.return_value = mock_conn

        repo = DictRepository()
        repo.list_dict_types(name="状态", page=1, page_size=10)

        # 验证 SQL 中包含 name LIKE 过滤
        execute_calls = mock_conn.execute.call_args_list
        assert any("name LIKE" in str(c) for c in execute_calls)

    @patch("backend.repositories.dict_repository._db_conn")
    def test_create_dict_type_returns_id(self, mock_db_conn):
        """create_dict_type 应执行 INSERT 并返回新 ID"""
        from backend.repositories.dict_repository import DictRepository

        mock_conn, _ = _make_mock_sqlite_conn()
        mock_db_conn.return_value = mock_conn

        repo = DictRepository()
        result = repo.create_dict_type({"name": "测试", "code": "test"})

        assert isinstance(result, str)
        assert len(result) > 0
        sql_arg = mock_conn.execute.call_args[0][0]
        assert "INSERT INTO dict_types" in sql_arg
        mock_conn.commit.assert_called_once()
        mock_conn.close.assert_called_once()

    @patch("backend.repositories.dict_repository._db_conn")
    def test_update_dict_type_executes_update(self, mock_db_conn):
        """update_dict_type 应执行 UPDATE 并提交"""
        from backend.repositories.dict_repository import DictRepository

        mock_conn, _ = _make_mock_sqlite_conn()
        mock_db_conn.return_value = mock_conn

        repo = DictRepository()
        repo.update_dict_type("type_123", {"name": "更新", "code": "updated", "status": "1"})

        sql_arg = mock_conn.execute.call_args[0][0]
        assert "UPDATE dict_types SET" in sql_arg
        assert "WHERE id=?" in sql_arg
        mock_conn.commit.assert_called_once()

    @patch("backend.repositories.dict_repository._db_conn")
    def test_delete_dict_type_executes_delete(self, mock_db_conn):
        """delete_dict_type 应执行 DELETE 并提交"""
        from backend.repositories.dict_repository import DictRepository

        mock_conn, _ = _make_mock_sqlite_conn()
        mock_db_conn.return_value = mock_conn

        repo = DictRepository()
        repo.delete_dict_type("type_123")

        sql_arg = mock_conn.execute.call_args[0][0]
        assert "DELETE FROM dict_types WHERE id=?" in sql_arg
        mock_conn.commit.assert_called_once()

    @patch("backend.repositories.dict_repository._db_conn")
    def test_create_dict_item_returns_id(self, mock_db_conn):
        """create_dict_item 应执行 INSERT 并返回新 ID"""
        from backend.repositories.dict_repository import DictRepository

        mock_conn, _ = _make_mock_sqlite_conn()
        mock_db_conn.return_value = mock_conn

        repo = DictRepository()
        result = repo.create_dict_item({"type_id": "t1", "label": "测试", "value": "test"})

        assert isinstance(result, str)
        sql_arg = mock_conn.execute.call_args[0][0]
        assert "INSERT INTO dict_items" in sql_arg
        mock_conn.commit.assert_called_once()

    @patch("backend.repositories.dict_repository._db_conn")
    def test_batch_delete_dict_items_returns_count(self, mock_db_conn):
        """batch_delete_dict_items 应返回删除行数"""
        from backend.repositories.dict_repository import DictRepository

        mock_conn, mock_cursor = _make_mock_sqlite_conn()
        mock_cursor.rowcount = 3
        mock_db_conn.return_value = mock_conn

        repo = DictRepository()
        result = repo.batch_delete_dict_items(["id1", "id2", "id3"])

        assert result == 3
        sql_arg = mock_conn.execute.call_args[0][0]
        assert "DELETE FROM dict_items WHERE id IN" in sql_arg
        mock_conn.commit.assert_called_once()

    def test_batch_delete_dict_items_empty_returns_zero(self):
        """batch_delete_dict_items 空列表应返回 0 且不访问数据库"""
        from backend.repositories.dict_repository import DictRepository

        repo = DictRepository()
        result = repo.batch_delete_dict_items([])
        assert result == 0


# ── AlertRepository 测试 ─────────────────────────────────────────────────────


class TestAlertRepository:
    """AlertRepository CRUD 测试 — 告警规则与历史事件的数据访问层"""

    @patch("backend.repositories.alert_repository.SessionLocal")
    def test_list_rules_returns_normalized_list(self, mock_session_local):
        """list_rules 应返回规范化后的规则字典列表"""
        from backend.repositories.alert_repository import AlertRepository

        mock_db = MagicMock()
        mock_session_local.return_value.__enter__.return_value = mock_db

        mock_rule = MagicMock()
        mock_rule.id = "rule-1"
        mock_rule.name = "价格告警"
        mock_rule.condition = '{"metric": "price", "operator": ">", "threshold": 100}'
        mock_rule.rule_type = "price"
        mock_rule.is_active = 1
        mock_rule.created_at = "2024-01-01T00:00:00Z"
        mock_rule.updated_at = "2024-01-01T00:00:00Z"
        mock_rule.trigger_count = 5
        mock_rule.last_triggered = "2024-01-02T00:00:00Z"

        mock_db.query.return_value.filter.return_value.order_by.return_value.all.return_value = [mock_rule]

        repo = AlertRepository()
        result = repo.list_rules("user-1")

        assert len(result) == 1
        assert result[0]["id"] == "rule-1"
        assert result[0]["name"] == "价格告警"
        assert result[0]["metric"] == "price"
        assert result[0]["threshold"] == 100.0
        assert result[0]["enabled"] is True
        assert result[0]["trigger_count"] == 5
        mock_db.query.assert_called_once()

    @patch("backend.repositories.alert_repository.SessionLocal")
    def test_get_rule_returns_rule_when_found(self, mock_session_local):
        """get_rule 应返回 ORM 对象"""
        from backend.repositories.alert_repository import AlertRepository

        mock_db = MagicMock()
        mock_session_local.return_value.__enter__.return_value = mock_db

        mock_rule = MagicMock()
        mock_rule.id = "rule-1"
        mock_db.query.return_value.filter.return_value.first.return_value = mock_rule

        repo = AlertRepository()
        result = repo.get_rule("rule-1", "user-1")

        assert result is mock_rule
        mock_db.query.assert_called_once()

    @patch("backend.repositories.alert_repository.SessionLocal")
    def test_get_rule_returns_none_when_not_found(self, mock_session_local):
        """get_rule 未找到时应返回 None"""
        from backend.repositories.alert_repository import AlertRepository

        mock_db = MagicMock()
        mock_session_local.return_value.__enter__.return_value = mock_db
        mock_db.query.return_value.filter.return_value.first.return_value = None

        repo = AlertRepository()
        result = repo.get_rule("nonexistent", "user-1")

        assert result is None

    @patch("backend.repositories.alert_repository.SessionLocal")
    def test_create_rule_persists_and_returns_dict(self, mock_session_local):
        """create_rule 应调用 add/commit/refresh 并返回规范化字典"""
        from backend.repositories.alert_repository import AlertRepository

        mock_db = MagicMock()
        mock_session_local.return_value.__enter__.return_value = mock_db

        mock_data = MagicMock()
        mock_data.name = "测试规则"
        mock_data.metric = "price"
        mock_data.operator = ">"
        mock_data.threshold = 50.0
        mock_data.frequency = "realtime"
        mock_data.channels = ["email"]
        mock_data.channel_config = {}
        mock_data.description = "测试"
        mock_data.enabled = True

        repo = AlertRepository()
        result = repo.create_rule("user-1", mock_data)

        assert isinstance(result, dict)
        assert result["name"] == "测试规则"
        assert result["metric"] == "price"
        assert result["threshold"] == 50.0
        assert result["enabled"] is True
        mock_db.add.assert_called_once()
        mock_db.commit.assert_called_once()
        mock_db.refresh.assert_called_once()

    @patch("backend.repositories.alert_repository.SessionLocal")
    def test_delete_rule_returns_true_when_found(self, mock_session_local):
        """delete_rule 找到规则时应调用 delete 并返回 True"""
        from backend.repositories.alert_repository import AlertRepository

        mock_db = MagicMock()
        mock_session_local.return_value.__enter__.return_value = mock_db

        mock_rule = MagicMock()
        mock_db.query.return_value.filter.return_value.first.return_value = mock_rule

        repo = AlertRepository()
        result = repo.delete_rule("rule-1", "user-1")

        assert result is True
        mock_db.delete.assert_called_once_with(mock_rule)
        mock_db.commit.assert_called_once()

    @patch("backend.repositories.alert_repository.SessionLocal")
    def test_delete_rule_returns_false_when_not_found(self, mock_session_local):
        """delete_rule 未找到规则时应返回 False"""
        from backend.repositories.alert_repository import AlertRepository

        mock_db = MagicMock()
        mock_session_local.return_value.__enter__.return_value = mock_db
        mock_db.query.return_value.filter.return_value.first.return_value = None

        repo = AlertRepository()
        result = repo.delete_rule("nonexistent", "user-1")

        assert result is False
        mock_db.delete.assert_not_called()

    @patch("backend.repositories.alert_repository.SessionLocal")
    def test_toggle_rule_flips_is_active(self, mock_session_local):
        """toggle_rule 应翻转 is_active 并提交"""
        from backend.repositories.alert_repository import AlertRepository

        mock_db = MagicMock()
        mock_session_local.return_value.__enter__.return_value = mock_db

        mock_rule = MagicMock()
        mock_rule.is_active = 1
        mock_db.query.return_value.filter.return_value.first.return_value = mock_rule

        repo = AlertRepository()
        result = repo.toggle_rule("rule-1", "user-1")

        assert result is mock_rule
        assert mock_rule.is_active == 0  # 1 → 0
        mock_db.commit.assert_called_once()

    @patch("backend.repositories.alert_repository.SessionLocal")
    def test_get_channel_settings_returns_defaults_when_no_row(self, mock_session_local):
        """get_channel_settings 无配置时应返回默认值"""
        from backend.repositories.alert_repository import AlertRepository

        mock_db = MagicMock()
        mock_session_local.return_value.__enter__.return_value = mock_db
        mock_db.get.return_value = None

        repo = AlertRepository()
        result = repo.get_channel_settings()

        assert result["smtp_host"] == "smtp.qq.com"
        assert result["smtp_port"] == 587
        assert result["smtp_pass_set"] is False
        assert "wechat_webhook" in result
        assert "sms_api_url" in result


# ── BreakEvenRepository 测试 ─────────────────────────────────────────────────


class TestBreakEvenRepository:
    """BreakEvenRepository CRUD 测试 — 盈亏平衡方案的数据访问层"""

    @patch("backend.repositories.break_even_repository._db_conn")
    def test_init_db_creates_table(self, mock_db_conn):
        """init_db 应执行 CREATE TABLE 并提交"""
        from backend.repositories.break_even_repository import BreakEvenRepository

        mock_conn, mock_cursor = _make_mock_sqlite_conn()
        mock_db_conn.return_value = mock_conn

        repo = BreakEvenRepository()
        repo.init_db()

        # BreakEven 使用 cursor.execute 模式
        assert mock_cursor.execute.call_count >= 1
        sql_args = [str(c[0][0]) for c in mock_cursor.execute.call_args_list]
        assert any("CREATE TABLE IF NOT EXISTS break_even_scenarios" in s for s in sql_args)
        mock_conn.commit.assert_called_once()
        mock_conn.close.assert_called_once()

    @patch("backend.repositories.break_even_repository._db_conn")
    def test_list_scenarios_returns_list(self, mock_db_conn):
        """list_scenarios 应返回方案字典列表"""
        from backend.repositories.break_even_repository import BreakEvenRepository

        mock_row = {
            "id": "s1",
            "name": "方案A",
            "description": "测试",
            "user_id": "u1",
            "advance_payment_days": 270,
            "final_payment_days": 180,
            "tax_days": 160,
            "storage_days": 180,
            "customs_storage_profit": 0,
            "dividend_ratio": 0.3,
            "joint_venture_rate": 0.045,
            "entrusted_rate": 0.035,
            "joint_margin_ratio": 0.1,
            "entrusted_margin_ratio": 0.2,
            "supplier_advance_ratio": 0.6,
            "tax_rate": 0.2208,
            "unit_price": 50000,
            "quantity": 28,
            "storage_unit_cost": 2.1,
            "customs_fee": 5500,
            "other_fees": 0,
            "daily_interest_rate": 0.000164,
            "calculated_results": json.dumps({"profit": 1000}),
            "created_at": "2024-01-01",
            "updated_at": "2024-01-01",
        }
        mock_conn, mock_cursor = _make_mock_sqlite_conn()
        mock_cursor.fetchall.return_value = [mock_row]
        mock_db_conn.return_value = mock_conn

        repo = BreakEvenRepository()
        result = repo.list_scenarios("u1")

        assert len(result) == 1
        assert result[0]["name"] == "方案A"
        assert result[0]["calculated_results"]["profit"] == 1000
        sql_arg = mock_cursor.execute.call_args[0][0]
        assert "WHERE user_id = ?" in sql_arg
        mock_conn.close.assert_called_once()

    @patch("backend.repositories.break_even_repository._db_conn")
    def test_get_scenario_returns_none_when_not_found(self, mock_db_conn):
        """get_scenario 未找到时应返回 None"""
        from backend.repositories.break_even_repository import BreakEvenRepository

        mock_conn, mock_cursor = _make_mock_sqlite_conn()
        mock_cursor.fetchone.return_value = None
        mock_db_conn.return_value = mock_conn

        repo = BreakEvenRepository()
        result = repo.get_scenario("nonexistent", "u1")

        assert result is None

    @patch("backend.repositories.break_even_repository._db_conn")
    def test_create_scenario_inserts_and_returns_dict(self, mock_db_conn):
        """create_scenario 应执行 INSERT 并返回方案字典"""
        from backend.repositories.break_even_repository import BreakEvenRepository

        mock_conn, mock_cursor = _make_mock_sqlite_conn()
        # create_scenario 使用 cursor = conn.cursor() 模式，然后 cursor.execute()
        # get_scenario 回读时也使用 cursor.execute() + cursor.fetchone()
        mock_row = {
            "id": "s1",
            "name": "新方案",
            "description": "",
            "user_id": "u1",
            "advance_payment_days": 270,
            "final_payment_days": 180,
            "tax_days": 160,
            "storage_days": 180,
            "customs_storage_profit": 0,
            "dividend_ratio": 0.3,
            "joint_venture_rate": 0.045,
            "entrusted_rate": 0.035,
            "joint_margin_ratio": 0.1,
            "entrusted_margin_ratio": 0.2,
            "supplier_advance_ratio": 0.6,
            "tax_rate": 0.2208,
            "unit_price": 50000,
            "quantity": 28,
            "storage_unit_cost": 2.1,
            "customs_fee": 5500,
            "other_fees": 0,
            "daily_interest_rate": 0.000164,
            "calculated_results": json.dumps({"profit": 500}),
            "created_at": "2024-01-01",
            "updated_at": "2024-01-01",
        }
        # get_scenario 回读时 fetchone 返回 mock_row
        mock_cursor.fetchone.return_value = mock_row
        mock_db_conn.return_value = mock_conn

        repo = BreakEvenRepository()
        result = repo.create_scenario("u1", {"name": "新方案", "description": ""}, {"profit": 500})

        assert result is not None
        assert result["name"] == "新方案"
        # create_scenario 使用 cursor.execute() 而非 conn.execute()
        # 第一次 cursor.execute 是 INSERT，第二次是 SELECT (get_scenario 回读)
        insert_sql = str(mock_cursor.execute.call_args_list[0][0][0])
        assert "INSERT INTO break_even_scenarios" in insert_sql

    @patch("backend.repositories.break_even_repository._db_conn")
    def test_delete_scenario_returns_true_when_found(self, mock_db_conn):
        """delete_scenario 找到方案时应返回 True"""
        from backend.repositories.break_even_repository import BreakEvenRepository

        mock_conn, mock_cursor = _make_mock_sqlite_conn()
        mock_cursor.rowcount = 1
        mock_db_conn.return_value = mock_conn

        repo = BreakEvenRepository()
        result = repo.delete_scenario("s1", "u1")

        assert result is True
        mock_conn.commit.assert_called_once()

    @patch("backend.repositories.break_even_repository._db_conn")
    def test_delete_scenario_returns_false_when_not_found(self, mock_db_conn):
        """delete_scenario 未找到方案时应返回 False"""
        from backend.repositories.break_even_repository import BreakEvenRepository

        mock_conn, mock_cursor = _make_mock_sqlite_conn()
        mock_cursor.rowcount = 0
        mock_db_conn.return_value = mock_conn

        repo = BreakEvenRepository()
        result = repo.delete_scenario("nonexistent", "u1")

        assert result is False


# ── LogsRepository 测试 ──────────────────────────────────────────────────────


class TestLogsRepository:
    """LogsRepository CRUD 测试 — 操作日志/系统日志/登录日志的数据访问层"""

    @patch("backend.repositories.logs_repository._db_conn")
    def test_init_db_creates_tables(self, mock_db_conn):
        """init_db 应执行建表脚本并提交"""
        from backend.repositories.logs_repository import LogsRepository

        mock_conn, _ = _make_mock_sqlite_conn()
        mock_db_conn.return_value = mock_conn

        repo = LogsRepository()
        repo.init_db()

        mock_conn.executescript.assert_called_once()
        mock_conn.commit.assert_called()
        mock_conn.close.assert_called_once()

    @patch("backend.repositories.logs_repository._db_conn")
    def test_list_operation_logs_returns_paginated(self, mock_db_conn):
        """list_operation_logs 应返回 (列表, 总数) 元组"""
        from backend.repositories.logs_repository import LogsRepository

        mock_row = {
            "id": "log-1",
            "user_email": "test@test.com",
            "user_name": "测试",
            "operation_module": "user",
            "operation_type": "create",
            "operation_desc": "创建用户",
            "created_at": "2024-01-01",
        }
        mock_conn, mock_cursor = _make_mock_sqlite_conn()
        mock_cursor.fetchone.return_value = [5]
        mock_cursor.fetchall.return_value = [mock_row]
        mock_db_conn.return_value = mock_conn

        repo = LogsRepository()
        result, total = repo.list_operation_logs(page=1, page_size=20)

        assert total == 5
        assert len(result) == 1
        assert result[0]["module"] == "user"  # operation_module → module 别名
        assert mock_conn.execute.call_count >= 2

    @patch("backend.repositories.logs_repository._db_conn")
    def test_create_operation_log_returns_id(self, mock_db_conn):
        """create_operation_log 应执行 INSERT 并返回日志 ID"""
        from backend.repositories.logs_repository import LogsRepository

        mock_conn, _ = _make_mock_sqlite_conn()
        mock_db_conn.return_value = mock_conn

        repo = LogsRepository()
        result = repo.create_operation_log(
            {
                "user_email": "test@test.com",
                "user_name": "测试",
                "module": "user",
                "operation_type": "create",
                "operation_desc": "创建用户",
            }
        )

        assert isinstance(result, str)
        assert len(result) > 0
        sql_arg = mock_conn.execute.call_args[0][0]
        assert "INSERT INTO operation_logs" in sql_arg
        mock_conn.commit.assert_called_once()

    @patch("backend.repositories.logs_repository._db_conn")
    def test_create_operation_log_compatible_field_names(self, mock_db_conn):
        """create_operation_log 应兼容 module / operation_module 两种字段名"""
        from backend.repositories.logs_repository import LogsRepository

        mock_conn, _ = _make_mock_sqlite_conn()
        mock_db_conn.return_value = mock_conn

        repo = LogsRepository()
        repo.create_operation_log({"module": "user", "operation_type": "query"})

        # 验证 params 中 operation_module 列接收了 "user"
        params = mock_conn.execute.call_args[0][1]
        # SQL 列顺序: id, user_email, user_name, operation_module, ...
        # params[3] 是 operation_module 的值 (第4个占位符)
        assert params[3] == "user"

    @patch("backend.repositories.logs_repository._db_conn")
    def test_create_system_log_returns_id(self, mock_db_conn):
        """create_system_log 应执行 INSERT 并返回日志 ID"""
        from backend.repositories.logs_repository import LogsRepository

        mock_conn, _ = _make_mock_sqlite_conn()
        mock_db_conn.return_value = mock_conn

        repo = LogsRepository()
        result = repo.create_system_log(
            {
                "log_level": "ERROR",
                "log_type": "system",
                "module": "auth",
                "message": "登录失败",
            }
        )

        assert isinstance(result, str)
        sql_arg = mock_conn.execute.call_args[0][0]
        assert "INSERT INTO system_logs" in sql_arg
        mock_conn.commit.assert_called_once()

    @patch("backend.repositories.logs_repository._db_conn")
    def test_create_login_log_hashes_email(self, mock_db_conn):
        """create_login_log 应对邮箱做 SHA-256 哈希后存储"""
        from backend.repositories.logs_repository import LogsRepository, _hash_email

        mock_conn, _ = _make_mock_sqlite_conn()
        mock_db_conn.return_value = mock_conn

        plain_email = "Test@Example.com"
        repo = LogsRepository()
        repo.create_login_log({"user_email": plain_email, "login_status": "success"})

        params = mock_conn.execute.call_args[0][1]
        stored_email_hash = params[1]  # 第2个参数是 user_email
        # 验证存储的是哈希值，不是明文
        assert stored_email_hash != plain_email
        assert stored_email_hash == _hash_email(plain_email)
        assert len(stored_email_hash) == 64  # SHA-256 hex 长度

    @patch("backend.repositories.logs_repository._db_conn")
    def test_list_login_logs_hashes_email_for_query(self, mock_db_conn):
        """list_login_logs 应对查询参数中的邮箱做哈希匹配"""
        from backend.repositories.logs_repository import LogsRepository, _hash_email

        mock_conn, mock_cursor = _make_mock_sqlite_conn()
        mock_cursor.fetchone.return_value = [0]
        mock_cursor.fetchall.return_value = []
        mock_db_conn.return_value = mock_conn

        plain_email = "query@test.com"
        repo = LogsRepository()
        repo.list_login_logs(user_email=plain_email)

        # 验证查询参数中邮箱被哈希
        count_call = mock_conn.execute.call_args_list[0]
        params = count_call[0][1]
        assert params[0] == _hash_email(plain_email)


# ── ProfitRepository 测试 ────────────────────────────────────────────────────


class TestProfitRepository:
    """ProfitRepository CRUD 测试 — 利润分析业务记录与草稿的数据访问层"""

    @patch("backend.repositories.profit_repository._db_conn")
    def test_init_db_creates_tables(self, mock_db_conn):
        """init_db 应执行建表脚本并提交"""
        from backend.repositories.profit_repository import ProfitRepository

        mock_conn, _ = _make_mock_sqlite_conn()
        mock_db_conn.return_value = mock_conn

        repo = ProfitRepository()
        repo.init_db()

        mock_conn.executescript.assert_called_once()
        mock_conn.commit.assert_called_once()
        mock_conn.close.assert_called_once()

    @patch("backend.repositories.profit_repository._db_conn")
    def test_list_records_returns_paginated(self, mock_db_conn):
        """list_records 应返回 (列表, 总数) 元组"""
        from backend.repositories.profit_repository import ProfitRepository

        mock_row = {
            "id": 1,
            "user_id": "u1",
            "user_email": "test@test.com",
            "user_name": "测试",
            "business_data": json.dumps({"revenue": 10000}),
            "create_time": "2024-01-01",
            "update_time": "2024-01-01",
        }
        mock_conn, mock_cursor = _make_mock_sqlite_conn()
        mock_cursor.fetchone.return_value = [3]
        mock_cursor.fetchall.return_value = [mock_row]
        mock_db_conn.return_value = mock_conn

        repo = ProfitRepository()
        result, total = repo.list_records("u1", is_admin=False, page=1, page_size=20)

        assert total == 3
        assert len(result) == 1
        assert result[0]["businessData"]["revenue"] == 10000
        assert result[0]["userName"] == "测试"

    @patch("backend.repositories.profit_repository._db_conn")
    def test_list_records_admin_sees_all(self, mock_db_conn):
        """list_records 管理员不应被 user_id 过滤"""
        from backend.repositories.profit_repository import ProfitRepository

        mock_conn, mock_cursor = _make_mock_sqlite_conn()
        mock_cursor.fetchone.return_value = [0]
        mock_cursor.fetchall.return_value = []
        mock_db_conn.return_value = mock_conn

        repo = ProfitRepository()
        repo.list_records("u1", is_admin=True, page=1, page_size=20)

        # 验证 SQL 中不包含 user_id 过滤（管理员模式）
        count_sql = str(mock_conn.execute.call_args_list[0][0][0])
        assert "user_id" not in count_sql

    @patch("backend.repositories.profit_repository._db_conn")
    def test_get_record_returns_dict_or_none(self, mock_db_conn):
        """get_record 存在时返回 dict，不存在时返回 None"""
        from backend.repositories.profit_repository import ProfitRepository

        # 测试不存在
        mock_conn, mock_cursor = _make_mock_sqlite_conn()
        mock_cursor.fetchone.return_value = None
        mock_db_conn.return_value = mock_conn

        repo = ProfitRepository()
        assert repo.get_record(999) is None

    @patch("backend.repositories.profit_repository._db_conn")
    def test_create_record_returns_id(self, mock_db_conn):
        """create_record 应执行 INSERT 并返回新记录 ID"""
        from backend.repositories.profit_repository import ProfitRepository

        mock_conn, mock_cursor = _make_mock_sqlite_conn()
        mock_cursor.lastrowid = 42
        mock_db_conn.return_value = mock_conn

        repo = ProfitRepository()
        result = repo.create_record("u1", "test@test.com", "测试", {"revenue": 5000})

        assert result == 42
        sql_arg = mock_conn.execute.call_args[0][0]
        assert "INSERT INTO profit_business" in sql_arg
        mock_conn.commit.assert_called_once()

    @patch("backend.repositories.profit_repository._db_conn")
    def test_update_record_executes_update(self, mock_db_conn):
        """update_record 应执行 UPDATE 并提交"""
        from backend.repositories.profit_repository import ProfitRepository

        mock_conn, _ = _make_mock_sqlite_conn()
        mock_db_conn.return_value = mock_conn

        repo = ProfitRepository()
        result = repo.update_record(1, {"revenue": 8000})

        assert result is True
        sql_arg = mock_conn.execute.call_args[0][0]
        assert "UPDATE profit_business SET business_data=?" in sql_arg
        mock_conn.commit.assert_called_once()

    @patch("backend.repositories.profit_repository._db_conn")
    def test_delete_record_executes_delete(self, mock_db_conn):
        """delete_record 应执行 DELETE 并提交"""
        from backend.repositories.profit_repository import ProfitRepository

        mock_conn, _ = _make_mock_sqlite_conn()
        mock_db_conn.return_value = mock_conn

        repo = ProfitRepository()
        result = repo.delete_record(1)

        assert result is True
        sql_arg = mock_conn.execute.call_args[0][0]
        assert "DELETE FROM profit_business WHERE id=?" in sql_arg
        mock_conn.commit.assert_called_once()

    @patch("backend.repositories.profit_repository._db_conn")
    def test_save_draft_inserts_new(self, mock_db_conn):
        """save_draft 无已有草稿时应执行 INSERT"""
        from backend.repositories.profit_repository import ProfitRepository

        mock_conn, mock_cursor = _make_mock_sqlite_conn()
        # 第一次 execute (SELECT) 返回 None → 走 INSERT 路径
        mock_cursor.fetchone.return_value = None
        mock_db_conn.return_value = mock_conn

        repo = ProfitRepository()
        repo.save_draft("u1", "test@test.com", {"step1": "data"}, 1)

        # 验证执行了两次 execute: SELECT + INSERT
        assert mock_conn.execute.call_count == 2
        insert_sql = str(mock_conn.execute.call_args_list[1][0][0])
        assert "INSERT INTO profit_drafts" in insert_sql
        mock_conn.commit.assert_called_once()

    @patch("backend.repositories.profit_repository._db_conn")
    def test_save_draft_updates_existing(self, mock_db_conn):
        """save_draft 已有草稿时应执行 UPDATE"""
        from backend.repositories.profit_repository import ProfitRepository

        mock_conn, mock_cursor = _make_mock_sqlite_conn()
        # 第一次 execute (SELECT) 返回已有记录 → 走 UPDATE 路径
        mock_cursor.fetchone.return_value = [1]  # existing id
        mock_db_conn.return_value = mock_conn

        repo = ProfitRepository()
        repo.save_draft("u1", "test@test.com", {"step2": "data"}, 2)

        # 验证执行了两次 execute: SELECT + UPDATE
        assert mock_conn.execute.call_count == 2
        update_sql = str(mock_conn.execute.call_args_list[1][0][0])
        assert "UPDATE profit_drafts" in update_sql
        mock_conn.commit.assert_called_once()


# ── StrategyRepository 测试 ──────────────────────────────────────────────────


class TestStrategyRepository:
    """StrategyRepository CRUD 测试 — 策略管理的数据访问层（SQLAlchemy ORM）"""

    def test_get_by_id_queries_with_filter(self):
        """get_by_id 应通过 id + user_id 过滤查询"""
        from backend.repositories.strategy_repository import StrategyRepository

        mock_db, query_chain = _make_mock_sa_session()
        mock_strategy = MagicMock()
        mock_strategy.id = "s1"
        query_chain.first.return_value = mock_strategy

        repo = StrategyRepository()
        result = repo.get_by_id(mock_db, "s1", "u1")

        assert result is mock_strategy
        mock_db.query.assert_called_once()
        query_chain.filter.assert_called()
        query_chain.first.assert_called_once()

    def test_list_strategies_returns_tuple(self):
        """list_strategies 应返回 (策略列表, 总数) 元组"""
        from backend.repositories.strategy_repository import StrategyRepository

        mock_db, query_chain = _make_mock_sa_session()
        mock_strategy = MagicMock()
        query_chain.count.return_value = 2
        query_chain.all.return_value = [mock_strategy, mock_strategy]

        repo = StrategyRepository()
        result, total = repo.list_strategies(mock_db, "u1", status="draft", limit=10, offset=0)

        assert total == 2
        assert len(result) == 2
        mock_db.query.assert_called_once()
        # status 过滤应触发 filter 调用
        assert query_chain.filter.call_count >= 2  # user_id filter + status filter

    def test_create_strategy_adds_and_flushes(self):
        """create_strategy 应调用 db.add 和 db.flush"""
        from backend.repositories.strategy_repository import StrategyRepository

        mock_db, _ = _make_mock_sa_session()

        repo = StrategyRepository()
        result = repo.create_strategy(
            mock_db,
            "u1",
            "均线策略",
            description="测试",
            code="ma_cross",
            params={"fast": 5, "slow": 20},
            asset_class="stock",
        )

        assert result.name == "均线策略"
        assert result.user_id == "u1"
        assert result.status == "draft"
        assert result.asset_class == "stock"
        mock_db.add.assert_called_once()
        mock_db.flush.assert_called_once()

    def test_update_strategy_updates_fields(self):
        """update_strategy 应更新指定字段"""
        from backend.repositories.strategy_repository import StrategyRepository

        mock_db, _ = _make_mock_sa_session()
        mock_strategy = MagicMock()
        mock_strategy.name = "旧名称"
        mock_strategy.status = "draft"

        repo = StrategyRepository()
        result = repo.update_strategy(
            mock_db,
            mock_strategy,
            name="新名称",
            status="active",
        )

        assert result is mock_strategy
        assert mock_strategy.name == "新名称"
        assert mock_strategy.status == "active"
        # updated_at 应被设置
        assert mock_strategy.updated_at is not None

    def test_update_strategy_ignores_none_values(self):
        """update_strategy 应忽略 None 值不更新"""
        from backend.repositories.strategy_repository import StrategyRepository

        mock_db, _ = _make_mock_sa_session()
        mock_strategy = MagicMock()
        mock_strategy.name = "保持不变"

        repo = StrategyRepository()
        repo.update_strategy(mock_db, mock_strategy, name=None, description="新描述")

        # name=None 时不应更新
        assert mock_strategy.name == "保持不变"
        assert mock_strategy.description == "新描述"

    def test_hard_delete_strategy_deletes_versions_and_strategy(self):
        """hard_delete_strategy 应删除所有版本和策略本身"""
        from backend.repositories.strategy_repository import StrategyRepository

        mock_db, query_chain = _make_mock_sa_session()
        mock_strategy = MagicMock()
        mock_strategy.id = "s1"

        repo = StrategyRepository()
        repo.hard_delete_strategy(mock_db, mock_strategy)

        # 应查询 StrategyVersion 并删除
        mock_db.query.assert_called_once()
        query_chain.filter.assert_called()
        query_chain.delete.assert_called_once()
        # 应删除策略本身
        mock_db.delete.assert_called_once_with(mock_strategy)

    def test_serialize_returns_dict(self):
        """serialize 应返回包含所有字段的字典"""
        from backend.repositories.strategy_repository import StrategyRepository

        mock_strategy = MagicMock()
        mock_strategy.id = "s1"
        mock_strategy.user_id = "u1"
        mock_strategy.name = "测试策略"
        mock_strategy.description = "描述"
        mock_strategy.code = "code"
        mock_strategy.params = '{"param": 1}'
        mock_strategy.asset_class = "stock"
        mock_strategy.status = "draft"
        mock_strategy.tags = '["tag1"]'
        mock_strategy.template_id = None
        mock_strategy.latest_evaluation = None
        mock_strategy.score = None
        mock_strategy.created_at = "2024-01-01"
        mock_strategy.updated_at = "2024-01-01"

        repo = StrategyRepository()
        result = repo.serialize(mock_strategy)

        assert isinstance(result, dict)
        assert result["id"] == "s1"
        assert result["name"] == "测试策略"
        assert result["params"] == {"param": 1}
        assert result["tags"] == ["tag1"]
        assert result["asset_class"] == "stock"
        assert result["status"] == "draft"

    def test_normalize_asset_class_converts_future_to_futures(self):
        """_normalize_asset_class 应将 'future' 转换为 'futures'"""
        from backend.repositories.strategy_repository import _normalize_asset_class

        assert _normalize_asset_class("future") == "futures"
        assert _normalize_asset_class("option") == "options"
        assert _normalize_asset_class("stock") == "stock"
        assert _normalize_asset_class(None) == "stock"
        assert _normalize_asset_class("") == "stock"
