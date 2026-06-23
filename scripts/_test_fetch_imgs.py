"""测试：抓取2篇文章图片，OCR识别价格表格"""

import re
from pathlib import Path

import requests
from bs4 import BeautifulSoup

TEST_URLS = [
    "https://mp.weixin.qq.com/s/YA3Huv44Oo7otLZF2OGXLQ",
    "https://mp.weixin.qq.com/s/-D4BYGHR7wZyrEIBOJxBeQ",
]

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Linux; Android 13; Pixel 7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Mobile Safari/537.36",
    "Referer": "https://weixin.qq.com/",
}

output_dir = Path(r"C:\Users\Scarcity\Desktop\Data-analysis\scripts\output\_test_ocr")
output_dir.mkdir(parents=True, exist_ok=True)

session = requests.Session()
session.headers.update(HEADERS)

for i, url in enumerate(TEST_URLS):
    print(f"\n{'=' * 60}")
    print(f"文章 {i + 1}: {url}")

    r = session.get(url, timeout=20)
    soup = BeautifulSoup(r.text, "html.parser")

    # 标题
    title_tag = soup.find("meta", property="og:title")
    title = title_tag.get("content", "") if title_tag else ""
    print(f"标题: {title}")

    # 日期
    ct_match = re.search(r"var\s+ct\s*=\s*'(\d+)'", r.text)
    from datetime import datetime

    pub_date = datetime.fromtimestamp(int(ct_match.group(1))).strftime("%Y-%m-%d") if ct_match else ""
    print(f"日期: {pub_date}")

    # 提取图片
    js = soup.find(id="js_content")
    if not js:
        print("  无js_content")
        continue

    imgs = js.find_all("img")
    img_urls = []
    for img in imgs:
        src = img.get("data-src", img.get("src", ""))
        if src and "mmbiz.qpic.cn" in src and "wx_fmt=gif" not in src.lower():
            img_urls.append(src)

    print(f"图片数: {len(img_urls)}")

    # 下载图片
    img_dir = output_dir / f"article_{i + 1}"
    img_dir.mkdir(exist_ok=True)

    for j, img_url in enumerate(img_urls):
        try:
            ir = session.get(img_url, timeout=30)
            if ir.status_code == 200 and len(ir.content) > 1000:
                # 确定扩展名
                fmt = "jpg"
                if "wx_fmt=png" in img_url:
                    fmt = "png"
                elif "wx_fmt=jpeg" in img_url:
                    fmt = "jpeg"
                fpath = img_dir / f"img_{j + 1}.{fmt}"
                with open(fpath, "wb") as f:
                    f.write(ir.content)
                print(f"  [{j + 1}] {len(ir.content)} bytes -> {fpath.name}")
            else:
                print(f"  [{j + 1}] 下载失败: HTTP {ir.status_code}, {len(ir.content)} bytes")
        except Exception as e:
            print(f"  [{j + 1}] 错误: {e}")

print(f"\n图片已保存到: {output_dir}")
