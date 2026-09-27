"""单测：_fetch_annual_faena_xlsx（INAC 年度分部门屠宰 1991→今）。

用本地 data/cattle_global/cattle_uruguay.db 现有 3 张年度表历史快照行作为 fixture，
mock 下载函数（_load_annual_faena_rows）返回 fixture 行，验证：
  - 按 year 分段到 3 张表（<=2000 / ==2001 / >=2002）
  - 幂等 upsert（row_hash + _insert_rows INSERT OR IGNORE）：重跑 0 新插入
  - 落库行列名匹配 COLUMN_MAPPINGS（year/department/category/dentition/head_count）
  - row_hash 唯一且非空

真实抓取需在可联网环境运行一次验证（沙箱联网被拦），本测试不触网。
"""

from __future__ import annotations

import asyncio
import sqlite3
from pathlib import Path

import openpyxl
import pytest
import xlrd

from backend.src.apps.crawler.cattle_global.infrastructure.adapters import uruguay_adapter
from backend.src.apps.crawler.cattle_global.infrastructure.adapters.uruguay_adapter import (
    COLUMN_MAPPINGS,
    _fetch_annual_faena_xlsx,
    _parse_annual_faena_xlsx,
)

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent  # backend/tests -> backend -> 项目根
REAL_DB = PROJECT_ROOT / "data" / "cattle_global" / "cattle_uruguay.db"

ANNUAL_TABLES = [
    "inac_annual_slaughter_faenaxdpto_1991_al_2000",
    "inac_annual_slaughter_faenaxdpto_2001",
    "inac_annual_slaughter_faenaxdpto_2002_en_adelante",
]


def _year_to_table(year: int) -> str:
    """与 uruguay_adapter._ANNUAL_FAENA_TABLES 完全一致的 year→表映射。"""
    if year <= 2000:
        return "inac_annual_slaughter_faenaxdpto_1991_al_2000"
    if year == 2001:
        return "inac_annual_slaughter_faenaxdpto_2001"
    return "inac_annual_slaughter_faenaxdpto_2002_en_adelante"


def _load_fixture_rows() -> list[dict]:
    """从真实 DB 读取 3 张年度表的历史快照真实数据行，作为 mock 下载的 fixture。

    过滤标题/元数据行（year 非数字），year→int、head_count→float，并按 5 元组去重。
    """
    real = sqlite3.connect(str(REAL_DB))
    rows: list[dict] = []
    try:
        for table in ANNUAL_TABLES:
            for year, dept, cat, dent, head in real.execute(
                f"SELECT year, department, category, dentition, head_count FROM '{table}'"
            ):
                try:
                    y = int(float(year))  # type: ignore[arg-type]
                except (TypeError, ValueError):
                    continue  # 标题/元数据/合计行
                try:
                    h = float(head) if head not in (None, "") else 0.0  # type: ignore[arg-type]
                except (TypeError, ValueError):
                    h = 0.0
                rows.append(
                    {
                        "year": y,
                        "department": dept or "",
                        "category": cat or "",
                        "dentition": dent or "",
                        "head_count": h,
                    }
                )
    finally:
        real.close()

    # 去重（历史快照中可能含完全重复行，避免 INSERT OR IGNORE 使行数 ≠ fixture 数）
    seen: set[tuple] = set()
    deduped: list[dict] = []
    for r in rows:
        key = (r["year"], r["department"], r["category"], r["dentition"], r["head_count"])
        if key in seen:
            continue
        seen.add(key)
        deduped.append(r)
    return deduped


@pytest.fixture
def fixture_rows() -> list[dict]:
    return _load_fixture_rows()


