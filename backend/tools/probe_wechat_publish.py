"""
测 /cgi-bin/appmsgpublish 新端点（2025+ 微信发布平台）
"""

import re
import sqlite3
import time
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

H = {"User-Agent": UA, "Accept-Language": "zh-CN,zh;q=0.9", "Cookie": cookie}

# 拿到 ticket
r = requests.get(
    f"{BASE}/cgi-bin/appmsg?t=media/appmsg_list&action=list_card&lang=zh_CN&token={token}",
    headers={**H, "Referer": f"{BASE}/"},
    timeout=15,
)
html = r.text
m = re.search(r'data:\s*\{[^}]*?ticket:\s*["\']([0-9a-zA-Z]{20,})["\']', html, re.DOTALL)
ticket = m.group(1) if m else None
print(f"ticket: {ticket}")

# searchbiz 拿 fakeid（领鲜云冻品）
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
for it in sb.get("list", []):
    if "领鲜云冻品" in (it.get("nickname") or ""):
        fakeid = it["fakeid"]
        print(f"fakeid: {fakeid} ({it['nickname']})")
        break

print("\n" + "=" * 60)
print("测 /cgi-bin/appmsgpublish 新端点")
print("=" * 60)

H_XHR = {
    "User-Agent": UA,
    "Referer": f"{BASE}/cgi-bin/appmsg?t=media/appmsg_list&action=list_card&lang=zh_CN&token={token}",
    "Accept": "application/json, text/plain, */*",
    "Accept-Language": "zh-CN,zh;q=0.9",
    "X-Requested-With": "XMLHttpRequest",
    "Cookie": cookie,
}


def trial(name, url, params, sleep_after=6):
    print(f"\n--- {name} ---")
    print(f"  URL: {url}")
    print(f"  ticket param: {'ticket' in params}")
    time.sleep(sleep_after)
    try:
        rr = requests.get(url, params=params, headers=H_XHR, timeout=15)
        d = rr.json()
        br = d.get("base_resp", {})
        msgs = d.get("app_msg_list", []) or d.get("list", []) or d.get("msg_list", [])
        print(f"  HTTP {rr.status_code}  ret={br.get('ret')} err={br.get('err_msg')}")
        print(f"  顶层 keys: {list(d.keys())[:12]}")
        print(f"  msgs/msg_list/list 候选总数: {len(msgs)}")
        for mm in (msgs or [])[:5]:
            if isinstance(mm, dict):
                t = mm.get("create_time", 0) or mm.get("publish_time", 0)
                dt = datetime.fromtimestamp(int(t) / 1000 if t and t > 10**12 else (t or 0)).strftime("%Y-%m-%d")
                title = mm.get("title") or mm.get("appmsg_title") or ""
                link = mm.get("link") or mm.get("appmsg_link") or ""
                print(f"    [{dt}] {title[:50]}\n           {link[:80]}")
        return d
    except Exception as e:
        print(f"  非 JSON: {e}; raw 头 200: {rr.text[:200]!r}")
        return None


# 1) appmsgpublish?sub=list  + 不知道哪些参数
trial(
    "[1] appmsgpublish sub=list",
    f"{BASE}/cgi-bin/appmsgpublish",
    {
        "sub": "list",
        "begin": "0",
        "count": "10",
        "token": token,
        "lang": "zh_CN",
        "f": "json",
        "ajax": "1",
        "ticket": ticket or "",
    },
)

# 2) action=list_ex + sub=list 组合
trial(
    "[2] appmsgpublish sub=list + action=list_ex",
    f"{BASE}/cgi-bin/appmsgpublish",
    {
        "sub": "list",
        "action": "list_ex",
        "begin": "0",
        "count": "10",
        "fakeid": fakeid,
        "type": "9",
        "query": "",
        "token": token,
        "lang": "zh_CN",
        "f": "json",
        "ajax": "1",
        "ticket": ticket or "",
    },
)

# 3) 用旧端点加 sub=list
trial(
    "[3] 旧端点加 sub=list",
    f"{BASE}/cgi-bin/appmsg",
    {
        "sub": "list",
        "begin": "0",
        "count": "10",
        "fakeid": fakeid,
        "action": "list_ex",
        "token": token,
        "lang": "zh_CN",
        "f": "json",
        "ajax": "1",
        "ticket": ticket or "",
    },
)

# 4) appmsgpublish + type=9 全类型
trial(
    "[4] appmsgpublish sub=appmsglist type=9",
    f"{BASE}/cgi-bin/appmsgpublish",
    {
        "sub": "appmsglist",
        "begin": "0",
        "count": "10",
        "fakeid": fakeid,
        "type": "9",
        "token": token,
        "lang": "zh_CN",
        "f": "json",
        "ajax": "1",
        "ticket": ticket or "",
    },
)

# 5) 干脆 POST 试一下
print("\n--- [5] appmsgpublish POST ---")
time.sleep(6)
data = {
    "sub": "list",
    "begin": 0,
    "count": 10,
    "fakeid": fakeid,
    "type": 9,
    "query": "",
    "token": token,
    "lang": "zh_CN",
    "f": "json",
    "ajax": 1,
    "ticket": ticket or "",
}
try:
    rr = requests.post(f"{BASE}/cgi-bin/appmsgpublish", data=data, headers=H_XHR, timeout=15)
    print(f"  HTTP {rr.status_code}")
    d = rr.json()
    print(
        f"  顶层 keys: {list(d.keys())[:12]}, ret={d.get('base_resp', {}).get('ret')}, err={d.get('base_resp', {}).get('err_msg')}"
    )
    for k, v in d.items():
        if isinstance(v, (list, dict)):
            print(f"    {k}: type={type(v).__name__} len={len(v) if hasattr(v, '__len__') else 'n/a'}")
except Exception as e:
    print(f"  异常: {e}; raw: {rr.text[:200]!r}")
