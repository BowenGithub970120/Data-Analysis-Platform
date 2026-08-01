"""
冻结断言测试：MAGyP 跨国对比价格表（magyp_mercosur_price / magyp_international_price）

数据治理决策（ADR-002）：MAGyP 命名空间只承载阿根廷官方数据，禁止混入
USDA/StatsCan/MLA/CEPEA/FRED 等第三方源。原始 MAGyP 对比 Excel 已 404 停发，
两表冻结于官方最后版本 2025-12。本测试锁定该不变式，防止未来有人重新引入
跨源拼凑逻辑导致第三方数据冒充 MAGyP 官方对比。

若目标 DB 不存在则跳过（适用于无 DB 的 CI 环境）。
"""

import os
import sqlite3

import pytest

_DB_CANDIDATES = [
    os.environ.get("CATTLE_ARGENTINA_DB"),
    os.path.join(os.environ.get("PROJECT_ROOT", ""), "data", "cattle_global", "cattle_argentina.db"),
    os.path.join(os.path.dirname(__file__), "..", "..", "data", "cattle_global", "cattle_argentina.db"),
]

TABLES = ["magyp_mercosur_price", "magyp_international_price"]
FROZEN_MAX_PERIOD = "2025-12"


@pytest.fixture(scope="module")
def db_path():
    for cand in _DB_CANDIDATES:
        if cand and os.path.exists(cand):
            return cand
    pytest.skip("cattle_argentina.db not found; skipping MAGyP frozen assertion")


def test_comparison_tables_frozen(db_path):
    """两表最大 period 应冻结于 2025-12，且不应有任何 >=2026-01 的第三方增量行。"""
    conn = sqlite3.connect(db_path)
    try:
        for tbl in TABLES:
            max_period = conn.execute(f'SELECT MAX(period) FROM "{tbl}"').fetchone()[0]
            future_rows = conn.execute(f'SELECT COUNT(*) FROM "{tbl}" WHERE period >= "2026-01"').fetchone()[0]
            assert max_period == FROZEN_MAX_PERIOD, (
                f"{tbl} max period = {max_period}, expected frozen at {FROZEN_MAX_PERIOD}"
            )
            assert future_rows == 0, f"{tbl} has {future_rows} rows >= 2026-01; third-party injection must not exist"
    finally:
        conn.close()