@pytest.fixture
def temp_annual_db(tmp_path: Path) -> sqlite3.Connection:
    """用真实 DB 的建表 DDL 在临时文件库复刻 3 张年度表（无 row_hash），供 upsert 测试。

    Q3 v2：另应用 cattle_uruguay/0002_fetch_state_v2.sql 建 fetch_state_v2，
    使 _fetch_annual_faena_xlsx 经公共层 write_fetch_state_v2 写入落库
    （公共层自开连接写 v2，故须用文件库而非 :memory:，且 v2 表须先建好）。
    """
    real = sqlite3.connect(str(REAL_DB))
    db_path = tmp_path / "u_annual.db"
    temp = sqlite3.connect(str(db_path))
    temp.execute("PRAGMA foreign_keys=ON")
    try:
        for table in ANNUAL_TABLES:
            sql = real.execute("SELECT sql FROM sqlite_master WHERE type='table' AND name=?", (table,)).fetchone()[0]
            temp.execute(sql)
    finally:
        real.close()
    temp.commit()

    # Q3 v2：建 fetch_state_v2（公共层写入目标），经迁移 SQL 而非内联 DDL。
    migration_sql = (
        PROJECT_ROOT
        / "backend"
        / "src"
        / "db"
        / "migrations"
        / "cattle_global"
        / "cattle_uruguay"
        / "0002_fetch_state_v2.sql"
    )
    for stmt in migration_sql.read_text(encoding="utf-8").split(";"):
        if stmt.strip():
            temp.execute(stmt)
    temp.commit()

    yield temp
    temp.close()


def test_annual_faena_split_and_upsert(
    fixture_rows: list[dict], temp_annual_db: sqlite3.Connection, monkeypatch: pytest.MonkeyPatch
) -> None:
    """验证 _fetch_annual_faena_xlsx 按 year 分段 + 幂等 upsert + 列匹配 COLUMN_MAPPINGS。"""

    # mock 下载+解析：每次返回 fixture 深拷贝（避免 _insert_rows 就地写 row_hash 污染源 fixture）
    async def fake_load() -> list[dict]:
        return [dict(r) for r in fixture_rows]

    monkeypatch.setattr(uruguay_adapter, "_load_annual_faena_rows", fake_load)

    # 各表期望行数（按 year 分段统计）
    expected = {t: 0 for t in ANNUAL_TABLES}
    for r in fixture_rows:
        expected[_year_to_table(r["year"])] += 1
    total_expected = sum(expected.values())
    assert total_expected > 0, "fixture 不应为空（真实 DB 含历史快照行）"

    # 首次运行
    inserted, skipped, errors = asyncio.run(_fetch_annual_faena_xlsx(temp_annual_db))
    assert errors == 0
    assert inserted == total_expected, f"首跑插入 {inserted} != 期望 {total_expected}"
    assert skipped == 0

    # 逐表校验行数 + 列匹配 COLUMN_MAPPINGS + row_hash 唯一非空
    for table in ANNUAL_TABLES:
        count = temp_annual_db.execute(f"SELECT COUNT(*) FROM '{table}'").fetchone()[0]
        assert count == expected[table], f"{table} 行数 {count} != 期望 {expected[table]}"
        cols = {r[1] for r in temp_annual_db.execute(f"PRAGMA table_info('{table}')").fetchall()}
        for col in COLUMN_MAPPINGS[table]:
            assert col in cols, f"{table} 缺少列 {col}（COLUMN_MAPPINGS 要求）"
        assert "row_hash" in cols, f"{table} 缺少 row_hash 列"
        nulls = temp_annual_db.execute(f"SELECT COUNT(*) FROM '{table}' WHERE row_hash IS NULL").fetchone()[0]
        assert nulls == 0, f"{table} 存在 NULL row_hash"
        uniq = temp_annual_db.execute(f"SELECT COUNT(DISTINCT row_hash) FROM '{table}'").fetchone()[0]
        assert uniq == count, f"{table} row_hash 不唯一（{uniq} != {count}）"

    # 二次运行：幂等，0 新插入，行数不变
    inserted2, _skipped2, errors2 = asyncio.run(_fetch_annual_faena_xlsx(temp_annual_db))
    assert errors2 == 0
    assert inserted2 == 0, f"二次运行不应有新插入，实际 {inserted2}"
    for table in ANNUAL_TABLES:
        count = temp_annual_db.execute(f"SELECT COUNT(*) FROM '{table}'").fetchone()[0]
        assert count == expected[table], f"{table} 二次运行后行数漂移 {count}"


def test_annual_faena_download_error(temp_annual_db: sqlite3.Connection, monkeypatch: pytest.MonkeyPatch) -> None:
    """下载/解析抛异常时应返回 (0, 0, 1) 且不影响既有表。"""

    async def fake_load() -> list[dict]:
        raise RuntimeError("network blocked in sandbox")

    monkeypatch.setattr(uruguay_adapter, "_load_annual_faena_rows", fake_load)
    inserted, skipped, errors = asyncio.run(_fetch_annual_faena_xlsx(temp_annual_db))
    assert errors == 1
    assert inserted == 0
    assert skipped == 0


