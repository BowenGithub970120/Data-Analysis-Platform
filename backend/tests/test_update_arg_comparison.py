"""
回归测试：Argentina 跨国对比价格表增量续更（scripts/update_arg_comparison.py）

覆盖 run_update() 的关键正确性 / 幂等性 / 边界（Tessa 审查 P0 用例）。
使用真实文件 SQLite（tmp_path）+ mock 5 个外部源，不依赖网络。

测试债务上下文（2026-07-30 工程保障审查）：
  本功能此前零测试覆盖。以下 P0 用例补齐核心路径；P1/P2 见 test backlog。
"""

import os
import sqlite3
import sys
import unittest
from pathlib import Path
from unittest import mock

import pytest

# 注入 scripts/ 目录，使 update_arg_comparison 可导入
_SCRIPTS = os.path.join(os.path.dirname(__file__), "..", "..", "scripts")
sys.path.insert(0, os.path.abspath(_SCRIPTS))

from update_arg_comparison import (  # noqa: E402
    INTERNATIONAL_COLS,
    MERCOSUR_COLS,
    TABLE_I,
    TABLE_M,
    run_update,
)


def _make_db(path: str, seed_max: str | None = "2025-12") -> sqlite3.Connection:
    """创建带完整 schema 的对比表 DB，并可选择性 seed 一行以控制 get_max_period。"""
    conn = sqlite3.connect(path)
    conn.execute("PRAGMA foreign_keys=OFF")
    for tbl, cols in [(TABLE_M, MERCOSUR_COLS), (TABLE_I, INTERNATIONAL_COLS)]:
        cdefs = [
            '"id" INTEGER PRIMARY KEY AUTOINCREMENT',
            '"row_hash" TEXT UNIQUE',
            '"period" TEXT',
            '"year" INTEGER',
            '"month" INTEGER',
            '"crawled_at" TEXT',
            '"Mes y año" TEXT',
        ]
        for c in cols:
            cdefs.append(f'"{c}" REAL')
        conn.execute(f'CREATE TABLE IF NOT EXISTS "{tbl}" ({", ".join(cdefs)})')
        if seed_max:
            y, m = seed_max.split("-")
            conn.execute(
                f'INSERT INTO "{tbl}" (row_hash, period, year, month, crawled_at, "Mes y año") '
                "VALUES (?, ?, ?, ?, ?, ?)",
                (f"seed-{seed_max}", seed_max, int(y), int(m), "2025-01-01", "x"),
            )
    conn.commit()
    return conn


def _count(conn: sqlite3.Connection, tbl: str) -> int:
    return conn.execute(f'SELECT COUNT(*) FROM "{tbl}"').fetchone()[0]


def _mock_fetches(return_data: dict) -> dict[str, mock.MagicMock]:
    """统一 mock 5 个外部源 + 2 次汇率拉取。

    return_data 结构:
      {"ar": {...}, "br": {...}, "cad": {...}, "aud": {...},
       "us": {...}, "ca": {...}, "au": {...}}
    """
    patches = {
        "fetch_argentina": mock.patch("update_arg_comparison.fetch_argentina", return_value=return_data.get("ar", {})),
        "fetch_brazil_sp": mock.patch("update_arg_comparison.fetch_brazil_sp", return_value=return_data.get("br", {})),
        "fetch_fred_rates": mock.patch(
            "update_arg_comparison.fetch_fred_rates",
            side_effect=lambda series, after: return_data.get(series, {}),
        ),
        "fetch_us": mock.patch("update_arg_comparison.fetch_us", return_value=return_data.get("us", {})),
        "fetch_canada": mock.patch("update_arg_comparison.fetch_canada", return_value=return_data.get("ca", {})),
        "fetch_australia": mock.patch("update_arg_comparison.fetch_australia", return_value=return_data.get("au", {})),
    }
    started = {k: p.start() for k, p in patches.items()}
    return started


