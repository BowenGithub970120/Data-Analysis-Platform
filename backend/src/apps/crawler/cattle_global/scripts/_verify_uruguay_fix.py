"""uruguay 修复后数据对账验证脚本（只读）。"""

import sqlite3

conn = sqlite3.connect("data/cattle_global/cattle_uruguay.db")
cur = conn.cursor()

print("=" * 70)
print("1) fetch_state（source='uruguay' 面板，最近一次）")
print("=" * 70)
rows = cur.execute(
    "SELECT dataset, slice_key, completed, row_count, updated_at FROM fetch_state "
    "WHERE source='uruguay' AND slice_key='latest' ORDER BY dataset"
).fetchall()
for r in rows:
    print(f"  {r[0]:12s} completed={r[2]} row_count={r[3]:>5}  updated={r[4]}")

print()
print("=" * 70)
print("2) 表内实际 hashed（本次修复后新增）行数 vs fetch_state.row_count")
print("=" * 70)
panel_tables = {
    "EXPO_P2": "inac_exportacion_producto",
    "EXPO_P3": "inac_exportacion_exportador",
    "EXPO_P5": "inac_exportacion_evolucion",
    "FAENA_P1": "inac_faena_bovinos_mensual",
    "FAENA_P2": "inac_faena_especie",
    "FAENA_P3": "inac_faena_establecimiento",
    "FAENA_P4": "inac_faena_establecimiento_mes",
    "FAENA_P5": "inac_faena_peso_categoria",
    "FAENA_P6": "inac_faena_peso_especie",
    "FAENA_P7": "inac_faena_edad",
}
for pk, tbl in panel_tables.items():
    cols = [r[1] for r in cur.execute(f'PRAGMA table_info("{tbl}")').fetchall()]
    fs = cur.execute(
        "SELECT row_count FROM fetch_state WHERE source='uruguay' AND dataset=? AND slice_key='latest'",
        (pk,),
    ).fetchone()
    if "row_hash" in cols:
        hashed = cur.execute(f'SELECT COUNT(*) FROM "{tbl}" WHERE row_hash IS NOT NULL').fetchone()[0]
    else:
        hashed = "NO_HASH_COL"
    print(f"  {pk:10s} fetch_state={fs[0] if fs else '?':>5}  hashed_in_table={hashed}")

print()
print("=" * 70)
print("3) 数值对账（修复后不应再 1000 倍缩水）")
print("=" * 70)
print("-- FAENA_P2 'Bovinos' 2026 前几个月（应=182967/183133/168115）:")
for r in cur.execute(
    "SELECT month, categoria, cabezas, cabezas_py FROM inac_faena_especie "
    "WHERE year=2026 AND categoria='Bovinos' AND month<=5 ORDER BY month"
).fetchall():
    print(f"    m{r[0]} {r[1]} cabezas={r[2]} cabezas_py={r[3]}")
print("-- FAENA_P4 2026 月 6/7（应≈万级，不再 9.917/4.936 这种）:")
for r in cur.execute(
    "SELECT month, ROUND(SUM(cabezas),0), MAX(cabezas) FROM inac_faena_establecimiento_mes "
    "WHERE year=2026 AND month IN (6,7) GROUP BY month ORDER BY month"
).fetchall():
    print(f"    m{r[0]} sum={r[1]:>12,.0f} max={r[2]:,.0f}")
print("-- FAENA_P7 2026 月 6/7（应=17465/44116/18078/18916 量级）:")
for r in cur.execute(
    "SELECT month, novillo_dl, novillo_2_4d, novillo_6d, novillo_8d, subtotal FROM inac_faena_edad "
    "WHERE year=2026 AND month IN (6,7) ORDER BY month"
).fetchall():
    print(f"    m{r[0]} dl={r[1]} 2_4d={r[2]} 6d={r[3]} 8d={r[4]} sub={r[5]}")
print("-- EXPO_P2 2026 m7 Carne bovina（usd_mil 应≈256868 非 256.868）:")
for r in cur.execute(
    "SELECT month, n1, usd_mil, peso_ton FROM inac_exportacion_producto "
    "WHERE year=2026 AND month=7 AND n1='Carne bovina' AND n2='' LIMIT 3"
).fetchall():
    print(f"    m{r[0]} {r[1]} usd_mil={r[2]} peso_ton={r[3]}")
print("-- EXPO_P5 2026 m6/m7（应≈238024/256868 非 0）:")
for r in cur.execute(
    "SELECT mes, bovinos_usd_mil, total_usd_mil, scraped_at FROM inac_exportacion_evolucion "
    "WHERE ano=2026 AND mes IN (6,7) ORDER BY mes"
).fetchall():
    print(f"    m{r[0]} bovinos={r[1]} total={r[2]} scraped_at={r[3]}")
print("-- EXPO_P5 hashed 行数（修复后应=24，修复前=0）:")
print("   ", cur.execute("SELECT COUNT(*) FROM inac_exportacion_evolucion WHERE row_hash IS NOT NULL").fetchone()[0])

print()
print("=" * 70)
print("4) EXPO_P1 / EXPO_P4（unavailable → fetch_state 应有 row_count=0 记录）")
print("=" * 70)
for pk in ("EXPO_P1", "EXPO_P4"):
    fs = cur.execute(
        "SELECT completed, row_count, updated_at FROM fetch_state WHERE source='uruguay' AND dataset=? AND slice_key='latest'",
        (pk,),
    ).fetchone()
    print(
        f"  {pk:8s} completed={fs[0] if fs else 'NO_RECORD'} row_count={fs[1] if fs else '-'} updated={fs[2] if fs else '-'}"
    )
print("-- inac_exportacion_destino 2026 8月应无产品行（修复前被污染）:")
print(
    "   hashed:", cur.execute("SELECT COUNT(*) FROM inac_exportacion_destino WHERE row_hash IS NOT NULL").fetchone()[0]
)
print("   2026 m7 国家行示例:")
for r in cur.execute(
    "SELECT month, pais, value FROM inac_exportacion_destino WHERE year=2026 AND month=7 LIMIT 5"
).fetchall():
    print("   ", r)

print()
print("=" * 70)
print("5) FAENA_P1（inac_faena_bovinos_mensual）2026 覆盖")
print("=" * 70)
for r in cur.execute(
    "SELECT month, novillos, vacas, terneros, toros, total, novillos_py, total_py "
    "FROM inac_faena_bovinos_mensual WHERE year=2026 ORDER BY month"
).fetchall():
    print(f"    m{r[0]:>2} nov={r[1]} vac={r[2]} ter={r[3]} tor={r[4]} total={r[5]} nov_py={r[6]} total_py={r[7]}")

conn.close()
print()
print("DONE")
