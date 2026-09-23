"""其他公众号报价文章爬虫 —— 国际冷链/中仓国际/天津宝润德/鑫雪进出口之外"""

import json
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

headers = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/122.0.0.0 Safari/537.36",
    "Cookie": cookie,
    "Referer": "https://mp.weixin.qq.com/",
    "Accept": "application/json, text/javascript, */*; q=0.01",
    "X-Requested-With": "XMLHttpRequest",
}

# 排除的4个公众号
EXCLUDE_ACCOUNTS = {"国际冷链", "中仓国际", "天津宝润德", "鑫雪进出口"}

# 报价相关关键词（标题过滤）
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
]

# 相关账号关键词（优先爬取）
RELEVANT_KEYWORDS = [
    "肉",
    "牛",
    "羊",
    "猪",
    "鸡",
    "冻品",
    "冷链",
    "进口",
    "畜禽",
    "食材",
    "新发地",
    "批发",
    "牧业",
    "畜牧",
    "品管",
    "牧集",
    "粮",
    "饲料",
    "养殖场",
    "食品",
    "批发",
    "超市",
]


def search_account(query, max_results=20):
    params = {
        "action": "search_biz",
        "begin": "0",
        "count": str(max_results),
        "query": query,
        "token": token,
        "lang": "zh_CN",
        "f": "json",
        "ajax": "1",
    }
    try:
        r = requests.get("https://mp.weixin.qq.com/cgi-bin/searchbiz", params=params, headers=headers, timeout=20)
        data = r.json()
        return data.get("list", [])
    except Exception:
        return []


def get_fakeid(nickname, alias=""):
    """通过账号昵称或别名获取 fakeid"""
    for q in [nickname, alias, nickname[:6]]:
        if not q:
            continue
        params = {
            "action": "search_biz",
            "begin": "0",
            "count": "10",
            "query": q,
            "token": token,
            "lang": "zh_CN",
            "f": "json",
            "ajax": "1",
        }
        try:
            r = requests.get("https://mp.weixin.qq.com/cgi-bin/searchbiz", params=params, headers=headers, timeout=15)
            data = r.json()
        except:
            continue
        for b in data.get("list", []):
            if str(b.get("nickname", "")) == nickname:
                return b.get("fakeid")
        time.sleep(random.uniform(0.2, 0.4))
    return None


def get_articles(fakeid, query="", max_pages=5):
    """从某公众号搜索文章"""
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
        except Exception:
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


def title_has_price_kw(title):
    return any(kw in title for kw in PRICE_KEYWORDS)


def is_relevant_account(name, alias=""):
    name = str(name).lower()
    alias = str(alias).lower()
    text = name + alias
    return any(kw in text for kw in RELEVANT_KEYWORDS)


# ========== 主流程 ==========
OUTPUT_ROOT = Path(__file__).resolve().parent / "output"
OUTPUT_ROOT.mkdir(exist_ok=True)

# 加载已发现的账号
accounts_file = OUTPUT_ROOT / "发现的其他公众号.json"
if accounts_file.exists():
    with open(accounts_file, encoding="utf-8") as f:
        all_found = json.load(f)
else:
    all_found = []

# 过滤出相关账号
relevant_accounts = [
    a
    for a in all_found
    if a["nickname"] not in EXCLUDE_ACCOUNTS and is_relevant_account(a["nickname"], a.get("alias", ""))
]

print(f"相关公众号总数: {len(relevant_accounts)}")
print("其中高度相关(肉类/冻品/进口): ", end="")
high_relevance_kws = ["肉", "牛", "羊", "猪", "鸡", "冻品", "冷链", "进口", "畜禽", "牧集", "批发"]
high = [
    a
    for a in relevant_accounts
    if any(kw in (a["nickname"] + (a.get("alias") or "")).lower() for kw in high_relevance_kws)
]
print(len(high))
for a in high[:20]:
    print(f"  - {a['nickname']} (alias={a.get('alias', '')})")

# ========== 多轮搜索每个相关公众号 ==========
collected = []
start_time = time.time()

total = len(high)  # 只爬高度相关的，避免太多无效搜索
print(f"\n=== 开始搜索 {total} 个高度相关公众号 ===")

# 搜索关键词轮次
search_rounds = [
    ("空query", ""),
    ("报盘", "报盘"),
    ("报价", "报价"),
    ("议价", "议价"),
    ("价格", "价格"),
    ("价格行情", "价格行情"),
    ("进口", "进口"),
]

for i, acc in enumerate(high):
    nickname = acc["nickname"]
    alias = acc.get("alias", "")

    # 获取 fakeid
    fakeid = get_fakeid(nickname, alias)
    if not fakeid:
        if (i + 1) % 20 == 0:
            print(f"  [{i + 1}/{total}] 账号:{nickname} 无法获取fakeid，跳过")
        continue

    for round_label, query in search_rounds:
        items = get_articles(fakeid, query=query, max_pages=3)
        for item in items:
            item["account"] = nickname
            item["alias"] = acc.get("alias", "")
            item["search_round"] = round_label
        collected.extend(items)
        time.sleep(random.uniform(0.2, 0.4))

    # 进度
    if (i + 1) % 20 == 0:
        elapsed = time.time() - start_time
        matched = len([x for x in collected if title_has_price_kw(x["title"])])
        print(f"  [{i + 1}/{total}] 账号:{nickname} | 累计命中:{matched}篇 | 用时:{elapsed:.0f}s")

print(f"\n搜索完成，共采集 {len(collected)} 条记录")

# ========== 去重 + 标题关键词过滤 ==========
# URL去重
seen_urls = set()
unique = []
for item in collected:
    link = item["link"].replace("http://", "https://").rstrip("#rd")
    if link and link not in seen_urls:
        seen_urls.add(link)
        unique.append(item)

print(f"去重后: {len(unique)} 条")

# 标题关键词过滤：只要标题含报价关键词的
price_articles = [x for x in unique if title_has_price_kw(x["title"])]
print(f"报价关键词命中: {len(price_articles)} 条")

# ========== 输出 ==========
if price_articles:
    rows = []
    for it in price_articles:
        rows.append(
            {
                "公众号": it["account"],
                "公众号别名": it.get("alias", ""),
                "发布日期": it["pub"],
                "文章标题": it["title"],
                "摘要": it["digest"],
                "文章链接": it["link"].replace("http://", "https://").rstrip("#rd"),
            }
        )
    df = pd.DataFrame(rows)
    out_path = OUTPUT_ROOT / "其他公众号_报价文章.xlsx"
    df.to_excel(out_path, sheet_name="报价文章", index=False)
    print(f"\n已保存: {out_path}")

    print("\n=== 命中公众号分布 ===")
    print(df["公众号"].value_counts().head(30))

    print("\n=== 标题示例（前30篇）===")
    for r in rows[:30]:
        print(f"  [{r['公众号']}] {r['发布日期']} | {r['文章标题'][:60]}")
else:
    print("未找到任何报价相关文章")

# 也保存全量搜索结果（参考）
if unique:
    rows_all = []
    for it in unique:
        rows_all.append(
            {
                "公众号": it["account"],
                "发布日期": it["pub"],
                "文章标题": it["title"],
                "摘要": it["digest"],
                "文章链接": it["link"].replace("http://", "https://").rstrip("#rd"),
            }
        )
    df_all = pd.DataFrame(rows_all)
    out_all = OUTPUT_ROOT / "其他公众号_全量文章.xlsx"
    df_all.to_excel(out_all, sheet_name="全量", index=False)
    print(f"\n全量文章已保存: {out_all}")
