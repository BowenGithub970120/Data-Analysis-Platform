import requests
from bs4 import BeautifulSoup

url = "https://mp.weixin.qq.com/s/-D4BYGHR7wZyrEIBOJxBeQ"
headers = {
    "User-Agent": "Mozilla/5.0 (Linux; Android 13; Pixel 7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Mobile Safari/537.36"
}
r = requests.get(url, headers=headers, timeout=20)
print("Status:", r.status_code)
print("Content length:", len(r.text))

soup = BeautifulSoup(r.text, "html.parser")
title_tag = soup.find("meta", property="og:title")
print("og:title:", title_tag.get("content", "") if title_tag else "NOT FOUND")

js = soup.find(id="js_content")
print("js_content found:", js is not None)

# Try to find image-containing elements
imgs = soup.find_all("img")
print("Total images:", len(imgs))
for idx, img in enumerate(imgs[:10]):
    src = img.get("data-src", img.get("src", ""))
    print(f"  img {idx}: data-src={src[:80] if src else 'NONE'}")
