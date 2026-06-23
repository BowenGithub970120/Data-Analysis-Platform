"""识别并列出非价格类文章 —— 标题不含典型价格关键词的"""
import pandas as pd
from pathlib import Path

EXCEL_PATH = r"C:\Users\Scarcity\Desktop\Data-analysis\scripts\output\三公众号_关键词文章.xlsx"
OUTPUT_ROOT = Path(r"C:\Users\Scarcity\Desktop\Data-analysis\scripts\output")

# 价格类标题关键词
price_keywords = ["价格信息", "价格行情", "报盘", "行情", "报价", "价格"]

df = pd.read_excel(EXCEL_PATH)
df = df[df["公众号"].isin(["国际冷链", "中仓国际"])].copy()
df = df.sort_values(["公众号", "发布日期"], ascending=[True, False]).reset_index(drop=True)

def is_price_article(title):
    return any(kw in str(title) for kw in price_keywords)

# 分类
df["类型"] = df["文章标题"].apply(
    lambda t: "价格类" if is_price_article(t) else "非价格类"
)

for acc in ["国际冷链", "中仓国际"]:
    sub = df[df["公众号"] == acc]
    price_count = len(sub[sub["类型"] == "价格类"])
    non_price_count = len(sub[sub["类型"] == "非价格类"])
    print(f"\n=== {acc} ===")
    print(f"  价格类: {price_count} 篇")
    print(f"  非价格类: {non_price_count} 篇")
    if non_price_count > 0:
        print(f"  非价格类文章标题:")
        for _, r in sub[sub["类型"] == "非价格类"].iterrows():
            print(f"    {r['发布日期']} | {r['文章标题']}")

# 保存筛选结果
output_path = OUTPUT_ROOT / "两公众号_非价格类文章.xlsx"
non_price_df = df[df["类型"] == "非价格类"].copy()
non_price_df.to_excel(output_path, index=False)
print(f"\n非价格类文章已保存: {output_path}")

# 同时打印所有图片目录中，对应非价格类文章的图片
from collections import defaultdict

non_price_images = []
for acc in ["国际冷链", "中仓国际"]:
    acc_dir = OUTPUT_ROOT / acc
    if not acc_dir.exists():
        continue
    # 找出非价格类文章标题片段，用于匹配文件名
    non_price_titles = df[(df["公众号"] == acc) & (df["类型"] == "非价格类")]["文章标题"].tolist()
    
    # 遍历所有图片，匹配文件名中的标题片段
    for img_path in acc_dir.rglob("*.png"):
        name = img_path.stem
        # 文件名: 日期_序号_标题_img_XX
        # 取标题部分
        parts = name.split("_")
        if len(parts) >= 3:
            file_title = "_".join(parts[2:-2])  # 去掉日期、序号、img、XX
            # 检查是否与某个非价格类标题匹配
            for t in non_price_titles:
                # 用简化字符串匹配
                simple_t = str(t).replace(" ", "").replace("　", "")
                simple_file = file_title.replace(" ", "")
                if any(kw in simple_file or kw in simple_t[:30] for kw in []):
                    pass
                # 简化: 取标题前10字做模糊匹配
                if simple_t[:15] in simple_file or simple_file[:15] in simple_t:
                    non_price_images.append(str(img_path))
                    break

print(f"\n非价格类文章对应的图片数: {len(non_price_images)}")

# 用更简单方式: 直接基于发布日期+标题匹配图片
non_price_images2 = []
for acc in ["国际冷链", "中仓国际"]:
    acc_dir = OUTPUT_ROOT / acc
    if not acc_dir.exists():
        continue
    sub = df[(df["公众号"] == acc) & (df["类型"] == "非价格类")]
    
    for _, r in sub.iterrows():
        pub = str(r["发布日期"])[:10]
        title = str(r["文章标题"])
        # 按日期+目录结构查找
        year = pub[:4]
        year_dir = acc_dir / year
        if not year_dir.exists():
            continue
        # 文件名以该日期开头
        date_matches = [p for p in year_dir.iterdir() if p.name.startswith(pub)]
        for p in date_matches:
            non_price_images2.append(str(p))
        # 输出信息方便用户验证
        print(f"  {pub} | {title[:50]} | 图片: {len(date_matches)} 张")

print(f"\n=== 总计 ===")
print(f"非价格类文章: {len(df[df['类型'] == '非价格类'])} 篇")
print(f"对应图片数: {len(non_price_images2)} 张")
