"""
下载鑫雪进出口报价表_完整版.xlsx中所有文章的图片
命名格式: 日期_序号_标题_img_XX.png
"""

import re
import time
from pathlib import Path

import pandas as pd
import requests
from bs4 import BeautifulSoup

EXCEL_PATH = r"C:\Users\Scarcity\Desktop\Data-analysis\scripts\output\鑫雪进出口报价表文章链接_完整版.xlsx"
OUTPUT_DIR = Path(r"C:\Users\Scarcity\Desktop\Data-analysis\scripts\output\xinxue_images")
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
}

IMG_HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "Accept": "image/avif,image/webp,image/apng,image/svg+xml,image/*,*/*;q=0.8",
}

session = requests.Session()
session.headers.update(HEADERS)


def safe_filename(s):
    """清理文件名中的非法字符"""
    s = re.sub(r'[\\/:*?"<>|\r\n\t]+', "_", s)
    s = re.sub(r"_+", "_", s).strip("_ ")
    return s[:80]


def download_article(row_idx, row, total_count):
    """下载单篇文章的图片"""
    pub_date = str(row["发布日期"])[:10]
    title = str(row["文章标题"])
    url = str(row["文章链接"]).strip()

    # 将 http:// 改为 https://
    if url.startswith("http://"):
        url = "https://" + url[7:]

    idx = int(row["序号"])

    # 创建文件夹: 按年份分
    year = pub_date[:4]
    year_dir = OUTPUT_DIR / year
    year_dir.mkdir(parents=True, exist_ok=True)

    # 下载HTML
    try:
        r = session.get(url, timeout=30)
        r.encoding = "utf-8"
        if r.status_code != 200 or len(r.text) < 200:
            print(
                f"  [{row_idx + 1}/{total_count}] 文章下载失败 status={r.status_code}, size={len(r.text)}: {title[:50]}"
            )
            return 0
    except Exception as e:
        print(f"  [{row_idx + 1}/{total_count}] 请求异常: {e}: {title[:50]}")
        return 0

    # 解析图片URL
    soup = BeautifulSoup(r.text, "html.parser")
    js = soup.find(id="js_content")
    if not js:
        print(f"  [{row_idx + 1}/{total_count}] 无正文内容: {title[:50]}")
        return 0

    imgs = js.find_all("img")
    img_urls = []
    for img in imgs:
        src = img.get("data-src", img.get("src", ""))
        if src and "mmbiz.qpic.cn" in src and "wx_fmt=gif" not in src.lower():
            img_urls.append(src)

    if not img_urls:
        print(f"  [{row_idx + 1}/{total_count}] 无报价图片: {title[:50]}")
        return 0

    # 下载图片
    base_name = f"{pub_date}_{idx:03d}_{safe_filename(title)}"
    saved_count = 0

    for i, img_url in enumerate(img_urls, 1):
        # 确定文件扩展名
        fmt = "png"
        if "wx_fmt=jpeg" in img_url or "wx_fmt=jpg" in img_url:
            fmt = "jpg"
        elif "wx_fmt=webp" in img_url:
            fmt = "webp"
        elif "mmbiz_jpg" in img_url:
            fmt = "jpg"

        try:
            img_headers = {**IMG_HEADERS, "Referer": url}
            ir = session.get(img_url, headers=img_headers, timeout=30)
            # 过滤小于 10KB 的图片（通常是微信图标或小装饰）
            if ir.status_code == 200 and len(ir.content) > 10240:
                fpath = year_dir / f"{base_name}_img_{i:02d}.{fmt}"
                with open(fpath, "wb") as f:
                    f.write(ir.content)
                saved_count += 1
        except Exception as e:
            print(f"    图片{i}异常: {e}")

        time.sleep(0.05)

    print(f"  [{row_idx + 1}/{total_count}] {pub_date} {title[:40]}: 下载 {saved_count}/{len(img_urls)} 张", flush=True)
    return saved_count


def main():
    df = pd.read_excel(EXCEL_PATH)
    total = len(df)
    print(f"开始下载 {total} 篇文章的图片...")
    print(f"输出目录: {OUTPUT_DIR}")
    print("=" * 70)

    total_images = 0
    start_time = time.time()

    for idx, row in df.iterrows():
        try:
            total_images += download_article(idx, row, total)
        except Exception as e:
            print(f"  [{idx + 1}/{total}] 处理异常: {e}")

        if (idx + 1) % 20 == 0:
            elapsed = time.time() - start_time
            print(f"--- 已处理 {idx + 1}/{total}, 累计图片 {total_images} 张, 用时 {elapsed:.0f}s ---")

        time.sleep(0.3)  # 文章间轻微间隔

    elapsed = time.time() - start_time
    print("=" * 70)
    print(f"完成! 共下载 {total_images} 张图片, 用时 {elapsed:.0f}s")


if __name__ == "__main__":
    main()
