"""调试中仓国际文章结构"""

import requests
from bs4 import BeautifulSoup

url = "https://mp.weixin.qq.com/s/"  # 从Excel取第一篇
# 用实际的URL

import pandas as pd

df = pd.read_excel(r"C:\Users\Scarcity\Desktop\Data-analysis\scripts\output\三公众号_关键词文章.xlsx")
row = df[df["公众号"] == "中仓国际"].iloc[0]
url = str(row["文章链接"])
title = str(row["文章标题"])

print(f"URL: {url}")
print(f"标题: {title}")

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/122.0.0.0 Safari/537.36",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
}

r = requests.get(url, headers=HEADERS, timeout=30)
r.encoding = "utf-8"
print(f"状态: {r.status_code}, 长度: {len(r.text)}")

soup = BeautifulSoup(r.text, "html.parser")

# 打印正文位置
for name in ["js_content", "js_article", "articleContent", "activity-detail"]:
    el = soup.find(id=name)
    if el:
        imgs = el.find_all("img")
        print(f"\nid='{name}' 中的img数: {len(imgs)}")
        for img in imgs[:10]:
            print(f"  data-src: {(img.get('data-src') or '')[:80]}")
            print(f"  src:     {(img.get('src') or '')[:80]}")

# 全局搜索所有 img
all_imgs = soup.find_all("img")
print(f"\n全局 img 标签总数: {len(all_imgs)}")

for img in all_imgs[:10]:
    ds = img.get("data-src", "")
    s = img.get("src", "")
    if "mmbiz" in ds or "mmbiz" in s:
        print(f"  data-src: {ds[:80]}")
        print(f"  src: {s[:80]}")
        print()
