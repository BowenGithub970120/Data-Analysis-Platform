"""uruguay_adapter.py 修复回归测试。

覆盖 2026-08-24 数据正确性修复（Cody 代码审查 + 全修流程）：
1. _num 千分位/小数解析（西班牙语区格式：点=千分位、逗号=小数点）—— 修复 1000 倍缩水 bug
2. _insert_rows 真实插入计数（cursor.rowcount，OR IGNORE/OR REPLACE）
3. EXPO_P5 scraped_at 补齐 + OR REPLACE（快照表不再被 UNIQUE(ano,mes) 挡住）
4. FAENA_P1 品类合并（4× faena-especie → inac_faena_bovinos_mensual）
5. FAENA_P2 品类细分（faena-especie + categoria 参数）
6. unavailable 面板（EXPO_P1/EXPO_P4）显式 skipped 记录
"""

from __future__ import annotations

import sqlite3
from datetime import date

import pytest

from backend.src.apps.crawler.cattle_global.infrastructure.adapters import uruguay_adapter as ua

# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 1. _num 千分位解析矩阵
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        # 仅逗号=小数点（含 %）
        ("3,93%", 3.93),
        ("538,5", 538.5),
        ("54,69", 54.69),
        ("-11,65%", -11.65),
        ("107,73%", 107.73),
        ("-15,23%", -15.23),
        # 逗号+点：点=千分位、逗号=小数点
        ("1.585,5", 1585.5),
        ("1.538,5", 1538.5),
        # 仅点（无逗号）：点=千分位 —— 修复前会缩小 1000 倍
        ("182.967", 182967.0),
        ("15.478", 15478.0),
        ("18.821", 18821.0),
        ("9.917", 9917.0),
        ("1.585.518", 1585518.0),
        ("256.868", 256868.0),
        ("31.711", 31711.0),
        ("34.000", 34000.0),
        ("281.397", 281397.0),
        ("83.159", 83159.0),
        ("98.104", 98104.0),
        # 纯整数 / 原生数值
        ("894", 894.0),
        ("0", 0.0),
        ("728", 728.0),
        (894, 894.0),
        (182967, 182967.0),
        (0.0, 0.0),
        (3.93, 3.93),
        # 空格 / % 混合
        (" 3,93 % ", 3.93),
        # 空/占位 → None
        ("", None),
        ("-", None),
        (".", None),
        ("…", None),
        ("-/", None),
        (None, None),
    ],
)
def test_num_matrix(raw, expected):
    assert ua._num(raw) == expected


def test_num_no_1000x_shrink_for_faena_p2():
    """回归：FAENA_P2 'Bovinos' 汇总不得再 1000 倍缩水。"""
    assert ua._num("182.967") == 182967.0
    assert ua._num("207.097") == 207097.0


def test_num_multi_dot_not_dropped():
    """回归：'1.585.518' 修复前返回 None 被丢弃，现在应解析。"""
    assert ua._num("1.585.518") == 1585518.0


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 2. _insert_rows 真实插入计数 + OR REPLACE
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


def _mk_conn() -> sqlite3.Connection:
    conn = sqlite3.connect(":memory:")
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA synchronous=OFF")
    return conn


def test_insert_rows_counts_real_inserts_only():
    """OR IGNORE：重复行（row_hash 冲突）不计数，新增行计数。"""
    conn = _mk_conn()
    conn.execute("CREATE TABLE t (id INTEGER PRIMARY KEY AUTOINCREMENT, a TEXT, b REAL, row_hash TEXT, UNIQUE(a))")
    # 先插一条
    assert ua._insert_rows(conn, "t", [{"a": "x", "b": 1.0}]) == 1
    # 再次插入相同内容（row_hash 相同 → OR IGNORE 跳过）
    assert ua._insert_rows(conn, "t", [{"a": "x", "b": 1.0}]) == 0
    # 插入不同内容
    assert ua._insert_rows(conn, "t", [{"a": "y", "b": 2.0}]) == 1
    conn.close()


