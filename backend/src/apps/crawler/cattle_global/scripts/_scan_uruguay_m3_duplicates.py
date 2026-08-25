"""uruguay m3 同类复制 bug 全库排查（只读，按月转移聚合版）。

检测"整月复制"签名（与 2026-08-24 修过的 faena_establecimiento_mes@2026-03 同类）：
对每个 (year,month) → 相邻月转移，统计"两个月份都出现的 entity 中，业务值逐列完全相同的
entity 数 / 占比"。占比高（>= 0.9 或绝对数量大）→ 疑似整月数据被复制到相邻月。

零值/小值巧合（个别 entity 恰好相邻月相同）会被占比聚合过滤掉，避免误报。
只读，不写库。用法：python _scan_uruguay_m3_duplicates.py
"""

import sqlite3
from collections import defaultdict

DB = "data/cattle_global/cattle_uruguay.db"

# (entity_cols, value_cols)
TABLES: dict[str, tuple[list[str], list[str]]] = {
    "inac_exportacion_destino": (["pais"], ["value"]),
    "inac_exportacion_evolucion": ([], ["bovinos_usd_mil", "ovinos_usd_mil", "otros_usd_mil", "total_usd_mil"]),
    "inac_exportacion_exportador": (["exporter"], ["usd_mensual", "usd_acumulado"]),
    "inac_exportacion_mercados": (["mercado"], ["valor", "value"]),
    "inac_exportacion_producto": (["n1", "n2", "n3", "n4"], ["usd_mil", "peso_ton"]),
    "inac_faena_bovinos_mensual": (
        [],
        [
            "novillos",
            "vacas",
            "terneros",
            "toros",
            "total",
            "novillos_py",
            "vacas_py",
            "terneros_py",
            "toros_py",
            "total_py",
        ],
    ),
    "inac_faena_edad": (["categoria"], ["novillo_dl", "novillo_2_4d", "novillo_6d", "novillo_8d", "subtotal"]),
    "inac_faena_especie": (["categoria"], ["cabezas", "cabezas_py"]),
    "inac_faena_establecimiento": (["establecimiento"], ["novillos", "vacas", "terneros", "toros", "total"]),
    "inac_faena_establecimiento_mes": (["establecimiento"], ["cabezas"]),
    "inac_faena_peso_categoria": (
        ["categoria"],
        ["kg_pie", "kg_4ta", "rendimiento", "kg_pie_py", "kg_4ta_py", "rendimiento_py"],
    ),
    "inac_faena_peso_especie": (
        ["especie"],
        ["kg_pie", "kg_4ta", "rendimiento", "kg_pie_py", "kg_4ta_py", "rendimiento_py"],
    ),
    "inac_monthly_slaughter_serie_faena": (
        ["establishment"],
        ["novillos", "vaquillona", "vacas", "terneros", "toros", "total"],
    ),
    "inac_monthly_weights_bovinos": (["category"], ["live_weight_kg", "hook_weight_kg", "yield_pct"]),
    "inac_precios": (["categoria", "tipo_precio"], ["value", "prev_year_value", "variacion_pct"]),
}

YEAR, MONTH = "year", "month"
RATIO_THRESHOLD = 0.9
MIN_IDENTICAL = 5  # 至少这么多 entity 完全相同才算可疑（过滤小表偶然）


def main() -> None:
    conn = sqlite3.connect(DB)
    print(f"{'table':38s} {'transition':12s} {'相同/共现':>14s} {'占比':>7s}  判定")
    print("-" * 100)
    flagged_total = 0
    for tbl, (ent, vals) in TABLES.items():
        cols = [r[1] for r in conn.execute(f'PRAGMA table_info("{tbl}")')]
        if YEAR not in cols or MONTH not in cols:
            print(f"[SKIP] {tbl}: no year/month")
            continue
        sel = ", ".join([YEAR, MONTH] + ent + vals)
        rows = conn.execute(f'SELECT {sel} FROM "{tbl}"').fetchall()
        ent_i = [2 + i for i in range(len(ent))]
        val_i = [2 + len(ent) + i for i in range(len(vals))]
        # entity -> (y,m) -> (valtuple, fullrow)
        by_ent: dict[tuple, dict] = defaultdict(dict)
        for r in rows:
            ek = tuple(r[i] for i in ent_i)
            by_ent[ek][(r[0], r[1])] = tuple(r[i] for i in val_i)
        # 统计每个转移
        trans: dict[tuple, list[bool]] = defaultdict(list)  # (y,m)->next: [identical?]
        for ek, ym_map in by_ent.items():
            for (y, m), v in ym_map.items():
                nxt = (y, m + 1) if m < 12 else (y + 1, 1)
                v2 = ym_map.get(nxt)
                if v2 is not None:
                    trans[(y, m)].append(v == v2)
        n_flag = 0
        for (y, m), flags in sorted(trans.items()):
            same = sum(1 for f in flags if f)
            total = len(flags)
            ratio = same / total if total else 0.0
            if ratio >= RATIO_THRESHOLD and same >= MIN_IDENTICAL:
                n_flag += 1
                flagged_total += 1
                nxt = (y, m + 1) if m < 12 else (y + 1, 1)
                print(
                    f"{tbl:38s} {y:04d}-{m:02d}->{nxt[0]:04d}-{nxt[1]:02d} {same:>5}/{total:<5} {ratio:6.1%}  [整月复制疑似]"
                )
            elif ratio >= 0.5 and same >= MIN_IDENTICAL:
                print(
                    f"{tbl:38s} {y:04d}-{m:02d}->{(y + 1 if m == 12 else y):04d}-{(1 if m == 12 else m + 1):02d} {same:>5}/{total:<5} {ratio:6.1%}  (部分相同，需人工看)"
                )
        if n_flag:
            print(f"  -> {tbl}: {n_flag} 个整月复制转移")
        else:
            print(f"[OK] {tbl}: {len(rows)} 行，无整月复制")
    print(f"\n==== 汇总: 疑似整月复制转移 {flagged_total} 处 ====")
    conn.close()


if __name__ == "__main__":
    main()
