"""检查白名单各表当前数据状态，判断哪些已恢复/可修复。"""
import sqlite3
import os
import glob

BASE = r"c:\Users\Scarcity\Desktop\Data-analysis\data\cattle_global"

# (db文件名, 表名, 日期列, 备注)
TARGETS = [
    ("cattle_climate.db", "grace_tws", "date", "GRACE"),
    ("cattle_agridata.db", "agridata_raw_milk_prices", None, "Agridata"),
    ("cattle_canada.db", "farm_prices", "REF_DATE", "StatCan farm_prices"),
    ("cattle_europe.db", "euro_milk_price", None, "Eurostat milk price"),
    ("cattle_brazil.db", "ipea_abate12_abpebo12", None, "IPEA ABATE12"),
    ("cattle_brazil.db", "ipea_ifs12_beefb12", None, "IPEA IFS12"),
    ("cattle_brazil.db", "ipea_deral12_prbgo12", None, "IPEA DERAL12"),
    ("cattle_argentina.db", "ipcva_precios_gancho", None, "IPCVA gancho"),
    ("cattle_argentina.db", "ipcva_precios_pie", None, "IPCVA pie"),
    ("cattle_argentina.db", "ipcva_production", None, "IPCVA production"),
    ("cattle_argentina.db", "ipcva_avg_weights", None, "IPCVA avg_weights"),
    ("cattle_argentina.db", "magyp_international_price", None, "MAGyP intl price"),
    ("cattle_argentina.db", "magyp_mercosur_price", None, "MAGyP mercosur"),
    ("cattle_uruguay.db", "inac_exportacion_mercados", None, "INAC mercados"),
]

for dbname, table, date_col, note in TARGETS:
    dbpath = os.path.join(BASE, dbname)
    if not os.path.exists(dbpath):
        print(f"[{note}] DB NOT FOUND: {dbpath}")
        continue
    conn = sqlite3.connect(dbpath)
    try:
        # 检查表是否存在
        t = conn.execute("SELECT name FROM sqlite_master WHERE type='table' AND name=?", (table,)).fetchone()
        if not t:
            print(f"[{note}] table {table} NOT FOUND in {dbname}")
            conn.close()
            continue
        cnt = conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
        # 尝试找日期列
        cols = [r[1] for r in conn.execute(f"PRAGMA table_info({table})").fetchall()]
        date_cols = [c for c in cols if c.lower() in ("date", "ref_date", "fecha", "period", "year", "month", "periodo", "período", "anio", "mes", "year_month", "ym")]
        info = f"cols={cols[:8]}"
        print(f"[{note}] {table}: rows={cnt} {info}")
        for dc in date_cols:
            try:
                mx = conn.execute(f"SELECT MAX({dc}) FROM {table}").fetchone()[0]
                mn = conn.execute(f"SELECT MIN({dc}) FROM {table}").fetchone()[0]
                print(f"    {dc}: min={mn} max={mx}")
            except Exception as e:
                print(f"    {dc}: ERR {e}")
    except Exception as e:
        print(f"[{note}] {table}: ERR {e}")
    conn.close()
