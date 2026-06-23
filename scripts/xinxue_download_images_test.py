"""小规模测试: 只下载前10篇文章"""

import sys

import pandas as pd

sys.path.insert(0, r"C:\Users\Scarcity\Desktop\Data-analysis\scripts")
from xinxue_download_images import EXCEL_PATH, OUTPUT_DIR, download_article

df = pd.read_excel(EXCEL_PATH).head(10)
total = len(df)
total_images = 0

for idx, row in df.iterrows():
    total_images += download_article(idx, row, total)

print(f"\n测试完成: {total_images} 张图片")
print(f"输出目录: {OUTPUT_DIR}")
