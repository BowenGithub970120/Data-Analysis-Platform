"""Mexico SIAP 端到端集成测试（网络无关，锁定完整链路）。

链路：MexicoCollector.collect() → _fetch_external → fetch_mexico →
fetch_mexico_siap_live → 写 mexico_slaughter(source='SIAP')。

通过 mock 掉真实网络抓取(_fetch_year)与代理解析(get_yfinance_proxy)，
验证：
1. 抓取器自修复 5 列唯一索引 uq_mexico_slaughter_full；
2. 解析出的 Bovino 年度行正确入库（inserted=14）；
3. collector 判定为 success（且幂等重跑不误报 SILENT-ZERO-GUARD）；
4. 唯一键可区分 SIAP 与（历史）FAOSTAT 占位行。

实时可达性由手工冒烟（见 deliverables/ 与 .workbuddy/memory）覆盖，
本测试只锁逻辑正确性，CI 稳定可跑。
"""

from __future__ import annotations

import asyncio
import sqlite3

import pytest

from backend.src.apps.crawler.cattle_global.infrastructure.adapters import (
    mexico_siap_scraper as scraper_mod,
)
from backend.src.apps.crawler.cattle_global.infrastructure.collectors.mexico_collector import (
    MexicoCollector,
)
from backend.src.apps.crawler.cattle_global.infrastructure.shared import config as cfg_mod
from backend.src.shared.core.config import settings

# 一份可被 _extract_bovino 解析的 SIAP 风格 HTML（Bovino 行 cells[4]=头数, cells[5]=胴体重）。
_CANNED_HTML = """
<html><body>
<table>
<tr><td>Producto/Especie</td><td>Produccion</td><td>Precio</td><td>Valor</td><td>Animales sacrificados</td><td>Peso(kilogramos)</td><td>x</td></tr>
<tr><td>Bovino</td><td>1,000</td><td>80</td><td>80,000</td><td>8,921,082</td><td>252.617</td><td>z</td></tr>
</table>
</body></html>
"""
_CANNED_BYTES = _CANNED_HTML.encode("iso-8859-1")


@pytest.fixture
def mexico_temp_db(monkeypatch, tmp_path):
    db = tmp_path / "cattle_mexico.db"
    paths = {"mexico": str(db)}
    monkeypatch.setattr(type(settings), "DB_PATHS", property(lambda self: paths))
    return str(db)


@pytest.fixture
def mock_siap(monkeypatch):
    # 不走真实网络 / 代理
    monkeypatch.setattr(cfg_mod, "get_yfinance_proxy", lambda: None)

    async def _mock_fetch_year(session, year, proxy):
        return _CANNED_BYTES

    monkeypatch.setattr(scraper_mod, "_fetch_year", _mock_fetch_year)
    monkeypatch.setenv("MEXICO_SIAP_LIVE", "1")
    yield


def _index_cols(db: str, idx: str) -> list[str]:
    conn = sqlite3.connect(db)
    try:
        rows = conn.execute(f"PRAGMA index_info('{idx}')").fetchall()
        return [r[2] for r in rows]
    finally:
        conn.close()


def test_mexico_siap_end_to_end_collector(mexico_temp_db, mock_siap):
    """完整链路：collect() 应入库 14 行真实 SIAP 数据并判定 success。

    注：collect() 的总 rows_inserted 在首跑时会把「adapter 写入(14)」与
    「_collect_table 全表重算(14)」累加（既有 collector 计账特性，非本源特有），
    故此处以 DB 真相（14 行 SIAP）为准，不卡 rows_inserted 绝对值。
    """
    result = asyncio.run(MexicoCollector().collect(full_refresh=True))

    assert result.success is True, f"collect failed: {result.error_message}"
    assert result.rows_errors == 0
    assert result.rows_inserted + result.rows_updated >= 14

    # DB 校验（真相来源）
    conn = sqlite3.connect(mexico_temp_db)
    try:
        cur = conn.cursor()
        cur.execute("SELECT source, COUNT(*) FROM mexico_slaughter GROUP BY source")
        assert dict(cur.fetchall()) == {"SIAP": 14}

        # 自修复索引必须存在且为 5 列
        cur.execute("PRAGMA index_list('mexico_slaughter')")
        idx_names = [r[1] for r in cur.fetchall()]
        assert "uq_mexico_slaughter_full" in idx_names
        cols = _index_cols(mexico_temp_db, "uq_mexico_slaughter_full")
        assert cols == ["date", "state", "species", "category", "source"], cols

        # 数据真实性：解析出的头数应正确写入
        cur.execute(
            "SELECT head_count, carcass_weight_kg FROM mexico_slaughter WHERE source='SIAP' AND date='2024-01-01'"
        )
        h, w = cur.fetchone()
        assert h == 8921082
        assert abs(w - 252.617) < 1e-6
    finally:
        conn.close()


def test_mexico_siap_idempotent_rerun_success(mexico_temp_db, mock_siap):
    """首次 full_refresh 入库后，再次 full_refresh 应判 success（幂等，不误报守卫）。"""
    asyncio.run(MexicoCollector().collect(full_refresh=True))
    second = asyncio.run(MexicoCollector().collect(full_refresh=True))

    # 第二次：所有行命中唯一键 -> 抓取器幂等覆盖(updated=14)，新写入(inserted)=0，errors=0。
    # 注：测试无 DB session，collector 的 _collect_table 会把整表重算进 rows_inserted
    # （既有 collector 计账特性，生产有 checkpoint 时不重复计），故此处看 updated 与 DB 真相。
    assert second.rows_updated == 14
    assert second.rows_errors == 0
    # updated>0 使 evaluate_fetch_success 的 written>0，自然通过 SILENT-ZERO-GUARD
    assert second.success is True, f"idempotent rerun mis-flagged: {second.error_message}"

    # DB 仍为 14 行（无重复写入）
    conn = sqlite3.connect(mexico_temp_db)
    try:
        cur = conn.cursor()
        cur.execute("SELECT source, COUNT(*) FROM mexico_slaughter GROUP BY source")
        assert dict(cur.fetchall()) == {"SIAP": 14}
    finally:
        conn.close()


def test_mexico_siap_distinguishes_faostat_placeholder(mexico_temp_db, mock_siap):
    """唯一键含 source 列：SIAP 与 FAOSTAT 占位行可共存、互不覆盖。"""
    asyncio.run(MexicoCollector().collect(full_refresh=True))

    conn = sqlite3.connect(mexico_temp_db)
    try:
        conn.execute(
            "INSERT INTO mexico_slaughter (date, state, species, category, head_count, "
            "carcass_weight_kg, unit, source) VALUES (?,?,?,?,?,?,?,?) "
            "ON CONFLICT(date, state, species, category, source) DO UPDATE SET head_count=excluded.head_count",
            ("2024-01-01", "", "Cattle", "All", 999, 1.0, "HEAD", "FAOSTAT"),
        )
        conn.commit()
        cur = conn.cursor()
        cur.execute("SELECT source, COUNT(*) FROM mexico_slaughter GROUP BY source")
        assert dict(cur.fetchall()) == {"SIAP": 14, "FAOSTAT": 1}
    finally:
        conn.close()