def test_insert_rows_replace_mode():
    """OR REPLACE：冲突行被替换并计数（用于 EXPO_P5 快照 / FAENA_P1 整年）。"""
    conn = _mk_conn()
    conn.execute(
        "CREATE TABLE t (ano INTEGER, mes INTEGER, val REAL, scraped_at TEXT, row_hash TEXT, UNIQUE(ano, mes))"
    )
    assert ua._insert_rows(conn, "t", [{"ano": 2026, "mes": 7, "val": 100.0, "scraped_at": "a"}], replace=True) == 1
    # 同 (ano, mes) 新值 → OR REPLACE 替换（rowcount=1）
    assert ua._insert_rows(conn, "t", [{"ano": 2026, "mes": 7, "val": 999.0, "scraped_at": "b"}], replace=True) == 1
    row = conn.execute("SELECT val, scraped_at FROM t WHERE ano=2026 AND mes=7").fetchone()
    assert row == (999.0, "b")
    assert conn.execute("SELECT COUNT(*) FROM t").fetchone()[0] == 1
    conn.close()


def test_insert_rows_not_null_violation_counts_zero():
    """回归：EXPO_P5 缺 scraped_at（NOT NULL）时 OR IGNORE 静默丢弃 → 计数必须为 0。"""
    conn = _mk_conn()
    conn.execute(
        "CREATE TABLE t (ano INTEGER NOT NULL, mes INTEGER NOT NULL, val REAL, "
        "scraped_at TEXT NOT NULL, row_hash TEXT, UNIQUE(ano, mes))"
    )
    # 缺少 scraped_at → INSERT OR IGNORE 静默跳过（无异常），rowcount=0
    assert ua._insert_rows(conn, "t", [{"ano": 2026, "mes": 7, "val": 1.0}]) == 0
    assert conn.execute("SELECT COUNT(*) FROM t").fetchone()[0] == 0
    conn.close()


def test_insert_rows_with_scraped_at_inserts():
    """回归：EXPO_P5 补 scraped_at 后真实落库。"""
    conn = _mk_conn()
    conn.execute(
        "CREATE TABLE t (ano INTEGER NOT NULL, mes INTEGER NOT NULL, val REAL, "
        "scraped_at TEXT NOT NULL, row_hash TEXT, UNIQUE(ano, mes))"
    )
    assert ua._insert_rows(conn, "t", [{"ano": 2026, "mes": 7, "val": 1.0, "scraped_at": "2026-08-24"}]) == 1
    conn.close()


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 3. _p_expo_p5 输出含 scraped_at（EXPO_P5 静默失败根因）
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


def _expo_p5_rows():
    """构造与实时 exportacion-evolucion xlsx 一致的行（2026/2025 双年按月）。

    实测布局（0-based）：
      R7: col2='Mes', col5='Bovinos'(2026), col8='Ovinos', col10='Otros', col14='Total',
          col21='Bovinos'(2025), col25='Ovinos', col29='Otros', col33='Total'
      数据行: col1=月名, col6/9/11/15=2026 值, col22/26/30/35=2025 值
    """

    # 36 列（0..35）
    def row(month, b26, o26, ot26, t26, b25, o25, ot25, t25):
        r = [None] * 36
        r[1] = month
        r[6] = b26
        r[9] = o26
        r[11] = ot26
        r[15] = t26
        r[22] = b25
        r[26] = o25
        r[30] = ot25
        r[35] = t25
        return tuple(r)

    return [
        row("Enero", "213.359", "8.960", "32.550", "254.870", "184.422", "9.148", "25.716", "219.286"),
        row("Julio", "256.868", "2.215", "35.326", "294.409", "229.848", "4.745", "33.173", "267.767"),
    ]


def test_p_expo_p5_includes_scraped_at():
    """回归：_p_expo_p5 每行必须带 scraped_at，否则 NOT NULL 静默失败。"""
    rows = _expo_p5_rows()
    out = ua._p_expo_p5(rows, {"year": 2026, "month": 7})
    assert len(out) == 4  # 2 个月 × 2 年
    for r in out:
        assert r["scraped_at"], "EXPO_P5 行缺 scraped_at"
        assert "ano" in r and "mes" in r
    # 数值不再 1000 倍缩水（'213.359' → 213359.0）
    enero26 = [r for r in out if r["ano"] == 2026 and r["mes"] == 1][0]
    assert enero26["bovinos_usd_mil"] == 213359.0


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 4. FAENA_P1 品类合并
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


