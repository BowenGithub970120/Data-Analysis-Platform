"""国际冷链 + 中仓国际 —— 批量下载所有文章中的图片"""

import re
import time
from pathlib import Path

import pandas as pd
import requests

EXCEL_PATH = r"C:\Users\Scarcity\Desktop\Data-analysis\scripts\output\三公众号_关键词文章.xlsx"
OUTPUT_ROOT = Path(r"C:\Users\Scarcity\Desktop\Data-analysis\scripts\output")

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/122.0.0.0 Safari/537.36",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
}

IMG_HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/122.0.0.0 Safari/537.36",
    "Accept": "image/avif,image/webp,image/apng,image/svg+xml,image/*,*/*;q=0.8",
}

session = requests.Session()
session.headers.update(HEADERS)


def safe_filename(s, maxlen=70):
    s = re.sub(r"[\\/:*?\"<>|\r\n\t]+", "_", s)
    s = re.sub(r"_+", "_", s).strip("_ ")
    return s[:maxlen]


def download_article(url, save_dir, base_name):
    """下载单篇文章的所有图片，返回下载数量"""
    try:
        r = session.get(url, timeout=30)
        r.encoding = "utf-8"
        if r.status_code != 200 or len(r.text) < 200:
            return 0
    except Exception:
        return 0

    # 解析正文
    from bs4 import BeautifulSoup

    soup = BeautifulSoup(r.text, "html.parser")
    js = soup.find(id="js_content")
    if not js:
        return 0

    imgs = js.find_all("img")
    img_urls = []
    for img in imgs:
        src = img.get("data-src", img.get("src", ""))
        if src and ("mmbiz.qpic.cn" in src or "mmbiz.qlogo.cn" in src):
            img_urls.append(src)

    if not img_urls:
        return 0

    saved = 0
    for i, img_url in enumerate(img_urls, 1):
        try:
            ir = session.get(img_url, headers={**IMG_HEADERS, "Referer": url}, timeout=30)
            if ir.status_code == 200 and len(ir.content) > 1024 * 10:  # 10KB 过滤小图标
                fmt = "png"
                if "wx_fmt=jpeg" in img_url or "wx_fmt=jpg" in img_url or "mmbiz_jpg" in img_url:
                    fmt = "jpg"
                elif "wx_fmt=webp" in img_url or "mmbiz_webp" in img_url:
                    fmt = "webp"
                elif "wx_fmt=gif" in img_url or "mmbiz_gif" in img_url:
                    continue  # 跳过GIF动图
                fpath = save_dir / f"{base_name}_img_{i:02d}.{fmt}"
                with open(fpath, "wb") as f:
                    f.write(ir.content)
                saved += 1
        except Exception:
            pass
        time.sleep(0.05)

    return saved


def main():
    df = pd.read_excel(EXCEL_PATH)

    # 只保留国际冷链 + 中仓国际
    df = df[df["公众号"].isin(["国际冷链", "中仓国际"])].copy()
    df = df.sort_values(["公众号", "发布日期"], ascending=[True, False]).reset_index(drop=True)

    total = len(df)
    print(f"共 {total} 篇文章")
    print(f"  国际冷链: {len(df[df['公众号'] == '国际冷链'])} 篇")
    print(f"  中仓国际: {len(df[df['公众号'] == '中仓国际'])} 篇")
    print("=" * 70)

    total_images = 0
    start_time = time.time()

    for idx, row in df.iterrows():
        account = str(row["公众号"])
        pub_date = str(row["发布日期"])[:10]
        title = str(row["文章标题"])
        url = str(row["文章链接"])

        # 目录结构：output/公众号名/年份/
        year = pub_date[:4]
        save_dir = OUTPUT_ROOT / account / year
        save_dir.mkdir(parents=True, exist_ok=True)

        # 修复 URL: http -> https，同时去掉末尾 #rd
        url = url.replace("http://", "https://").rstrip("#rd")

        # 在该公众号内的序号
        acc_articles = df[df["公众号"] == account]
        acc_idx = list(acc_articles.index).index(idx) + 1

        base_name = f"{pub_date}_{acc_idx:03d}_{safe_filename(title)}"

        # 跳过已存在的（避免重复下载 —— 检查第一张图是否已下载）
        existing = (
            list(save_dir.glob(f"{base_name}_img_*.png"))
            + list(save_dir.glob(f"{base_name}_img_*.jpg"))
            + list(save_dir.glob(f"{base_name}_img_*.webp"))
        )
        if existing:
            print(f"  [{idx + 1}/{total}] SKIP {account} {pub_date} | 已下载 {len(existing)} 张", flush=True)
            total_images += len(existing)
            continue

        n = download_article(url, save_dir, base_name)
        total_images += n
        print(f"  [{idx + 1}/{total}] {account} {pub_date} {title[:30]}: 下载{n}张", flush=True)

        if (idx + 1) % 50 == 0:
            elapsed = time.time() - start_time
            print(f"--- 已处理 {idx + 1}/{total}, 累计图片 {total_images} 张, 用时 {elapsed:.0f}s ---")

        time.sleep(0.2)

    elapsed = time.time() - start_time
    print("\n" + "=" * 70)
    print(f"完成! 共下载 {total_images} 张图片, 用时 {elapsed:.0f}s")
    print(f"目录: {OUTPUT_ROOT}/国际冷链/ 和 {OUTPUT_ROOT}/中仓国际/")

    # 按年份统计
    for acc in ["国际冷链", "中仓国际"]:
        acc_dir = OUTPUT_ROOT / acc
        if acc_dir.exists():
            all_files = list(acc_dir.rglob("*.png")) + list(acc_dir.rglob("*.jpg")) + list(acc_dir.rglob("*.webp"))
            print(f"\n[{acc}] 总图片数: {len(all_files)}")
            years = sorted(set(p.parent.name for p in all_files))
            for y in years:
                y_dir = acc_dir / y
                count = (
                    len(list(y_dir.glob("*.png"))) + len(list(y_dir.glob("*.jpg"))) + len(list(y_dir.glob("*.webp")))
                )
                print(f"  {y}年: {count} 张")


if __name__ == "__main__":
    main()
