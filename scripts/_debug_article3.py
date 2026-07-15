"""Fetch article content - try different approaches"""

import base64
import sys
from pathlib import Path

import requests
from dotenv import load_dotenv

for p in [
    Path("c:/Users/Scarcity/Desktop/Data-analysis/backend/.env.local"),
    Path("c:/Users/Scarcity/Desktop/Data-analysis/backend/.env"),
    Path("c:/Users/Scarcity/Desktop/Data-analysis/.env.local"),
    Path("c:/Users/Scarcity/Desktop/Data-analysis/.env"),
]:
    if p.exists():
        load_dotenv(p)

sys.path.insert(0, "c:/Users/Scarcity/Desktop/Data-analysis/backend")
sys.path.insert(0, "c:/Users/Scarcity/Desktop/Data-analysis")

from beef_crawler.db_modules.wechat_db import get_wechat_config

from services.exchange_service import ExchangeService

config = get_wechat_config()
svc = ExchangeService()
cookie_str = svc.decrypt_value(base64.b64decode(config["cookie"]))

# Approach 1: HTTPS with proper headers
url1 = "https://mp.weixin.qq.com/s?__biz=MzkyODQwODQwNg==&mid=2247492544&idx=1&sn=848b0dc32803ff13204d797c362777bb&chksm=c21b95f9f56c1cef782aa314f3344de74c2b8cbf8ec6bb9e6c2358b5e2a3e61fc5fae1a8a0f4#rd"

headers = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8",
    "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
    "Accept-Encoding": "gzip, deflate, br",
    "Connection": "keep-alive",
    "Upgrade-Insecure-Requests": "1",
    "Sec-Fetch-Dest": "document",
    "Sec-Fetch-Mode": "navigate",
    "Sec-Fetch-Site": "none",
    "Sec-Fetch-User": "?1",
    "Cache-Control": "max-age=0",
}

print("=== Approach 1: HTTPS no cookie ===")
r = requests.get(url1, headers=headers, timeout=20, allow_redirects=True)
print("Status:", r.status_code)
print("URL:", r.url[:100])
from bs4 import BeautifulSoup

soup = BeautifulSoup(r.text, "html.parser")
js = soup.find(id="js_content")
if js:
    print("js_content found, text len:", len(js.get_text()))
    print("Images:", len(js.find_all("img")))
    print("Tables:", len(js.find_all("table")))
    print("First 500:", js.get_text()[:500])
else:
    body = soup.get_text()
    if "环境异常" in body:
        print("ANTI-BOT")
    elif "参数错误" in body:
        print("PARAM ERROR")
    else:
        print("Other:", body[:300])

print("\n=== Approach 2: HTTPS with wechat cookie ===")
r2 = requests.get(url1, headers={**headers, "Cookie": cookie_str}, timeout=20, allow_redirects=True)
print("Status:", r2.status_code)
soup2 = BeautifulSoup(r2.text, "html.parser")
js2 = soup2.find(id="js_content")
if js2:
    print("js_content found, text len:", len(js2.get_text()))
    print("First 500:", js2.get_text()[:500])
else:
    body = soup2.get_text()
    print("Result:", body[:300])

print("\n=== Approach 3: HTTP (no redirect to HTTPS) ===")
url3 = url1.replace("https://", "http://")
r3 = requests.get(url3, headers={**headers, "Cookie": cookie_str}, timeout=20, allow_redirects=True)
print("Status:", r3.status_code)
soup3 = BeautifulSoup(r3.text, "html.parser")
js3 = soup3.find(id="js_content")
if js3:
    print("js_content found, text len:", len(js3.get_text()))
    imgs = js3.find_all("img")
    for img in imgs[:3]:
        src = img.get("data-src", "")
        print("  img:", src[:120])
    print("First 500:", js3.get_text()[:500])
else:
    body = soup3.get_text()
    print("Result:", body[:300])
