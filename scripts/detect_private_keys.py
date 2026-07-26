"""pre-commit hook: 扫描暂存文件中是否包含硬编码私钥 / API Key / Token。

用法：
    python scripts/detect_private_keys.py file1.py file2.yaml ...

退出码 1 表示检测到潜在凭据，0 表示安全。
"""

import re
import sys

PATTERNS = [
    r"-----BEGIN (RSA|DSA|EC|OPENSSH|PGP) PRIVATE KEY-----",
    r"-----BEGIN PRIVATE KEY-----",
    r"-----BEGIN ENCRYPTED PRIVATE KEY-----",
    r"sk-[a-zA-Z0-9]{32,}",
    r"ghp_[a-zA-Z0-9]{36}",
    r"gho_[a-zA-Z0-9]{36}",
    r"ghu_[a-zA-Z0-9]{36}",
    r"ghs_[a-zA-Z0-9]{36}",
    r"ghr_[a-zA-Z0-9]{36}",
    r"AKIA[0-9A-Z]{16}",
    r"AIza[0-9A-Za-z\-_]{35}",
]


def main() -> int:
    """扫描传入的文件列表，返回检测到的敏感信息数量。"""
    found = False
    for filepath in sys.argv[1:]:
        try:
            with open(filepath, "r", encoding="utf-8", errors="ignore") as fh:
                for lineno, line in enumerate(fh, 1):
                    for pat in PATTERNS:
                        if re.search(pat, line):
                            print(f"{filepath}:{lineno}: potential secret/key detected")
                            found = True
        except OSError:
            print(f"{filepath}: unable to read file", file=sys.stderr)
            found = True
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main())
