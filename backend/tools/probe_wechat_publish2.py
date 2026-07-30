"""
看 /cgi-bin/appmsgpublish 真正返回什么（ret=0 了）
"""

import json
import re
import sqlite3
import time

import requests

db = "C:/Users/Scarcity/Desktop/Data-analysis/data/crawler/beef_cattle_articles.db"
c = sqlite3.connect(db)
c.row_factory = sqlite3.Row
row = c.execute("SELECT cookie, token FROM wechat_config WHERE id=1").fetchone()
cookie = row["cookie"]
token = row["token"]
BASE = "https://mp.weixin.qq.com"
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36"

H = {"User-Agent": UA, "Accept-Language": "zh-CN,zh;q=0.9", "Cookie": cookie}

# 取 ticket
r = requests.get(
    f"{BASE}/cgi-bin/appmsg?t=media/appmsg_list&action=list_card&lang=zh_CN&token={token}",
    headers={**H, "Referer": f"{BASE}/"},
    timeout=15,
)
html = r.text
m = re.search(r'data:\s*\{[^}]*?ticket:\s*["\']([0-9a-zA-Z]{20,})["\']', html, re.DOTALL)
ticket = m.group(1) if m else None
print(f"ticket: {ticket}")

# 取 fakeid
sb = requests.get(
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
    headers={**H, "X-Requested-With": "XMLHttpRequest"},
    timeout=15,
).json()
fakeid = next((it["fakeid"] for it in sb["list"] if "领鲜云冻品" in it.get("nickname", "")), "Mzk0MTM5OTU5NA==")
print(f"fakeid: {fakeid}")

H_XHR = {
    "User-Agent": UA,
    "Referer": f"{BASE}/cgi-bin/appmsg?t=media/appmsg_list&action=list_card&lang=zh_CN&token={token}",
    "Accept": "application/json, text/plain, */*",
    "Accept-Language": "zh-CN,zh;q=0.9",
    "X-Requested-With": "XMLHttpRequest",
    "Cookie": cookie,
}

# 等几秒避免前面刚请求过
time.sleep(15)

print("\n" + "=" * 60)
print("[A] 直接调 appmsgpublish?sub=list — 看 publish_page 内容")
print("=" * 60)
r1 = requests.get(
    f"{BASE}/cgi-bin/appmsgpublish",
    params={
        "sub": "list",
        "begin": "0",
        "count": "10",
        "token": token,
        "lang": "zh_CN",
        "f": "json",
        "ajax": "1",
        "ticket": ticket or "",
    },
    headers=H_XHR,
    timeout=15,
)
print(f"HTTP {r1.status_code}")
try:
    d = r1.json()
    print("完整 JSON（缩进）:")
    print(json.dumps(d, indent=2, ensure_ascii=False)[:3000])
except Exception as e:
    print(f"非 JSON: {e}; raw: {r1.text[:800]!r}")
