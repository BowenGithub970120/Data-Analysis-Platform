"""调试：检查为什么现货行0数据"""

# 模拟表头列坐标
col_positions = {"分类": 84, "厂号": 269, "品名": 441, "所在地": 785}
# 注意：报价列没被识别到！因为"议价"在Row 2，不在Row 3(表头行)

# 数据行
data_rows = [
    [{"text": "4554", "cx": 249}, {"text": "60.20", "cx": 613}],
    [{"text": "4413", "cx": 252}],
    [{"text": "1920", "cx": 252}, {"text": "50", "cx": 640}, {"text": "上海", "cx": 792}],
]

# 问题：col_positions中没有"报价"列！
# 因为"议价"在Row 2，而find_header_row只看包含"品名"的Row 3
# Row 3只有：分类(x=84), 号/品牌(x=269), 品名(x=441), 所在地(x=785)
# "议价"(x=626)在Row 2，不在Row 3

print('问题：表头行(Row 3)没有"报价"列关键词')
print(f"col_positions: {col_positions}")
print()
print("解决方案：需要合并Row 2和Row 3来构建完整的表头列坐标")
print("或者：在find_header_row中，也检查表头行附近的行")
