"""
尝试更多参数组合 + 加延迟，看能否拿到真实文章
"""

import random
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

H_PAGE = {
    "User-Agent": UA,
    "Referer": "https://mp.weixin.qq.com/",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "zh-CN,zh;q=0.9",
    "Cookie": cookie,
}

# 先刷新 ticket（防止前面 reuse 触发限频）
url_page = f"{BASE}/cgi-bin/appmsg?t=media/appmsg_list&action=list_card&lang=zh_CN&token={token}"
r = requests.get(url_page, headers=H_PAGE, timeout=15)
html = r.text
m = re.search(r'data:\s*\{[^}]*?ticket:\s*["\']([0-9a-zA-Z]{20,})["\']', html, re.DOTALL)
ticket = m.group(1) if m else None
data_ticket = r.cookies.get("data_ticket")
print(f"已获取 ticket: {ticket[:20]}... | data_ticket(cookie): {(data_ticket or '')[:30]}")

# 重新 search biz 拿真实 fakeid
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
    headers={**H_PAGE, "X-Requested-With": "XMLHttpRequest"},
    timeout=15,
).json()
biz_list = sb.get("list", [])
print(f"searchbiz 命中 {len(biz_list)} 条")
for it in biz_list[:3]:
    print(f"  nick={it.get('nickname')!r} alias={it.get('alias')!r} fakeid={it.get('fakeid', '')!r}")

fakeid = "Mzk0MTM5OTU5NA=="
for it in biz_list:
    if it.get("gh_id") == "gh_370c168b9fae":
        fakeid = it["fakeid"]
        break
    if it.get("alias") == "gh_370c168b9fae":
        fakeid = it["fakeid"]
        break
print(f"最终选用 fakeid: {fakeid}")

H_XHR = {
    "User-Agent": UA,
    "Referer": f"{BASE}/cgi-bin/appmsg?t=media/appmsg_list&action=list_card&lang=zh_CN&token={token}",
    "Accept": "application/json, text/plain, */*",
    "X-Requested-With": "XMLHttpRequest",
    "Cookie": cookie,
}


def trial(name, params, sleep_after=3):
    print(f"\n--- {name} ---")
    print(f"  params keys: {sorted(params.keys())}")
    time.sleep(sleep_after)
    rr = requests.get(f"{BASE}/cgi-bin/appmsg", params=params, headers=H_XHR, timeout=15)
    try:
        d = rr.json()
        br = d.get("base_resp", {})
        msgs = d.get("app_msg_list", [])
        print(f"  ret={br.get('ret')} err={br.get('err_msg')}  msgs={len(msgs)}")
        if msgs:
            from datetime import datetime

            for m in msgs[:5]:
                t = m.get("create_time", 0)
                dt = datetime.fromtimestamp(int(t)).strftime("%Y-%m-%d") if t else "?"
                print(f"    [{dt}] {m.get('title', '')[:50]}")
        return d
    except Exception as e:
        print(f"  非 JSON: {e}, raw: {rr.text[:150]!r}")
        return None


# 1) 只带 ticket
trial(
    "[1] ticket 来自 data",
    {
        "action": "list_ex",
        "begin": "0",
        "count": "5",
        "fakeid": fakeid,
        "type": "9",
        "query": "",
        "token": token,
        "lang": "zh_CN",
        "f": "json",
        "ajax": "1",
        "ticket": ticket,
    },
)

# 2) 把 data_ticket 作为 ticket
trial(
    "[2] ticket=cookie.data_ticket",
    {
        "action": "list_ex",
        "begin": "0",
        "count": "5",
        "fakeid": fakeid,
        "type": "9",
        "query": "",
        "token": token,
        "lang": "zh_CN",
        "f": "json",
        "ajax": "1",
        "ticket": data_ticket,
    },
)

# 3) 复杂参数（多个可选字段）
trial(
    "[3] 全部 + random_r",
    {
        "action": "list_ex",
        "begin": "0",
        "count": "5",
        "fakeid": fakeid,
        "type": "9",
        "query": "",
        "token": token,
        "lang": "zh_CN",
        "f": "json",
        "ajax": "1",
        "ticket": ticket,
        "random": str(random.random()),
        "_": int(time.time() * 1000),
    },
)

# 4) 改成 action=list_ex + type=10（只图文）
trial(
    "[4] type=10 + ticket",
    {
        "action": "list_ex",
        "begin": "0",
        "count": "5",
        "fakeid": fakeid,
        "type": "10",
        "query": "",
        "token": token,
        "lang": "zh_CN",
        "f": "json",
        "ajax": "1",
        "ticket": ticket,
    },
)

# 5) 把 token 字段名替换为 ticket 看看
trial(
    "[5] 只把 ticket 当 token 用",
    {
        "action": "list_ex",
        "begin": "0",
        "count": "5",
        "fakeid": fakeid,
        "type": "9",
        "query": "",
        "lang": "zh_CN",
        "f": "json",
        "ajax": "1",
        "ticket": ticket,
    },
)
