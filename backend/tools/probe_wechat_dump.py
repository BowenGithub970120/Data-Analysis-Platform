"""
把图文素材页 + home 页实际内容 dump 出来看 appmsg_token 的真实形态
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

H = {
    "User-Agent": UA,
    "Referer": "https://mp.weixin.qq.com/",
    "Accept": ("text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,*/*;q=0.8"),
    "Accept-Language": "zh-CN,zh;q=0.9",
    "Cookie": cookie,
}

# ── A) 抓图文素材页全文 + 找所有 token 形态 ──
url = f"{BASE}/cgi-bin/appmsg?t=media/appmsg_list&action=list_card&lang=zh_CN&token={token}"
r = requests.get(url, headers=H, timeout=15, allow_redirects=True)
html = r.text
print(f"图文素材页: HTTP {r.status_code}, len={len(html)}")

print("\n=== [A] 全文搜索 token 相关关键字（忽略大小写、限前 20 命中）===")
patterns = [
    r"appmsg_token",
    r"appmsgToken",
    r"appmsgtoken",
    r"['\"]?token['\"]?\s*[:=]\s*['\"]([0-9a-zA-Z_]{8,})['\"]",
    r"window\.[a-zA-Z_]*[tT]oken",
    r"var\s+\w*[tT]oken\w*\s*=",
]
for pat in patterns:
    matches = list(re.finditer(pat, html, re.IGNORECASE))[:20]
    if matches:
        print(f"\n  pattern: {pat}")
        for m in matches[:8]:
            ctx = html[max(0, m.start() - 20) : m.end() + 50].replace("\n", " ")
            print(f"    [{m.start()}] {ctx[:90]}")

print("\n=== [B] 打印标题 + 头 500 字符（含 meta/redirect）===")
m_t = re.search(r"<title>(.*?)</title>", html, re.IGNORECASE | re.DOTALL)
print(f"  <title>: {m_t.group(1).strip() if m_t else '(无)'}")
print(f"  头 500: {html[:500]}")

# ── C) 看看 home 页 ──
print("\n\n" + "=" * 60)
print("home 页（验证会话整体是否健康）")
print("=" * 60)
r2 = requests.get(
    f"{BASE}/cgi-bin/home?t=home/index&token={token}&lang=zh_CN", headers=H, timeout=15, allow_redirects=True
)
html2 = r2.text
print(f"len={len(html2)}, 含 '登录': {'登录' in html2}")
# home 页通常会写入 nickname / 头像等
for kw in ["nick_name", "nickname", "profile", "head_img", "appmsg", "token"]:
    matches = list(re.finditer(kw, html2, re.IGNORECASE))[:5]
    if matches:
        for m in matches:
            ctx = html2[max(0, m.start() - 15) : m.end() + 60].replace("\n", " ")
            print(f"    '{kw}' @[{m.start()}]: {ctx[:90]}")

# ── D) 看主页里有没有 appmsg_token（home 页常常含） ──
print("\n=== [D] home 页全文搜 appmsg_token ===")
for kw in ["appmsg_token", "appmsgToken", "appmsgtoken"]:
    pos = html2.find(kw)
    if pos >= 0:
        print(f"  '{kw}' @ {pos}: {html2[pos - 15 : pos + 60]!r}")

# ── E) 看返回的 set-cookie 头 ──
print("\n=== [E] 响应 set-cookie ===")
print(f"  cookies count: {len(r2.cookies)}")
for c_ in r2.cookies:
    print(f"    {c_.name}={c_.value[:30]}{'...' if len(c_.value) > 30 else ''}")

# ── F) 既然图文素材页有内容，看是否含 data 加密串里 ──
# 现代微信常常把 appmsg_token 嵌在 data.token 或 data.appmsg_token 里
print("\n=== [F] data: 后的 32 位 token 形态 ===")
for m in re.finditer(r"data:\s*\{[^}]{0,300}", html, re.IGNORECASE | re.DOTALL):
    print(f"    {m.group(0)[:300]!r}")
