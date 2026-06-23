"""
批量修改所有 router 文件的 prefix
将 /api/xxx 改为 /api/v1/xxx
"""

import os
import re


# 查找所有包含 APIRouter 的文件
def find_router_files(root_dir):
    files = []
    for dirpath, _, filenames in os.walk(root_dir):
        for f in filenames:
            if f.endswith(".py"):
                filepath = os.path.join(dirpath, f)
                with open(filepath, encoding="utf-8") as file:
                    content = file.read()
                    if "APIRouter(prefix=" in content:
                        files.append(filepath)
    return files


def update_router_prefix(filepath):
    """更新单个文件的 prefix"""
    with open(filepath, encoding="utf-8") as file:
        content = file.read()

    original = content

    # 匹配 /api/ 但不是 /api/v1/ 或 /api/python/ 等已有版本的
    # 使用负向前瞻：确保不匹配已经包含 v1 的路径
    pattern = r'(prefix="/api/(?![v\d]|python|backtrader))'
    replacement = r'prefix="/api/v1/'

    content = re.sub(pattern, replacement, content)

    if content != original:
        with open(filepath, "w", encoding="utf-8") as file:
            file.write(content)
        return True
    return False


def main():
    root_dir = "backend/routers"
    files = find_router_files(root_dir)

    print(f"找到 {len(files)} 个需要修改的 router 文件\n")

    modified = []
    for filepath in sorted(files):
        if update_router_prefix(filepath):
            modified.append(filepath)
            print(f"[OK] {filepath}")

    print(f"\n[OK] 共修改了 {len(modified)} 个文件")


if __name__ == "__main__":
    main()