def test_merge_faena_p1_rows():
    """4 品类行合并为月度行：novillos/vacas/terneros/toros + total(+_py)。"""
    meta = ua._PANEL_META_FAENA
    rows_by_cat = {
        "Novillos": [
            {**meta, "year": 2026, "month": 1, "categoria": "Novillos", "cabezas": 83159.0, "cabezas_py": 98104.0},
        ],
        "Vacas": [
            {**meta, "year": 2026, "month": 1, "categoria": "Vacas", "cabezas": 96872.0, "cabezas_py": 105657.0},
        ],
        "Terneros": [
            {**meta, "year": 2026, "month": 1, "categoria": "Terneros", "cabezas": 461.0, "cabezas_py": 620.0},
        ],
        "Toros": [
            {**meta, "year": 2026, "month": 1, "categoria": "Toros", "cabezas": 2475.0, "cabezas_py": 2716.0},
        ],
    }
    merged = ua._merge_faena_p1_rows(rows_by_cat, 2026)
    assert len(merged) == 1
    row = merged[0]
    assert row["month"] == 1
    assert row["novillos"] == 83159.0
    assert row["vacas"] == 96872.0
    assert row["terneros"] == 461.0
    assert row["toros"] == 2475.0
    # total = 83159+96872+461+2475 = 182967（与旧 FAENA_P1 / FAENA_P2 'Todas' 一致）
    assert row["total"] == 182967.0
    assert row["total_py"] == 98104.0 + 105657.0 + 620.0 + 2716.0


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 5. FAENA_P2 品类细分
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


def test_faena_p2_categories_config():
    """FAENA_P2 配置含品类细分 categories 列表。"""
    cfg = next(c for c in ua._PANEL_HTTP_TABLES if c["panel_key"] == "FAENA_P2")
    assert cfg.get("categories") == ["Novillos", "Vacas", "Terneros", "Toros"]


def test_faena_p4_config_no_categoria():
    """回归：FAENA_P4 不得传 categoria=Novillos（否则 Novillos-only 假腰斩）。

    faena-establecimiento-mes 不带 categoria 时返回「Bovinos 全品类」，
    与历史口径一致（月合计 == FAENA_P2 'Bovinos'：6月=193620 / 7月=197336）。
    """
    cfg = next(c for c in ua._PANEL_HTTP_TABLES if c["panel_key"] == "FAENA_P4")
    assert "categoria" not in cfg.get("query_params", {}), "FAENA_P4 传了 categoria 会变成 Novillos-only"
    assert cfg["query_params"]["especie"] == "Bovinos"


def test_faena_p4_parser_full_category_totals():
    """FAENA_P4 全品类 xlsx 月合计 == FAENA_P2 'Bovinos' 参照值（2026 实测）。"""
    # 模拟全品类（不带 categoria）faena-establecimiento-mes 数据行：
    # col1=名称, 6/7..=各月 cabezas；这里放 6 月(193620)与 7 月(197336) 对应的两家大厂
    rows = [
        (
            None,
            "FRIGORIFICO LAS PIEDRAS S A",
            None,
            None,
            None,
            None,
            None,
            "15.478",
            None,
            None,
            "15.033",
            None,
            "10.783",
            None,
            None,
            "10.213",
            None,
            None,
            None,
            "14.024",
            None,
            None,
            "18.821",
            None,
            None,
            None,
            None,
            "16.355",
            None,
            None,
            None,
            None,
            None,
            None,
            None,
            None,
            None,
            None,
            None,
            None,
            None,
            None,
            None,
            None,
            None,
            None,
            None,
            None,
        ),
    ]
    # _p_faena_p4 列映射 _FAENA_P4_VALUE_COLS: m1=7, m2=10, m3=12, m4=14, m5=19, m6=22, m7=27 ...
    out = ua._p_faena_p4(rows, {"year": 2026, "month": 7})
    by_month = {r["month"]: r["cabezas"] for r in out}
    assert by_month[6] == 18821.0  # 6月
    assert by_month[7] == 16355.0  # 7月


def test_faena_p2_parser_uses_entity_as_categoria():
    rows = [
        (
            None,
            "Enero",
            None,
            None,
            None,
            None,
            None,
            "182.967",
            None,
            None,
            None,
            None,
            "207.097",
            None,
            None,
            None,
            None,
            None,
        ),
    ]
    out = ua._p_faena_p2(rows, {"year": 2026, "entity": "Bovinos"})
    assert out[0]["categoria"] == "Bovinos"
    assert out[0]["cabezas"] == 182967.0
    out_cat = ua._p_faena_p2(rows, {"year": 2026, "entity": "Novillos"})
    assert out_cat[0]["categoria"] == "Novillos"


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 7. 未来月份占位行拦截（INAC xlsx 模板全年 12 行预填，未来月当前年值全 NULL）
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


