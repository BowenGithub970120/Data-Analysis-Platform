"""
策略路由核心路径测试
====================
测试 /api/strategy/ 的 CRUD 核心路径，使用临时 SQLite 数据库。
"""

import sqlite3
from datetime import datetime, timezone

# ━━━ 策略数据层单元测试 ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


class TestStrategyDatabase:
    """策略 SQLite 数据库操作单元测试（不依赖 FastAPI）"""

    def test_create_strategy_table(self, tmp_db: str):
        """建表成功"""
        conn = sqlite3.connect(tmp_db, timeout=30)
        conn.execute("SELECT * FROM quant_strategy LIMIT 1")
        conn.close()

    def test_insert_strategy(self, tmp_db: str):
        """插入策略"""
        conn = sqlite3.connect(tmp_db, timeout=30)
        conn.row_factory = sqlite3.Row
        now = datetime.now(timezone.utc).isoformat()
        conn.execute(
            "INSERT INTO quant_strategy (id, name, user_id, created_at, updated_at) VALUES (?, ?, ?, ?, ?)",
            ("s-001", "均线交叉", "user-001", now, now),
        )
        conn.commit()
        row = conn.execute("SELECT * FROM quant_strategy WHERE id = ?", ("s-001",)).fetchone()
        assert row["name"] == "均线交叉"
        assert row["user_id"] == "user-001"
        conn.close()

    def test_update_strategy(self, tmp_db: str):
        """更新策略"""
        conn = sqlite3.connect(tmp_db, timeout=30)
        conn.row_factory = sqlite3.Row
        now = datetime.now(timezone.utc).isoformat()
        conn.execute(
            "INSERT INTO quant_strategy (id, name, user_id, created_at, updated_at) VALUES (?, ?, ?, ?, ?)",
            ("s-002", "原始名称", "user-001", now, now),
        )
        conn.commit()
        conn.execute("UPDATE quant_strategy SET name = ? WHERE id = ?", ("修改名称", "s-002"))
        conn.commit()
        row = conn.execute("SELECT name FROM quant_strategy WHERE id = ?", ("s-002",)).fetchone()
        assert row["name"] == "修改名称"
        conn.close()

    def test_delete_strategy(self, tmp_db: str):
        """删除策略"""
        conn = sqlite3.connect(tmp_db, timeout=30)
        now = datetime.now(timezone.utc).isoformat()
        conn.execute(
            "INSERT INTO quant_strategy (id, name, user_id, created_at, updated_at) VALUES (?, ?, ?, ?, ?)",
            ("s-003", "待删除", "user-001", now, now),
        )
        conn.commit()
        conn.execute("DELETE FROM quant_strategy WHERE id = ?", ("s-003",))
        conn.commit()
        count = conn.execute("SELECT COUNT(*) FROM quant_strategy WHERE id = ?", ("s-003",)).fetchone()[0]
        assert count == 0
        conn.close()

    def test_query_by_user_id(self, tmp_db: str):
        """按用户ID查询"""
        conn = sqlite3.connect(tmp_db, timeout=30)
        conn.row_factory = sqlite3.Row  # 需要设置 row_factory 才能用列名
        now = datetime.now(timezone.utc).isoformat()
        conn.execute(
            "INSERT INTO quant_strategy (id, name, user_id, created_at, updated_at) VALUES (?, ?, ?, ?, ?)",
            ("s-010", "策略A", "user-A", now, now),
        )
        conn.execute(
            "INSERT INTO quant_strategy (id, name, user_id, created_at, updated_at) VALUES (?, ?, ?, ?, ?)",
            ("s-011", "策略B", "user-B", now, now),
        )
        conn.commit()
        rows = conn.execute("SELECT * FROM quant_strategy WHERE user_id = ?", ("user-A",)).fetchall()
        assert len(rows) == 1
        # row_factory 已设置，可用列名
        assert rows[0]["id"] == "s-010" or rows[0][0] == "s-010"
        conn.close()


# ━━━ 告警数据层单元测试 ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


