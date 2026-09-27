"""回归测试：fetch 失败不得清空已有数据（一键更新数据丢失事故）。

事故背景（2026-08，已实锤）：
- europe.agridata 6 表、usa.fas_gats_beef_trade 在 fetch-all / fullRefresh 时采用
  "先备份清表、后灌数"；上游失败时表被清空（约 40 万行丢失，备份可恢复）。
- base_collector._clean_source_table 采用 "DELETE 全表/按 source 再 INSERT" 的
  替换语义；清洗/灌数失败或上游返回不完整数据时，旧数据被删除。

修复方向：所有 fetch 写入路径改为纯增量 upsert（不清表）；
fetch 失败（0 行/异常）必须保证旧数据原样保留。

本文件为"fetch 失败不得清空已有数据"这一核心安全属性补回归测试。
断言的是**目标语义**：
- 修复落地前，full_refresh + 上游失败、_clean_source_table 替换语义下的严格用例
  会失败——这恰恰证明它们能捕获缺陷（回归价值所在）。
- 修复落地后（删除 full_refresh 清表、_clean_source_table 改纯 upsert），
  全部用例应通过。
"""

from __future__ import annotations

import sqlite3

import pytest

from backend.src.apps.crawler.cattle_global.domain.value_objects import DataSourceType
from backend.src.apps.crawler.cattle_global.infrastructure.adapters import (
    agridata_adapter as agridata_adapter_mod,
)
from backend.src.apps.crawler.cattle_global.infrastructure.adapters import (
    fas_gats as fas_gats_mod,
)
from backend.src.apps.crawler.cattle_global.infrastructure.adapters.agridata_adapter import (
    AgridataAdapter,
)
from backend.src.apps.crawler.cattle_global.infrastructure.adapters.fas_gats import (
    _ers_write_to_db,
    _migrate_schema,
    fetch_fas_gats,
)
from backend.src.apps.crawler.cattle_global.infrastructure.adapters.http_client import HttpClient
from backend.src.apps.crawler.cattle_global.infrastructure.base_collector import BaseCollector
from backend.src.apps.crawler.cattle_global.infrastructure.shared import (
    config as shared_config,
)
from backend.src.apps.crawler.cattle_global.infrastructure.shared import (
    data_cleaner,
)

# ═══════════════════════════════════════════════════════════════════════════════
# 工具函数
# ═══════════════════════════════════════════════════════════════════════════════


def _count_rows(db_path: str, table: str) -> int:
    conn = sqlite3.connect(db_path)
    try:
        return int(conn.execute(f'SELECT COUNT(*) FROM "{table}"').fetchone()[0])
    finally:
        conn.close()


