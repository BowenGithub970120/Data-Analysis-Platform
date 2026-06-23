import sys

sys.path.insert(0, r"c:\Users\Scarcity\Desktop\Data-analysis\scripts")

import requests
from bs4 import BeautifulSoup

url = "https://mp.weixin.qq.com/s/-D4BYGHR7wZyrEIBOJxBeQ"
headers = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
}

print("Fetching URL...")
r = requests.get(url, headers=headers, timeout=30)
print(f"Status: {r.status_code}, Length: {len(r.text)}")
r.encoding = r.apparent_encoding
html = r.text
print(f"First 500 chars: {html[:500]}")
print()

soup = BeautifulSoup(html, "html.parser")

# Check all meta tags with property
print("=== META TAGS WITH PROPERTY ===")
for meta in soup.find_all("meta", property=True):
    print(f"  property={meta.get('property')}: content={meta.get('content', '')[:60]}")

print()
print("=== META TAGS WITH NAME ===")
for meta in soup.find_all("meta", attrs={"name": True}):
    if meta.get("name") in ["title", "description"]:
        print(f"  name={meta.get('name')}: content={meta.get('content', '')[:60]}")

# Check h1 tags
print()
print("=== H1/H2 TAGS ===")
for tag in soup.find_all(["h1", "h2", "h3"]):
    text = tag.get_text(strip=True)
    if text:
        print(f"  {tag.name}: {text[:60]}")

# Check js_content
print()
js = soup.find(id="js_content")
print(f"js_content found: {js is not None}")
if js:
    print(f"js_content text preview: {js.get_text(' ', strip=True)[:200]}")

    imgs = js.find_all("img")
    print(f"Images inside js_content: {len(imgs)}")
    for i, img in enumerate(imgs[:5]):
        ds = img.get("data-src")
        s = img.get("src")
        print(f"  img {i}: data-src={ds[:80] if ds else 'NONE'}, src={s[:60] if s else 'NONE'}")
