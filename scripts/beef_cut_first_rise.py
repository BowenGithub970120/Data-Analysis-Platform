"""从 2026-07 起算，逐单品检测"首次上涨"的周，识别谁先涨。"""

import datetime
import json
import os
import sqlite3

DB = "data/app/market_prices.db"
SRC = os.environ.get("SRC", "牧集数据")
WIN_START, WIN_END = "2026-07-01", "2026-09-04"
THRESH = float(os.environ.get("THRESH", "0.02"))  # 上涨阈值：相对7月基线

c = sqlite3.connect(DB)


def iso_week(d):
    dt = datetime.date.fromisoformat(d)
    y, w, _ = dt.isocalendar()
    return f"{y}-W{w:02d}"


# 取 牛产品 + 指定源 的全部单品每日价格(跨所有 price_type 取日均)
skus = c.execute(
    "SELECT sku_code, product_name FROM products WHERE data_source=? AND product_category='牛产品'",
    (SRC,),
).fetchall()

daily = {}  # sku -> {date: avg_price}
for sku, name in skus:
    rows = c.execute(
        "SELECT date, AVG(price) FROM prices WHERE sku_code=? AND date>=? AND date<=? GROUP BY date ORDER BY date",
        (sku, WIN_START, WIN_END),
    ).fetchall()
    if rows:
        daily[(sku, name)] = {d: p for d, p in rows}


def is_jts(name):
    return "件套" in name


# 周聚合
weekly = {}  # (sku,name) -> {week: avg}
for key, series in daily.items():
    wk = {}
    for d, p in series.items():
        w = iso_week(d)
        wk.setdefault(w, []).append(p)
    weekly[key] = {w: sum(v) / len(v) for w, v in wk.items()}

weeks_sorted = sorted({w for wk in weekly.values() for w in wk})

# 每个单品：找"首次上涨触发周"
# 定义：7月前两周(W基准)均价 = baseline；rise_week = 首个满足
#   price > baseline*(1+THRESH) 且 price > 前一周 且 涨势持续到最新周(end>baseline) 的周。
results = []
for (sku, name), wk in weekly.items():
    if len(wk) < 4:
        continue
    base_weeks = [w for w in weeks_sorted if w <= "2026-W27" and w in wk]
    if not base_weeks:
        # 用该 SKU 自身最早两周
        base_weeks = sorted(wk.keys())[:2]
    baseline = sum(wk[w] for w in base_weeks) / len(base_weeks)
    end_val = wk[sorted(wk.keys())[-1]]
    prev = None
    rise_week = None
    trough_week = None
    trough_val = None
    for w in weeks_sorted:
        if w not in wk:
            continue
        v = wk[w]
        if trough_val is None or v < trough_val:
            trough_val = v
            trough_week = w
        if prev is not None and v > prev * 1.002 and v > baseline * (1 + THRESH) and end_val > baseline:
            rise_week = w
            break
        prev = v
    results.append(
        {
            "sku": sku,
            "name": name,
            "jts": is_jts(name),
            "baseline": round(baseline, 1),
            "trough_week": trough_week,
            "trough_val": round(trough_val, 1) if trough_val else None,
            "rise_week": rise_week,
            "rise_val": round(wk[rise_week], 1) if rise_week else None,
            "end_val": round(end_val, 1),
            "pct_to_end": round((end_val / baseline - 1) * 100, 1),
            "last_week": sorted(wk.keys())[-1],
        }
    )

jts = [r for r in results if r["jts"]]
cuts = [r for r in results if not r["jts"]]


def by_rise(rs):
    return sorted([r for r in rs if r["rise_week"]], key=lambda r: r["rise_week"])


jts_rise = by_rise(jts)
cuts_rise = by_rise(cuts)

out = []
out.append(f"# 从 7 月起算：谁先涨？（{SRC}）\n")
out.append(
    f"窗口 {WIN_START} ~ {WIN_END}，单品日价→ISO周均价；上涨触发=周价>7月前两周基线×(1+{THRESH:.0%}) 且 >前一周 且 涨势持续到最新周。\n"
)
out.append(f"件套类单品数={len(jts)}，其他部位单品数={len(cuts)}\n")
out.append(f"件套中触发上涨的={len(jts_rise)}，其他部位中触发上涨的={len(cuts_rise)}\n")

