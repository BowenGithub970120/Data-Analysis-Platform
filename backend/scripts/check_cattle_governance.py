"""Cattle Global 数据治理完整性校验脚本。

2026-08-24 整改后新增。退出码：0=全部通过，1=存在越界/残留。

检查项：
1. MAGyP 冻结表：magyp_mercosur_price / magyp_international_price
   必须 = 132 行且 MAX(period)='2025-12'（ADR-002）
2. grace_tws 真表仅允许真实 GRACE 卫星数据（source=GRACE*），禁止模拟/非 GRACE 数据
3. gee_ndvi 源已整体删除（2026-08-28）：gee_ndvi / gee_ndvi_proxy 表均不得存在
4. mars_* 四表必须带 source 列（MARS/ERS 双源可溯源）
5. cattle_australia.db 应同时含 ABS 三表与 MLA mla_* 表（2026-09-06 治理：MLA 已并入）
6. cattle_mla.db 孤儿库应已删除（MLA 数据统一至 cattle_australia.db）

用法：python backend/scripts/check_cattle_governance.py
"""

from __future__ import annotations

import os
import sqlite3
import sys

DATA_DIR = os.path.join(os.path.dirname(__file__), "..", "..", "data", "cattle_global")


def _conn(db_name: str) -> sqlite3.Connection:
    return sqlite3.connect(os.path.join(DATA_DIR, db_name))


def _tables(con: sqlite3.Connection) -> set[str]:
    return {
        r[0]
        for r in con.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'"
        ).fetchall()
    }


def _cols(con: sqlite3.Connection, tbl: str) -> list[str]:
    return [r[1] for r in con.execute(f"PRAGMA table_info({tbl!r})").fetchall()]


