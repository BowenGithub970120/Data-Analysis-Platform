"""
单次请求 + 大延迟 + 完整 Referer 复现浏览器链路
"""

import json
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

# 模拟浏览器完整访问链
S = requests.Session()
S.headers.update(
    {
        "User-Agent": UA,
        "Accept-Language": "zh-CN,zh;q=0.9",
        "Cookie": cookie,
    }
)

# Step 1: GET 首页（刷新 set-cookie）
print("[1] GET 首页...")
home_url = f"{BASE}/cgi-bin/home?t=home/index&token={token}&lang=zh_CN"
r1 = S.get(home_url, timeout=15, allow_redirects=True)
print(f"  HTTP {r1.status_code} 最终 {r1.url[:90]}")
print(f"  session.cookies 字段数: {len(S.cookies)}")
# 查看现有 cookie 是否齐全
for c_ in S.cookies:
    print(f"    {c_.name}={c_.value[:25]}{'...' if len(c_.value) > 25 else ''}")

time.sleep(4)  # 模拟人浏览

# Step 2: GET 图文素材页（拿 ticket）
print("\n[2] GET 图文素材页...")
page_url = f"{BASE}/cgi-bin/appmsg?t=media/appmsg_list&action=list_card&lang=zh_CN&token={token}"
r2 = S.get(page_url, timeout=15)
html = r2.text
print(f"  HTTP {r2.status_code} len={len(html)}")

m = re.search(r'data:\s*\{[^}]*?ticket:\s*["\']([0-9a-zA-Z]{20,})["\']', html, re.DOTALL)
ticket = m.group(1) if m else None
print(f"  ticket 提取: {ticket}")

time.sleep(5)

# Step 3: 模拟用户在图文素材页点"图文 / 全部 / 头条"按钮时的 XHR
print("\n[3] AJAX 列表请求（模拟浏览器 XHR）...")
fakeid = "Mzk0MTM5OTU5NA=="
params = {
    "sub": "list",
    "searchinfo": json.dumps({"type": "all", "keyword": ""}, separators=(",", ":")),
    "begintime": "",
    "endtime": "",
    "pubusernickname": "",
    "pubusername": "",
    "formatbegintime": "",
    "formatendtime": "",
    "action": "list_ex",
    "begin": "0",
    "count": "5",
    "free_publish_type": "1",
    "real_no_need_to_publish": "1",
    "only_publish": "0",
    "language": "zh_CN",
    "f": "json",
    "ajax": "1",
    "token": token,
    "lang": "zh_CN",
    "type": "9",
    "fakeid": fakeid,
    "query": "",
}
if ticket:
    params["ticket"] = ticket

H_XHR = {
    "User-Agent": UA,
    "Referer": page_url,
    "Accept": "application/json, text/plain, */*",
    "Accept-Language": "zh-CN,zh;q=0.9",
    "X-Requested-With": "XMLHttpRequest",
    "Cookie": "; ".join(f"{c_.name}={c_.value}" for c_ in S.cookies),
}

# 不带 ticket 兜底
url = f"{BASE}/cgi-bin/appmsg"
print(f"  URL: {url}")
print(f"  ticket = {ticket or '(空)'}")
r3 = S.get(url, params=params, headers=H_XHR, timeout=15)
print(f"  HTTP {r3.status_code}")
print("  返回头 X-*: 暂无解析，仅看 body")
try:
    d = r3.json()
    br = d.get("base_resp", {})
    msgs = d.get("app_msg_list", [])
    print(f"  base_resp: ret={br.get('ret')} err={br.get('err_msg')}")
    print(f"  app_msg_list: {len(msgs)} 条")
    for mm in msgs[:6]:
        ct = mm.get("create_time", 0)
        dt = datetime.fromtimestamp(int(ct)).strftime("%Y-%m-%d") if ct else "?"
        print(f"    [{dt}] {mm.get('title', '')[:60]}")
        print(f"           {mm.get('link', '')[:80]}")
except Exception as e:
    print(f"  非 JSON: {e}")
    print(f"  raw 头 500: {r3.text[:500]!r}")