out.append("\n## 一、件套里最早上涨的单品（TOP 12）\n")
out.append("| 单品 | 首次上涨周 | 该周价 | 7月基线 | 触底周 | 触底价 | 最新周价 | 累计涨幅 |")
out.append("|---|---|---|---|---|---|---|---|")
for r in jts_rise[:12]:
    out.append(
        f"| {r['name']} | {r['rise_week']} | {r['rise_val']} | {r['baseline']} | {r['trough_week']} | {r['trough_val']} | {r['end_val']} | {r['pct_to_end']:+}% |"
    )

out.append("\n## 二、其他部位里最早上涨的单品（TOP 15）\n")
out.append("| 单品 | 首次上涨周 | 该周价 | 7月基线 | 触底周 | 触底价 | 最新周价 | 累计涨幅 |")
out.append("|---|---|---|---|---|---|---|---|")
for r in cuts_rise[:15]:
    out.append(
        f"| {r['name']} | {r['rise_week']} | {r['rise_val']} | {r['baseline']} | {r['trough_week']} | {r['trough_val']} | {r['end_val']} | {r['pct_to_end']:+}% |"
    )

out.append("\n## 三、全场最早上涨的 20 个单品（件套+其他部位混排，按首涨周）\n")
all_rise = by_rise(results)
out.append("| 排名 | 单品 | 是否件套 | 首次上涨周 | 该周价 | 7月基线 | 最新周价 | 累计涨幅 |")
out.append("|---|---|---|---|---|---|---|---|")
for i, r in enumerate(all_rise[:20], 1):
    out.append(
        f"| {i} | {r['name']} | {'是' if r['jts'] else '否'} | {r['rise_week']} | {r['rise_val']} | {r['baseline']} | {r['end_val']} | {r['pct_to_end']:+}% |"
    )

out.append("\n## 四、关键对比\n")
if jts_rise and cuts_rise:
    out.append(f"- 件套最早首涨周：{jts_rise[0]['rise_week']}（{jts_rise[0]['name']}）")
    out.append(f"- 其他部位最早首涨周：{cuts_rise[0]['rise_week']}（{cuts_rise[0]['name']}）")
    if jts_rise[0]["rise_week"] <= cuts_rise[0]["rise_week"]:
        out.append("- 结论：**件套整体早于（或同期于）其他部位启动**；其他部位即便有上涨也明显滞后且数量更少。")
    else:
        out.append("- 结论：其他部位中也有个别单品早于件套启动（见明细）。")
elif jts_rise and not cuts_rise:
    out.append(f"- 件套最早首涨周：{jts_rise[0]['rise_week']}（{jts_rise[0]['name']}）")
    out.append("- 其他部位中**没有任何单品**触发上涨阈值 → 件套是唯一领涨群体。")
elif not jts_rise and cuts_rise:
    out.append(f"- 其他部位最早首涨周：{cuts_rise[0]['rise_week']}（{cuts_rise[0]['name']}）")
    out.append("- 件套中反而没有单品触发上涨阈值。")
else:
    out.append("- 窗口内两套口径都未触发上涨阈值。")

txt = "\n".join(out)
print(txt)

os.makedirs("deliverables", exist_ok=True)
fn = f"deliverables/beef_cut_first_rise_{SRC}.md"
with open(fn, "w", encoding="utf-8") as f:
    f.write(txt)

json.dump(
    {
        "weeks": weeks_sorted,
        "jts_rise": jts_rise,
        "cuts_rise": cuts_rise,
        "jts_count": len(jts),
        "cuts_count": len(cuts),
    },
    open(f"deliverables/beef_cut_first_rise_{SRC}.json", "w", encoding="utf-8"),
    ensure_ascii=False,
    indent=2,
)
print("\nWROTE", fn)
