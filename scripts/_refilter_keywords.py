"""严格标题关键词过滤 —— 只保留标题精确命中关键词的文章"""

from pathlib import Path

import pandas as pd

input_path = Path(r"C:\Users\Scarcity\Desktop\Data-analysis\scripts\output\三公众号_价格文章_完整版.xlsx")
output_path = Path(r"C:\Users\Scarcity\Desktop\Data-analysis\scripts\output\三公众号_关键词文章.xlsx")

df = pd.read_excel(input_path)

# 每个公众号对应的关键词
keyword_map = {
    "国际冷链": ["牛肉", "猪肉"],
    "天津宝润德": ["最新期货报盘"],
    "中仓国际": ["牛肉报盘"],
}


# 逐行检查 —— 只有标题中至少包含该公众号的一个关键词才保留
def keep_row(row):
    account = str(row["公众号"])
    title = str(row["文章标题"])
    keywords = keyword_map.get(account, [])
    return any(kw in title for kw in keywords)


filtered = df[df.apply(keep_row, axis=1)].copy()

# 统计
print("过滤前:", len(df))
print("过滤后:", len(filtered))
print()

for account, kws in keyword_map.items():
    sub = filtered[filtered["公众号"] == account]
    print(f"{account} ({' / '.join(kws)}): {len(sub)} 篇")

# 保存
filtered.to_excel(output_path, sheet_name="文章链接", index=False)
print(f"\n已保存到: {output_path}")

# 按公众号显示各前5篇标题
print("\n=== 示例标题 (各前10篇) ===")
for account, kws in keyword_map.items():
    sub = filtered[filtered["公众号"] == account].head(10)
    print(f"\n[{account} —— {' / '.join(kws)}]")
    for _, row in sub.iterrows():
        print(f"  {row['发布日期']} | {str(row['文章标题'])[:60]}")