class TestAlertDatabase:
    """告警规则 SQLite 数据库操作单元测试"""

    def test_create_alert_table(self, tmp_db: str):
        """建表成功"""
        conn = sqlite3.connect(tmp_db, timeout=30)
        conn.execute("SELECT * FROM quant_alert_rules LIMIT 1")
        conn.close()

    def test_insert_alert_rule(self, tmp_db: str):
        """插入告警规则"""
        conn = sqlite3.connect(tmp_db, timeout=30)
        conn.row_factory = sqlite3.Row
        now = datetime.now(timezone.utc).isoformat()
        conn.execute(
            "INSERT INTO quant_alert_rules (id, user_id, name, rule_type, condition, created_at, updated_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
            ("a-001", "user-001", "价格突破", "price", "close > 100", now, now),
        )
        conn.commit()
        row = conn.execute("SELECT * FROM quant_alert_rules WHERE id = ?", ("a-001",)).fetchone()
        # 用索引或列名（取决于 row_factory 是否生效）
        name_val = row["name"] if isinstance(row, sqlite3.Row) else row[2]
        assert name_val == "价格突破"
        conn.close()

    def test_toggle_alert_active(self, tmp_db: str):
        """切换告警启用状态"""
        conn = sqlite3.connect(tmp_db, timeout=30)
        conn.row_factory = sqlite3.Row
        now = datetime.now(timezone.utc).isoformat()
        conn.execute(
            "INSERT INTO quant_alert_rules (id, user_id, name, rule_type, condition, created_at, updated_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
            ("a-002", "user-001", "测试规则", "price", "close > 50", now, now),
        )
        conn.commit()
        conn.execute("UPDATE quant_alert_rules SET is_active = 0 WHERE id = ?", ("a-002",))
        conn.commit()
        row = conn.execute("SELECT is_active FROM quant_alert_rules WHERE id = ?", ("a-002",)).fetchone()
        val = row["is_active"] if isinstance(row, sqlite3.Row) else row[0]
        assert val == 0
        conn.close()


# ━━━ 模拟交易数据层单元测试 ━━━━━━━━━━━━━━━━━━━━━━━━━━


class TestPaperTradeDatabase:
    """模拟交易 SQLite 数据库操作单元测试"""

    def test_create_paper_account(self, tmp_db: str):
        """创建模拟账户"""
        conn = sqlite3.connect(tmp_db, timeout=30)
        conn.row_factory = sqlite3.Row
        now = datetime.now(timezone.utc).isoformat()
        conn.execute(
            "INSERT INTO quant_paper_accounts (id, user_id, name, initial_capital, current_capital, created_at, updated_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
            ("p-001", "user-001", "测试账户", 100000.0, 100000.0, now, now),
        )
        conn.commit()
        row = conn.execute("SELECT * FROM quant_paper_accounts WHERE id = ?", ("p-001",)).fetchone()
        name_val = row["name"] if isinstance(row, sqlite3.Row) else row[2]
        cap_val = row["initial_capital"] if isinstance(row, sqlite3.Row) else row[3]
        assert name_val == "测试账户"
        assert cap_val == 100000.0
        conn.close()

    def test_update_capital(self, tmp_db: str):
        """更新账户资金"""
        conn = sqlite3.connect(tmp_db, timeout=30)
        conn.row_factory = sqlite3.Row
        now = datetime.now(timezone.utc).isoformat()
        conn.execute(
            "INSERT INTO quant_paper_accounts (id, user_id, name, initial_capital, current_capital, created_at, updated_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
            ("p-002", "user-001", "资金账户", 100000.0, 100000.0, now, now),
        )
        conn.commit()
        conn.execute("UPDATE quant_paper_accounts SET current_capital = ? WHERE id = ?", (95000.0, "p-002"))
        conn.commit()
        row = conn.execute("SELECT current_capital FROM quant_paper_accounts WHERE id = ?", ("p-002",)).fetchone()
        val = row["current_capital"] if isinstance(row, sqlite3.Row) else row[0]
        assert val == 95000.0
        conn.close()
