"""离线测试：INE（乌拉圭国家统计所）官方 IPC 采集通道（2026-08-30 接入）。

背景：INAC Power BI 的 preciospbi 实体停更于 2024-12（已实拉上游确认），官方
通胀序列改由 INE 直连补。本测试通过 mock 下载（不触网）验证：

- 官方 URL 常量指向 www5.ine.gub.uy 的 Base Octubre 2022=100 文件；
- xlsx 解析正确（year/month/indice/var_mensual/var_12m，西语表头偏移）；
- 早于 _INE_IPC_START_YEAR 的历史行被丢弃（1937 起的 1e-07 量级值会毁掉图表刻度）；
- 当月数据被跳过（INE 次月初才发布，提前写会拿到不完整值）；
- 幂等：二次运行 inserted=0/skipped=N，UNIQUE(year, month) 防重复；
- 数据源隔离：datasource='INE_Uruguay'，与 INAC 的 'INAC_Uruguay' 不混；
- 失败路径（HTTP 非 200 / 解析 0 行）返回 errors=1 且拒绝落库。
"""

from __future__ import annotations

import asyncio
import datetime as dt
import io
import sqlite3
import sys
from unittest.mock import patch

import pytest

sys.path.insert(0, "C:/Users/Scarcity/Desktop/Data-analysis")
from backend.src.apps.crawler.cattle_global.infrastructure.adapters import uruguay_adapter as ua

NOW = dt.datetime.now()
NOW_Y, NOW_M = NOW.year, NOW.month


def _make_xlsx(rows: list[tuple[dt.datetime, float | None, float | None, float | None, float | None]]) -> bytes:
    """构造与 INE 官方文件同布局的 xlsx（前 8 行标题/表头，数据自第 9 行起）。"""
    import openpyxl

    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "IPC_Cua 2.0"
    ws.append(["Índice de Precios del Consumo"])
    ws.append(["Total País"])
    ws.append(["Índice General y variación mensual"])
    ws.append(["Base Octubre 2022 = 100"])
    ws.append(["Período: desde Julio 1937"])
    ws.append([])
    ws.append(["", "Número", "Variaciones"])
    ws.append(["Mes y año", "Índice", "Mensual", "Acum. año", "Acum.12 meses", "Trimestre"])
    for d, idx, mensual, acum_anio, acum12 in rows:
        ws.append([d, idx, mensual, acum_anio, acum12, None])
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


# 覆盖各类边界：史前行 / 正常历史 / 空索引 / 当月
SAMPLE_ROWS = [
    (dt.datetime(1937, 7, 1), 1.5944905510202967e-07, None, None, None),  # 早于起点，丢弃
    (dt.datetime(2024, 12, 1), 114.31555218, -0.09348866, 3.65, 3.64787255),  # 保留
    (dt.datetime(2025, 6, 1), 113.30589616, -0.08817307, 1.2, 4.58580794),  # 保留
    (dt.datetime(2025, 7, 1), None, None, None, None),  # 索引为空，丢弃
    (dt.datetime(NOW_Y, NOW_M, 1), 999.0, 0.1, 0.2, 0.3),  # 当月，跳过
]


class _FakeResp:
    def __init__(self, data: bytes, status: int = 200) -> None:
        self._data = data
        self.status = status

    async def read(self) -> bytes:
        return self._data

    async def __aenter__(self):
        return self

    async def __aexit__(self, *exc) -> bool:
        return False


class _FakeSession:
    def __init__(self, data: bytes, status: int = 200) -> None:
        self._data = data
        self._status = status

    def get(self, *args, **kwargs):
        return _FakeResp(self._data, self._status)

    async def __aenter__(self):
        return self

    async def __aexit__(self, *exc) -> bool:
        return False


@pytest.fixture
def db(tmp_path):
    conn = sqlite3.connect(str(tmp_path / "t.db"))
    yield conn
    conn.close()


def test_official_url_contract():
    """官方 URL 必须指向 INE 官方域名的 Base Octubre 2022=100 文件。"""
    assert "www5.ine.gub.uy" in ua._INE_IPC_URL
    assert "IPC" in ua._INE_IPC_URL
    assert "Base%20Octubre%202022=100" in ua._INE_IPC_URL
    assert ua._INE_IPC_URL.endswith(".xlsx")
    assert ua._INE_IPC_START_YEAR == 2016  # 与 inac_precios_publico 起点对齐


