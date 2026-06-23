FILE = r"C:\Users\Scarcity\Desktop\Data-analysis\vite.config.ts"

with open(FILE, encoding="utf-8") as f:
    lines = f.readlines()

# 找到 additionalData 段落的起始和结束行
start = -1
end = -1
for i, line in enumerate(lines):
    if "additionalData:" in line and "`" in line:
        start = i
    if start >= 0 and i > start and "`" in line and "'" not in line.split("`")[0]:
        # 找到 closing backtick（同一行有 ` 且不是 opening）
        # 简单策略：从 start 开始找第一个只包含 ` 的行（closing）
        if line.strip() == "`" or line.strip().endswith("`"):
            # 检查这行是否 closing（在 start 之后且不是 opening）
            # opening 在 start 行，所以这是 closing
            end = i
            break

print(f"Found additionalData at line {start + 1}, closing at line {end + 1}")

# 构建新的 additionalData 段落
indent = lines[start][: len(lines[start]) - len(lines[start].lstrip())]
new_section = [
    indent + "additionalData: `\n",
    indent + '  @use "@styles/core/el-light.scss" as *;\n',
    indent + '  @use "@styles/core/mixin.scss" as *;\n',
    indent + '  @use "@styles/core/variables.scss" as *;\n',
    indent + "  `\n",
]

# 替换
lines[start : end + 1] = new_section

with open(FILE, "w", encoding="utf-8") as f:
    f.writelines(lines)

print("[OK] 已修复 vite.config.ts additionalData 段落")
print("现在 additionalData 只包含 @use 语句，没有内联 @mixin 定义")
