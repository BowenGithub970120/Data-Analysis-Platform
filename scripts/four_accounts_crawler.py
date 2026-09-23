"""4个目标公众号价格文章爬虫"""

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
for p in [str(_backend_dir), str(_project_root)]:
    if p not in sys.path:
        sys.path.insert(0, p)

import base64

from services.exchange_service import ExchangeService

from backend.src.apps.beef_crawler.db_modules.wechat_db import get_wechat_config

config = get_wechat_config()
svc = ExchangeService()
cookie = svc.decrypt_value(base64.b64decode(config["cookie"]))
token = svc.decrypt_value(base64.b64decode(config["token"]))

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/122.0.0.0 Safari/537.36",
    "Cookie": cookie,
    "Referer": "https://mp.weixin.qq.com/",
    "Accept": "application/json, text/javascript, */*; q=0.01",
    "X-Requested-With": "XMLHttpRequest",
}

TARGET_ACCOUNTS = ["冻师傅-查理", "蔡金素牧和牛羊肉", "食心食意刘舸ge", "乔东强-牧伦"]

PRICE_KEYWORDS = [
    "报盘",
    "报价",
    "议价",
    "价格信息",
    "价格行情",
    "行情",
    "今日价格",
    "实时价格",
    "出厂价",
    "批发价",
    "进口价",
    "期货报价",
    "现货价",
    "到港价",
    "价格",
    "价",
]


def search_biz(query, page=0, count=20):
    params = {
        "action": "search_biz",
        "begin": str(page),
        "count": str(count),
        "query": query,
        "token": token,
        "lang": "zh_CN",
        "f": "json",
        "ajax": "1",
    }
    try:
        r = requests.get("https://mp.weixin.qq.com/cgi-bin/searchbiz", params=params, headers=HEADERS, timeout=20)
        return r.json().get("list", [])
    except:
        return []


def get_articles(fakeid, query="", max_pages=10):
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
            r = requests.get("https://mp.weixin.qq.com/cgi-bin/appmsg", params=params, headers=HEADERS, timeout=30)
            data = r.json()
        except:
            break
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
            except:
                pub = ""
            all_items.append({"title": title, "link": link, "digest": digest, "pub": pub})
        begin += count
        if len(msgs) < count:
            break
        time.sleep(random.uniform(0.4, 0.8))
    return all_items


def find_account(nickname):
    """根据账号昵称搜索公众号"""
    # 精确搜索
    variants = [nickname]
    parts = nickname.split("-")
    if len(parts) > 1:
        variants.append(parts[0])
        variants.append(parts[0][:4])
    # 去除空格搜索
    variants.append(nickname.replace("-", ""))
    variants.append(nickname.replace("-", "")[:6])

    for v in variants:
        if not v or len(v) < 2:
            continue
        results = search_biz(v)
        for b in results:
            bname = str(b.get("nickname", ""))
            # 完全匹配或部分匹配
            if nickname in bname or bname in nickname:
                return b
        time.sleep(random.uniform(0.3, 0.6))

    # 再试一次，宽松搜索
    for v in variants:
        if not v or len(v) < 2:
            continue
        results = search_biz(v, count=20)
        for b in results:
            bname = str(b.get("nickname", ""))
            # 取前4个字做部分匹配
            common = set(nickname[:4]) & set(bname[:4])
            if len(common) >= 2:
                return b
        time.sleep(random.uniform(0.3, 0.6))

    return None


OUTPUT_ROOT = Path(__file__).resolve().parent / "output"
OUTPUT_ROOT.mkdir(exist_ok=True)

print("=== 开始搜索 4 个目标公众号...")

all_price_articles = []
found_accounts = []

for nickname in TARGET_ACCOUNTS:
    print(f"\n>>> 搜索: {nickname}")
    account = find_account(nickname)
    if not account:
        print("  ✗ 未找到账号")
        continue

    found_name = account.get("nickname", "")
    fakeid = account.get("fakeid", "")
    alias = account.get("alias", "")
    print(f"  ✓ 找到: {found_name} (fakeid={fakeid}, alias={alias})")
    found_accounts.append(
        {
            "原始名称": nickname,
            "匹配账号": found_name,
            "alias": alias,
            "fakeid": fakeid,
        }
    )

    # 多轮搜索文章
    search_queries = ["", "报盘", "报价", "价格", "议价", "价格行情", "进口"]
    collected = []
    for q in search_queries:
        items = get_articles(fakeid, query=q, max_pages=10)
        for it in items:
            it["account"] = found_name
            it["original_name"] = nickname
        collected.extend(items)
        time.sleep(random.uniform(0.3, 0.6))

    # URL去重
    seen = set()
    unique = []
    for item in collected:
        link = item["link"].replace("http://", "https://").rstrip("#rd")
        if link and link not in seen:
            seen.add(link)
            unique.append(item)

    # 价格关键词过滤
    price_items = []
    for item in unique:
        if any(kw in item["title"] for kw in PRICE_KEYWORDS):
            price_items.append(item)

    print(f"  全量文章: {len(unique)} 篇, 价格类: {len(price_items)} 篇")
    all_price_articles.extend(price_items)

    time.sleep(random.uniform(1.5, 2.5))

print("\n" + "=" * 60)
print(f"总计价格类文章: {len(all_price_articles)} 篇")

# 保存
rows = []
for it in all_price_articles:
    rows.append(
        {
            "公众号": it["account"],
            "发布日期": it["pub"],
            "文章标题": it["title"],
            "摘要": it["digest"],
            "文章链接": it["link"].replace("http://", "https://").rstrip("#rd"),
        }
    )

if rows:
    df = pd.DataFrame(rows)
    out_path = OUTPUT_ROOT / "4个公众号_价格文章.xlsx"
    df.to_excel(out_path, index=False)
    print(f"已保存: {out_path}")

    print("\n=== 公众号分布 ===")
    print(df["公众号"].value_counts())

    print("\n=== 标题示例（前50篇）===")
    for r in rows[:50]:
        print(f"  [{r['公众号']} {r['发布日期']} | {r['文章标题'][:60]}")
else:
    print("未找到价格类文章")

# 同时保存找到的账号清单
if found_accounts:
    df_acc = pd.DataFrame(found_accounts)
    out_acc = OUTPUT_ROOT / "4个公众号_账号信息.xlsx"
    df_acc.to_excel(out_acc, index=False)
    print(f"\n账号信息已保存: {out_acc}")
