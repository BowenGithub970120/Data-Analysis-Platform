"""
调试脚本：下载测试文章图片，做详细OCR分析
"""

import sys
from pathlib import Path

import requests
from bs4 import BeautifulSoup

OCR_LIB_DIR = Path(r"C:\Users\Scarcity\Desktop\Data-analysis\scripts\ocr_libs")
if str(OCR_LIB_DIR) not in sys.path:
    sys.path.insert(0, str(OCR_LIB_DIR))

import easyocr

reader = easyocr.Reader(
    ["ch_sim", "en"], gpu=False, model_storage_directory=str(OCR_LIB_DIR), user_network_directory=str(OCR_LIB_DIR)
)

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Linux; Android 13; Pixel 7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Mobile Safari/537.36",
}

TEST_URLS = [
    "https://mp.weixin.qq.com/s/YA3Huv44Oo7otLZF2OGXLQ",
    "https://mp.weixin.qq.com/s/-D4BYGHR7wZyrEIBOJxBeQ",
]

OUTPUT_DIR = Path(r"C:\Users\Scarcity\Desktop\Data-analysis\scripts\output\_debug_images")
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

for art_idx, url in enumerate(TEST_URLS):
    print(f"\n{'=' * 80}")
    print(f"文章 {art_idx + 1}: {url}")
    print("=" * 80)

    r = requests.get(url, headers=HEADERS, timeout=20)
    soup = BeautifulSoup(r.text, "html.parser")

    title_tag = soup.find("meta", property="og:title")
    title = title_tag.get("content", "") if title_tag else ""
    print(f"标题: {title}")

    js = soup.find(id="js_content")
    imgs = js.find_all("img") if js else []

    img_urls = []
    for img in imgs:
        src = img.get("data-src", img.get("src", ""))
        if src and "mmbiz.qpic.cn" in src and "wx_fmt=gif" not in src.lower():
            img_urls.append(src)

    print(f"图片: {len(img_urls)} 张")

    art_dir = OUTPUT_DIR / f"article_{art_idx + 1}"
    art_dir.mkdir(parents=True, exist_ok=True)

    for img_idx, img_url in enumerate(img_urls):
        try:
            ir = requests.get(img_url, headers=HEADERS, timeout=30)
            if ir.status_code != 200 or len(ir.content) < 1000:
                continue
            fmt = "png" if "wx_fmt=png" in img_url else "jpg"
            fpath = art_dir / f"img_{img_idx + 1:02d}.{fmt}"
            with open(fpath, "wb") as f:
                f.write(ir.content)
        except Exception:
            continue

        # OCR 详细结果
        print(f"\n  --- 图片 {img_idx + 1} ({fpath.name}) ---")
        results = reader.readtext(str(fpath), detail=1)

        # 保存原始OCR文本
        raw_text_path = art_dir / f"img_{img_idx + 1:02d}_raw.txt"
        with open(raw_text_path, "w", encoding="utf-8") as f:
            for bbox, text, conf in results:
                cx = sum(p[0] for p in bbox) / 4
                cy = sum(p[1] for p in bbox) / 4
                f.write(f"y={cy:7.1f} x={cx:7.1f} conf={conf:.3f} | {text}\n")

        # 按Y聚类显示
        items = []
        for bbox, text, conf in results:
            if conf < 0.15 or not text.strip():
                continue
            cx = sum(p[0] for p in bbox) / 4
            cy = sum(p[1] for p in bbox) / 4
            items.append({"text": text.strip(), "cx": cx, "cy": cy, "conf": conf})

        if not items:
            print("  （空）")
            continue

        items.sort(key=lambda x: x["cy"])
        rows = []
        current_row = [items[0]]
        for item in items[1:]:
            avg_y = sum(it["cy"] for it in current_row) / len(current_row)
            if abs(item["cy"] - avg_y) < 15:
                current_row.append(item)
            else:
                current_row.sort(key=lambda x: x["cx"])
                rows.append(current_row)
                current_row = [item]
        if current_row:
            current_row.sort(key=lambda x: x["cx"])
            rows.append(current_row)

        # 显示前30行
        for ri, row in enumerate(rows[:30]):
            row_text = " | ".join(f"{it['text']}(x={it['cx']:.0f})" for it in row)
            print(f"  Row {ri:2d} (y={row[0]['cy']:.0f}): {row_text}")

        print(f"  ... 共 {len(rows)} 行, {len(items)} 个文本块")

print("\n\n完成！原始OCR结果保存在:", OUTPUT_DIR)
