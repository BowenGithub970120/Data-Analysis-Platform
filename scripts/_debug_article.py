"""Debug: check article HTML structure"""

import sys
from pathlib import Path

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
import base64

import requests
from beef_crawler.db_modules.wechat_db import get_wechat_config

from services.exchange_service import ExchangeService

config = get_wechat_config()
svc = ExchangeService()
cookie = svc.decrypt_value(base64.b64decode(config["cookie"]))
headers = {"User-Agent": "Mozilla/5.0", "Cookie": cookie}

# 鑫雪进出口 article
url = "https://mp.weixin.qq.com/s?__biz=MzkyODQwODQwNg==&mid=2247492544&idx=1&sn=848b0dc"
r = requests.get(url, headers=headers, timeout=20)
from bs4 import BeautifulSoup

soup = BeautifulSoup(r.text, "html.parser")

# Check what IDs exist
for div_id in ["js_content", "rich_media_content", "js_article", "img-content"]:
    d = soup.find(id=div_id) or soup.find("div", id=div_id)
    print(f"{div_id}: {d is not None}")

# Check for img tags anywhere
imgs = soup.find_all("img")
print(f"Total imgs in page: {len(imgs)}")
for i, img in enumerate(imgs[:10]):
    src = img.get("data-src", img.get("src", ""))
    print(f"  img[{i}] {str(src)[:120]}")

# Check for table tags
tables = soup.find_all("table")
print(f"Tables: {len(tables)}")

# Check page title
title = soup.find("title")
print(f"Title: {title.text.strip() if title else 'none'}")

# Try to find content in rich_media
rm = soup.find("div", class_="rich_media_content")
print(f"rich_media_content class: {rm is not None}")

# Try to find by common patterns
for kl in ["rich_media_content", "rich_media_area_primary", "img-content"]:
    d = soup.find("div", class_=kl)
    if d:
        print(f"Found {kl}, text len: {len(d.get_text())}")
        imgs_in = d.find_all("img")
        print(f"  imgs: {len(imgs_in)}")
        for img in imgs_in[:3]:
            src = img.get("data-src", img.get("src", ""))
            print(f"  {str(src)[:120]}")

# Check for hidden content
hidden = soup.find(id="js_content") or soup.find("div", style=lambda v: v and "visibility:hidden" in v)
if hidden:
    print(f"Hidden content found, text: {len(hidden.get_text())} chars")

# Check all text
body_text = soup.get_text()
print(f"Page text length: {len(body_text)}")
# Print first 500 chars
print("=== First 1000 chars ===")
print(body_text[:1000])
