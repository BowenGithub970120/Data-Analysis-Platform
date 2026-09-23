"""件套 vs 其他部位 2026-07~08 上涨启动时序分析 (牧集数据 / 综合价格数据)."""

import datetime
import json
import sqlite3
import statistics
from collections import defaultdict

DB = "data/app/market_prices.db"
import os

WIN_START, WIN_END = "2026-05-01", "2026-08-31"
PRICE_TYPE = None  # 综合价格数据：跨所有 price_type 取日均价
SRC = os.environ.get("SRC", "牧集数据")

c = sqlite3.connect(DB)

# --- 取 牧集 牛产品 sku -> name ---
sku_name = {}
for sku, name in c.execute(
    "SELECT sku_code, product_name FROM products WHERE data_source=? AND product_category='牛产品'",
    (SRC,),
):
    sku_name[sku] = name

COMPOSITE_PRIMAL = {"牛前", "牛后", "牛前后", "牛前躯", "牛后躯", "公牛四分体", "母牛四分体"}

jts, cuts = [], []
for sku, name in sku_name.items():
    if "件套" in name:
        jts.append(sku)
    elif name not in COMPOSITE_PRIMAL:
        cuts.append(sku)


# 每日均价序列(综合所有 price_type)，并统计窗口内有效天数
def daily_series(sku):
    if PRICE_TYPE:
        rows = c.execute(
            """SELECT date, AVG(price) FROM prices
               WHERE sku_code=? AND price_type=? AND date>=? AND date<=?
               GROUP BY date ORDER BY date""",
            (sku, PRICE_TYPE, WIN_START, WIN_END),
        ).fetchall()
    else:
        rows = c.execute(
            """SELECT date, AVG(price) FROM prices
               WHERE sku_code=? AND date>=? AND date<=?
               GROUP BY date ORDER BY date""",
            (sku, WIN_START, WIN_END),
        ).fetchall()
    return {d: p for d, p in rows}, len(rows)


# ISO 周 -> 周内日均价
def weekly(sku):
    daily, ndays = daily_series(sku)
    if ndays < 50:  # 覆盖不足，剔除
        return None, ndays
    wk = defaultdict(list)
    for d, p in daily.items():
        dt = datetime.date.fromisoformat(d)
        iso = dt.isocalendar()
        # 周键: 该周一日期
        monday = dt - datetime.timedelta(days=dt.weekday())
        wk[monday.isoformat()].append(p)
    return {w: statistics.mean(v) for w, v in wk.items()}, ndays


# 起始基线周(窗口内最早有数据的周)
def build_group(skus):
    out = {}  # sku -> {week: avg}; keep only covered
    ndays_map = {}
    for sku in skus:
        w, n = weekly(sku)
        if w:
            out[sku] = w
            ndays_map[sku] = n
    return out, ndays_map


jts_w, jts_n = build_group(jts)
cuts_w, cuts_n = build_group(cuts)

ALL_WEEKS = sorted({w for d in (list(jts_w.values()) + list(cuts_w.values())) for w in d})


def group_weekly(grp):
    # 每周平均 = 该周各产品周均价的简单平均(等权)
    res = {}
    for w in ALL_WEEKS:
        vals = [g[w] for g in grp.values() if w in g]
        if vals:
            res[w] = statistics.mean(vals)
    return res


jts_gw = group_weekly(jts_w)
cuts_gw = group_weekly(cuts_w)


# 基线周 & 指数
def index_series(gw):
    base_w = min(gw.keys())
    base_v = gw[base_w]
    return {w: v / base_v * 100 for w, v in gw.items()}, base_w, base_v


jts_idx, jts_base_w, jts_base_v = index_series(jts_gw)
cuts_idx, cuts_base_w, cuts_base_v = index_series(cuts_gw)


# 单产品"持续突破"启动周: 首次周价>=基线*1.03 且之后不再跌破基线
def breakout_week(daily_by_week, baseline):
    weeks = sorted(daily_by_week.keys())
    # 找到最早周 w 满足 daily_by_week[w]>=baseline*1.03 且之后所有周 >= baseline*0.99
    for i, w in enumerate(weeks):
        if daily_by_week[w] >= baseline * 1.03:
            ok = all(daily_by_week[ww] >= baseline * 0.99 for ww in weeks[i:])
            if ok:
                return w
    return None


def group_breakout(grp):
    res = {}
    for sku, w in grp.items():
        # 基线=该组最早有数据的周均价
        bw = min(w.keys())
        bv = w[bw]
        bo = breakout_week(w, bv)
        if bo:
            res[sku] = bo
    return res


jts_bo = group_breakout(jts_w)
cuts_bo = group_breakout(cuts_w)


