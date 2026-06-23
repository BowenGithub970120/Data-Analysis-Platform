import pandas as pd

path = r"C:\Users\Scarcity\Desktop\Data-analysis\scripts\output\鑫雪进出口报价表文章链接_完整版.xlsx"
df = pd.read_excel(path)
print(f"总行数: {len(df)}")
print(f"列名: {list(df.columns)}")
print()
print(df.head(3).to_string())
print()
print(df.tail(3).to_string())
