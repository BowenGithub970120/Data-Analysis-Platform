"""把非价格类文章的图片移动到独立文件夹"""

import shutil
from pathlib import Path

import pandas as pd

OUTPUT_ROOT = Path(r"C:\Users\Scarcity\Desktop\Data-analysis\scripts\output")
EXCEL_PATH = OUTPUT_ROOT / "三公众号_关键词文章.xlsx"

price_keywords = ["价格信息", "价格行情", "报盘", "行情", "报价", "价格"]

df = pd.read_excel(EXCEL_PATH)
df = df[df["公众号"].isin(["国际冷链", "中仓国际"])].copy()


def is_price_article(title):
    return any(kw in str(title) for kw in price_keywords)


df["类型"] = df["文章标题"].apply(lambda t: "价格类" if is_price_article(t) else "非价格类")

# 创建目标目录
target_dir = OUTPUT_ROOT / "非价格类图片"
target_dir.mkdir(exist_ok=True)

# 构建非价格类文章的发布日期集合（做粗筛选）
non_price_articles = df[df["类型"] == "非价格类"]
print(f"非价格类文章: {len(non_price_articles)} 篇")

# 策略：对每篇非价格文章，找出它在目录中的图片
# 图片文件命名: 日期_序号_标题_img_XX.png
# 由于标题中有特殊字符，先做一个"清理后的标题"匹配


def clean_title(s):
    """清理标题用于模糊匹配"""
    s = str(s)
    # 去掉 HTML/空格/标点
    for ch in [
        " ",
        "　",
        "<em>",
        "</em>",
        "《",
        "》",
        "！",
        "!",
        "?",
        "？",
        '"',
        '"',
        """, """,
        ":",
        "：",
        ";",
        "；",
        ",",
        "，",
        ".",
        "。",
        "(",
        ")",
        "（",
        "）",
        "[",
        "]",
        "/",
        "\\",
        "-",
        "—",
    ]:
        s = s.replace(ch, "")
    return s


# 构建每篇非价格文章的简化标识
non_price_ids = []
for _, r in non_price_articles.iterrows():
    pub = str(r["发布日期"])[:10]
    title = clean_title(r["文章标题"])
    non_price_ids.append((pub, title))

print(f"准备匹配 {len(non_price_ids)} 篇非价格文章的图片...")

# 遍历两个公众号目录下的所有图片
moved_count = 0
skipped_count = 0
matched_articles = set()

for acc in ["国际冷链", "中仓国际"]:
    acc_dir = OUTPUT_ROOT / acc
    if not acc_dir.exists():
        continue
    # 遍历所有年份子目录
    for year_dir in sorted(acc_dir.iterdir()):
        if not year_dir.is_dir():
            continue
        for img_file in sorted(year_dir.iterdir()):
            if not img_file.is_file():
                continue
            if img_file.suffix not in [".png", ".jpg", ".webp"]:
                continue

            # 解析文件名: 日期_序号_标题_img_XX.png
            name = img_file.stem  # 不含扩展名
            parts = name.split("_")

            if len(parts) < 4:
                continue

            # 提取日期和标题部分
            file_date = parts[0]
            # 标题部分: 去掉日期(1)、序号(1)、img(1)、XX(1) = 中间剩余部分
            file_title_parts = parts[2:-2] if parts[-2] == "img" else parts[2:-1]
            file_title = clean_title("".join(file_title_parts))

            # 判断是否匹配某篇非价格文章
            is_non_price = False
            matched_title = None
            for pub, title in non_price_ids:
                if file_date != pub:
                    continue
                # 标题模糊匹配：任一方包含对方前20个字符
                if (title[:20] and title[:20] in file_title) or (file_title[:20] and file_title[:20] in title):
                    is_non_price = True
                    matched_title = title
                    break
                # 或者更宽松：两者有10个以上连续字符相同
                for i in range(len(title) - 10):
                    if title[i : i + 10] in file_title:
                        is_non_price = True
                        matched_title = title
                        break
                if is_non_price:
                    break

            if is_non_price:
                # 移动到新目录
                target = target_dir / f"{acc}_{file_date}_{img_file.name}"
                shutil.move(str(img_file), str(target))
                moved_count += 1
                matched_articles.add(file_date)
            else:
                skipped_count += 1

print("\n=== 完成 ===")
print(f"移动图片: {moved_count} 张")
print(f"保留图片: {skipped_count} 张（价格类）")
print(f"目标目录: {target_dir}")

# 统计移动后各公众号价格类图片数量
print("\n=== 价格类图片分布（保留位置） ===")
for acc in ["国际冷链", "中仓国际"]:
    acc_dir = OUTPUT_ROOT / acc
    if not acc_dir.exists():
        continue
    total = 0
    for year_dir in acc_dir.iterdir():
        if year_dir.is_dir():
            count = len([f for f in year_dir.iterdir() if f.is_file() and f.suffix in [".png", ".jpg", ".webp"]])
            total += count
    print(f"  {acc}: {total} 张")

print("\n=== 非价格类图片（已移至新目录） ===")
count = len([f for f in target_dir.iterdir() if f.is_file()])
print(f"  {target_dir.name}/: {count} 张")
