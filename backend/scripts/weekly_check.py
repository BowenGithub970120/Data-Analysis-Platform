#!/usr/bin/env python3
"""一条命令出全部健康信号（W01）—— 把每周维持成本从 ~30 分钟压到 ~3 分钟。

为什么要有它：
    维持成本高于 15 分钟/周的纪律，坚持不过 3 个月。而"每周不定时间"的前提下，
    大多数周你只有 2 小时甚至更少 —— 那时正确的动作是**只巡检、不开发**，
    但巡检本身如果要敲 8 条命令、翻三个地方，它就不会发生。

它检查什么：
    1. 四道门禁（数据布局 / 架构 / DDL 漂移 / 后端规则）
    2. 备份新鲜度（$ART_DB_BACKUP_DIR 下最新文件距今多少小时）
    3. 数据体积（data/ 合计）
    4. 可选：`--tests` 跑一次 pytest --no-cov（约 3-5 分钟，默认不开）

用法：
    python backend/scripts/weekly_check.py            # 3 分钟巡检
    python backend/scripts/weekly_check.py --tests    # 加跑后端单测
    python backend/scripts/weekly_check.py --no-log   # 不写 docs/health-log.md
"""

from __future__ import annotations

import argparse
import os
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
BACKEND = REPO / "backend"
SCRIPTS = BACKEND / "scripts"
# 备份根（2026-10-19 迁出仓库）：与 scripts/backup_sqlite.py / restore_drill.py 同源。
# 不跟着改会让「备份新鲜度」永远报缺失 —— 一个恒红的巡检等于没有巡检。
BACKUP_ROOT = Path(os.environ.get("ART_DB_BACKUP_DIR") or (Path.home() / "Desktop" / "ART-db-backups"))
DATA = REPO / "data"
HEALTH_LOG = REPO / "docs" / "health-log.md"

GATES = [
    ("数据布局", "db_layout_check.py"),
    ("架构守护", "architecture_gate.py"),
    ("DDL 漂移", "ddl_drift_check.py"),
    ("后端规则", "backend_gate.py"),
]

BACKUP_MAX_AGE_HOURS = 24


def _force_utf8_console() -> None:
    for stream in (sys.stdout, sys.stderr):
        reconfigure = getattr(stream, "reconfigure", None)
        if callable(reconfigure):
            try:
                reconfigure(encoding="utf-8")
            except (ValueError, OSError):
                pass


def run(cmd: list[str]) -> tuple[int, float]:
    t0 = time.perf_counter()
    proc = subprocess.run(
        cmd,
        cwd=REPO,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    return proc.returncode, time.perf_counter() - t0


def newest_backup_age_hours() -> float | None:
    files = list(BACKUP_ROOT.rglob("*.db")) if BACKUP_ROOT.exists() else []
    if not files:
        return None
    newest = max(files, key=lambda p: p.stat().st_mtime)
    return (time.time() - newest.stat().st_mtime) / 3600


def data_size_gb() -> float:
    total = 0
    for p in DATA.rglob("*"):
        if p.is_file():
            try:
                total += p.stat().st_size
            except OSError:
                pass
    return total / (1024**3)


def main() -> int:
    _force_utf8_console()
    ap = argparse.ArgumentParser(description="一条命令出全部健康信号")
    ap.add_argument("--tests", action="store_true", help="额外跑一次后端单测（约 3-5 分钟）")
    ap.add_argument("--no-log", action="store_true", help="不写入 docs/health-log.md")
    args = ap.parse_args()

    py = sys.executable
    print("═" * 72)
    print(f" 健康巡检  {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print("═" * 72)

    problems: list[str] = []

    print("\n── 门禁 ──")
    for name, script in GATES:
        code, secs = run([py, str(SCRIPTS / script)])
        flag = "✅" if code == 0 else "❌"
        print(f"  {flag} {name:8s} {secs:5.1f}s")
        if code != 0:
            problems.append(f"门禁失败：{name} ({script})")

    print("\n── 备份 ──")
    age = newest_backup_age_hours()
    if age is None:
        print(f"  ❌ 未找到任何备份文件（{BACKUP_ROOT} 为空或不存在）")
        problems.append("无任何备份")
    else:
        ok = age <= BACKUP_MAX_AGE_HOURS
        print(f"  {'✅' if ok else '❌'} 最新备份距今 {age:.1f} 小时（阈值 {BACKUP_MAX_AGE_HOURS}h）")
        if not ok:
            problems.append(f"备份已过期（{age:.1f}h）")

    print("\n── 容量 ──")
    size = data_size_gb()
    print(f"  ℹ️  data/ 合计 {size:.2f} GB")
    if size > 8:
        problems.append(f"data/ 体积偏大（{size:.2f} GB），考虑归档/清理")

    if args.tests:
        print("\n── 后端单测（全量，含 slow）──")
        # 默认 addopts 带 -m "not slow"（把套件压到约 3 分钟）；
        # 巡检要看全量，所以显式覆盖为"全都要"。命令行 -m 会覆盖 addopts。
        code, secs = run(
            [
                py,
                "-m",
                "pytest",
                "backend/tests",
                "-q",
                "-p",
                "no:cacheprovider",
                "--no-cov",
                "-m",
                "slow or not slow",
            ]
        )
        print(f"  {'✅' if code == 0 else '❌'} pytest {secs / 60:.1f} 分钟")
        if code != 0:
            problems.append("后端单测存在红灯")

    print("\n" + "═" * 72)
    if problems:
        print("❌ 需要处理：")
        for p in problems:
            print(f"   · {p}")
    else:
        print("✅ 全部正常，可以收工。")
    print("═" * 72)

    if not args.no_log:
        HEALTH_LOG.parent.mkdir(parents=True, exist_ok=True)
        line = (
            f"| {datetime.now().strftime('%Y-%m-%d %H:%M')} | "
            f"{'✅' if not problems else '❌'} | "
            f"{'—' if age is None else f'{age:.1f}h'} | {size:.2f} GB | "
            f"{'; '.join(problems) or '—'} |\n"
        )
        need_header = not HEALTH_LOG.exists()
        with HEALTH_LOG.open("a", encoding="utf-8") as f:
            if need_header:
                f.write("# 健康巡检记录\n\n| 时间 | 结果 | 备份距今 | data 体积 | 问题 |\n|---|---|---|---|---|\n")
            f.write(line)
        print(f"\n已记录：{HEALTH_LOG.relative_to(REPO).as_posix()}")

    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
