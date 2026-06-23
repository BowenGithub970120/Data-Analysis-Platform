import sys
from pathlib import Path

import requests

sys.path.insert(0, r"c:\Users\Scarcity\Desktop\Data-analysis\scripts")

from xinxue_image_ocr_v6 import (
    cluster_into_rows,
    get_ocr_reader,
    merge_price_parts,
    parse_row_content,
)

# 先获取文章页面中的图片URL
article_url = "https://mp.weixin.qq.com/s/-D4BYGHR7wZyrEIBOJxBeQ"
headers = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
}

r = requests.get(article_url, headers=headers, timeout=30)
r.encoding = "utf-8"

from bs4 import BeautifulSoup

soup = BeautifulSoup(r.text, "html.parser")
js = soup.find(id="js_content")
imgs = js.find_all("img")

print(f"文章标题: {soup.find('meta', property='og:title').get('content', '')}")
print(f"找到 {len(imgs)} 张图片")

# 下载第1张图片 (牛产品)
for idx in range(min(4, len(imgs))):
    img_url = imgs[idx].get("data-src", "")
    if not img_url:
        continue

    print(f"\n{'=' * 60}")
    print(f"图片 {idx + 1}: {img_url[:80]}")

    # 下载图片
    img_headers = dict(headers)
    img_headers["Referer"] = article_url
    ir = requests.get(img_url, headers=img_headers, timeout=30)

    tmp_dir = Path(r"c:\Users\Scarcity\Desktop\Data-analysis\scripts\output\_tmp_imgs")
    tmp_dir.mkdir(parents=True, exist_ok=True)
    fpath = tmp_dir / f"debug_img_{idx + 1}.png"

    with open(fpath, "wb") as f:
        f.write(ir.content)

    print(f"下载: {len(ir.content)} bytes -> {fpath}")

    # 运行OCR
    reader = get_ocr_reader()
    results = reader.readtext(str(fpath), detail=1)

    print(f"\nOCR 输出 ({len(results)} items):")
    print(f"{'Text':<25} {'X范围':<15} {'Y范围':<15}")
    print("-" * 60)

    for item in results:
        bbox = item[0]
        text = item[1]
        conf = item[2]
        xs = [p[0] for p in bbox]
        ys = [p[1] for p in bbox]
        cx = sum(xs) / 4
        cy = sum(ys) / 4
        print(
            f"  {text:<25} x={min(xs):.0f}-{max(xs):.0f} y={min(ys):.0f}-{max(ys):.0f} cx={cx:.0f} cy={cy:.0f} conf={conf:.2f}"
        )

    # 按Y坐标聚合成行
    ocr_items = [{"bbox": item[0], "text": item[1], "confidence": item[2]} for item in results]

    # 计算每个item的中心坐标
    for item in ocr_items:
        bbox = item["bbox"]
        xs = [p[0] for p in bbox]
        ys = [p[1] for p in bbox]
        item["cx"] = sum(xs) / 4
        item["cy"] = sum(ys) / 4

    rows = cluster_into_rows(ocr_items, y_tolerance=12)

    print(f"\n聚合成 {len(rows)} 行:")
    for ri, row in enumerate(rows[:50]):
        row_items = parse_row_content(row)
        row_items = merge_price_parts(row_items)
        row_text = " ".join(t for t, _ in row_items)
        if len(row_text) > 2:
            print(f"  [row {ri:2d}] {row_text[:80]}")