def weeknum(w):
    return datetime.date.fromisoformat(w).isocalendar()[1]


def summarize(bo_map, name_map):
    wk = [weeknum(w) for w in bo_map.values()]
    if not wk:
        return None, None, []
    return statistics.median(wk), min(wk), [(name_map[s], w) for s, w in bo_map.items()]


jts_med, jts_min, jts_list = summarize(jts_bo, sku_name)
cuts_med, cuts_min, cuts_list = summarize(cuts_bo, sku_name)

# 输出
lines = []


def p(s=""):
    lines.append(s)


p("# 牛肉各部位 2026年7–8月上涨启动时序分析")
p()
p(f"- 数据源：综合价格数据 → {SRC}（price_type={PRICE_TYPE}）")
p(f"- 窗口：{WIN_START} ~ {WIN_END}（含5–6月作基线）")
p(f"- 件套组：{len(jts_w)} 个产品（{', '.join(sku_name[s] for s in jts_w)}）")
p(f"- 其他部位组：{len(cuts_w)} 个产品（等权，剔除件套与四分体/牛前后等复合部位）")
p()
p(f"## 一、两组周度均价与指数（基线周={jts_base_w} = 100）")
p()
p("| 周(周一) | ISO周 | 件套均价 | 件套指数 | 部位均价 | 部位指数 |")
p("|---|---|---|---|---|---|")


def _fmt(x):
    return f"{x:.1f}" if isinstance(x, (int, float)) else "-"


for w in ALL_WEEKS:
    jv = jts_gw.get(w, "")
    cv = cuts_gw.get(w, "")
    ji = jts_idx.get(w, "")
    ci = cuts_idx.get(w, "")
    p(f"| {w} | {weeknum(w)} | {_fmt(jv)} | {_fmt(ji)} | {_fmt(cv)} | {_fmt(ci)} |")
p()
p("## 二、持续突破启动周（+3% 突破且不再跌破基线）")
p()
p(f"- **件套组**：中位启动 ISO 周 = **{jts_med}**（最早 {jts_min}）；明细：")
for nm, w in sorted(jts_list, key=lambda x: x[1]):
    p(f"  - {nm}: 第 {weeknum(w)} 周（{w}）")
p()
p(f"- **其他部位组**：中位启动 ISO 周 = **{cuts_med}**（最早 {cuts_min}）；明细（前20）：")
for nm, w in sorted(cuts_list, key=lambda x: x[1])[:20]:
    p(f"  - {nm}: 第 {weeknum(w)} 周（{w}）")
p()
lead = "件套" if (jts_med or 99) < (cuts_med or 99) else "其他部位"
p("## 三、结论")
p()
if jts_med is not None and cuts_med is not None:
    diff = cuts_med - jts_med
    if diff > 0:
        p(
            f"**件套组中位启动于第 {jts_med} 周，其他部位组中位启动于第 {cuts_med} 周，件套领先约 {diff} 周 → 支持“件套率先启动上涨”假设。**"
        )
    elif diff < 0:
        p(
            f"**其他部位组中位启动于第 {cuts_med} 周，早于件套组第 {jts_med} 周（{abs(diff)} 周）→ 不支持“件套率先启动”假设，其他部位反而领先。**"
        )
    else:
        p(f"**两组中位启动周相同（第 {jts_med} 周）→ 无明显先后，不支持“件套率先带动”假设。**")
else:
    p("（部分组无达到 +3% 持续突破的产品，无法判定）")

txt = "\n".join(lines)
with open(f"deliverables/beef_cut_rally_analysis_{SRC}.md", "w", encoding="utf-8") as f:
    f.write(txt)

# 同时输出 JSON 供绘图
out = {
    "weeks": ALL_WEEKS,
    "jts_weekly": [round(jts_gw.get(w, 0), 1) for w in ALL_WEEKS],
    "cuts_weekly": [round(cuts_gw.get(w, 0), 1) for w in ALL_WEEKS],
    "jts_index": [round(jts_idx.get(w, 0), 1) for w in ALL_WEEKS],
    "cuts_index": [round(cuts_idx.get(w, 0), 1) for w in ALL_WEEKS],
    "jts_med_week": jts_med,
    "cuts_med_week": cuts_med,
    "jts_count": len(jts_w),
    "cuts_count": len(cuts_w),
}
with open(f"deliverables/beef_cut_rally_analysis_{SRC}.json", "w", encoding="utf-8") as f:
    json.dump(out, f, ensure_ascii=False, indent=2)

print(txt)
print("\n--- JSON ---")
print(
    json.dumps(
        {"jts_med_week": jts_med, "cuts_med_week": cuts_med, "jts_count": len(jts_w), "cuts_count": len(cuts_w)},
        ensure_ascii=False,
    )
)
