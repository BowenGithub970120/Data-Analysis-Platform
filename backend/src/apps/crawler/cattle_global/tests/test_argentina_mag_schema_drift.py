"""argentina_mag.py schema-drift 修复回归测试。

覆盖 2026-08-31 修复：
1. _union_sample 合并所有行的列键（含仅出现在后续行的列，如 mag_movimientos 的 'total'）。
2. _ensure_table_dynamic 在表已存在时，对 sample 中新增列执行 ALTER ADD COLUMN，
   避免后续行 INSERT 报 "no column named ..."。
"""

from __future__ import annotations

import sqlite3

from backend.src.apps.crawler.cattle_global.infrastructure.adapters import argentina_mag as am


def _cols(conn: sqlite3.Connection, table: str) -> set[str]:
    return {r[1] for r in conn.execute(f'PRAGMA table_info("{table}")')}


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 1. _union_sample：必须合并后续行才有的列
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


def test_union_sample_includes_later_row_keys():
    """首行无 'total'，后续行有 'total' —— 并集必须包含 total（修复前只取 rows[0] 会漏）。"""
    rows = [
        {"col": 1.0, "en_pie": 2.0, "fecha": "2026-08-31"},
        {"col": 3.0, "en_pie": 4.0, "total": 9.0, "fecha": "2026-08-31"},
    ]
    union = am._union_sample(rows)
    assert "total" in union, "并集样本必须包含仅出现在后续行的 'total' 列"
    assert set(union.keys()) == {"col", "en_pie", "total", "fecha"}


def test_union_sample_keeps_first_non_null_type():
    """类型代表取首个非 None 值，避免 REAL/TEXT 误判。"""
    rows = [{"a": None, "fecha": "x"}, {"a": 1.5, "fecha": "y"}]
    union = am._union_sample(rows)
    assert union["a"] == 1.5


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 2. _ensure_table_dynamic：表已存在时补缺失列
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


def test_ensure_table_dynamic_adds_missing_column_on_existing_table():
    """复刻 mag_movimientos 场景：表首建时无 total，后续样本带 total → 必须 ALTER 补列。"""
    conn = sqlite3.connect(":memory:")
    # 首建表（模拟历史事件：首行样本无 total）
    am._ensure_table_dynamic(conn, "mag_movimientos", {"col": 0.0, "en_pie": 0.0, "fecha": "x"})
    assert "total" not in _cols(conn, "mag_movimientos")

    # 后续 fetch：并集样本包含 total（修复后 caller 传入 _union_sample(rows)）
    am._ensure_table_dynamic(conn, "mag_movimientos", {"col": 0.0, "en_pie": 0.0, "total": 5.0, "fecha": "y"})
    assert "total" in _cols(conn, "mag_movimientos"), "schema 漂移必须自动补列，否则后续行 INSERT 失败"
    conn.close()


def test_ensure_table_dynamic_idempotent_on_repeat():
    """重复传入相同列不报错（幂等）。"""
    conn = sqlite3.connect(":memory:")
    am._ensure_table_dynamic(conn, "t", {"a": 1.0, "fecha": "x"})
    am._ensure_table_dynamic(conn, "t", {"a": 2.0, "fecha": "y", "b": 3.0})
    am._ensure_table_dynamic(conn, "t", {"a": 2.0, "fecha": "y", "b": 3.0})
    assert _cols(conn, "t") == {"a", "fecha", "b", "row_hash"}
    conn.close()


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 3. #novillitos_401 混合表头硬化（2026-09-07 修复）
#    防止任何重抓重新生成乱码列名 p_r_e_c_i_o_s_p_r_e_c_i_o_s_prom，
#    并稳定映射到库内已有干净列名，保证幂等（不把历史数据拆到新列）。
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


def test_collapse_doubled_prefix_neutralizes_garbled():
    """上游旧格式把 'Precios' 逐字符拆开且父表头被解析两次 →
    'p_r_e_c_i_o_s_p_r_e_c_i_o_s_prom' 必须折叠为 'p_r_e_c_i_o_s_prom'。"""
    assert am._collapse_doubled_prefix("p_r_e_c_i_o_s_p_r_e_c_i_o_s_prom") == "p_r_e_c_i_o_s_prom"


