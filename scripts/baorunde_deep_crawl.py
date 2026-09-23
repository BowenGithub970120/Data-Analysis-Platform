"""天津宝润德 深度多轮搜索 —— 专抓'最新期货报盘'"""

import os
import random
import sys
import time
from datetime import datetime
from pathlib import Path

import pandas as pd
import requests

os.environ.setdefault("FERNET_KEY", "nWwZX9nhWhx2nU0f3xpL0IpKVPVsFn2l8RBdkIooX5Q=")

_project_root = Path(__file__).resolve().parent.parent
_backend_dir = _project_root / "backend"
if str(_backend_dir) not in sys.path:
    sys.path.insert(0, str(_backend_dir))
if str(_project_root) not in sys.path:
    sys.path.insert(0, str(_project_root))

import base64

from services.exchange_service import ExchangeService

from backend.src.apps.beef_crawler.db_modules.wechat_db import get_wechat_config

config = get_wechat_config()
svc = ExchangeService()
cookie = svc.decrypt_value(base64.b64decode(config["cookie"]))
token = svc.decrypt_value(base64.b64decode(config["token"]))

headers = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/122.0.0.0 Safari/537.36",
    "Cookie": cookie,
    "Referer": "https://mp.weixin.qq.com/",
    "Accept": "application/json, text/javascript, */*; q=0.01",
    "X-Requested-With": "XMLHttpRequest",
}

# ===== 搜索 fakeid =====
fakeid = None
for qname in ["天津宝润德", "宝润德", "tianjinbaorunde"]:
    params = {
        "action": "search_biz",
        "begin": "0",
        "count": "10",
        "query": qname,
        "token": token,
        "lang": "zh_CN",
        "f": "json",
        "ajax": "1",
    }
    r = requests.get("https://mp.weixin.qq.com/cgi-bin/searchbiz", params=params, headers=headers, timeout=20)
    data = r.json()
    for b in data.get("list", []):
        if "宝润德" in b.get("nickname", ""):
            fakeid = b.get("fakeid")
            print(f"找到公众号: {b.get('nickname')} | fakeid={fakeid}")
            break
    if fakeid:
        break

if not fakeid:
    print("未找到 fakeid，无法继续")
    sys.exit(1)


# ===== 多轮搜索 list_ex =====
def search_round(query, max_pages, label):
    """执行一轮搜索，返回文章列表"""
    all_items = []
    begin = 0
    count = 20
    for page in range(max_pages):
        params = {
            "action": "list_ex",
            "begin": str(begin),
            "count": str(count),
            "fakeid": fakeid,
            "type": "9",
            "query": query,
            "token": token,
            "lang": "zh_CN",
            "f": "json",
            "ajax": "1",
        }
        try:
            r = requests.get("https://mp.weixin.qq.com/cgi-bin/appmsg", params=params, headers=headers, timeout=30)
            data = r.json()
        except Exception as e:
            print(f"  [{label}] page{page + 1} 异常: {e}")
            time.sleep(random.uniform(1.5, 2.5))
            continue
        if data.get("base_resp", {}).get("ret") != 0:
            break
        msgs = data.get("app_msg_list", [])
        if not msgs:
            break
        for m in msgs:
            title = str(m.get("title", "")).strip()
            link = str(m.get("link", "")).strip()
            digest = str(m.get("digest", "")).strip()
            ct = int(m.get("create_time") or 0)
            try:
                pub = datetime.fromtimestamp(ct).strftime("%Y-%m-%d")
            except Exception:
                pub = ""
            all_items.append({"title": title, "link": link, "digest": digest, "pub": pub})
        begin += count
        # 检查是否到末尾（公众号通常每页数量递减）
        if len(msgs) < count:
            break
        time.sleep(random.uniform(0.6, 1.2))
    print(f"  [{label}] query='{query}': {len(all_items)} 篇")
    return all_items


# ========== 搜索策略 ==========
collected = []

# 第1轮：空 query 拉全量
collected.extend(search_round("", 300, "轮1-空query"))

# 第2轮：所有关键词变体
for kw in [
    "最新期货报盘",
    "期货报盘",
    "最新报盘",
    "最新期货",
    "报盘",
    "期货",
    "宝润德报盘",
    "宝润德最新",
    "现货报盘",
    "现货期货",
    "报价",
    "最新报价",
    "价格",
    "进口牛肉",
    "牛肉报价",
    "猪肉报价",
    "2022",
    "2023",
    "2024",
    "2025",
    "2026",
]:
    collected.extend(search_round(kw, 10, f"kw-{kw}"))

