"""Quick test: 5 articles with mobile UA"""

import random
import re
import time
from pathlib import Path

import openpyxl
import requests
from bs4 import BeautifulSoup

wb = openpyxl.load_workbook(
    r"C:\Users\Scarcity\Desktop\Data-analysis\scripts\output\公众号报价爬虫_20260617_225332.xlsx"
)
ws = wb["命中文章"]
rows = list(ws.iter_rows(values_only=True))

targets = ["鑫雪进出口", "国际冷链"]
articles = []
for r in rows[1:]:
    if r[0] in targets:
        articles.append({"name": r[0], "title": r[3], "url": r[5]})

print(f"Total articles: {len(articles)}")

session = requests.Session()
session.headers.update(
    {
        "User-Agent": "Mozilla/5.0 (Linux; Android 13; Pixel 7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Mobile Safari/537.36",
        "Accept": "text/html,application/xhtml+xml",
        "Accept-Language": "zh-CN,zh;q=0.9",
        "Referer": "https://weixin.qq.com/",
    }
)

img_dir = Path("c:/Users/Scarcity/Desktop/Data-analysis/scripts/output/_images")
img_dir.mkdir(parents=True, exist_ok=True)

success = 0
fail = 0
total_imgs = 0

for i, art in enumerate(articles[:5]):
    url = art["url"]
    if "#wechat_redirect" not in url:
        url = url.rstrip("/") + "#wechat_redirect"

    r = session.get(url, timeout=20, allow_redirects=True)
    soup = BeautifulSoup(r.text, "html.parser")
    js = soup.find(id="js_content")

    if js and len(js.get_text(strip=True)) > 10:
        imgs = js.find_all("img")
        data_imgs = []
        for img in imgs:
            src = img.get("data-src", img.get("src", ""))
            if src and "mmbiz.qpic.cn" in src and "wx_fmt=gif" not in src.lower():
                data_imgs.append(src)

        success += 1
        total_imgs += len(data_imgs)
        short_title = str(art["title"])[:40]
        print(f"[{i + 1}] {art['name']}: {short_title} -> {len(data_imgs)} images")

        if data_imgs:
            img_r = session.get(data_imgs[0], headers={"Referer": "https://weixin.qq.com/"}, timeout=30)
            safe = re.sub(r"[^\w\s-]", "", str(art["title"]))[:30]
            fname = img_dir / (f"test_{i + 1:02d}_{safe}.png")
            fname.write_bytes(img_r.content)
            print(f"  Saved: {len(img_r.content)} bytes")
    else:
        fail += 1
        print(f"[{i + 1}] {art['name']}: FAILED")

    time.sleep(random.uniform(0.5, 1.0))

print(f"\nDone: {success} success, {fail} fail, {total_imgs} total images")
