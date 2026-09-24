"""
backend/utils.py — 跨模块公共工具函数

将原本分散在各 scheduler 中的工具函数集中到此处，
避免模块间借用私有函数。
"""

import logging
import os
import sys

logger = logging.getLogger(__name__)

# ── Python 解释器检测 ────────────────────────────────────────────────
# 缓存一次，避免重复 IO 检测
_PYTHON_EXE: str | None = None


def get_python_executable() -> str:
    """
    返回当前运行环境的 Python 解释器路径。

    优先级：
    1. 虚拟环境（VIRTUAL_ENV 环境变量）
    2. Conda 环境（CONDA_PREFIX 环境变量）
    3. 当前进程解释器（sys.executable）

    结果缓存，多次调用只检测一次。
    """
    global _PYTHON_EXE
    if _PYTHON_EXE is not None:
        return _PYTHON_EXE

    # 1. 虚拟环境
    venv = os.getenv("VIRTUAL_ENV")
    if venv:
        exe = os.path.join(
            venv,
            "Scripts" if sys.platform == "win32" else "bin",
            "python.exe" if sys.platform == "win32" else "python",
        )
        if os.path.exists(exe):
            logger.info(f"[utils] Python (venv): {exe}")
            _PYTHON_EXE = exe
            return exe

    # 2. Conda 环境
    conda = os.getenv("CONDA_PREFIX")
    if conda:
        exe = os.path.join(conda, "python.exe") if sys.platform == "win32" else os.path.join(conda, "bin", "python")
        if os.path.exists(exe):
            logger.info(f"[utils] Python (conda): {exe}")
            _PYTHON_EXE = exe
            return exe

    # 3. 当前解释器
    logger.info(f"[utils] Python (current): {sys.executable}")
    _PYTHON_EXE = sys.executable
    return sys.executable
