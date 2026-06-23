FILE = r"C:\Users\Scarcity\Desktop\Data-analysis\vite.config.ts"

with open(FILE, encoding="utf-8") as f:
    content = f.read()

# 把 additionalData 的内容替换成只有 @use 语句
old_pattern = r"(\s+)additionalData:\s*`[^`]*`"

new_additional_data = """            additionalData: `
              @use "@styles/core/el-light.scss" as *;
              @use "@styles/core/mixin.scss" as *;
              @use "@styles/core/variables.scss" as *;
            `"""

# 用更精确的方式：找到 additionalData: ` 和对应的 closing `
lines = content.split("\n")
in_additional = False
new_lines = []
i = 0
while i < len(lines):
    line = lines[i]
    if "additionalData:" in line and "`" in line:
        in_additional = True
        indent = line[: len(line) - len(line.lstrip())]
        new_lines.append(indent + "additionalData: `")
        new_lines.append(indent + '  @use "@styles/core/el-light.scss" as *;')
        new_lines.append(indent + '  @use "@styles/core/mixin.scss" as *;')
        new_lines.append(indent + '  @use "@styles/core/variables.scss" as *;')
        # 跳过直到找到 closing backtick
        while i < len(lines) and "`" not in lines[i]:
            i += 1
        # 现在 i 指向有 closing backtick 的行，跳过它
        # 但先加新的 closing backtick
        new_lines.append(indent + "            `")
        i += 1
        in_additional = False
        continue
    if not in_additional:
        new_lines.append(line)
    i += 1

with open(FILE, "w", encoding="utf-8") as f:
    f.write("\n".join(new_lines))

print("[OK] 已修复 vite.config.ts additionalData（只保留 @use）")
