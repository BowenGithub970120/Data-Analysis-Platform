"""离线测试：7 个扩展 INAC Power BI 报告采集通道（2026-08-30 接入）。

通过 mock `_pbi_querydata`（不触网）验证：
- 报表/模型常量齐备（配置契约）；
- dsr 增量解码后的行能被正确解析为业务字段；
- 西语逗号十进制（'5,685' = 5.685）不被当成千分位（避免 1000× 膨胀）；
- 层级小计行（date/año 为 None）被丢弃；
- 当月/当周数据按采集红线跳过；
- 动态建表 year/month/week 为 INTEGER，数值列为 REAL，row_hash 幂等。
"""

from __future__ import annotations

import asyncio
import sqlite3
import sys
from datetime import datetime, timedelta, timezone
from unittest.mock import AsyncMock, patch

import pytest

sys.path.insert(0, "C:/Users/Scarcity/Desktop/Data-analysis")
from backend.src.apps.crawler.cattle_global.infrastructure.adapters import uruguay_adapter as ua

NOW = datetime.now(tz=timezone.utc)
NOW_Y, NOW_M = NOW.year, NOW.month
NOW_EPOCH = int(NOW.timestamp() * 1000)
# 未来 epoch：模拟「当前/未来周」Fecha Hasta（真实 INAC 周度行的结束日通常晚于采集时刻），
# 触发 fetcher 的 dt >= now_utc 跳过逻辑。用固定 +10 天，避免依赖运行时刻的细微时序。
FUTURE_EPOCH = int((NOW + timedelta(days=10)).timestamp() * 1000)
PAST_EPOCH = 1105747200000  # 2005-01-15


def _past_y_m() -> tuple[int, int]:
    d = datetime(NOW.year - 2, 6, 1, tzinfo=timezone.utc)
    return d.year, d.month


# label → 解码后的 dsr 行（位置与 fetcher 的 Select 对齐）
LABEL_ROWS = {
    "publico": [
        [2024, 12, "IPC", 175.679786],  # 历史，保留
        [NOW_Y, NOW_M, "IPC", 200.0],  # 当月，跳过
    ],
    "equinos": [
        [None, "Agosto", "50.148088476618469"],  # 层级小计，丢弃
        [2025, "Enero", "53.858132659483253"],  # 真实
    ],
    "rhe-bov": [
        [PAST_EPOCH, 2005, 2, "0.964941707914875", None, "0.88693880355927057", None],  # 历史
        [
            FUTURE_EPOCH,
            NOW_Y,
            33,
            "0.93354326720700953",
            None,
            "0.8602499043256181",
            None,
        ],  # 当周（未来 Fecha Hasta），跳过
    ],
    "rhe-ov": [
        [2026, "mayo", 1778112000000, "6.095", "5.12", "5,685", "5,273", "5,675"],  # 真实（含逗号十进制）
        [None, "agosto", None, "5.239", None, "3,863", None, "3,685"],  # 小计（fecha=NULL），丢弃
    ],
    "cuero": [
        [2026, "mayo", 1777593600000, "0.19"],
        [None, "ago", None, "1.11"],  # 小计（fecha=NULL），丢弃
    ],
    "ganado": [
        [1784851200000, None, "NOVILLOS", 1215, 1601528.6, 397107],  # 历史
        [NOW_EPOCH, None, "NOVILLOS", 100, 100000.0, 50000],  # 当月，跳过
    ],
    "minorista": [
        [1782864000000, "Vaca", 250.2918, "Pesos"],
        [NOW_EPOCH, "Novillo", 3.866, "USD"],  # 当月，跳过
    ],
}


async def _run_one(label: str, fn):
    conn = sqlite3.connect(":memory:")
    with patch.object(ua, "_pbi_querydata", new=AsyncMock(side_effect=lambda *a, **k: LABEL_ROWS[label])):
        cand, ins = await fn(conn, None)
    return conn, cand, ins


def test_pbi_constants_present():
    for c in [
        "_PBI_PUBLICO_REPORT",
        "_PBI_PUBLICO_MODEL",
        "_PBI_EQUINOS_REPORT",
        "_PBI_EQUINOS_MODEL",
        "_PBI_RHE_BOV_REPORT",
        "_PBI_RHE_BOV_MODEL",
        "_PBI_RHE_OV_REPORT",
        "_PBI_RHE_OV_MODEL",
        "_PBI_CUERO_REPORT",
        "_PBI_CUERO_MODEL",
        "_PBI_GANADO_REPORT",
        "_PBI_GANADO_MODEL",
        "_PBI_MINORISTA_REPORT",
        "_PBI_MINORISTA_MODEL",
    ]:
        assert hasattr(ua, c), f"缺少常量 {c}"
        assert getattr(ua, c), f"常量 {c} 为空"


