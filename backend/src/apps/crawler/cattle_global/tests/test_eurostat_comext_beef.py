"""Eurostat COMEXT 真实牛肉贸易采集器测试。

核心验证（基于 2026-09-08 联机实测的 API 真实结构）：
1. DS-045409 度量维度名为 `indicators`（VALUE_IN_EUROS / QUANTITY_IN_100KG），
   仅 VALUE_IN_EUROS 被保留；章级产品码 0201/0202/0206/1502 视为牛肉，
   非牛肉(0102 活牛)被过滤。
2. 不可达 / 404 时诚实返回 errors=1 且 euro_beef_trade 为空，绝不降级写入 SITC 食品大类
   （守「牛肉」字段单源、语义纯净红线）。

沙箱不可达 ec.europa.eu，故用 monkeypatch 注入模拟响应，不依赖真实网络。
"""

from __future__ import annotations

import asyncio
import itertools
import sqlite3
from datetime import datetime

from backend.src.apps.crawler.cattle_global.infrastructure.adapters import (
    eurostat_comext as mod,
)
from backend.src.shared.core.paths import PROJECT_ROOT

# 借 migrations/ 的建表 SQL 在临时库上建 fetch_state_v2（Q3 v2：写入走公共层，
# 不再内联建 v1 fetch_state）。不自己算跨 app 路径，规避架构门禁「路径推算·越界」。
_MIGRATION_SQL = (
    PROJECT_ROOT
    / "backend"
    / "src"
    / "db"
    / "migrations"
    / "cattle_global"
    / "cattle_europe"
    / "0002_fetch_state_v2.sql"
)


def _apply_v2_migration(db_path: str) -> None:
    sql = _MIGRATION_SQL.read_text(encoding="utf-8")
    conn = sqlite3.connect(db_path)
    try:
        conn.execute("BEGIN IMMEDIATE")
        for stmt in sql.split(";"):
            if stmt.strip():
                conn.execute(stmt)
        conn.execute("COMMIT")
    finally:
        conn.close()


def _build_payload():
    """构造模拟 DS-045409 扁平响应（indicators 度量 + 章级产品 + 月度时间）。"""
    dims = {
        "product": {"0201": "0201", "0202": "0202", "0102": "0102"},  # 0102 非牛肉
        "flow": {"1": "Import", "2": "Export"},
        "indicators": {"VALUE_IN_EUROS": "VALUE_IN_EUROS", "QUANTITY_IN_100KG": "QUANTITY_IN_100KG"},
        "time": {f"2023-{m:02d}": f"2023-{m:02d}" for m in range(1, 13)} | {"2024-06": "2024-06"},
    }
    order = list(dims.keys())
    sizes = {d: len(dims[d]) for d in order}
    dimension = {}
    for d in order:
        idx_map = {code: i for i, code in enumerate(dims[d].keys())}
        lbl_map = {code: lbl for code, lbl in dims[d].items()}
        dimension[d] = {"category": {"index": idx_map, "label": lbl_map}}

    value: dict[str, float] = {}
    beef = {c for c in dims["product"] if c[:4] in ("0201", "0202", "0206", "1502")}
    for combo in itertools.product(*[list(dims[d].keys()) for d in order]):
        dvals = dict(zip(order, combo, strict=False))
        flat = 0
        stride = 1
        for d in reversed(order):
            flat += list(dims[d].keys()).index(dvals[d]) * stride
            stride *= sizes[d]
        is_beef = dvals["product"] in beef
        is_eur = dvals["indicators"] == "VALUE_IN_EUROS"
        # 牛肉 + EUR 给正常值；非牛肉 / 数量给污染值（999）便于断言过滤
        value[str(flat)] = 100.0 if (is_beef and is_eur) else 999.0

    return {"dimension": dimension, "value": value}


class _FakeResp:
    def __init__(self, status: int, payload: dict | None = None):
        self.status = status
        self._payload = payload

    async def __aenter__(self):
        return self

    async def __aexit__(self, *a):
        return False

    async def json(self):
        return self._payload


class _FakeSession:
    def __init__(self, resp: _FakeResp):
        self._resp = resp

    async def __aenter__(self):
        return self

    async def __aexit__(self, *a):
        return False

    def get(self, *a, **k):
        return self._resp


def test_is_beef_chapter():
    assert mod._is_beef_chapter("0201")
    assert mod._is_beef_chapter("0202")
    assert mod._is_beef_chapter("0206")
    assert mod._is_beef_chapter("1502")
    assert mod._is_beef_chapter("02011000")  # 8 位码前缀仍识别
    assert not mod._is_beef_chapter("0102")  # 活牛
    assert not mod._is_beef_chapter("0401")  # 乳
    assert not mod._is_beef_chapter("")


def test_decode_and_accumulate():
    """验证只累加牛肉章 + VALUE_IN_EUROS，非牛肉/数量被过滤，且按年聚合。"""
    payload = _build_payload()
    sums: dict = {}
    counts: dict = {}
    year_months: dict = {}
    mod._decode_and_accumulate(payload, sums, counts, year_months)

    # 期望键：牛肉章(0201,0202) × flow(1,2) × 年(2023 完整12月, 2024 单月)
    years = {"2023", "2024"}
    expected_keys = {(p, f, y) for p in ("0201", "0202") for f in ("1", "2") for y in years}
    assert set(sums.keys()) == expected_keys, sums.keys()
    # 非牛肉 0102 绝不可进入
    assert all("0102" not in k[0] for k in sums)
    # 年度聚合值：2023 = 100 × 12 月，2024 = 100 × 1 月
    assert sums[("0201", "1", "2023")] == 1200.0
    assert sums[("0201", "1", "2024")] == 100.0
    assert counts[("0201", "1", "2023")] == 12
    assert counts[("0201", "1", "2024")] == 1


