"""
tests/backend/conftest.py — T1.x 权限回归测试配置

设置 Python 路径，确保 backend/ 和 src/ 可被 import。
"""

import sys
from pathlib import Path

# tests/backend/ → project root
_PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
_BACKEND = _PROJECT_ROOT / "backend"
_SRC = _PROJECT_ROOT / "src"

for _p in (str(_PROJECT_ROOT), str(_BACKEND), str(_SRC)):
    if _p not in sys.path:
        sys.path.insert(0, _p)