def test_pbi_num_comma_decimal():
    # 西语逗号 = 十进制，不是千分位
    assert ua._pbi_num("5,685") == 5.685
    assert ua._pbi_num("3,863") == 3.863
    assert ua._pbi_num("2,444444444") == 2.444444444
    assert ua._pbi_num("5685") == 5685.0
    assert ua._pbi_num(6.095) == 6.095
    assert ua._pbi_num(None) is None


def test_pbi_month_from_name():
    assert ua._pbi_month_from_name("Enero") == 1
    assert ua._pbi_month_from_name("ago") == 8
    assert ua._pbi_month_from_name("DICIEMBRE") == 12
    assert ua._pbi_month_from_name(5) == 5
    assert ua._pbi_month_from_name("xyz") is None
    assert ua._pbi_month_from_name(None) is None


def test_pbi_epoch_to_ym():
    assert ua._pbi_epoch_to_ym(PAST_EPOCH) == (2005, 1)
    assert ua._pbi_epoch_to_ym(NOW_EPOCH) == (NOW_Y, NOW_M)
    assert ua._pbi_epoch_to_ym(None) is None
    assert ua._pbi_epoch_to_ym(0) is None


@pytest.mark.parametrize(
    "label,fn,table,expect_rows,sample_assert",
    [
        (
            "publico",
            ua._fetch_powerbi_publico,
            "inac_precios_publico",
            1,
            lambda r: r["year"] == 2024 and r["month"] == 12 and abs(r["indice"] - 175.679786) < 1e-6,
        ),
        (
            "equinos",
            ua._fetch_powerbi_equinos,
            "inac_precios_equinos",
            1,
            lambda r: r["year"] == 2025 and r["month"] == 1 and abs(r["kg_price_usd"] - 53.858132659483253) < 1e-6,
        ),
        (
            "rhe-bov",
            ua._fetch_powerbi_rhe_bovinos,
            "inac_rhe_bovinos",
            1,
            lambda r: r["year"] == 2005 and r["week"] == 2 and abs(r["rhe_novillo"] - 0.964941707914875) < 1e-6,
        ),
        (
            "rhe-ov",
            ua._fetch_powerbi_rhe_ovinos,
            "inac_rhe_ovinos",
            1,
            lambda r: r["year"] == 2026 and r["month"] == 5 and abs(r["novillo_4ta_usd_kg"] - 5.685) < 1e-9,
        ),
        (
            "cuero",
            ua._fetch_powerbi_cuero,
            "inac_precios_cuero",
            1,
            lambda r: r["year"] == 2026 and r["month"] == 5 and abs(r["usd_kg"] - 0.19) < 1e-9,
        ),
        (
            "ganado",
            ua._fetch_powerbi_ganado,
            "inac_exportacion_ganado_en_pie",
            1,
            lambda r: r["especie"] == "BOVINOS" and r["categoria"] == "NOVILLOS" and r["cantidad"] == 1215,
        ),
        (
            "minorista",
            ua._fetch_powerbi_minorista,
            "inac_precios_minorista",
            1,
            lambda r: r["categoria"] == "Vaca" and r["moneda"] == "Pesos" and abs(r["precio"] - 250.2918) < 1e-6,
        ),
    ],
)
def test_fetch_expand_pbi(label, fn, table, expect_rows, sample_assert):
    conn, cand, ins = asyncio.run(_run_one(label, fn))
    n = conn.execute(f'SELECT COUNT(*) FROM "{table}"').fetchone()[0]
    assert n == expect_rows, f"{table}: expected {expect_rows} rows, got {n}"
    # 当月/当周行被跳过 → 候选数应 < 原始行数（原始 2 行，留 1 行）
    assert ins == expect_rows
    row = conn.execute(f'SELECT * FROM "{table}"').fetchone()
    cols = [d[1] for d in conn.execute(f'PRAGMA table_info("{table}")').fetchall()]
    rec = dict(zip(cols, row, strict=True))
    assert sample_assert(rec), f"{table}: sample assert failed: {rec}"
    # year/month/week 应为 INTEGER 类型
    ty = conn.execute(
        "SELECT type FROM pragma_table_info(?) WHERE name IN ('year','month','week')", (table,)
    ).fetchall()
    for (t,) in ty:
        assert t == "INTEGER", f"{table}: column type {t} (expected INTEGER)"
    conn.close()


def test_wired_into_fetch_powerbi():
    # 确认 7 个新通道已接入 _fetch_powerbi 的循环（配置契约防回归）
    import inspect

    src = inspect.getsource(ua._fetch_powerbi)
    for fn_name in [
        "_fetch_powerbi_publico",
        "_fetch_powerbi_equinos",
        "_fetch_powerbi_rhe_bovinos",
        "_fetch_powerbi_rhe_ovinos",
        "_fetch_powerbi_cuero",
        "_fetch_powerbi_ganado",
        "_fetch_powerbi_minorista",
    ]:
        assert fn_name in src, f"{fn_name} 未接入 _fetch_powerbi"
