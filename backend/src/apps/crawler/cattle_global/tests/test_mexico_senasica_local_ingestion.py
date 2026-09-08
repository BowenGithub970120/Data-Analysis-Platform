"""墨西哥 SIAP/SENASICA 本地文件接入（真实源）自测。

验证 `local_slaughter.fetch_local_slaughter` 在 `MEXICO_SIAP_DATA_URL`（本地文件）
或 `MEXICO_SIAP_DATA_DIR`（本地目录）配置下，能真实解析 Excel/CSV 并写入
`mexico_slaughter`，且 source 标记为官方源（'SIAP'），不臆造数据。
"""

from __future__ import annotations

import asyncio
import sqlite3

from backend.src.apps.crawler.cattle_global.infrastructure.adapters.mexico_senasica import (
    _MEXICO_SLAUGHTER_DDL,
)
from backend.src.apps.crawler.cattle_global.infrastructure.shared.local_slaughter import (
    _parse_date,
    fetch_local_slaughter,
)


def _make_db(tmp_path):
    db = tmp_path / "cattle_mexico.db"
    conn = sqlite3.connect(str(db))
    conn.execute(_MEXICO_SLAUGHTER_DDL)
    conn.commit()
    return conn


_CSV = "date,state,head_count,carcass_weight_kg\n2025-03,AL,1200,300.5\n2025-07,AL,1300,305.0\n2025-11,BC,800,310.2\n"


def test_parse_date_preserves_month():
    """回归：裸年-月（2025-02 等）不得塌缩到 1 月，否则月度真实数据全损。"""
    assert _parse_date("2025-01") == "2025-01-01"
    assert _parse_date("2025-02") == "2025-02-01"
    assert _parse_date("2025-07") == "2025-07-01"
    assert _parse_date("2025-11") == "2025-11-01"
    assert _parse_date("2025-03-15") == "2025-03-01"
    assert _parse_date("03/2025") == "2025-03-01"
    assert _parse_date("202503") == "2025-03-01"
    assert _parse_date("2025") == "2025-01-01"
    assert _parse_date("not-a-date") is None


def test_mexico_local_file_url_ingests(tmp_path):
    """MEXICO_SIAP_DATA_URL 指向本地 CSV → 真实写入 3 行，source=SIAP。"""
    conn = _make_db(tmp_path)
    csvp = tmp_path / "senasica_bovino.csv"
    csvp.write_text(_CSV, encoding="utf-8")

    ins, skp, err = asyncio.run(
        fetch_local_slaughter(
            session=None,
            conn=conn,
            table="mexico_slaughter",
            geo_column="state",
            candidate_urls=[str(csvp)],
            proxy_url=None,
            source_label="SIAP",
        )
    )
    assert err == 0, (ins, skp, err)
    assert ins == 3, (ins, skp, err)

    rows = conn.execute("SELECT state, head_count, source FROM mexico_slaughter ORDER BY state, date").fetchall()
    assert len(rows) == 3
    assert all(r[2] == "SIAP" for r in rows)
    assert rows[0] == ("AL", 1200, "SIAP")
    conn.close()


def test_mexico_local_dir_env_ingests(tmp_path, monkeypatch):
    """MEXICO_SIAP_DATA_DIR 指向本地目录 → 目录内首个可解析文件被读取。"""
    conn = _make_db(tmp_path)
    d = tmp_path / "senasica_drop"
    d.mkdir()
    (d / "cierre_pecuario_2025.csv").write_text(_CSV, encoding="utf-8")
    monkeypatch.setenv("MEXICO_SIAP_DATA_DIR", str(d))

    # 第一个候选是真实 HTTP（不可用），但本地目录已插入到最前，应优先读盘。
    ins, skp, err = asyncio.run(
        fetch_local_slaughter(
            session=None,
            conn=conn,
            table="mexico_slaughter",
            geo_column="state",
            candidate_urls=["http://example.invalid/nope.csv"],
            proxy_url=None,
            source_label="SIAP",
        )
    )
    assert err == 0, (ins, skp, err)
    assert ins == 3, (ins, skp, err)
    assert conn.execute("SELECT COUNT(*) FROM mexico_slaughter WHERE source='SIAP'").fetchone()[0] == 3
    conn.close()


