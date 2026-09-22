"""
最干净的单次请求测试：刷新 ticket → 调 appmsgpublish → 看是否能拿到文章列表
"""

import json
import re
import sqlite3
from datetime import datetime

import requests

db = "C:/Users/Scarcity/Desktop/Data-analysis/data/crawler/beef_cattle_articles.db"
c = sqlite3.connect(db)
c.row_factory = sqlite3.Row
row = c.execute("SELECT cookie, token FROM wechat_config WHERE id=1").fetchone()
cookie = row["cookie"]
token = row["token"]
BASE = "https://mp.weixin.qq.com"
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36"

# Step 1: 拿 ticket (浏览器风格 header)
print("[1] GET 图文素材页（拿 ticket）")
r1 = requests.get(
    f"{BASE}/cgi-bin/appmsg?t=media/appmsg_list&action=list_card&lang=zh_CN&token={token}",
    headers={
        "User-Agent": UA,
        "Referer": "https://mp.weixin.qq.com/",
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        "Accept-Language": "zh-CN,zh;q=0.9",
        "Cookie": cookie,
    },
    timeout=15,
)
html1 = r1.text
print(f"  HTTP {r1.status_code} len={len(html1)}")
m = re.search(r"data:\s*\{[^}]*?ticket:\s*[\"\']([0-9a-zA-Z_]{8,})[\"\']", html1, re.DOTALL)
ticket = m.group(1) if m else None
print(f"  ticket: {ticket}")

# Step 2: searchbiz 拿 fakeid
print("\n[2] searchbiz")
r2 = requests.get(
    f"{BASE}/cgi-bin/searchbiz",
    params={
        "action": "search_biz",
        "begin": "0",
        "count": "5",
        "query": "领鲜云冻品",
        "token": token,
        "lang": "zh_CN",
        "f": "json",
        "ajax": "1",
    },
    headers={
        "User-Agent": UA,
        "Referer": "https://mp.weixin.qq.com/",
        "Accept": "application/json, text/plain, */*",
        "X-Requested-With": "XMLHttpRequest",
        "Cookie": cookie,
    },
    timeout=15,
)
d2 = r2.json()
fakeid = next((it["fakeid"] for it in d2.get("list", []) if "领鲜云冻品" in it.get("nickname", "")), "")
print(f"  fakeid: {fakeid}")

# Step 3: 调 appmsgpublish
print("\n[3] GET appmsgpublish (新端点)")
referer = f"{BASE}/cgi-bin/appmsg?t=media/appmsg_list&action=list_card&lang=zh_CN&token={token}"
params = {
    "sub": "list",
    "begin": "0",
    "count": "20",
    "fakeid": fakeid,
    "type": "9",
    "query": "",
    "token": token,
    "lang": "zh_CN",
    "f": "json",
    "ajax": "1",
}
if ticket:
    params["ticket"] = ticket
r3 = requests.get(
    f"{BASE}/cgi-bin/appmsgpublish",
    params=params,
    headers={
        "User-Agent": UA,
        "Referer": referer,
        "Accept": "application/json, text/plain, */*",
        "X-Requested-With": "XMLHttpRequest",
        "Cookie": cookie,
    },
    timeout=15,
)
print(f"  HTTP {r3.status_code}")
try:
    d3 = r3.json()
    br = d3.get("base_resp", {})
    print(f"  base_resp: {br}")
    pp_str = d3.get("publish_page", "")
    if pp_str:
        pp = json.loads(pp_str)
        total = pp.get("total_count", 0)
        plist = pp.get("publish_list", [])
        print(f"  total_count: {total},  本次 publish_list: {len(plist)} 组（每组代表一次推送/群发）")
        print(f"\n  抽样前 8 组（共 {len(plist)} 组）：")
        for idx, item in enumerate(plist[:8]):
            info_str = item.get("publish_info", "")
            try:
                info = json.loads(info_str)
            except Exception:
                info = {}
            sent_info = info.get("sent_info", {})
            t = sent_info.get("time", 0)
            dt = datetime.fromtimestamp(int(t)).strftime("%Y-%m-%d") if t else "?"
            appmsgs = info.get("appmsg_info", [])
            print(f"    [{dt}] 组 #{idx} 含 {len(appmsgs)} 篇文章")
            for a in appmsgs[:2]:
                print(f"      - {a.get('title', '')[:50]}")
                print(f"        {a.get('content_url', '')[:90]}")
except Exception as e:
    print(f"  异常: {e}; raw: {r3.text[:300]!r}")
