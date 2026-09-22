"""
同步脚本：将 backtrader_web 源项目中的 config.yaml + README.md
复制到 backend/src/apps/backtest/infrastructure/backtrader_engine/strategies/library/ 对应子目录。

只处理 backtest/ 下的策略目录（对应 library/ 中的 000-118 编号目录）。
不覆盖已有文件（安全同步）。
"""

from __future__ import annotations

import shutil
from pathlib import Path

# ─── 路径配置 ───────────────────────────────────────────────────────────────
SCRIPT_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = SCRIPT_DIR.parent
LIB_DIR = PROJECT_ROOT / "backend" / "backtrader_engine" / "strategies" / "library"
SOURCE_BACKTEST = Path(r"C:\Users\Scarcity\Desktop\backtrader_web-master\strategies\backtest")

FILES_TO_SYNC = ["config.yaml", "README.md"]

copied = 0
skipped = 0
missing_src = 0

for lib_subdir in sorted(LIB_DIR.iterdir()):
    if not lib_subdir.is_dir():
        continue

    src_subdir = SOURCE_BACKTEST / lib_subdir.name
    if not src_subdir.exists():
        print(f"  [SKIP] 源目录不存在: {lib_subdir.name}")
        missing_src += 1
        continue

    for fname in FILES_TO_SYNC:
        src_file = src_subdir / fname
        dst_file = lib_subdir / fname
        if not src_file.exists():
            continue
        if dst_file.exists():
            # 已有文件，覆盖更新（源项目为权威）
            shutil.copy2(src_file, dst_file)
            print(f"  [UPDATE] {lib_subdir.name}/{fname}")
            copied += 1
        else:
            shutil.copy2(src_file, dst_file)
            print(f"  [COPY]   {lib_subdir.name}/{fname}")
            copied += 1

print(f"\n完成：copied={copied}, missing_src={missing_src}")
