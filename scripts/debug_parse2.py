import requests
from bs4 import BeautifulSoup

for url in ["https://mp.weixin.qq.com/s/YA3Huv44Oo7otLZF2OGXLQ", "https://mp.weixin.qq.com/s/-D4BYGHR7wZyrEIBOJxBeQ"]:
    print(f"\n=== URL: {url} ===")
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
    }
    r = requests.get(url, headers=headers, timeout=30)
    r.encoding = "utf-8"

    soup = BeautifulSoup(r.text, "html.parser")
    title_tag = soup.find("meta", property="og:title")
    title = title_tag.get("content", "") if title_tag else ""
    print(f"Title (UTF-8): {title}")

    js = soup.find(id="js_content")
    if js:
        text = js.get_text(" ", strip=True)
        print(f"js_content text (first 300 chars): {text[:300]}")

        imgs = js.find_all("img")
        img_urls = []
        for img in imgs:
            src = img.get("data-src", img.get("src", ""))
            if src and "mmbiz.qpic.cn" in src and "wx_fmt=gif" not in src.lower():
                img_urls.append(src)
        print(f"Valid images: {len(img_urls)}")
        for i, iu in enumerate(img_urls):
            print(f"  [{i}] {iu[:80]}")
    else:
        print("js_content not found!")

        # Try other selectors
        print("Trying alternative selectors...")
        for sel in ["#page-content", "#img-content", "article", ".rich_media_content"]:
            found = soup.select_one(sel)
            if found:
                print(f"  Found with {sel}: text={found.get_text(' ', strip=True)[:200]}")
