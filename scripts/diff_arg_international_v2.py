"""对比 magyp_international_price_v2（重建）与 magyp_international_price（原冻结表）。

输出：
  1) 表结构差异（列集、列类型）
  2) 行数 / 月份区间
  3) 2025-12 重叠行的各列 % 差异（数值列统一按 float 比较）
  4) 各国/各列覆盖（非 NULL 月份数）与缺口

注意：原冻结表价格以 TEXT 存储，v2 以 REAL 存储；本脚本统一转 float 比较。
"""
from __future__ import annotations

import sqlite3
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
DB = str(PROJECT_ROOT / "data" / "cattle_global" / "cattle_argentina.db")
V2 = "magyp_international_price_v2"
FROZEN = "magyp_international_price"
COLS = [
    "EE.UU / Novillo Choice",
    "EE.UU / Vaquillona Choice",
    "Canadá / Novillo",
    "Canadá / Vaquillona",
    "Australia / Novillo (1)",
    "Australia / Novillo (2)",
]


def col_info(conn, table):
    rows = conn.execute(f'PRAGMA table_info("{table}")').fetchall()
    return {r[1]: r[2] for r in rows}


def main():
    conn = sqlite3.connect(DB)
    print("="*60)
    print(f"对比: {V2}  vs  {FROZEN}")
    print("="*60)

    # 1) schema
    c2, c1 = col_info(conn, V2), col_info(conn, FROZEN)
    print("\n[1] 列集差异")
    print("  仅冻结表有:", sorted(set(c1) - set(c2)))
    print("  仅 v2 有   :", sorted(set(c2) - set(c1)))
    print("  共有列     :", sorted(set(c1) & set(c2)))
    print("  v2 列类型  :", {k: c2[k] for k in COLS})
    print("  冻结列类型 :", {k: c1.get(k) for k in COLS})

    # 2) row counts / ranges
    n2 = conn.execute(f'SELECT COUNT(*) FROM "{V2}"').fetchone()[0]
    n1 = conn.execute(f'SELECT COUNT(*) FROM "{FROZEN}"').fetchone()[0]
    r2 = conn.execute(f'SELECT MIN(period),MAX(period) FROM "{V2}"').fetchone()
    r1 = conn.execute(f'SELECT MIN(period),MAX(period) FROM "{FROZEN}"').fetchone()
    print("\n[2] 行数 / 月份区间")
    print(f"  冻结: 行数={n1}  区间={r1}")
    print(f"  v2  : 行数={n2}  区间={r2}")

    # 3) 2025-12 overlap diff
    print("\n[3] 2025-12 重叠行差异 (%)")
    f = conn.execute(f'SELECT * FROM "{FROZEN}" WHERE period="2025-12"').fetchone()
    fn = [d[0] for d in conn.execute(f'SELECT * FROM "{FROZEN}" LIMIT 1').description]
    v = conn.execute(f'SELECT * FROM "{V2}" WHERE period="2025-12"').fetchone()
    vn = [d[0] for d in conn.execute(f'SELECT * FROM "{V2}" LIMIT 1').description]
    if not f or not v:
        print("  (无 2025-12 重叠行)")
    else:
        fmap = dict(zip(fn, f)); vmap = dict(zip(vn, v))
        for col in COLS:
            fv = fmap.get(col); vv = vmap.get(col)
            def f2(x):
                try: return float(x)
                except (TypeError, ValueError): return None
            a, b = f2(fv), f2(vv)
            if a is None and b is None:
                print(f"  {col}: 两侧均空")
            elif a is None or b is None:
                print(f"  {col}: 一侧缺失 (冻结={a}, v2={b})")
            else:
                diff = (b - a) / a * 100 if a else 0.0
                print(f"  {col}: 冻结={a:.4f} v2={b:.4f} 差异={diff:+.2f}%")

    # 4) coverage
    print("\n[4] 各列非 NULL 月份数")
    print(f"  {'列':28s} {'冻结':>8s} {'v2':>8s}")
    for col in COLS:
        nn1 = conn.execute(f'SELECT COUNT(*) FROM "{FROZEN}" WHERE "{col}" IS NOT NULL AND "{col}"<>\'\'').fetchone()[0]
        nn2 = conn.execute(f'SELECT COUNT(*) FROM "{V2}" WHERE "{col}" IS NOT NULL').fetchone()[0]
        print(f"  {col:28s} {nn1:>8d} {nn2:>8d}")

    conn.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