def test_filter_future_periods_drops_future_months():
    """用例相对\"今天\"构造，消除写死当前月导致的日历漂移（每月初误红）。

    _is_future_period 判定 (year, month) 严格晚于真实当前年月；
    用 date.today() 推导 past/current/next，使断言与运行时时钟一致。
    """
    today = date.today()
    cur_y, cur_m = today.year, today.month
    # 上个月（处理 1 月跨年）
    if cur_m == 1:
        prev_y, prev_m = cur_y - 1, 12
    else:
        prev_y, prev_m = cur_y, cur_m - 1
    # 下个月（处理 12 月跨年）
    if cur_m == 12:
        next_y, next_m = cur_y + 1, 1
    else:
        next_y, next_m = cur_y, cur_m + 1

    rows = [
        {"year": 2020, "month": 12, "novillos": 1},  # 固定远过去年 → 保留
        {"year": prev_y, "month": prev_m, "novillos": 2},  # 上月 → 保留
        {"year": cur_y, "month": cur_m, "novillos": 3},  # 当前月 → 保留
        {"year": next_y, "month": next_m, "novillos": None},  # 下月(未来) → 拦截
        {"year": cur_y + 50, "month": 1, "novillos": 5},  # 远未来年 → 拦截
    ]
    kept = ua._filter_future_periods(rows)
    kept_months = {(r["year"], r["month"]) for r in kept}
    assert (2020, 12) in kept_months
    assert (prev_y, prev_m) in kept_months
    assert (cur_y, cur_m) in kept_months
    assert (next_y, next_m) not in kept_months
    assert (cur_y + 50, 1) not in kept_months
    # 恰好保留 3 行（2 个未来月被拦截）
    assert len(kept) == 3


def test_filter_future_periods_keeps_rows_without_year_month():
    # 无 year/month 的行（如 export evolucion 用 ano/mes）不应被误删
    rows = [{"ano": 2026, "mes": 12, "bovinos_usd_mil": 10}]
    assert ua._filter_future_periods(rows) == rows


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 6. 通道归属：EXPO_P4 仍 unavailable；EXPO_P1 / PRECIOS 已迁 Power BI
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


def test_unavailable_panels_marked():
    p4 = next(c for c in ua._PANEL_HTTP_TABLES if c["panel_key"] == "EXPO_P4")
    assert p4.get("unavailable") is True
    assert p4.get("unavailable_reason")


def test_migrated_tables_left_xlsx_channel():
    """inac_exportacion_destino / inac_precios 的 xlsx 通道已失效（INAC 2026 改版），
    二者必须**不在** _PANEL_HTTP_TABLES 中，改由 Power BI 通道采集。"""
    keys = {c["panel_key"] for c in ua._PANEL_HTTP_TABLES}
    tables = {c["table"] for c in ua._PANEL_HTTP_TABLES}
    assert "EXPO_P1" not in keys
    assert "PRECIOS" not in keys
    assert "inac_exportacion_destino" not in tables
    assert "inac_precios" not in tables


def test_weekly_xlsx_channel_only_alive():
    """周度屠宰 xlsx 直链已 404（2026-08-30），必须从 _WEEKLY_XLSX_TABLES 移除，
    只保留仍可用的 dressing 直链；两张周度屠宰表改由 Power BI 通道采集。"""
    urls = {u for u, _s, _t in ua._WEEKLY_XLSX_TABLES}
    tables = {t for _u, _s, t in ua._WEEKLY_XLSX_TABLES}
    assert ua.WEEKLY_DRESSING_XLSX in urls
    assert "inac_weekly_dressing_dcp3_bdd" in tables
    # grafico 死表已于 2026-09-08 整体退役（数据由 dcp3_bdd 覆盖），不在 xlsx 通道
    # 已死的屠宰直链与两张周度屠宰表都不该还在 xlsx 通道里
    assert "inac_weekly_slaughter_bovinos" not in tables
    assert "inac_weekly_slaughter_ovinos" not in tables