def test_fetch_beef_404_honest_empty(monkeypatch, tmp_path):
    """404（或不可达）时诚实返回空，不降级到食品大类。"""
    monkeypatch.setattr(mod.aiohttp, "ClientSession", lambda *a, **k: _FakeSession(_FakeResp(404)))
    db = str(tmp_path / "europe.db")
    _apply_v2_migration(db)
    result = asyncio.run(mod.fetch_eurostat_comext_beef(db, full_refresh=True))

    assert result["errors"] == 1, result
    assert result["inserted"] == 0, result

    conn = sqlite3.connect(db)
    count = conn.execute("SELECT COUNT(*) FROM euro_beef_trade").fetchone()[0]
    assert count == 0  # 空表，无食品污染


def _build_payload_for_year(year: str, months: int = 12):
    """构造仅含指定年份 months 个月、牛肉章 + VALUE_IN_EUROS 的模拟响应。"""
    dims = {
        "product": {"0201": "0201", "0202": "0202"},  # 牛肉章
        "flow": {"1": "Import", "2": "Export"},
        "indicators": {"VALUE_IN_EUROS": "VALUE_IN_EUROS"},
        "time": {f"{year}-{m:02d}": f"{year}-{m:02d}" for m in range(1, months + 1)},
    }
    order = list(dims.keys())
    sizes = {d: len(dims[d]) for d in order}
    dimension: dict = {}
    for d in order:
        idx_map = {code: i for i, code in enumerate(dims[d].keys())}
        lbl_map = {code: code for code in dims[d].keys()}
        dimension[d] = {"category": {"index": idx_map, "label": lbl_map}}
    value: dict[str, float] = {}
    for combo in itertools.product(*[list(dims[d].keys()) for d in order]):
        dvals = dict(zip(order, combo, strict=False))
        flat = 0
        stride = 1
        for d in reversed(order):
            flat += list(dims[d].keys()).index(dvals[d]) * stride
            stride *= sizes[d]
        value[str(flat)] = 100.0
    return {"dimension": dimension, "value": value}


def _seed_euro_beef(db: str, rows: list[tuple]) -> None:
    conn = sqlite3.connect(db)
    conn.execute(
        "CREATE TABLE IF NOT EXISTS euro_beef_trade "
        "(product TEXT, flow TEXT, time TEXT, value REAL, unit TEXT, reporter TEXT, partner TEXT)"
    )
    conn.executemany("INSERT INTO euro_beef_trade VALUES (?,?,?,?,?,?,?)", rows)
    conn.commit()
    conn.close()


def test_beef_incremental_skip_when_latest_year(monkeypatch, tmp_path):
    """已是最新完整年时不触网、直接跳过（避免资源过度消耗）。"""

    class _RaiseSession:
        def __init__(self, *a, **k):
            raise AssertionError("network must NOT be touched on skip")

        def __aenter__(self):
            return self

        def __aexit__(self, *a):
            return False

        def get(self, *a, **k):
            raise AssertionError("network must NOT be touched on skip")

    monkeypatch.setattr(mod.aiohttp, "ClientSession", _RaiseSession)

    db = str(tmp_path / "europe.db")
    _apply_v2_migration(db)
    _seed_euro_beef(db, [("0201", "1", "2025", 1.0, "百万 EUR", "EU27", "WORLD")])

    result = asyncio.run(mod.fetch_eurostat_comext_beef(db, full_refresh=False))
    assert result["skipped"] == 1, result
    assert result["inserted"] == 0, result
    assert result["errors"] == 0, result
    # 已入库行保持不动
    conn = sqlite3.connect(db)
    rows = conn.execute("SELECT COUNT(*) FROM euro_beef_trade WHERE time='2025'").fetchone()[0]
    conn.close()
    assert rows == 1


def test_beef_incremental_inserts_only_new_year(monkeypatch, tmp_path):
    """增量拉取仅写入新完整年，已入库年不重复写。"""
    cur_year = datetime.now().year
    new_year = str(cur_year - 1)  # 上一个可成年的年份（应被本次增量拉到）
    existing_year = str(cur_year - 2)  # 已入库年

    async def _fake_fetch(session, url):
        return _build_payload_for_year(new_year, 12)

    monkeypatch.setattr(mod, "_fetch_one_payload", _fake_fetch)

    db = str(tmp_path / "europe.db")
    _apply_v2_migration(db)
    _seed_euro_beef(db, [("0201", "1", existing_year, 1.0, "百万 EUR", "EU27", "WORLD")])

    result = asyncio.run(mod.fetch_eurostat_comext_beef(db, full_refresh=False))
    assert result["inserted"] > 0, result
    assert result["errors"] == 0, result

    conn = sqlite3.connect(db)
    new_rows = conn.execute("SELECT COUNT(*) FROM euro_beef_trade WHERE time=?", (new_year,)).fetchone()[0]
    old_rows = conn.execute("SELECT COUNT(*) FROM euro_beef_trade WHERE time=?", (existing_year,)).fetchone()[0]
    conn.close()
    assert new_rows > 0, "新完整年应被写入"
    assert old_rows == 1, "已入库年不应被重复写"
