"""检查国际冷链+中仓国际的文章列表"""

from pathlib import Path

import pandas as pd

path = Path(r"C:\Users\Scarcity\Desktop\Data-analysis\scripts\output\三公众号_关键词文章.xlsx")
df = pd.read_excel(path)

for acc in ["国际冷链", "中仓国际"]:
    sub = df[df["公众号"] == acc]
    print(f"\n=== {acc} 共 {len(sub)} 篇 ===")
    print("前5篇:")
    for _, r in sub.head(5).iterrows():
        print(f"  {r['发布日期']} | {str(r['文章标题'])[:60]}")

# 同时也用全量的版本 —— 三公众号_价格文章_完整版.xlsx (没有标题关键词过滤)
path_full = Path(r"C:\Users\Scarcity\Desktop\Data-analysis\scripts\output\三公众号_价格文章_完整版.xlsx")
df_full = pd.read_excel(path_full)

print("\n=== 全量版本 (按关键词过滤前) ===")
for acc in ["国际冷链", "中仓国际"]:
    sub = df_full[df_full["公众号"] == acc]
    print(f"  {acc}: {len(sub)} 篇")
