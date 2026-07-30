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
r = requests.get(
    f"{BASE}/cgi-bin/appmsg?t=media/appmsg_list&action=list_card&lang=zh_CN&token={token}",
    headers={
        "User-Agent": UA,
        "Referer": "https://mp.weixin.qq.com/",
        "Accept": "text/html,*/*",
        "Accept-Language": "zh-CN,zh;q=0.9",
        "Cookie": cookie,
    },
    timeout=15,
)
html = r.text
print(f"HTML len={len(html)}")
print(f"含 '登录': {'登录' in html}")
print(f"含 '扫码登录': {'扫码登录' in html}")
print(f"含 '请使用' 或 '重新登录': {'请使用' in html or '重新登录' in html}")
m_t = re.search(r"<title>(.*?)</title>", html)
print(f"<title>: {m_t.group(1) if m_t else '(无)'}")
m = re.search(r"data:\s*\{[^}]*?ticket:\s*[\"\']([0-9a-zA-Z_-]{8,})[\"\']", html, re.DOTALL)
print(f"ticket match: {m.group(1) if m else None}")