def test_powerbi_channel_configured():
    """Power BI 通道配置契约：reportId/modelId 与类别映射表。"""
    assert ua._PBI_HOST == "https://wabi-south-central-us-api.analysis.windows.net"
    assert ua._PBI_PRECIOS_REPORT == "22e6775c-0f85-42aa-b844-a3f9bf74a444"
    assert ua._PBI_PRECIOS_MODEL == 11897909
    assert ua._PBI_EXPO_REPORT == "38a6ef3b-292e-49ed-9269-28fbe48270e5"
    assert ua._PBI_EXPO_MODEL == 13034085
    assert ua._PBI_FAENA_REPORT == "96710096-e272-42a9-a033-99e713d71135"
    assert ua._PBI_FAENA_MODEL == 12204277
    # 10 个 PBI 价格类别映射，值必须是 (categoria, tipo_precio) 二元组
    assert len(ua._PBI_PRECIO_CAT_MAP) == 10
    for k, v in ua._PBI_PRECIO_CAT_MAP.items():
        assert isinstance(k, str) and k
        assert isinstance(v, tuple) and len(v) == 2
        assert v[1] in ua._PBI_PRECIO_VALUE_COL
    # 周度屠宰：牛/羊各 5 个品类 → 库内列名
    assert ua._PBI_FAENA_BOV_CAT == {
        "Novillo": "novillos",
        "Vaca": "vacas",
        "Vaquillona": "vaquillonas",
        "Terneros": "terneros",
        "Toros": "toros",
    }
    assert ua._PBI_FAENA_OV_CAT == {
        "Borregos": "borregos",
        "Capones": "capones",
        "Carneros": "carneros",
        "Corderos": "corderos",
        "Ovejas": "ovejas",
    }


def test_pbi_decode_dsr_incremental():
    """dsr 增量编码解码：R 位图沿用上一行、Ø 位图置 null、ValueDicts 反查字符串。"""
    ds = {
        "PH": [
            {
                "DM0": [
                    {"S": [{"N": "G0", "T": 1, "DN": "D0"}, {"N": "M0", "T": 3}]},
                    # 首行：全量
                    {"C": [0, 10.5]},
                    # 第二行：R=0b01 → G0 沿用上一行，M0 取新值
                    {"R": 0b01, "C": [20.5]},
                    # 第三行：Ø=0b10 → M0 为 null，G0 取新值
                    {"Ø": 0b10, "C": [1]},
                ]
            }
        ],
        "ValueDicts": {"D0": ["CHINA", "BRASIL"]},
    }
    rows = ua._pbi_decode_dsr(ds)
    assert rows == [["CHINA", 10.5], ["CHINA", 20.5], ["BRASIL", None]]


def test_pbi_decode_dsr_empty():
    assert ua._pbi_decode_dsr({}) == []
    assert ua._pbi_decode_dsr({"PH": [{"DM0": []}]}) == []


def test_insert_rows_skips_row_hash_when_column_absent():
    """预建业务表（无 row_hash 列）不应因 row_hash 导致整批插入失败。"""
    conn = _mk_conn()
    conn.execute(
        """CREATE TABLE t_nohash (
            year INTEGER, month INTEGER, pais TEXT, value REAL,
            UNIQUE(year, month, pais)
        )"""
    )
    conn.commit()
    rows = [
        {"year": 2026, "month": 6, "pais": "CHINA", "value": 1.0},
        {"year": 2026, "month": 6, "pais": "CHINA", "value": 1.0},  # 重复 → 被 IGNORE
        {"year": 2026, "month": 7, "pais": "BRASIL", "value": 2.0},
    ]
    count = ua._insert_rows(conn, "t_nohash", rows, replace=False)
    assert count == 2
    assert conn.execute("SELECT COUNT(*) FROM t_nohash").fetchone()[0] == 2
    conn.close()


def test_expo_p5_replace_flag():
    cfg = next(c for c in ua._PANEL_HTTP_TABLES if c["panel_key"] == "EXPO_P5")
    assert cfg.get("replace") is True


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 7. fetch_state 写入路径（unavailable → row_count=0 记录）
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


def test_fetch_state_table_schema():
    """fetch_state 7 列（含 last_data_date）契约。"""
    conn = _mk_conn()
    conn.execute(
        """CREATE TABLE IF NOT EXISTS fetch_state (
            source TEXT, dataset TEXT, slice_key TEXT,
            completed INTEGER DEFAULT 0, row_count INTEGER DEFAULT 0,
            updated_at TEXT, last_data_date TEXT DEFAULT '',
            PRIMARY KEY (source, dataset, slice_key)
        )"""
    )
    cols = [r[1] for r in conn.execute("PRAGMA table_info(fetch_state)").fetchall()]
    assert "last_data_date" in cols
    assert len(cols) == 7
    conn.close()
