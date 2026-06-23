import os

FILE = r"C:\Users\Scarcity\Desktop\Data-analysis\src\assets\styles\core\mixin.scss"

with open(FILE, 'r', encoding='utf-8') as f:
    lines = f.readlines()

# 只保留前 157 行（原始内容，不含追加的响应式 mixin）
original = lines[:157]

with open(FILE, 'w', encoding='utf-8') as f:
    f.writelines(original)

print(f"✅ 已恢复 mixin.scss 到原始状态（删除了 158 行及以后的追加内容）")
print(f"文件现在共 {len(original)} 行")