def _seed_agridata(db_path: str, rows: list[tuple]) -> None:
    """按 agridata_adapter._ensure_table 的 DDL 建表并预置 N 行旧数据。

    唯一键: (member_state_code, begin_date, product_category, product_name)。
    """
    conn = sqlite3.connect(db_path)
    try:
        AgridataAdapter._ensure_table(conn, "agridata_beef_prices")
        conn.executemany(
            """
            INSERT INTO agridata_beef_prices
                (member_state_code, member_state_name, product_category,
                 product_name, begin_date, end_date, price)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            rows,
        )
        conn.commit()
    finally:
        conn.close()


def _seed_fas_gats(db_path: str, rows: list[tuple]) -> None:
    """建 fas_gats_beef_trade + fetch_state 表并预置 N 行旧数据。

    唯一键: (date, reporter_code, partner_code, hs_code, flow)。
    """
    conn = sqlite3.connect(db_path)
    try:
        _migrate_schema(conn)
        # Q3 v2：fetch_state 状态追踪已迁到 fetch_state_v2，补建该表供 write_fetch_state_v2 写入
        # （与 backend/src/db/migrations/cattle_global/cattle_usa/0002_fetch_state_v2.sql 同构）。
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS fetch_state_v2 (
                source TEXT NOT NULL,
                report_id TEXT NOT NULL,
                from_date TEXT,
                to_date TEXT,
                completed INTEGER DEFAULT 0,
                row_count INTEGER DEFAULT 0,
                last_data_date TEXT,
                updated_at TEXT,
                PRIMARY KEY (source, report_id, from_date, to_date)
            )
            """
        )
        conn.executemany(
            """
            INSERT INTO fas_gats_beef_trade
                (date, reporter_code, reporter_name, partner_code,
                 partner_name_en, partner_name_cn, hs_code, hs_desc,
                 flow, value_usd, quantity_kg)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            rows,
        )
        conn.commit()
    finally:
        conn.close()


_AGRI_SEED_ROWS: list[tuple] = [
    ("DE", "Germany", "Cows", "Beef", "2024-01-01", "2024-01-08", 500.0),
    ("DE", "Germany", "Cows", "Beef", "2024-01-08", "2024-01-15", 505.0),
    ("FR", "France", "Young bulls", "Beef", "2024-01-01", "2024-01-08", 480.0),
]

_FAS_SEED_ROWS: list[tuple] = [
    ("2024", "US", "United States", "CN", "China", "中国", "0201", "Beef Fresh/Chilled", "export", 1000000.0, 120000.0),
    ("2024", "US", "United States", "JP", "Japan", "日本", "0201", "Beef Fresh/Chilled", "export", 800000.0, 90000.0),
    ("2024", "BR", "Brazil", "US", "United States", "美国", "0202", "Beef Frozen", "import", 500000.0, 60000.0),
]


# ═══════════════════════════════════════════════════════════════════════════════
# 1) agridata 失败保护
# ═══════════════════════════════════════════════════════════════════════════════


class TestAgridataFailureProtection:
    """核心安全属性：agridata 任何 fetch 失败路径都不得清空已有数据。"""

    TABLE = "agridata_beef_prices"

    @pytest.mark.asyncio
    async def test_incremental_fetch_exception_keeps_existing_rows(self, monkeypatch, tmp_path):
        """增量（full_refresh=False）上游抛异常 → 表内行数保持 N，旧数据未被删。"""
        db_path = str(tmp_path / "agridata.db")
        _seed_agridata(db_path, _AGRI_SEED_ROWS)

        adapter = AgridataAdapter(HttpClient(delay=0))

        async def _boom(url, params=None):
            raise RuntimeError("upstream 500")

        monkeypatch.setattr(adapter._client, "get_json", _boom)

        result = await adapter._fetch_endpoint("/api/beef/prices", db_path, self.TABLE, full_refresh=False)

        assert result["errors"] >= 1
        assert _count_rows(db_path, self.TABLE) == len(_AGRI_SEED_ROWS)

    @pytest.mark.asyncio
    async def test_full_refresh_fetch_exception_keeps_existing_rows(self, monkeypatch, tmp_path):
        """【事故回归】full_refresh=True 上游抛异常 → 不得先清表，行数保持 N。

        修复前（agridata_adapter 264-269 full_refresh 先 DELETE 再灌数）此用例失败：
        表被清空。修复后（删除清表、纯 upsert）应通过。
        """
        db_path = str(tmp_path / "agridata.db")
        _seed_agridata(db_path, _AGRI_SEED_ROWS)
        monkeypatch.setattr(agridata_adapter_mod, "backup_db", lambda *a, **k: None)

        adapter = AgridataAdapter(HttpClient(delay=0))

        async def _boom(url, params=None):
            raise RuntimeError("upstream down")

        monkeypatch.setattr(adapter._client, "get_json", _boom)

        result = await adapter._fetch_endpoint("/api/beef/prices", db_path, self.TABLE, full_refresh=True)

        assert result["errors"] >= 1
        # 核心断言：全量刷新失败不得清空已有数据
        assert _count_rows(db_path, self.TABLE) == len(_AGRI_SEED_ROWS)

    @pytest.mark.asyncio
    async def test_full_refresh_empty_response_keeps_existing_rows(self, monkeypatch, tmp_path):
        """【事故回归】full_refresh=True 上游返回空（0 行）→ 不得清空已有数据。

        修复前（264-269 先清表）此用例失败：上游返回空 → 表被清空。
        修复后（不清表）应通过。
        """
        db_path = str(tmp_path / "agridata.db")
        _seed_agridata(db_path, _AGRI_SEED_ROWS)
        monkeypatch.setattr(agridata_adapter_mod, "backup_db", lambda *a, **k: None)

        adapter = AgridataAdapter(HttpClient(delay=0))

        async def _empty(url, params=None):
            return {"data": [], "total": 0}

        monkeypatch.setattr(adapter._client, "get_json", _empty)

        result = await adapter._fetch_endpoint("/api/beef/prices", db_path, self.TABLE, full_refresh=True)

        assert result["errors"] == 0
        assert _count_rows(db_path, self.TABLE) == len(_AGRI_SEED_ROWS)

    def test_upsert_rows_is_idempotent(self, tmp_path):
        """upsert 幂等：同一批数据写两次 → 行数不变（不重复插入）。"""
        db_path = str(tmp_path / "agridata.db")
        conn = sqlite3.connect(db_path)
        try:
            AgridataAdapter._ensure_table(conn, self.TABLE)
            rows = [
                {
                    "member_state_code": "DE",
                    "member_state_name": "Germany",
                    "product_category": "Cows",
                    "product_name": "Beef",
                    "begin_date": "2024-01-01",
                    "end_date": "2024-01-08",
                    "price": 500.0,
                },
                {
                    "member_state_code": "FR",
                    "member_state_name": "France",
                    "product_category": "Young bulls",
                    "product_name": "Beef",
                    "begin_date": "2024-01-01",
                    "end_date": "2024-01-08",
                    "price": 480.0,
                },
            ]
            adapter = AgridataAdapter(HttpClient(delay=0))
            adapter._upsert_rows(conn, self.TABLE, rows)
            first = _count_rows(db_path, self.TABLE)
            adapter._upsert_rows(conn, self.TABLE, rows)
            second = _count_rows(db_path, self.TABLE)
        finally:
            conn.close()

        assert first == len(rows)
        assert second == first  # 第二次不重复插入


# ═══════════════════════════════════════════════════════════════════════════════
# 2) fas_gats 失败保护
# ═══════════════════════════════════════════════════════════════════════════════


class TestFasGatsFailureProtection:
    """核心安全属性：fas_gats 任何 fetch 失败路径都不得清空已有数据。"""

    TABLE = "fas_gats_beef_trade"

    @pytest.mark.asyncio
    async def test_fas_gats_no_api_key_ers_failure_keeps_rows(self, monkeypatch, tmp_path):
        """无 API key → ERS 公开源失败（full_refresh=False）→ 行数不变，且**如实报错**。

        2026-08-29 语义变更（事故第二层根因 #3）：ERS 兜底失败不再被吞掉。
        修复前此路径 ``except Exception`` 后返回 ``{"inserted":0,"skipped":1,"errors":0}``
        —— 一行没写却报 SUCCESS，正是 crawl_log 出现
        ``status='SUCCESS', rows_inserted=0`` 的成因。现必须 errors>=1。
        """
        db_path = str(tmp_path / "usa.db")
        _seed_fas_gats(db_path, _FAS_SEED_ROWS)

        monkeypatch.setattr(shared_config, "_load_env", lambda: None)
        monkeypatch.delenv("USDA_FAS_API_KEY", raising=False)

        async def _ers_fail(db_path, source_detail=fas_gats_mod._ERS_SOURCE_DETAIL):
            raise RuntimeError("ERS download failed")

        monkeypatch.setattr(fas_gats_mod, "_fetch_fas_public_ers", _ers_fail)

        result = await fetch_fas_gats(db_path, full_refresh=False)

        # 核心：降级失败不得再伪装成成功
        assert result["errors"] >= 1, "ERS 降级失败仍被吞掉（errors=0）"
        assert result["inserted"] == 0
        # 旧数据必须原样保留
        assert _count_rows(db_path, self.TABLE) == len(_FAS_SEED_ROWS)

    @pytest.mark.asyncio
    async def test_fas_gats_full_refresh_no_api_key_ers_failure_keeps_rows(self, monkeypatch, tmp_path):
        """【事故回归】full_refresh=True + 无 key + ERS 失败 → 行数不变。

        修复前（fas_gats 229-235 full_refresh 先 DELETE 再灌数）此用例失败：
        表被清空。修复后（删除 DELETE、纯 upsert）应通过。
        """
        db_path = str(tmp_path / "usa.db")
        _seed_fas_gats(db_path, _FAS_SEED_ROWS)
        monkeypatch.setattr(fas_gats_mod, "backup_db", lambda *a, **k: None)

        monkeypatch.setattr(shared_config, "_load_env", lambda: None)
        monkeypatch.delenv("USDA_FAS_API_KEY", raising=False)

        async def _ers_fail(db_path, source_detail=fas_gats_mod._ERS_SOURCE_DETAIL):
            raise RuntimeError("ERS download failed")

        monkeypatch.setattr(fas_gats_mod, "_fetch_fas_public_ers", _ers_fail)

        await fetch_fas_gats(db_path, full_refresh=True)

        # 核心断言：全量刷新失败不得清空已有数据
        assert _count_rows(db_path, self.TABLE) == len(_FAS_SEED_ROWS)

    @pytest.mark.asyncio
    async def test_fas_gats_invalid_api_key_degrades_to_ers(self, monkeypatch, tmp_path):
        """【2026-08-29 新语义】API key 失效（403）→ **降级到 ERS**，不再跳过抓取。

        修复前：key 存在但探测失败 → 直接 ``return {"inserted":0,"skipped":1,"errors":0}``
        （注释写着 "no Comtrade fallback"），一行不写却报成功 = 静默掉数据。
        修复后：必须走 ERS 降级并写入数据。ERS 在此被打桩，避免依赖网络。
        """
        db_path = str(tmp_path / "usa.db")
        _seed_fas_gats(db_path, _FAS_SEED_ROWS)

        monkeypatch.setattr(shared_config, "_load_env", lambda: None)
        monkeypatch.setenv("USDA_FAS_API_KEY", "dummy-key")

        async def _key_fail(api_key, proxy_url=None):
            return False, "ValueError: HTTP 403 for https://apps.fas.usda.gov/OpenData/api/gats/exports"

        calls: dict = {}

        async def _ers_ok(db_path, source_detail=fas_gats_mod._ERS_SOURCE_DETAIL):
            calls["db_path"] = db_path
            calls["source_detail"] = source_detail
            return 42, 0

        monkeypatch.setattr(fas_gats_mod, "_test_fas_api_key", _key_fail)
        monkeypatch.setattr(fas_gats_mod, "_fetch_fas_public_ers", _ers_ok)

        result = await fetch_fas_gats(db_path, full_refresh=False)

        # 核心：必须真正降级到 ERS，而不是静默返回 0 行
        assert result["inserted"] == 42, "key 失效未降级到 ERS（仍是静默掉数据）"
        assert result["errors"] == 0
        assert calls.get("db_path") == db_path, "ERS 未收到 db_path"
        # source_detail 必须写明是 ERS 降级及原因（可追溯性）
        assert "degraded from FAS API" in (calls.get("source_detail") or "")
        assert "403" in (calls.get("source_detail") or "")
        # 旧数据原样保留
        assert _count_rows(db_path, self.TABLE) == len(_FAS_SEED_ROWS)

    def test_fas_gats_ers_write_is_idempotent(self, tmp_path):
        """upsert 幂等（DO NOTHING）：同一批 ERS 数据写两次 → 行数不变。"""
        db_path = str(tmp_path / "usa.db")
        conn = sqlite3.connect(db_path)
        try:
            _migrate_schema(conn)
            agg = {
                "export": {2024: {"CN": ["China", 120000.0]}},
                "import": {2024: {"BR": ["Brazil", 60000.0]}},
            }
            inserted1, errors1 = _ers_write_to_db(conn, agg)
            first = _count_rows(db_path, self.TABLE)
            inserted2, errors2 = _ers_write_to_db(conn, agg)
            second = _count_rows(db_path, self.TABLE)
        finally:
            conn.close()

        assert errors1 == 0 and errors2 == 0
        assert first == 2
        assert second == first  # 第二次不重复插入


# ═══════════════════════════════════════════════════════════════════════════════
# 3) base_collector._clean_source_table：失败保护 + upsert 语义
# ═══════════════════════════════════════════════════════════════════════════════


class _CleanTestCollector(BaseCollector):
    """测试用 Collector：source_name 指向 europe（复用清洗规则注册表）。"""

    source_name = "europe"
    source_type = DataSourceType.API
    _TABLES = ["test_clean_table"]


def _cleaner_drop_old(rows: list[dict]) -> list[dict]:
    """模拟上游返回不完整数据：只保留 K1（并更新其 value），丢弃 K2。

    行数变化（2 -> 1）会触发 _clean_source_table 的变更检测；
    修复后的 upsert 必须保留未出现在清洗结果中的 K2。
    """
    return [{**r, "value": 20} for r in rows if r["k"] == "K1"]


def _cleaner_update_and_add(rows: list[dict]) -> list[dict]:
    """更新 K1 的 value 并新增 K3（长度变化触发变更检测）。"""
    out = [{**r, "value": 20} if r["k"] == "K1" else r for r in rows]
    out.append({"k": "K3", "value": 30, "date": "2024-03-01"})
    return out


def _cleaner_ensure_new_row(rows: list[dict]) -> list[dict]:
    """幂等清洗：确保 K3 存在（不存在才添加），已存在则原样返回。"""
    out = list(rows)
    if not any(r["k"] == "K3" for r in rows):
        out.append({"k": "K3", "value": 30, "date": "2024-03-01"})
    return out


def _cleaner_empty(rows: list[dict]) -> list[dict]:
    """模拟上游返回空/全部被过滤（事故中 '6 rows error' 场景）。"""
    return []


def _make_conn(db_path: str, *, with_source_col: bool = False) -> sqlite3.Connection:
    conn = sqlite3.connect(db_path)
    if with_source_col:
        conn.execute(
            """
            CREATE TABLE test_clean_table (
                k TEXT PRIMARY KEY, value REAL, date TEXT, source TEXT
            )
            """
        )
    else:
        conn.execute(
            """
            CREATE TABLE test_clean_table (
                k TEXT PRIMARY KEY, value REAL, date TEXT
            )
            """
        )
    conn.commit()
    conn.row_factory = sqlite3.Row
    return conn


class TestCleanSourceTableNoDelete:
    """_clean_source_table 必须从"DELETE 再 INSERT"改为纯 upsert，绝不删除旧数据。"""

    def _patch_rule(self, monkeypatch, cleaner) -> None:
        monkeypatch.setattr(
            data_cleaner,
            "CLEANING_RULES",
            [("europe", "test_clean_table", cleaner)],
        )

    def test_upsert_preserves_old_rows_when_cleaned_missing(self, monkeypatch, tmp_path):
        """清洗结果缺旧行（上游不完整）→ 旧行必须保留，不得 DELETE 重建。

        修复前（843-857 DELETE 全表再 INSERT）此用例失败：K2 被丢弃。
        修复后（纯 upsert）应通过。
        """
        db_path = str(tmp_path / "eu.db")
        conn = _make_conn(db_path)
        conn.execute("INSERT INTO test_clean_table VALUES ('K1', 10, '2024-01-01')")
        conn.execute("INSERT INTO test_clean_table VALUES ('K2', 99, '2024-02-01')")
        conn.commit()

        self._patch_rule(monkeypatch, _cleaner_drop_old)
        collector = _CleanTestCollector()
        collector._clean_source_table(conn, "test_clean_table")
        conn.commit()

        rows = {r["k"]: dict(r) for r in conn.execute("SELECT * FROM test_clean_table")}
        conn.close()

        assert "K2" in rows  # 旧行未被删除
        assert rows["K1"]["value"] == 20  # 旧行被更新列覆盖
        assert len(rows) == 2  # 行数不减（2 旧行都保留，K1 更新）

    def test_upsert_updates_old_and_inserts_new(self, monkeypatch, tmp_path):
        """upsert 语义：更新旧行 + 新行插入。"""
        db_path = str(tmp_path / "eu.db")
        conn = _make_conn(db_path)
        conn.execute("INSERT INTO test_clean_table VALUES ('K1', 10, '2024-01-01')")
        conn.commit()

        self._patch_rule(monkeypatch, _cleaner_update_and_add)
        collector = _CleanTestCollector()
        collector._clean_source_table(conn, "test_clean_table")
        conn.commit()

        rows = {r["k"]: dict(r) for r in conn.execute("SELECT * FROM test_clean_table")}
        conn.close()

        assert rows["K1"]["value"] == 20  # 更新
        assert "K3" in rows  # 新行
        assert len(rows) == 2  # 1 旧 + 1 新

    def test_empty_cleaned_keeps_rows(self, monkeypatch, tmp_path):
        """【事故回归】cleaned 为空（上游 0 行/全被过滤）→ 不得 DELETE，行数不变。

        修复前（817-841 cleaned 为空时 <=100 行直接 DELETE 全表）此用例失败：
        表被清空。修复后（返回 0 并记日志，不 DELETE）应通过。
        """
        db_path = str(tmp_path / "eu.db")
        conn = _make_conn(db_path)
        conn.execute("INSERT INTO test_clean_table VALUES ('K1', 10, '2024-01-01')")
        conn.execute("INSERT INTO test_clean_table VALUES ('K2', 99, '2024-02-01')")
        conn.commit()

        self._patch_rule(monkeypatch, _cleaner_empty)
        collector = _CleanTestCollector()
        collector._clean_source_table(conn, "test_clean_table")
        conn.commit()

        n = conn.execute("SELECT COUNT(*) FROM test_clean_table").fetchone()[0]
        conn.close()

        assert n == 2  # 不清空

    def test_empty_cleaned_keeps_rows_scoped_source(self, monkeypatch, tmp_path):
        """【事故回归-多源表】cleaned 为空时只影响本源行 → 本源与其他源行都保留。

        表含 source 列：修复前按 source DELETE（831-834），本源行被清空。
        修复后（不 DELETE）应全部保留。
        """
        db_path = str(tmp_path / "eu.db")
        conn = _make_conn(db_path, with_source_col=True)
        conn.execute("INSERT INTO test_clean_table VALUES ('K1', 10, '2024-01-01', 'europe')")
        conn.execute("INSERT INTO test_clean_table VALUES ('K2', 99, '2024-02-01', 'europe')")
        conn.execute("INSERT INTO test_clean_table VALUES ('KX', 7, '2024-01-01', 'other')")
        conn.commit()

        self._patch_rule(monkeypatch, _cleaner_empty)
        collector = _CleanTestCollector()
        collector._clean_source_table(conn, "test_clean_table")
        conn.commit()

        n = conn.execute("SELECT COUNT(*) FROM test_clean_table").fetchone()[0]
        rows = {r["k"]: dict(r) for r in conn.execute("SELECT * FROM test_clean_table")}
        conn.close()

        assert n == 3  # 本源与其他源的行都保留
        assert "K1" in rows and "K2" in rows and "KX" in rows

    def test_clean_is_idempotent(self, monkeypatch, tmp_path):
        """upsert 幂等：同一清洗结果跑两次 → 行数不变（不重复插入）。"""
        db_path = str(tmp_path / "eu.db")
        conn = _make_conn(db_path)
        conn.execute("INSERT INTO test_clean_table VALUES ('K1', 10, '2024-01-01')")
        conn.execute("INSERT INTO test_clean_table VALUES ('K2', 99, '2024-02-01')")
        conn.commit()

        self._patch_rule(monkeypatch, _cleaner_ensure_new_row)
        collector = _CleanTestCollector()
        collector._clean_source_table(conn, "test_clean_table")
        conn.commit()
        first = _count_rows(db_path, "test_clean_table")
        n_k3 = conn.execute("SELECT COUNT(*) FROM test_clean_table WHERE k='K3'").fetchone()[0]

        collector._clean_source_table(conn, "test_clean_table")
        conn.commit()
        second = _count_rows(db_path, "test_clean_table")
        n_k3_2 = conn.execute("SELECT COUNT(*) FROM test_clean_table WHERE k='K3'").fetchone()[0]
        conn.close()

        assert first == 3  # K1 + K2 + 新 K3
        assert second == first  # 幂等，不重复插入
        assert n_k3 == 1 and n_k3_2 == 1  # K3 只插入一次
