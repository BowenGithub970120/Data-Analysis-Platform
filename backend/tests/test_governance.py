"""Test B — 治理脚本接入 CI（守住修复点 ①：MLA 并入主库）。

覆盖 2026-09-06 治理：
- ① cattle_australia.db 应同时含 ABS 三表与 MLA mla_* 表（MLA 已并入）。
- ② cattle_mla.db 孤儿库应已删除（MLA 数据统一至 cattle_australia.db）。
- ③ mars 加工/合成表（mars_direct_slaughter / mars_daily_summary）应已移除。

做法：复用 scripts/check_cattle_governance.py 的核心断言逻辑（import 其模块，
解析 main() 退出码）。由于 CI 运行环境不一定带有真实生产 DB，本测试在临时目录
构造一份「满足全部 11 项治理检查」的最小数据集，断言 main() 返回 0；
随后分别注入 3 种回退（孤儿库重现 / MLA 表被移除 / mars 加工表重现），
断言 main() 返回 1 —— 即 CI 能自动拦截 MLA 并入回退。

不依赖真实网络或生产数据。
"""

from __future__ import annotations

import importlib.util
import os
import sqlite3

# ── 加载治理脚本模块（按绝对路径 importlib 加载，避免污染 sys.modules）─────────
_SCRIPT_PATH = os.path.join(os.path.dirname(__file__), "..", "scripts", "check_cattle_governance.py")
_SCRIPT_PATH = os.path.abspath(_SCRIPT_PATH)

_spec = importlib.util.spec_from_file_location("check_cattle_governance_test", _SCRIPT_PATH)
gov = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(gov)


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 最小「全绿」数据集构造器
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


def _create(path: str, tables: dict[str, list[str]]) -> None:
    con = sqlite3.connect(path)
    try:
        for tname, cols in tables.items():
            con.execute(f'CREATE TABLE IF NOT EXISTS "{tname}" ({", ".join(cols)})')
        con.commit()
    finally:
        con.close()


def _insert(path: str, tname: str, n: int, col: str = "x", value: str = "v") -> None:
    con = sqlite3.connect(path)
    try:
        con.executemany(f'INSERT INTO "{tname}" ("{col}") VALUES (?)', [(value,) for _ in range(n)])
        con.commit()
    finally:
        con.close()


def _build_good_fixture(data_dir: str) -> None:
    """构造一份满足 check_cattle_governance.main() 全部 11 项检查的最小数据集。"""
    os.makedirs(data_dir, exist_ok=True)
    db = lambda name: os.path.join(data_dir, name)

    # 1. argentina — magyp 冻结表 132 行, MAX(period)='2025-12'
    _create(
        db("cattle_argentina.db"),
        {"magyp_mercosur_price": ["period TEXT"], "magyp_international_price": ["period TEXT"]},
    )
    _insert(db("cattle_argentina.db"), "magyp_mercosur_price", 132, col="period", value="2025-12")
    _insert(db("cattle_argentina.db"), "magyp_international_price", 132, col="period", value="2025-12")

    # 2/3. climate — grace_tws 真表(空, 含 source 列); 无 gee_ndvi/gee_ndvi_proxy
    _create(db("cattle_climate.db"), {"grace_tws": ["source TEXT"]})

    # 4/9/11. usa — mars 四表(含 source); ers_livestock_outlook 0 行; 无加工表
    _create(
        db("cattle_usa.db"),
        {
            "mars_boxed_beef": ["source TEXT"],
            "mars_feeder_cattle": ["source TEXT"],
            "mars_weekly_slaughter": ["source TEXT"],
            "mars_feedlot_cost": ["source TEXT"],
            "ers_livestock_outlook": ["placeholder TEXT"],
        },
    )

    # 5/6. australia — ABS 三表 + MLA 两表; 不创建 cattle_mla.db
    _create(
        db("cattle_australia.db"),
        {
            "aus_slaughter_v2": ["x TEXT"],
            "aus_meat_prod_v2": ["x TEXT"],
            "aus_export_price_idx": ["x TEXT"],
            "mla_report1_exports": ["x TEXT"],
            "mla_report3_slaughter_prod": ["x TEXT"],
        },
    )

    # 7/10. korea — korea_imports 已填充; korea_hanwoo 占位空表
    _create(db("cattle_korea.db"), {"korea_imports": ["x TEXT"], "korea_hanwoo": ["x TEXT"]})
    _insert(db("cattle_korea.db"), "korea_imports", 1)

    # 7/10. mexico — mexico_exports + mexico_slaughter 已填充
    _create(db("cattle_mexico.db"), {"mexico_exports": ["x TEXT"], "mexico_slaughter": ["x TEXT"]})
    _insert(db("cattle_mexico.db"), "mexico_exports", 1)
    _insert(db("cattle_mexico.db"), "mexico_slaughter", 1)

    # 7/10. paraguay — paraguay_exports + paraguay_slaughter 已填充
    _create(db("cattle_paraguay.db"), {"paraguay_exports": ["x TEXT"], "paraguay_slaughter": ["x TEXT"]})
    _insert(db("cattle_paraguay.db"), "paraguay_exports", 1)
    _insert(db("cattle_paraguay.db"), "paraguay_slaughter", 1)

    # 7. japan — 无 japan_imports
    _create(db("cattle_japan.db"), {})

    # 10. fao — 无 4 国替代表
    _create(db("cattle_fao.db"), {})

    # 11. uruguay — inac_exportacion_exportador, usd_acumulado 全 NULL(0 行)
    _create(db("cattle_uruguay.db"), {"inac_exportacion_exportador": ["usd_acumulado INTEGER"]})


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 集成测试：跑真实 main()，解析退出码
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