def test_annual_faena_empty_rows(temp_annual_db: sqlite3.Connection, monkeypatch: pytest.MonkeyPatch) -> None:
    """解析到 0 行应安全跳过（与 _fetch_ine_ipc 一致返回 errors=1），且不写入任何行。"""

    async def fake_load() -> list[dict]:
        return []

    monkeypatch.setattr(uruguay_adapter, "_load_annual_faena_rows", fake_load)
    inserted, skipped, errors = asyncio.run(_fetch_annual_faena_xlsx(temp_annual_db))
    assert errors == 1
    assert inserted == 0
    assert skipped == 0
    for table in ANNUAL_TABLES:
        count = temp_annual_db.execute(f"SELECT COUNT(*) FROM '{table}'").fetchone()[0]
        assert count == 0, f"{table} 空下载不应写入行"


def test_parse_annual_faena_xls_routes_to_xlrd(monkeypatch: pytest.MonkeyPatch) -> None:
    """上游 file/1277 实为 .xls（OLE2），必须走 xlrd 且正确抽取单元格（防 openpyxl BadZipFile 回归）。"""

    class _FakeSheet:
        nrows = 3
        ncols = 5

        def cell_value(self, r: int, c: int):
            if r == 0:
                return ["Año", "Depto", "Categoria", "Denticion", "Cabezas"][c]
            return [1991, "MONTEVIDEO", "NOVILLO", "2", "12345"][c]

    class _FakeBook:
        def sheets(self):
            return [_FakeSheet()]

    monkeypatch.setattr(xlrd, "open_workbook", lambda file_contents: _FakeBook())
    data = b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1" + b"junk"  # OLE2 魔数 → xlrd 分支
    rows = _parse_annual_faena_xlsx(data)
    assert len(rows) == 2
    assert rows[0]["year"] == 1991
    assert rows[0]["head_count"] == 12345.0
    assert rows[0]["department"] == "MONTEVIDEO"
    assert rows[0]["category"] == "NOVILLO"
    assert rows[0]["dentition"] == "2"


def test_parse_annual_faena_xlsx_still_works(monkeypatch: pytest.MonkeyPatch) -> None:
    """非 OLE 字节（.xlsx 分支）仍走 openpyxl 且抽取正确（回归保护，避免改坏既有 .xlsx 路径）。"""

    class _FakeSheet:
        def __init__(self) -> None:
            self._rows = [
                ("Año", "Depto", "Categoria", "Denticion", "Cabezas"),
                (1991, "MONTEVIDEO", "NOVILLO", "2", "12345"),
                (1992, "SALTO", "TERNERA", "4", "67890"),
            ]

        def iter_rows(self, values_only=True):
            for r in self._rows:
                yield r

    class _FakeWB:
        def __init__(self) -> None:
            self.worksheets = [_FakeSheet()]

    monkeypatch.setattr(openpyxl, "load_workbook", lambda *a, **k: _FakeWB())
    data = b"PK\x03\x04notreallyzip"  # 非 OLE 魔数 → openpyxl 分支
    rows = _parse_annual_faena_xlsx(data)
    assert len(rows) == 2
    assert rows[0]["year"] == 1991
    assert rows[0]["head_count"] == 12345.0
    assert rows[1]["year"] == 1992


def test_real_inac_annual_download_parse() -> None:
    """可联网真验：真实下载 file/1277 并解析出 >0 行且含历史年份（<=2000）。

    沙箱无直连外网（_download_annual_faena_xlsx 内 trust_env=False）且代理不稳 →
    抓取抛异常时 skip；在用户联网机器上自动真跑（用户要的最终真实验证）。
    """

    async def _run() -> list[dict]:
        try:
            data = await uruguay_adapter._download_annual_faena_xlsx()
        except Exception as exc:  # 沙箱离线 / 代理不稳
            pytest.skip(f"no network in sandbox: {exc}")
        return _parse_annual_faena_xlsx(data)

    rows = asyncio.run(_run())
    assert len(rows) > 0
    assert min(r["year"] for r in rows) <= 2000
