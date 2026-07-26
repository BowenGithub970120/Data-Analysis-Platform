"""pre-commit hook: 防止提交超大文件（>5MB），避免仓库膨胀。

用法：
    python scripts/check_large_files.py file1.bin file2.mp4 ...

退出码 1 表示检测到大文件，0 表示全部通过。
"""

import os
import sys

MAX_SIZE_MB = 5
MAX_SIZE = MAX_SIZE_MB * 1024 * 1024


def main() -> int:
    found = False
    for filepath in sys.argv[1:]:
        if os.path.isfile(filepath):
            size = os.path.getsize(filepath)
            if size > MAX_SIZE:
                print(f"{filepath}: {size / 1024 / 1024:.1f}MB exceeds {MAX_SIZE_MB}MB limit")
                found = True
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main())
