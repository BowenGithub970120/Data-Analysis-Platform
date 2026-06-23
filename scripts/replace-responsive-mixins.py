import os
import re

# 断点像素值
BREAKPOINTS = {
    "xs": 480,
    "sm": 640,
    "md": 768,
    "ml": 960,
    "lg": 1024,
    "xl": 1280,
    "2xl": 1536,
    "3xl": 1920,
    "sidebar_collapse": 1180,
    "mobile_sidebar": 800,
}


def max_width(bp):
    return f"{BREAKPOINTS[bp] - 0.02:.2f}px"


def min_width(bp):
    return f"{BREAKPOINTS[bp]}px"


# 匹配 @include respond-below(xs) { ... } （跨行）
# 策略：逐文件读取，用正则替换
def fix_file(filepath):
    with open(filepath, encoding="utf-8") as f:
        content = f.read()

    original = content

    # 替换 @include respond-below(xxx) {  →  @media (max-width: xxx) {
    for bp in BREAKPOINTS:
        pattern = rf"@include\s+respond-below\({bp}\)\s*\{{"
        replacement = f"@media (max-width: {max_width(bp)}) {{"
        content = re.sub(pattern, replacement, content)

    # 替换 @include respond-above(xxx) {  →  @media (min-width: xxx) {
    for bp in BREAKPOINTS:
        pattern = rf"@include\s+respond-above\({bp}\)\s*\{{"
        replacement = f"@media (min-width: {min_width(bp)}) {{"
        content = re.sub(pattern, replacement, content)

    # 替换 @include respond-between(lower, upper) {
    # 只处理常见的几种组合
    combos = [
        ("xs", "sm", 480, 639.98),
        ("sm", "md", 640, 767.98),
        ("md", "lg", 768, 1023.98),
        ("lg", "xl", 1024, 1279.98),
    ]
    for lower, upper, min_v, max_v in combos:
        pattern = rf"@include\s+respond-between\({lower},\s*{upper}\)\s*\{{"
        replacement = f"@media (min-width: {min_v}px) and (max-width: {max_v}px) {{"
        content = re.sub(pattern, replacement, content)

    if content != original:
        with open(filepath, "w", encoding="utf-8") as f:
            f.write(content)
        return True
    return False


# 扫描所有 SCSS 文件
src_dir = r"C:\Users\Scarcity\Desktop\Data-analysis\src"
fixed = []

for root, dirs, files in os.walk(src_dir):
    for fname in files:
        if fname.endswith(".scss"):
            fpath = os.path.join(root, fname)
            try:
                if fix_file(fpath):
                    fixed.append(fpath.replace(src_dir + "\\", ""))
            except Exception as e:
                print(f"ERROR {fpath}: {e}")

print(f"\n[OK] 已修复 {len(fixed)} 个文件：")
for f in fixed[:20]:
    print(f"  {f}")
if len(fixed) > 20:
    print(f"  ... 共 {len(fixed)} 个")
