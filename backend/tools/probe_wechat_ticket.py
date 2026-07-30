"""
验证现代微信接口用 'ticket' 替代 'appmsg_token'
"""

import re
import sqlite3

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
H_XHR = {
    "User-Agent": UA,
    "Referer": "https://mp.weixin.qq.com/",
    "Accept": "application/json, text/plain, */*",
    "X-Requested-With": "XMLHttpRequest",
    "Cookie": cookie,
}

# ── 1) 从图文素材页 HTML 中提取 ticket ──
url_page = f"{BASE}/cgi-bin/appmsg?t=media/appmsg_list&action=list_card&lang=zh_CN&token={token}"
r = requests.get(url_page, headers=H_PAGE, timeout=15)
html = r.text
print(f"图文素材页: HTTP {r.status_code}, len={len(html)}")

# 方式 1：data: { ticket: "..." }
m = re.search(r'data:\s*\{[^}]*?ticket:\s*["\']([0-9a-zA-Z]{20,})["\']', html, re.DOTALL)
ticket_in_data = m.group(1) if m else None
print(f"从 data: {{ ticket }} 提取: {ticket_in_data}")

# 方式 2：响应 cookie
ticket_in_cookie = r.cookies.get("data_ticket")
print(f"从 set-cookie data_ticket: {ticket_in_cookie}")

# 方式 3：var ticket = '...'
m3 = re.search(r'var\s+ticket\s*=\s*["\']([0-9a-zA-Z]{20,})["\']', html)
print(f"从 var ticket = '...': {m3.group(1) if m3 else None}")

# 方式 4：window.ticket
m4 = re.search(r'window\.ticket\s*=\s*["\']([0-9a-zA-Z]{20,})["\']', html)
print(f"从 window.ticket = '...': {m4.group(1) if m4 else None}")

tickets = {"data": ticket_in_data, "cookie": ticket_in_cookie}
tickets = {k: v for k, v in tickets.items() if v}

print(f"\n可用 ticket 候选: {len(tickets)} 个")
for src, val in tickets.items():
    print(f"  [{src}] {val}")


# ── 2) 用每个 ticket 试调 appmsg list_ex ──
def try_list_ex(ticket_value, label):
    fakeid = "Mzk0MTM5OTU5NA=="
    params = {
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
        "ticket": ticket_value,  # ← 现代参数名
    }
    r = requests.get(f"{BASE}/cgi-bin/appmsg", params=params, headers=H_XHR, timeout=15)
    print(f"\n[{label}] ticket 长度={len(ticket_value)}")
    print(f"  HTTP {r.status_code}")
    try:
        d = r.json()
        br = d.get("base_resp", {})
        msgs = d.get("app_msg_list", [])
        print(f"  base_resp: ret={br.get('ret')} err_msg={br.get('err_msg')}")
        print(f"  app_msg_list: {len(msgs)} 条")
        for m in msgs[:5]:
            t = m.get("create_time", 0)
            import datetime

            dt = datetime.datetime.fromtimestamp(int(t)).strftime("%Y-%m-%d") if t else "?"
            print(f"    [{dt}] {m.get('title', '')[:40]}")
    except Exception as e:
        print(f"  非 JSON: {e}, raw: {r.text[:200]!r}")


print("\n" + "=" * 60)
print("实测：用 ticket 替代 appmsg_token 调 list_ex")
print("=" * 60)
for src, val in tickets.items():
    try_list_ex(val, f"ticket 来自 {src}")

# ── 3) 对照：不带任何 ticket（确认基线） ──
print("\n[基线] 不带 ticket 也不带 appmsg_token：")
fakeid = "Mzk0MTM5OTU5NA=="
params = {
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
}
r = requests.get(f"{BASE}/cgi-bin/appmsg", params=params, headers=H_XHR, timeout=15)
try:
    d = r.json()
    br = d.get("base_resp", {})
    msgs = d.get("app_msg_list", [])
    print(f"  base_resp: ret={br.get('ret')} err_msg={br.get('err_msg')}, msgs={len(msgs)}")
except Exception as e:
    print(f"  非 JSON: {e}")
