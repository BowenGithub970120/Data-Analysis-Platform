"""回归测试：get_last_date 加固契约（Test D）。

覆盖科迪（code-reviewer）对
backend/src/apps/crawler/cattle_global/infrastructure/shared/incremental_utils.py:77
的加固内容：

1. 缺失列不再返回字面量 —— 列不存在时返回 None（而非 'date' 等字面量污染下游）。
2. 正常列返回 MAX(date_col)。
3. 表名/列名仍走 _is_safe_identifier 白名单，注入被拦截返回 None。
4. 表不存在 / 空表返回 None。
5. 缺失列与注入场景产生 logger.warning。

用临时文件型 SQLite 库构造测试表，互不污染。
"""

import logging
import sqlite3

import pytest

from backend.src.apps.crawler.cattle_global.infrastructure.shared.incremental_utils import (
    get_last_date,
)
from backend.src.apps.crawler.cattle_global.infrastructure.shared.incremental_utils import (
    logger as _module_logger,
)

MODULE_NAME = _module_logger.name


@pytest.fixture
def conn(tmp_path):
    """基于临时文件的 SQLite 连接，测试间互不污染。"""
    db = sqlite3.connect(str(tmp_path / "guard.db"))
    yield db
    db.close()


def _create_table(db: sqlite3.Connection, name: str, columns: str) -> None:
    db.execute(f"CREATE TABLE {name} ({columns})")


# ── 用例 1：缺失列不能返回字面量（关键回归）────────────────────────────────────
def test_missing_column_returns_none_not_literal(conn, caplog):
    _create_table(conn, "t_missing", "id INTEGER, result_date TEXT")
    conn.commit()

    with caplog.at_level(logging.WARNING, logger=MODULE_NAME):
        result = get_last_date(conn, "t_missing", "date")

    assert result is None
    # 关键断言：绝不能把缺失的列名当字符串字面量返回
    assert result != "date"
    assert any("not found" in r.message for r in caplog.records), "缺失列应记录 warning 日志"


# ── 用例 2：正常列返回 MAX ──────────────────────────────────────────────────
def test_normal_column_returns_max(conn):
    _create_table(conn, "t_normal", "id INTEGER, result_date TEXT")
    conn.executemany(
        "INSERT INTO t_normal (id, result_date) VALUES (?, ?)",
        [(1, "2024-01-01"), (2, "2024-06-15"), (3, "2023-12-31")],
    )
    conn.commit()

    result = get_last_date(conn, "t_normal", "result_date")

    assert result == "2024-06-15"


# ── 用例 3：注入被 _is_safe_identifier 拦截，返回 None ─────────────────────────
def test_injection_blocked_returns_none(conn, caplog):
    _create_table(conn, "t_inject", "id INTEGER, date TEXT")
    conn.commit()

    with caplog.at_level(logging.WARNING, logger=MODULE_NAME):
        result = get_last_date(conn, "t_inject", 'date"; DROP TABLE t_inject--')

    assert result is None
    assert any("unsafe" in r.message.lower() for r in caplog.records), "注入列名应记录 unsafe warning 日志"


# ── 用例 4：表不存在返回 None ────────────────────────────────────────────────
def test_table_not_found_returns_none(conn):
    result = get_last_date(conn, "no_such_table", "date")
    assert result is None


# ── 用例 5：空表返回 None ───────────────────────────────────────────────────
def test_empty_table_returns_none(conn):
    _create_table(conn, "t_empty", "id INTEGER, result_date TEXT")
    conn.commit()

    result = get_last_date(conn, "t_empty", "result_date")
    assert result is None


# ── 用例 6（可选）：带 where_clause 的正常列返回正确 MAX ───────────────────────
def test_normal_column_with_where_clause(conn):
    _create_table(conn, "t_where", "id INTEGER, result_date TEXT, region TEXT")
    conn.executemany(
        "INSERT INTO t_where (id, result_date, region) VALUES (?, ?, ?)",
        [
            (1, "2024-01-01", "AU"),
            (2, "2024-06-15", "AU"),
            (3, "2024-09-30", "US"),
        ],
    )
    conn.commit()

    # 仅对 AU 区域取 MAX，应得到 '2024-06-15'，而非全局 '2024-09-30'
    result = get_last_date(
        conn,
        "t_where",
        "result_date",
        where_clause="region = ?",
        where_params=("AU",),
    )

    assert result == "2024-06-15"