# 第3轮：月份
for m in range(1, 13):
    for prefix in ["", "2022", "2023", "2024", "2025", "2026"]:
        if prefix:
            q = f"{prefix}年{m}月"
        else:
            q = f"{m}月"
        collected.extend(search_round(q, 5, f"date-{q}"))

# 第4轮：日期精确搜索
for d in range(1, 32):
    for m in range(1, 13):
        q = f"{m}.{d}"
        collected.extend(search_round(q, 3, f"md-{q}"))

# 第5轮：数字搜索 (很多报盘带日期数字)
for n in range(1, 32):
    collected.extend(search_round(str(n), 3, f"num-{n}"))

# 第6轮：摘要/正文关键词回退 —— 用摘要关键词搜索
# 虽然是标题搜索，但公众号search会搜摘要
for kw in ["期货报", "最新期货", "报"]:
    collected.extend(search_round(kw, 5, f"extra-{kw}"))

# ========== 去重 ==========
seen = set()
unique = []
for item in collected:
    if item["link"] and item["link"] not in seen:
        seen.add(item["link"])
        unique.append(item)

print("\n=== 汇总 ===")
print(f"多轮搜索后: {len(unique)} 篇 (已URL去重)")

# 标题关键词过滤
target_keywords = ["最新期货报盘"]

# 宽松匹配：同时也抓可能包含"期货报盘"但不含"最新"的，以及含"宝润德"+"报盘"组合的
matched_exact = []
matched_flexible = []

for item in unique:
    title = item["title"]
    has_exact = any(kw in title for kw in target_keywords)
    has_flexible = ("期货" in title and "报" in title) or ("最新" in title and "报盘" in title)
    if has_exact:
        matched_exact.append(item)
    elif has_flexible:
        matched_flexible.append(item)

print(f"精确匹配 '最新期货报盘': {len(matched_exact)} 篇")
print(f"宽松匹配 (期货+报/最新+报盘): {len(matched_flexible)} 篇")

# ========== 输出 ==========
output_dir = Path(__file__).resolve().parent / "output"
output_dir.mkdir(exist_ok=True)

# 精确结果
if matched_exact:
    rows = []
    for it in matched_exact:
        rows.append(
            {
                "公众号": "天津宝润德",
                "发布日期": it["pub"],
                "文章标题": it["title"],
                "摘要": it["digest"],
                "文章链接": it["link"],
            }
        )
    df1 = pd.DataFrame(rows)
    out1 = output_dir / "天津宝润德_最新期货报盘.xlsx"
    df1.to_excel(out1, sheet_name="最新期货报盘", index=False)
    print(f"\n精确结果已保存: {out1}")
    print("\n=== 精确匹配前20篇标题 ===")
    for r in rows[:20]:
        print(f"  {r['发布日期']} | {r['文章标题'][:70]}")

# 宽松结果（额外文件）
if matched_flexible:
    rows = []
    for it in matched_flexible:
        rows.append(
            {
                "公众号": "天津宝润德",
                "发布日期": it["pub"],
                "文章标题": it["title"],
                "摘要": it["digest"],
                "文章链接": it["link"],
            }
        )
    df2 = pd.DataFrame(rows)
    out2 = output_dir / "天津宝润德_期货报盘宽松.xlsx"
    df2.to_excel(out2, sheet_name="期货报盘", index=False)
    print(f"\n宽松结果已保存: {out2}")
    print("\n=== 宽松匹配前20篇标题 ===")
    for r in rows[:20]:
        print(f"  {r['发布日期']} | {r['文章标题'][:70]}")

# 全部文章（参考用）
all_rows = []
for it in unique:
    all_rows.append(
        {
            "发布日期": it["pub"],
            "文章标题": it["title"],
            "文章链接": it["link"],
        }
    )
df_all = pd.DataFrame(all_rows)
out_all = output_dir / "天津宝润德_全量文章.xlsx"
df_all.to_excel(out_all, sheet_name="全部", index=False)
print(f"\n全部文章 (参考): {out_all}")
print("\n全量文章中按日期分布 (前30篇):")
for r in all_rows[:30]:
    print(f"  {r['发布日期']} | {r['文章标题'][:70]}")
