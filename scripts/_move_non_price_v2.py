"""精确匹配：按公众号内序号+日期识别非价格文章图片，然后移动"""
import shutil
import pandas as pd
from pathlib import Path

OUTPUT_ROOT = Path(r"C:\Users\Scarcity\Desktop\Data-analysis\scripts\output")
EXCEL_PATH = OUTPUT_ROOT / "三公众号_关键词文章.xlsx"

price_keywords = ["价格信息", "价格行情", "报盘", "行情", "报价", "价格"]

df = pd.read_excel(EXCEL_PATH)
df = df[df["公众号"].isin(["国际冷链", "中仓国际"])].copy()

# 与下载脚本相同的排序：按公众号+日期降序
df = df.sort_values(["公众号", "发布日期"], ascending=[True, False]).reset_index(drop=True)

def is_price_article(title):
    return any(kw in str(title) for kw in price_keywords)

df["类型"] = df["文章标题"].apply(lambda t: "价格类" if is_price_article(t) else "非价格类")

# 为每篇文章计算它在公众号内的序号（跟下载脚本一致）
non_price_image_keys = []  # 存储 (账号, 日期, 序号) 用于精确匹配文件名

for acc in ["国际冷链", "中仓国际"]:
    acc_articles = df[df["公众号"] == acc].reset_index(drop=True)
    for idx, r in acc_articles.iterrows():
        if r["类型"] == "非价格类":
            acc_idx = idx + 1  # 序号从1开始
            pub_date = str(r["发布日期"])[:10]
            title = str(r["文章标题"])
            non_price_image_keys.append((acc, pub_date, acc_idx, title))

print(f"需要移动的非价格文章: {len(non_price_image_keys)} 篇")

# 把已移走的37张移回原位置（如果存在的话）— 避免重复
already_moved_dir = OUTPUT_ROOT / "非价格类图片"
if already_moved_dir.exists():
    for f in list(already_moved_dir.iterdir()):
        if f.is_file():
            fname = f.name
            # 文件名格式: 公众号_日期_日期_序号_原标题_img_XX.png
            # 解析原来的账号和日期信息
            parts = fname.split("_", 2)
            if len(parts) >= 2:
                orig_acc = parts[0]
                orig_date = parts[1]
                year = orig_date[:4]
                target = OUTPUT_ROOT / orig_acc / year / fname.replace(f"{orig_acc}_{orig_date}_", "", 1)
                try:
                    shutil.move(str(f), str(target))
                except:
                    pass
    print("已将之前移动的37张图片归位")

# 创建最终目标目录
target_dir = OUTPUT_ROOT / "非价格类图片"
target_dir.mkdir(exist_ok=True)

# 精确匹配：查找文件名为 日期_序号_* 的图片
moved_count = 0
total_files = 0

for acc, pub_date, acc_idx, title in non_price_image_keys:
    year = pub_date[:4]
    source_dir = OUTPUT_ROOT / acc / year
    if not source_dir.exists():
        continue
    
    prefix = f"{pub_date}_{acc_idx:03d}_"
    matched = []
    for f in source_dir.iterdir():
        if f.is_file() and f.name.startswith(prefix):
            matched.append(f)
    
    if matched:
        for img_file in matched:
            target = target_dir / f"{acc}_{img_file.name}"
            shutil.move(str(img_file), str(target))
            moved_count += 1
        print(f"  [{acc_idx:03d}] {pub_date} {title[:50]}: 移动 {len(matched)} 张")
    else:
        print(f"  [{acc_idx:03d}] {pub_date} {title[:50]}: 未找到图片")

# 统计剩余图片
print(f"\n=== 完成 ===")
print(f"共移动: {moved_count} 张非价格类图片")
print(f"目标目录: {target_dir}")

print(f"\n=== 价格类图片分布（保留原位置） ===")
for acc in ["国际冷链", "中仓国际"]:
    acc_dir = OUTPUT_ROOT / acc
    if not acc_dir.exists():
        continue
    total = 0
    for year_dir in sorted(acc_dir.iterdir()):
        if year_dir.is_dir():
            count = len([f for f in year_dir.iterdir() if f.is_file() and f.suffix in ['.png', '.jpg', '.webp']])
            total += count
            print(f"  {acc}/{year_dir.name}/: {count} 张")
    print(f"  {acc} 小计: {total} 张")

non_price_count = len([f for f in target_dir.iterdir() if f.is_file()])
print(f"\n=== 非价格类图片（统一存放） ===")
print(f"  非价格类图片/: {non_price_count} 张")
