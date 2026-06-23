import pandas as pd

path = r"C:\Users\Scarcity\Desktop\Data-analysis\scripts\output\鑫雪进出口图片价格识别_测试V6.xlsx"
df = pd.read_excel(path)

print(f"总行数: {len(df)}")
print(f"列名: {list(df.columns)}")
print()

# 按产品大类分组统计
for cat in df["产品大类"].unique():
    subset = df[df["产品大类"] == cat]
    print(f"{cat}: {len(subset)} 条")
    # 日期分布
    date_counts = subset["报盘日期"].value_counts()
    for d, c in date_counts.items():
        print(f"  {d}: {c} 条")
print()

# 显示第二篇文章（6月1日）的数据
print("=== 6月1日 牛产品（前10条）===")
june1_beef = df[(df["报盘日期"] == "2026-06-01") & (df["产品大类"] == "冷冻牛肉")]
print(june1_beef.head(10).to_string(index=False))
print()

print("=== 6月1日 鸡产品（全部）===")
june1_chicken = df[(df["报盘日期"] == "2026-06-01") & (df["产品大类"] == "冷冻鸡肉")]
print(june1_chicken.to_string(index=False))
print()

# 检查有多少行没有价格
no_price = df[df["议价（元/kg）"].isna() | (df["议价（元/kg）"] == "")]
print(f"没有价格的行: {len(no_price)} / {len(df)}")
print()

# 检查有多少行没有所在地
no_location = df[df["所在地"].isna() | (df["所在地"] == "")]
print(f"没有所在地的行: {len(no_location)} / {len(df)}")
