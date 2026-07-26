#!/usr/bin/env python3
"""
批量修复 SCSS 文件中的硬编码断点：
1. 添加 @use '@styles/core/_responsive-mixins.scss' as *;（如未包含）
2. 将 @media (width <= NNNNpx) 替换为 @include respond-below(...)
"""

import os
import re

# 断点映射到 mixin 调用
BREAKPOINT_MAP = {
    "1180": "sidebar_collapse",
    "800": "mobile_sidebar",
    "640": "sm",
    "768": "md",
    "1024": "lg",
    "1280": "xl",
}


def fix_scss_file(filepath):
    with open(filepath, encoding="utf-8") as f:
        content = f.read()

    original = content

    # 1. 确保有 @use 引入 mixin
    if "@styles/core/_responsive-mixins.scss" not in content and "respond-below" in content:
        # 在文件开头添加 @use
        content = "@use '@styles/core/_responsive-mixins.scss' as *;\n" + content

    # 2. 替换硬编码 @media (width <= NNNNpx) 模式
    # 匹配：@media only screen and (width <= 800px) { 或 @media screen and (width <= 800px) { 或 @media (width <= 640px) {
    pattern = r"@media\s+(?:only\s+)?(?:screen\s+and\s+)?\(width\s*<=?\s*(\d+)px\)\s*\{"

    def replace_media(match):
        full = match.group(0)
        width = match.group(1)
        bp = BREAKPOINT_MAP.get(width)
        if bp:
            indent = full[: match.start()].split("\n")[-1] if "\n" in full else ""
            return f"@include respond-below({bp}) {{"
        return full

    content = re.sub(pattern, replace_media, content)

    # 3. 同时替换对应的闭合 brace（@media 块结束）
    # 这个比较复杂，因为需要知道哪个 } 对应哪个 @media
    # 简单处理：如果文件中有 @media ... (width <= NNNNpx) 的闭合，需要对应改为 }
    # 但 @include respond-below(...) { ... } 的闭合也是 }，所以结构不变
    # 只需要确保嵌套正确

    if content != original:
        with open(filepath, "w", encoding="utf-8") as f:
            f.write(content)
        print(f"  [OK] 修复: {filepath}")
        return True
    else:
        print(f"  ⚪ 跳过: {filepath}（无需修改）")
        return False


def main():
    root = r"C:\Users\Scarcity\Desktop\Data-analysis\src"
    count = 0
    for dirpath, dirnames, filenames in os.walk(root):
        for fn in filenames:
            if fn.endswith(".scss"):
                fp = os.path.join(dirpath, fn)
                if fix_scss_file(fp):
                    count += 1
    print(f"\n共修复 {count} 个文件")


if __name__ == "__main__":
    main()
