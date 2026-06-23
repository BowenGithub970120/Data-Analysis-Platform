"""调试 URL 访问 —— 中仓国际的URL格式"""

import requests

# 从之前的输出拿到的URL
url = "http://mp.weixin.qq.com/s?__biz=MzYzOTE0Mjc2MA==&mid=2247484940&idx=1&sn=b26869d30b53b93c96f76479ea35b747&chksm=f0d6580bc7a1d11d004fdee1eb7c5673f089957a592a85133abc7248bc45f48eafa53ac59133#rd"

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/122.0.0.0 Safari/537.36",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
    "Accept-Encoding": "gzip, deflate, br",
    "Connection": "keep-alive",
    "Upgrade-Insecure-Requests": "1",
}

# 用 https 试试
url_https = url.replace("http://", "https://")
print(f"访问: {url_https}")
r = requests.get(url_https, headers=HEADERS, timeout=30, allow_redirects=True)
print(f"状态: {r.status_code}, 最终URL: {r.url}")
print(f"长度: {len(r.text)}")

# 看看最终URL格式
print(f"\n最终URL: {r.url[:200]}")

# 用最终URL再试一次
r2 = requests.get(r.url, headers=HEADERS, timeout=30)
print(f"\n直接访问最终URL: {r2.status_code}, 长度: {len(r2.text)}")
if len(r2.text) > 200:
    print(r2.text[:500])
