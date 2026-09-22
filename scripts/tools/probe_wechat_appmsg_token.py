"""
深度探测当前 cookie 是否真能拿到 appmsg_token（多种 URL / header 组合）
"""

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

# ── 1) 拆 cookie 字段，看有没有 appmsgtoken / ticket / uuid 这类能直接拿来当 appmsg_token 的 ──
print("=" * 60)
print("[1] cookie 字段拆分")
print("=" * 60)
parts = [p.strip() for p in cookie.split(";") if p.strip()]
print(f"字段数: {len(parts)}")
for p in parts:
    k, _, v = p.partition("=")
    interesting = any(
        s in k.lower() for s in ["appmsg", "token", "ticket", "uuid", "session", "uin", "skey", "slave", "rand"]
    )
    head = "★" if interesting else " "
    if interesting:
        masked = (v[:20] + "...") if len(v) > 20 else v
        print(f"  {head} {k} = {masked}")
print()

# ── 2) 多种 URL / header 组合，看哪里能拿到 appmsg_token ──
print("=" * 60)
print("[2] 多 URL 探测（找 appmsg_token 来源）")
print("=" * 60)


def probe(url, headers, label):
    print(f"\n--- {label} ---")
    print(f"  URL: {url[:100]}")
    try:
        r = requests.get(url, headers=headers, timeout=15, allow_redirects=True)
    except Exception as e:
        print(f"  请求异常: {e}")
        return None
    print(f"  最终URL:   {r.url[:100]}")
    print(f"  HTTP {r.status_code}  len={len(r.text)}")
    print(f"  重定向:    {[h.status_code for h in r.history] or '无'}")
    print(f"  含'登录':  {'登录' in r.text}")
    # 找 appmsg_token / appmsgtoken
    for kw in ["appmsg_token", "appmsgtoken"]:
        idx = r.text.find(kw)
        if idx >= 0:
            print(f"  ★ 找到 '{kw}' @ pos {idx}: {r.text[idx - 10 : idx + 50]!r}")
    return r


# A) 浏览器风格请求图文素材页
H_BROWSER = {
    "User-Agent": UA,
    "Referer": "https://mp.weixin.qq.com/",
    "Accept": ("text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,*/*;q=0.8"),
    "Accept-Language": "zh-CN,zh;q=0.9",
    "Cookie": cookie,
}
probe(
    f"{BASE}/cgi-bin/appmsg?t=media/appmsg_list&action=list_card&lang=zh_CN&token={token}",
    H_BROWSER,
    "A) 浏览器风格 + 图文素材页",
)

# B) 简洁请求（最接近爬虫 header）
H_XHR = {
    "User-Agent": UA,
    "Referer": "https://mp.weixin.qq.com/",
    "Accept": "application/json, text/plain, */*",
    "X-Requested-With": "XMLHttpRequest",
    "Cookie": cookie,
}
probe(f"{BASE}/cgi-bin/appmsg?action=list&lang=zh_CN&token={token}", H_XHR, "B) XHR 风格 + 旧版 appmsg action=list")

# C) 首页
probe(f"{BASE}/", H_BROWSER, "C) 浏览器风格 + 首页")

# D) home 页面
probe(f"{BASE}/cgi-bin/home?t=home/index&token={token}&lang=zh_CN", H_BROWSER, "D) home 页面")

# ── 3) 不管 appmsg_token 从哪来，直接试 appmsg list_ex（带空值、看看是否会换路径） ──
print("\n" + "=" * 60)
print("[3] appmsg list_ex 直试（看实际 ret 与响应体）")
print("=" * 60)
fakeid = "Mzk0MTM5OTU5NA=="  # 领鲜云冻品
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
# 3a 不带 appmsg_token
r = requests.get(f"{BASE}/cgi-bin/appmsg", params=params, headers=H_XHR, timeout=15)
print("\n[3a] 不带 appmsg_token:")
try:
    d = r.json()
    print(f"  base_resp: {d.get('base_resp')}")
    msgs = d.get("app_msg_list", [])
    print(f"  app_msg_list: {len(msgs)} 条")
except Exception as e:
    print(f"  非 JSON: {e}, raw头: {r.text[:200]!r}")

# 3b 看看 cookie 里有没有 appmsg_token 候选
candidate_keys = ["appmsgtoken", "appmsg_token", "wxtoken", "wxtokenkey", "ticket"]
for p in parts:
    k, _, v = p.partition("=")
    if k.lower() in [c.lower() for c in candidate_keys]:
        params["appmsg_token"] = v
        print(f"\n[3b] 试 cookie 字段 {k}={v[:15]}... 当 appmsg_token:")
        r2 = requests.get(f"{BASE}/cgi-bin/appmsg", params=params, headers=H_XHR, timeout=15)
        try:
            d2 = r2.json()
            print(f"  base_resp: {d2.get('base_resp')}")
            print(f"  app_msg_list: {len(d2.get('app_msg_list', []))} 条")
            if d2.get("app_msg_list"):
                print(f"  ✅ 命中！第一条标题: {d2['app_msg_list'][0].get('title')}")
        except Exception as e:
            print(f"  非 JSON: {e}")