def test_collapse_doubled_prefix_does_not_harm_legit_names():
    """折叠仅作用于"单字符 token 组成的重复前缀"，不能误伤正常列名。"""
    for name in ("p_r_e_c_i_o_s_máximo", "total_cabezas", "kgs_cab", "fecha", "p_r_e_c_i_o_s_med"):
        assert am._collapse_doubled_prefix(name) == name, name


def test_canonical_mag_price_header_stable_and_idempotent():
    """Máx/Máximo/Max 等措辞差异都必须映射到库内稳定列名，且对已规范名幂等。"""
    assert am._canonical_mag_price_header("p_r_e_c_i_o_s_máx") == "p_r_e_c_i_o_s_máximo"
    assert am._canonical_mag_price_header("p_r_e_c_i_o_s_mín") == "p_r_e_c_i_o_s_mínimo"
    assert am._canonical_mag_price_header("p_r_e_c_i_o_s_med") == "p_r_e_c_i_o_s_med"
    assert am._canonical_mag_price_header("p_r_e_c_i_o_s_prom") == "p_r_e_c_i_o_s_prom"
    # 幂等：已是库内列名不再变化
    assert am._canonical_mag_price_header("p_r_e_c_i_o_s_máximo") == "p_r_e_c_i_o_s_máximo"
    # 非价格列不受影响
    assert am._canonical_mag_price_header("total_cabezas") == "total_cabezas"


def test_novillitos_401_parse_yields_clean_stable_columns():
    """端到端：旧格式（父表头 'P r e c i o s' + 子表头 Prom/Máx/Mín）解析后，
    列名必须对齐库内已修复的干净列，绝不再出现乱码翻倍列。"""
    html = (
        "<table>"
        "<tr><th>P r e c i o s</th><th>P r e c i o s</th><th>P r e c i o s</th></tr>"
        "<tr><th>Prom</th><th>M&aacute;x</th><th>M&iacute;n</th></tr>"
        "<tr><td>1620,27</td><td>1770</td><td>1270</td></tr>"
        "</table>"
    )
    rows = am._parse_mag_html(html, "mag_novillitos_401", "01/08/2026")
    cols = set(rows[0].keys())
    assert "p_r_e_c_i_o_s_p_r_e_c_i_o_s_prom" not in cols, "禁止再生成乱码翻倍列"
    assert {"p_r_e_c_i_o_s_prom", "p_r_e_c_i_o_s_máximo", "p_r_e_c_i_o_s_mínimo"} <= cols
    assert rows[0]["p_r_e_c_i_o_s_prom"] == 1620.27


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 4. #cotas 残留缺口硬化（2026-09-07 后披露）
#    'cotas_p_r_e_c_i_o_s*' 必须剥掉 'cotas_' 前缀并收敛到库内稳定列名，
#    否则 _canonical_mag_price_header 因 'cotas_' 阻断而无法映射。
#    预防性：当前 DB 已干净（caretaker 重建消除该列），此测试守护硬化不再回退。
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


def test_cotas_prefix_collapsed():
    """cotas_p_r_e_c_i_o_s* 必须剥掉 'cotas_' 前缀并收敛到库内稳定列名。

    历史根因：解析键 'Novillo_de_Exportacion'（无é）≠ 库列 'Novillo_de_Exportación'（有é），
    曾导致 1116 次 INSERT no column 被静默吞；'cotas_' 前缀列名同样会阻断规范映射。
    """
    # 单测：剥离前缀
    assert am._strip_cotas_prefix("cotas_p_r_e_c_i_o_s_máximo") == "p_r_e_c_i_o_s_máximo"
    assert am._strip_cotas_prefix("cotas_p_r_e_c_i_o_s_máx") == "p_r_e_c_i_o_s_máx"
    # 不误伤无 cotas_ 前缀的列
    assert am._strip_cotas_prefix("p_r_e_c_i_o_s_máximo") == "p_r_e_c_i_o_s_máximo"
    # 不误伤非价格类的 cotas_ 普通列
    assert am._strip_cotas_prefix("cotas_otra_col") == "cotas_otra_col"
    # 端到端：经硬化收敛为库内稳定列名（'máx' → 'máximo'）
    assert am._canonical_mag_price_header(am._strip_cotas_prefix("cotas_p_r_e_c_i_o_s_máx")) == "p_r_e_c_i_o_s_máximo"