def test_mexico_local_file_xlsx_ingests(tmp_path):
    """本地 XLSX 也能解析（openpyxl 可用时）。"""
    try:
        from openpyxl import Workbook
    except ImportError:
        import pytest

        pytest.skip("openpyxl 不可用，跳过 XLSX 用例")

    conn = _make_db(tmp_path)
    xlsx = tmp_path / "senasica_bovino.xlsx"
    wb = Workbook()
    ws = wb.active
    ws.append(["date", "state", "head_count", "carcass_weight_kg"])
    ws.append(["2025-03", "AL", 1400, 298.0])
    ws.append(["2025-03", "BC", 900, 312.0])
    wb.save(str(xlsx))

    ins, skp, err = asyncio.run(
        fetch_local_slaughter(
            session=None,
            conn=conn,
            table="mexico_slaughter",
            geo_column="state",
            candidate_urls=[str(xlsx)],
            proxy_url=None,
            source_label="SIAP",
        )
    )
    assert err == 0, (ins, skp, err)
    assert ins == 2, (ins, skp, err)
    assert conn.execute("SELECT COUNT(*) FROM mexico_slaughter WHERE source='SIAP'").fetchone()[0] == 2
    conn.close()


def test_real_ingest_purges_placeholder_seed(tmp_path):
    """单源保证（指令①：不混源）：真实 SIAP 入库后，清掉 FAOSTAT 占位种子，
    mexico_slaughter 只保留 SIAP 单一数据源，杜绝「同一字段混合多个源」。"""
    import logging

    from backend.src.apps.crawler.cattle_global.infrastructure.shared.country_adapter_base import (
        BaseCountryAdapter,
        CountryAdapterConfig,
    )

    conn = _make_db(tmp_path)
    # 既有 FAOSTAT 占位种子（与线上 96 行同款：单一 National/All 桶，source 默认 FAOSTAT）
    conn.execute(
        "INSERT INTO mexico_slaughter (date, state, species, category, head_count, source) "
        "VALUES ('2024-01-01','National','Cattle','','999','FAOSTAT')"
    )
    conn.execute(
        "INSERT INTO mexico_slaughter (date, state, species, category, head_count, source) "
        "VALUES ('2024-02-01','National','Cattle','','888','FAOSTAT')"
    )
    conn.commit()
    assert conn.execute("SELECT COUNT(*) FROM mexico_slaughter WHERE source='FAOSTAT'").fetchone()[0] == 2

    csvp = tmp_path / "senasica_bovino.csv"
    csvp.write_text(_CSV, encoding="utf-8")

    ins, skp, err = asyncio.run(
        fetch_local_slaughter(
            session=None,
            conn=conn,
            table="mexico_slaughter",
            geo_column="state",
            candidate_urls=[str(csvp)],
            proxy_url=None,
            source_label="SIAP",
        )
    )
    assert ins == 3 and err == 0, (ins, skp, err)

    # 复刻 fetch() 中「真实源入库后清非本源」逻辑
    cfg = CountryAdapterConfig(
        module_name="mexico_senasica",
        log_module_prefix="Mexico SENASICA",
        country_name="Mexico",
        source_label="SIAP",
        slaughter_ddl=_MEXICO_SLAUGHTER_DDL,
        exports_ddl="",
        slaughter_table="mexico_slaughter",
        exports_table="mexico_exports",
        geo_column="state",
        env_url_var="MEXICO_SIAP_DATA_URL",
        candidate_urls=[],
        reporter_m49=484,
        fallback_message="x",
    )
    adapter = BaseCountryAdapter(cfg, logging.getLogger("test"))
    adapter._purge_non_source_rows(conn, "mexico_slaughter", "SIAP")

    # 只剩 SIAP 真实数据，FAOSTAT 占位被清 → 单源
    rows = conn.execute("SELECT source FROM mexico_slaughter").fetchall()
    assert all(r[0] == "SIAP" for r in rows)
    assert conn.execute("SELECT COUNT(*) FROM mexico_slaughter WHERE source='FAOSTAT'").fetchone()[0] == 0
    assert conn.execute("SELECT COUNT(*) FROM mexico_slaughter WHERE source='SIAP'").fetchone()[0] == 3
    conn.close()