class TestRunUpdateP0(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(__file__).parent / ".." / ".."  # not used directly
        import tempfile

        self._tmpdir = tempfile.mkdtemp(prefix="argcmp_")
        self.db_path = os.path.join(self._tmpdir, "test_cattle_argentina.db")

    def tearDown(self):
        import shutil

        shutil.rmtree(self._tmpdir, ignore_errors=True)

    # TC-P0-01: dry-run 不写入 DB
    def test_dry_run_no_write(self):
        _make_db(self.db_path, seed_max="2025-12")
        before_m = _count(sqlite3.connect(self.db_path), TABLE_M)
        before_i = _count(sqlite3.connect(self.db_path), TABLE_I)

        data = {
            "ar": {"2026-01": 2.9, "2026-02": 3.0},
            "br": {"2026-01": 4.0, "2026-02": 4.1},
            "cad": {"2026-01": 0.73, "2026-02": 0.73},
            "aud": {"2026-01": 0.66, "2026-02": 0.66},
            "us": {"2026-01": {"EE.UU / Novillo Choice": 5.0}},
            "ca": {"2026-01": {"Canadá / Novillo": 4.0}},
            "au": {"2026-01": {"Australia / Novillo (1)": 5.0}},
        }
        mocks = _mock_fetches(data)
        try:
            res = run_update(self.db_path, commit=False)
        finally:
            for p in mocks.values():
                p.stop()

        self.assertEqual(res["committed"], False)
        self.assertGreater(res["mercosur_new"], 0)
        after_m = _count(sqlite3.connect(self.db_path), TABLE_M)
        after_i = _count(sqlite3.connect(self.db_path), TABLE_I)
        self.assertEqual(after_m, before_m, "dry-run 不应改变行数")
        self.assertEqual(after_i, before_i, "dry-run 不应改变行数")

    # TC-P0-02: 写入 fetch 返回的新月份，并保留历史 seed 行
    # 注：增量过滤（period > max_period）由各 fetch_* 函数内部完成，
    #     run_update 信任其返回值直接写入。此处 mock 仅返回新月份（真实 fetch 行为），
    #     验证 run_update 不破坏历史行、且幂等键正确。
    def test_preserves_history_and_writes_new(self):
        _make_db(self.db_path, seed_max="2025-12")
        data = {
            "ar": {"2026-01": 3.0, "2026-02": 3.1},
            "br": {"2026-01": 4.0, "2026-02": 4.1},
            "cad": {"2026-01": 0.73, "2026-02": 0.73},
            "aud": {"2026-01": 0.66, "2026-02": 0.66},
            "us": {"2026-01": {"EE.UU / Novillo Choice": 5.0}, "2026-02": {"EE.UU / Novillo Choice": 5.1}},
            "ca": {"2026-01": {"Canadá / Novillo": 4.0}},
            "au": {"2026-01": {"Australia / Novillo (1)": 5.0}},
        }
        mocks = _mock_fetches(data)
        try:
            res = run_update(self.db_path, commit=True)
        finally:
            for p in mocks.values():
                p.stop()

        conn = sqlite3.connect(self.db_path)
        periods_m = [r[0] for r in conn.execute(f'SELECT period FROM "{TABLE_M}" ORDER BY period')]
        # 历史 seed 2025-12 保留 + 新增 2026-01/2026-02
        self.assertIn("2025-12", periods_m, "历史行不应被覆盖/删除")
        self.assertIn("2026-01", periods_m)
        self.assertIn("2026-02", periods_m)
        self.assertEqual(res["mercosur_new"], 2)
        # 总计数 = seed(1) + new(2) = 3
        self.assertEqual(_count(conn, TABLE_M), 3)

    # TC-P0-03: INSERT OR REPLACE 幂等性 — 重复运行不膨胀
    def test_idempotency(self):
        _make_db(self.db_path, seed_max="2025-12")
        data = {
            "ar": {"2026-01": 3.0},
            "br": {"2026-01": 4.0},
            "cad": {"2026-01": 0.73},
            "aud": {"2026-01": 0.66},
            "us": {"2026-01": {"EE.UU / Novillo Choice": 5.0}},
            "ca": {"2026-01": {"Canadá / Novillo": 4.0}},
            "au": {"2026-01": {"Australia / Novillo (1)": 5.0}},
        }
        for _ in range(2):
            mocks = _mock_fetches(data)
            try:
                run_update(self.db_path, commit=True)
            finally:
                for p in mocks.values():
                    p.stop()

        conn = sqlite3.connect(self.db_path)
        # seed(2025-12) + 1 新增(2026-01) = 2 行，重复运行不应膨胀
        self.assertEqual(_count(conn, TABLE_M), 2)
        self.assertEqual(_count(conn, TABLE_I), 2)

    # TC-P0-04: 数据已最新时快速返回，不调用任何 fetch
    def test_up_to_date_fast_return(self):
        # seed 未来月份，确保 >= 当前月份，走 up_to_date 早返回
        _make_db(self.db_path, seed_max="2099-12")
        mocks = _mock_fetches({})
        try:
            res = run_update(self.db_path, commit=True)
        finally:
            for p in mocks.values():
                p.stop()

        self.assertTrue(res.get("up_to_date"))
        mocks["fetch_argentina"].assert_not_called()
        mocks["fetch_brazil_sp"].assert_not_called()
        mocks["fetch_us"].assert_not_called()

    # TC-P0-05: DB 不存在时返回结构化 error 而非崩溃
    def test_db_not_found(self):
        bad = os.path.join(self._tmpdir, "nope.db")
        res = run_update(bad, commit=True)
        self.assertIn("error", res)
        self.assertEqual(res["mercosur_new"], 0)
        self.assertEqual(res["intl_new"], 0)


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