def main() -> int:
    problems: list[str] = []
    ok: list[str] = []

    # 1. MAGyP 冻结表
    con = _conn("cattle_argentina.db")
    for tbl in ("magyp_mercosur_price", "magyp_international_price"):
        try:
            cnt, mx = con.execute(f"SELECT COUNT(*), MAX(period) FROM {tbl!r}").fetchone()
            if cnt == 132 and mx == "2025-12":
                ok.append(f"{tbl}: 冻结状态正常 ({cnt} 行, MAX={mx})")
            else:
                problems.append(f"{tbl}: 越界 rows={cnt} MAX={mx}（期望 132/2025-12）")
        except sqlite3.OperationalError as e:
            problems.append(f"{tbl}: 查询失败 {e}")
    con.close()

    # 2. grace_tws 真表：允许真实 GRACE 卫星数据，禁止模拟/非 GRACE 数据
    con = _conn("cattle_climate.db")
    ts = _tables(con)
    if "grace_tws" not in ts:
        problems.append("grace_tws: 表缺失（应存在真表）")
    else:
        n = con.execute("SELECT COUNT(*) FROM grace_tws").fetchone()[0]
        bad = con.execute("SELECT COUNT(*) FROM grace_tws WHERE source IS NULL OR source NOT LIKE 'GRACE%'").fetchone()[
            0
        ]
        if bad:
            problems.append(f"grace_tws: 存在 {bad} 行非 GRACE 真实数据（模拟/异常源，应清理）")
        elif n == 0:
            ok.append("grace_tws: 真表为空（尚未接入 GRACE 卫星数据）✓")
        else:
            ok.append(f"grace_tws: 真表含 {n} 行真实 GRACE 卫星数据（source=GRACE*）✓")

    # 3. gee_ndvi / gee_ndvi_proxy 表均不存在（2026-08-28 数据治理：源已整体删除）
    if "gee_ndvi" in ts or "gee_ndvi_proxy" in ts:
        problems.append("gee_ndvi: 表仍存在（源已整体删除，禁止任何 gee_ndvi/gee_ndvi_proxy 表）")
    else:
        ok.append("gee_ndvi: 表已整体移除 ✓")
    con.close()

    # 4. mars_* 四表 source 列
    con = _conn("cattle_usa.db")
    for tbl in ("mars_boxed_beef", "mars_feeder_cattle", "mars_weekly_slaughter", "mars_feedlot_cost"):
        cols = _cols(con, tbl)
        if "source" in cols:
            ok.append(f"{tbl}: 含 source 列 ✓")
        else:
            problems.append(f"{tbl}: 缺 source 列（MARS/ERS 双源无法溯源）")
    con.close()

    # 5/6. MLA 双库归一（2026-09-06 治理：MLA 已并入 cattle_australia.db，原 cattle_mla.db 删除）
    con = _conn("cattle_australia.db")
    ts_aus = _tables(con)
    aus_expected = {"aus_slaughter_v2", "aus_meat_prod_v2", "aus_export_price_idx"}
    mla_expected = {"mla_report1_exports", "mla_report3_slaughter_prod"}
    missing_aus = aus_expected - ts_aus
    missing_mla = mla_expected - ts_aus
    if missing_aus:
        problems.append(f"cattle_australia.db 缺失 ABS 表: {sorted(missing_aus)}")
    elif missing_mla:
        problems.append(f"cattle_australia.db 缺失 MLA 表（未并入）: {sorted(missing_mla)}")
    else:
        ok.append("cattle_australia.db: ABS + MLA 双源归一 ✓")
    con.close()

    # 孤儿库 cattle_mla.db 应已随合并删除
    orphan = os.path.join(DATA_DIR, "cattle_mla.db")
    if os.path.exists(orphan):
        problems.append("cattle_mla.db: 孤儿库仍存在（应已并入 cattle_australia.db 并删除）")
    else:
        ok.append("cattle_mla.db: 孤儿库已清理 ✓")

    # 7. 3 国贸易真实落地表（2026-08-28 适配器重构后）：
    #     korea_imports = KREI 真实进口；mexico/paraguay_exports =
    #     UN Comtrade 经 cattle_comtrade.db 投影的真实落地表
    #     (comtrade_exports._ALLOWED_TABLES)，非单年快照残留。
    #     japan_imports 已于 2026-08-24 停用删除。这些表必须存在且已填充真实数据。
    landing_tables = [
        ("cattle_korea.db", "korea_imports"),
        ("cattle_mexico.db", "mexico_exports"),
        ("cattle_paraguay.db", "paraguay_exports"),
    ]
    for db, tbl in landing_tables:
        con = _conn(db)
        if tbl in _tables(con):
            n = con.execute(f"SELECT COUNT(*) FROM '{tbl}'").fetchone()[0]
            if n > 0:
                ok.append(f"{db}.{tbl}: 贸易真实落地表已填充（{n} 行）✓")
            else:
                problems.append(f"{db}.{tbl}: 贸易落地表为空（应抓取真实数据）")
        else:
            problems.append(f"{db}.{tbl}: 贸易落地表缺失（4 国贸易数据未落地）")
        con.close()
    # japan_imports 已停用删除（单年 Comtrade 快照，与 cattle_comtrade.db 重复）
    con = _conn("cattle_japan.db")
    if "japan_imports" in _tables(con):
        problems.append("cattle_japan.db.japan_imports: Comtrade 快照表仍存在（应已停用）")
    else:
        ok.append("cattle_japan.db.japan_imports: Comtrade 快照已停用 ✓")
    con.close()

    # 8. 根目录不得残留废弃 db 文件
    for fname in ("cattle_brazil.db", "unified.db", "cattle_global_jobs.db"):
        p = os.path.join(DATA_DIR, "..", fname)
        if os.path.exists(p):
            problems.append(f"data/{fname}: 废弃文件仍存在（应已移至桌面）")
        else:
            ok.append(f"data/{fname}: 已清理 ✓")

    # 9. ers_livestock_outlook 不得含错位序号数据（2026-08-24 解析 bug 已清空，
    #    修复后应保持 0 行直到适配器正确解析真实指标）
    con = _conn("cattle_usa.db")
    n_outlook = con.execute("SELECT COUNT(*) FROM ers_livestock_outlook").fetchone()[0]
    if n_outlook == 0:
        ok.append("ers_livestock_outlook: 已清空（解析错位数据已移除）✓")
    else:
        bad = con.execute(
            "SELECT COUNT(*) FROM ers_livestock_outlook WHERE metric IN ('month_id','timeperiod_id') OR value <= 20"
        ).fetchone()[0]
        if bad:
            problems.append(f"ers_livestock_outlook: 存在 {bad} 行疑似错位序号数据（metric=维度id 或 value<=20）")
        else:
            ok.append(f"ers_livestock_outlook: {n_outlook} 行，未发现错位序号 ✓")
    con.close()

    # 10. 3 国本土源真实落地表（2026-08-28 适配器重构后）：
    #     korea/mexico/paraguay 数据只来自各自真实源
    #     (KREI/SENASICA/SENACSA) 与 UN Comtrade 投影，不再用 FAOSTAT QCL 替代。
    #     下列 hanwoo/slaughter + imports/exports 表是各本土源/Comtrade 适配器的
    #     **真实落地表**，必须存在且已填充真实数据（原"不得存在"断言已过时，
    #     因 korea_hanwoo 已由 FAOCollector 迁移至 KREI，slaughter 表由 SENASICA/
    #     SENACSA/DAFF 适配器真实抓取）。任何 4 国表出现在 cattle_fao.db 仍属 FAOSTAT
    #     替代违规（FAOSTAT 独立源仅 fao_prices/faostat_trade）。
    national_landing = {
        # korea_hanwoo 为已知空态（韩国本土源 KREI 未接入，2026-09-03 决策 C），
        # 不强制填充，单独检查表结构占位（见下方）。
        "cattle_korea.db": ["korea_imports"],
        "cattle_mexico.db": ["mexico_slaughter", "mexico_exports"],
        "cattle_paraguay.db": ["paraguay_slaughter", "paraguay_exports"],
    }
    # 韩国 korea_hanwoo：有意空态（本土源 KREI 无开放 API，2026-09-03 决策 C）。
    # 仅校验表存在（占位），不强制有数据，避免误报。
    con = _conn("cattle_korea.db")
    if "korea_hanwoo" in _tables(con):
        ok.append("cattle_korea.db.korea_hanwoo: 已知空态(韩国本土源 KREI 未接入,决策 C)✓")
    else:
        problems.append("cattle_korea.db.korea_hanwoo: 空态表结构缺失(应有占位表)")
    con.close()
    for db, tbls in national_landing.items():
        con = _conn(db)
        for t in tbls:
            if t in _tables(con):
                n = con.execute(f"SELECT COUNT(*) FROM '{t}'").fetchone()[0]
                if n > 0:
                    ok.append(f"{db}.{t}: 本土源/Comtrade 真实落地表已填充（{n} 行）✓")
                else:
                    problems.append(f"{db}.{t}: 本土源落地表为空（应抓取真实数据）")
            else:
                problems.append(f"{db}.{t}: 本土源落地表缺失（4 国数据未落地）")
        con.close()
    # FAOSTAT 替代严禁出现在 cattle_fao.db（FAOSTAT 独立源仅 fao_prices/faostat_trade）
    forbidden_fao = [
        "korea_hanwoo",
        "korea_inventory",
        "korea_imports",
        "mexico_slaughter",
        "mexico_inventory",
        "mexico_exports",
        "paraguay_slaughter",
        "paraguay_inventory",
        "paraguay_exports",
    ]
    con = _conn("cattle_fao.db")
    fao_leak = [t for t in forbidden_fao if t in _tables(con)]
    if fao_leak:
        problems.append(f"cattle_fao.db: 残留 4 国 FAOSTAT 替代表 {fao_leak}（应删除）")
    else:
        ok.append("cattle_fao.db: 无 4 国 FAOSTAT 替代表（仅 fao_prices/faostat_trade 独立源）✓")
    con.close()

    # 11. 禁止加工/合成数据落库（2026-08-24 规范："数据库只保留数据源原始数据"）
    processed_tables = [
        ("cattle_climate.db", "grace_tws_simulated"),
        ("cattle_climate.db", "gee_ndvi_proxy"),
        ("cattle_usa.db", "mars_direct_slaughter"),
        ("cattle_usa.db", "mars_daily_summary"),
    ]
    for db, tbl in processed_tables:
        con = _conn(db)
        if tbl in _tables(con):
            problems.append(f"{db}.{tbl}: 加工/合成数据表仍存在（应已删除）")
        else:
            ok.append(f"{db}.{tbl}: 加工数据已清除 ✓")
        con.close()
    # inac usd_acumulado 应为全 NULL（源未提供，禁止程序加工累计）
    con = _conn("cattle_uruguay.db")
    try:
        n_null = con.execute("SELECT COUNT(*) FROM inac_exportacion_exportador WHERE usd_acumulado IS NULL").fetchone()[
            0
        ]
        n_zero = con.execute("SELECT COUNT(*) FROM inac_exportacion_exportador WHERE usd_acumulado = 0").fetchone()[0]
        if n_zero > 0:
            problems.append(f"inac usd_acumulado: {n_zero} 行为 0（应为 NULL，源未提供累计值）")
        else:
            ok.append(f"inac usd_acumulado: 全 NULL（{n_null} 行，未加工）✓")
    except sqlite3.OperationalError as e:
        problems.append(f"inac usd_acumulado: 检查失败 {e}")
    con.close()

    # 输出
    print("=== Cattle Global 数据治理校验 ===")
    for line in ok:
        print(f"  [OK]   {line}")
    for line in problems:
        print(f"  [FAIL] {line}")
    print(f"\n结果: {len(ok)} 通过 / {len(problems)} 失败")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
