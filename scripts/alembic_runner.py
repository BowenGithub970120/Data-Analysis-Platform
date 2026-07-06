"""Alembic 命令的 UTF-8 安全封装（Windows 兼容）。

背景：
  Windows 默认 LC_CTYPE=CP936 (GBK)，而 alembic 1.18 内部使用
  ``encoding="locale"`` 读取 alembic.ini，会把含中文注释的 ini
  解析为 GBK 并抛 UnicodeDecodeError。

用法：
  # 代替 ``alembic upgrade head``
  python scripts/alembic_runner.py upgrade head

  # 代替 ``alembic revision --autogenerate -m "..."``
  python scripts/alembic_runner.py revision --autogenerate -m "..."

  # 完整往返验证（CI 必跑）
  python scripts/alembic_runner.py upgrade head
  python scripts/alembic_runner.py downgrade -1
  python scripts/alembic_runner.py upgrade head
"""

from __future__ import annotations

import functools
import sys
from pathlib import Path

# 让项目根目录可被 import（与 alembic/env.py 行为一致）
_PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(_PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(_PROJECT_ROOT))
if str(_PROJECT_ROOT / "backend") not in sys.path:
    sys.path.insert(0, str(_PROJECT_ROOT / "backend"))


def _patch_alembic_encoding() -> None:
    """把 alembic 读取 ini 的编码从 locale 强制改成 utf-8。"""
    import alembic.util.compat as compat

    if getattr(compat, "_utf8_patched", False):
        return

    def _patched(file_config, files):
        return file_config.read(files, encoding="utf-8")

    functools.update_wrapper(_patched, compat.read_config_parser)
    compat.read_config_parser = _patched
    compat._utf8_patched = True  # type: ignore[attr-defined]


def main() -> int:
    _patch_alembic_encoding()
    from alembic.config import CommandLine

    # 把用户传入的子命令透传过去（去掉脚本自身的 argv[0]）
    return CommandLine().main(argv=sys.argv[1:] or ["--help"])


if __name__ == "__main__":
    sys.exit(main())