def test_parse_extracts_columns_and_filters():
    """解析：列偏移正确 + 丢弃史前行与空索引行。"""
    rows = ua._parse_ine_ipc_xlsx(_make_xlsx(SAMPLE_ROWS))
    got = {(r["year"], r["month"]): r for r in rows}
    # 当月被跳过是在 _fetch_ine_ipc 里做的，parse 阶段只过滤起点年份与空索引
    assert (1937, 7) not in got  # 早于起点
    assert (2025, 7) not in got  # 索引为空
    assert set(got) == {(2024, 12), (2025, 6), (NOW_Y, NOW_M)}
    r = got[(2025, 6)]
    assert r["indice"] == pytest.approx(113.305896, abs=1e-6)
    assert r["var_mensual"] == pytest.approx(-0.088173, abs=1e-6)
    assert r["var_12m"] == pytest.approx(4.585808, abs=1e-6)
    assert r["datasource"] == "INE_Uruguay"
    assert r["dataset"] == "ine_ipc"


def test_fetch_inserts_and_skips_current_month(db):
    """落库：当月跳过、数据源独立标记。"""
    with patch("aiohttp.ClientSession", return_value=_FakeSession(_make_xlsx(SAMPLE_ROWS))):
        inserted, skipped, errors = asyncio.run(ua._fetch_ine_ipc(db))
    assert errors == 0
    assert inserted == 2
    cur = db.cursor()
    cur.execute("SELECT year, month, indice FROM ine_ipc ORDER BY year, month")
    assert cur.fetchall() == [(2024, 12, 114.315552), (2025, 6, 113.305896)]
    cur.execute("SELECT DISTINCT datasource FROM ine_ipc")
    assert [r[0] for r in cur.fetchall()] == ["INE_Uruguay"]  # 禁混源：不写 INAC


def test_fetch_idempotent(db):
    """幂等：二次运行 0 新增，行数不变（UNIQUE(year, month) 生效）。"""
    data = _make_xlsx(SAMPLE_ROWS)
    with patch("aiohttp.ClientSession", return_value=_FakeSession(data)):
        first = asyncio.run(ua._fetch_ine_ipc(db))
    with patch("aiohttp.ClientSession", return_value=_FakeSession(data)):
        second = asyncio.run(ua._fetch_ine_ipc(db))
    assert first[0] == 2
    assert second == (0, 2, 0)  # inserted=0, skipped=2, errors=0
    cur = db.cursor()
    cur.execute("SELECT COUNT(*) FROM ine_ipc")
    assert cur.fetchone()[0] == 2


def test_table_has_unique_business_key(db):
    """表结构：UNIQUE(year, month) 是幂等的最终防线。"""
    with patch("aiohttp.ClientSession", return_value=_FakeSession(_make_xlsx(SAMPLE_ROWS))):
        asyncio.run(ua._fetch_ine_ipc(db))
    cur = db.cursor()
    cur.execute("SELECT sql FROM sqlite_master WHERE name='ine_ipc'")
    sql = cur.fetchone()[0]
    assert "UNIQUE(year, month)" in sql


def test_http_error_returns_error(db):
    """HTTP 非 200 → errors=1，不静默当成功。"""
    with patch("aiohttp.ClientSession", return_value=_FakeSession(b"", status=500)):
        assert asyncio.run(ua._fetch_ine_ipc(db)) == (0, 0, 1)


def test_zero_rows_rejected(db):
    """解析 0 行 → errors=1 且拒绝落库（防静默丢数据）。"""
    only_old = [(dt.datetime(1937, 7, 1), 1.59e-07, None, None, None)]
    with patch("aiohttp.ClientSession", return_value=_FakeSession(_make_xlsx(only_old))):
        assert asyncio.run(ua._fetch_ine_ipc(db)) == (0, 0, 1)
    cur = db.cursor()
    cur.execute("SELECT name FROM sqlite_master WHERE name='ine_ipc'")
    assert cur.fetchone() is None
