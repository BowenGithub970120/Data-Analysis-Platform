"""乔东强-牧伦食心食意 全量文章爬取"""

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

FAKEID = "MzYzMzg3MTE3Ng=="
ACCOUNT_NAME = "乔先生-某食品公司"


def get_articles(fakeid, query="", max_pages=20):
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
        time.sleep(random.uniform(0.3, 0.7))
    return all_items


OUTPUT_ROOT = Path(__file__).resolve().parent / "output"
OUTPUT_ROOT.mkdir(exist_ok=True)

print(f"=== 爬取 {ACCOUNT_NAME} 的全部文章 ===")

# 多轮搜索
search_rounds = [
    ("空query全量", ""),
    ("报盘", "报盘"),
    ("报价", "报价"),
    ("价格", "价格"),
    ("价格行情", "价格行情"),
    ("食心食意", "食心食意"),
    ("河南", "河南"),
    ("最新", "最新"),
    ("牛羊肉", "牛羊肉"),
    ("2026", "2026"),
    ("2025", "2025"),
    ("2024", "2024"),
]

all_collected = []
for label, query in search_rounds:
    items = get_articles(FAKEID, query=query, max_pages=20)
    print(f"  [{label}] 返回 {len(items)} 篇")
    all_collected.extend(items)
    time.sleep(random.uniform(0.5, 1.0))

# URL 去重
seen = set()
unique = []
for item in all_collected:
    link = item["link"].replace("http://", "https://").rstrip("#rd")
    if link and link not in seen:
        seen.add(link)
        unique.append(item)

print(f"\n去重后共: {len(unique)} 篇")

# 按日期排序
unique.sort(key=lambda x: x["pub"], reverse=True)

# 输出
rows = []
for it in unique:
    rows.append(
        {
            "公众号": ACCOUNT_NAME,
            "发布日期": it["pub"],
            "文章标题": it["title"],
            "摘要": it["digest"],
            "文章链接": it["link"].replace("http://", "https://").rstrip("#rd"),
        }
    )

df = pd.DataFrame(rows)
out_path = OUTPUT_ROOT / "乔先生-某食品公司_全量文章.xlsx"
df.to_excel(out_path, index=False)

print(f"\n已保存: {out_path}")
print(f"共 {len(rows)} 篇文章")

print("\n=== 文章标题预览（全部）===")
for r in rows:
    print(f"  {r['发布日期']} | {r['文章标题'][:70]}")