def test_governance_full_pass(tmp_path, monkeypatch, capsys):
    """MLA 已正确并入时，治理脚本 main() 应返回 0（全绿）。"""
    data_dir = str(tmp_path / "data" / "cattle_global")
    _build_good_fixture(data_dir)
    monkeypatch.setattr(gov, "DATA_DIR", data_dir)

    rc = gov.main()
    assert rc == 0, "MLA 已正确并入时治理脚本应全绿(rc=0)"


def test_governance_detects_mla_orphan(tmp_path, monkeypatch, capsys):
    """回退①：cattle_mla.db 孤儿库重现 → CI 必须拦截（rc=1）。"""
    data_dir = str(tmp_path / "data" / "cattle_global")
    _build_good_fixture(data_dir)
    # 注入回退：重新创建孤儿库
    open(os.path.join(data_dir, "cattle_mla.db"), "w").close()
    monkeypatch.setattr(gov, "DATA_DIR", data_dir)

    rc = gov.main()
    captured = capsys.readouterr().out
    assert rc == 1
    assert "cattle_mla.db" in captured, "治理脚本未检测到孤儿库 cattle_mla.db 重现"


def test_governance_detects_mla_unmerged(tmp_path, monkeypatch, capsys):
    """回退①：MLA 表从 cattle_australia.db 被移除（并入回退）→ CI 必须拦截（rc=1）。"""
    data_dir = str(tmp_path / "data" / "cattle_global")
    _build_good_fixture(data_dir)
    # 注入回退：删掉 cattle_australia.db 中的 MLA 表
    con = sqlite3.connect(os.path.join(data_dir, "cattle_australia.db"))
    con.execute('DROP TABLE IF EXISTS "mla_report1_exports"')
    con.execute('DROP TABLE IF EXISTS "mla_report3_slaughter_prod"')
    con.commit()
    con.close()
    monkeypatch.setattr(gov, "DATA_DIR", data_dir)

    rc = gov.main()
    captured = capsys.readouterr().out
    assert rc == 1
    assert "MLA" in captured, "治理脚本未检测到 MLA 表未并入 cattle_australia.db"


def test_governance_detects_mars_processed(tmp_path, monkeypatch, capsys):
    """回退③：mars 加工表 mars_direct_slaughter 重现 → CI 必须拦截（rc=1）。"""
    data_dir = str(tmp_path / "data" / "cattle_global")
    _build_good_fixture(data_dir)
    # 注入回退：重新创建加工表
    con = sqlite3.connect(os.path.join(data_dir, "cattle_usa.db"))
    con.execute('CREATE TABLE "mars_direct_slaughter" ("x" TEXT)')
    con.commit()
    con.close()
    monkeypatch.setattr(gov, "DATA_DIR", data_dir)

    rc = gov.main()
    captured = capsys.readouterr().out
    assert rc == 1
    assert "mars" in captured, "治理脚本未检测到 mars 加工表重现"


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 聚焦测试：直接复用脚本自身的 _conn / _tables helper 做精确断言
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


def test_focused_mla_merge_reuses_script_helpers(tmp_path, monkeypatch):
    """用脚本自身的 _conn/_tables helper 精确断言 MLA 并入状态（盲区 ①）。"""
    data_dir = str(tmp_path / "focused" / "cattle_global")
    os.makedirs(data_dir, exist_ok=True)
    db = lambda n: os.path.join(data_dir, n)

    con = sqlite3.connect(db("cattle_australia.db"))
    for t in (
        "aus_slaughter_v2",
        "aus_meat_prod_v2",
        "aus_export_price_idx",
        "mla_report1_exports",
        "mla_report3_slaughter_prod",
    ):
        con.execute(f'CREATE TABLE "{t}" ("x" TEXT)')
    con.commit()
    con.close()

    monkeypatch.setattr(gov, "DATA_DIR", data_dir)

    ts = gov._tables(gov._conn("cattle_australia.db"))
    aus_expected = {"aus_slaughter_v2", "aus_meat_prod_v2", "aus_export_price_idx"}
    mla_expected = {"mla_report1_exports", "mla_report3_slaughter_prod"}
    assert not (aus_expected - ts), f"cattle_australia.db 缺失 ABS 表: {sorted(aus_expected - ts)}"
    assert not (mla_expected - ts), f"cattle_australia.db 缺失 MLA 表(未并入): {sorted(mla_expected - ts)}"
    assert not os.path.exists(db("cattle_mla.db")), "孤儿库 cattle_mla.db 不应存在"
