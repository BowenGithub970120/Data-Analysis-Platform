#!/usr/bin/env python3
"""
SQLite 数据库定期备份脚本

用法：
  # 手动备份
  python scripts/backup_sqlite.py

  # 备份所有 .db 文件
  python scripts/backup_sqlite.py --all

  # 只列出将要备份的库，不实际执行
  python scripts/backup_sqlite.py --dry-run

  # 保留 14 天（默认 7）
  python scripts/backup_sqlite.py --all --retention 14

定时备份：
  本脚本不自带调度（--schedule 从未实现）。请用 OS 级定时器调用它，不要挂在应用
  进程内的 APScheduler 上——进程没开定时任务就不会跑，且无 misfire 补跑。
  Windows: schtasks /create /tn "ART-DBBackup" /sc daily /st 03:30 /tr "..."
  Linux:   crontab -e → 30 3 * * * cd <repo> && python scripts/backup_sqlite.py --all

备份策略：
  - 每日增量备份核心 .db 文件到 backup/ 目录
  - 保留最近 7 天备份，自动清理过期文件
  - 使用 SQLite .backup API 确保一致性

恢复说明（从备份恢复数据库）：
  0. 备份根目录 = $ART_DB_BACKUP_DIR（默认 ~/Desktop/ART-db-backups，2026-10-19 已迁出仓库）
  1. 找到目标备份文件：ls $ART_DB_BACKUP_DIR/<subdir>/<db_name>/<db_name>_YYYYMMDD_HHMMSS.db
  2. 停止应用进程（确保无写入）：pkill -f "backend/start_simple.py"
  3. 复制备份覆盖原库：cp $ART_DB_BACKUP_DIR/app/unified/unified_20250101_120000.db data/app/unified.db
  4. 重启应用：pnpm dev
  5. 恢复后立即执行一次健康检查确认数据完整性
"""

import argparse
import logging
import os
import sqlite3
from datetime import datetime
from pathlib import Path

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
log = logging.getLogger(__name__)

# 项目根目录
PROJECT_ROOT = Path(__file__).resolve().parent.parent
DATA_ROOT = PROJECT_ROOT / "data"

# 备份根目录（2026-10-19 迁出仓库）
# 原为 <repo>/database/backups，该目录已迁到桌面 ART-db-backups ——
# 备份是**副本**而非真相源，放在仓库内会撑大工作区、污染扫描口径，
# 且极易被误当活库纳入备份/迁移范围。
# 现默认读环境变量 ART_DB_BACKUP_DIR，与 backend/scripts/db_snapshot.py 同名同义，
# 保证「写备份」与「快照/演练」两端指向同一处，不会各写各的。
DEFAULT_BACKUP_DIR = Path.home() / "Desktop" / "ART-db-backups"
BACKUP_DIR = Path(os.environ.get("ART_DB_BACKUP_DIR") or DEFAULT_BACKUP_DIR)

# 要扫描的数据库子目录（相对于 data/）
DB_SUBDIRS = ["app", "crawler", "cattle_global", "scheduler"]

# 默认自动发现 data/ 下所有子目录的 .db 文件
# 如需只备份指定文件，可通过命令行参数传入或修改此列表
CORE_DBS: list[str] | None = None

# 保留天数
RETENTION_DAYS = 7


def backup_database(db_path: Path, backup_dir: Path) -> bool:
    """使用 SQLite .backup API 安全备份数据库"""
    if not db_path.exists():
        log.warning(f"数据库文件不存在，跳过: {db_path}")
        return False

    backup_dir.mkdir(parents=True, exist_ok=True)
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    backup_path = backup_dir / f"{db_path.stem}_{timestamp}{db_path.suffix}"

    try:
        # 使用 SQLite 内置备份 API（在线一致性备份）
        source = sqlite3.connect(str(db_path))
        dest = sqlite3.connect(str(backup_path))
        source.backup(dest)
        dest.close()
        source.close()
        log.info(f"[OK] 备份成功: {db_path.name} → {backup_path.name}")
        return True
    except Exception as e:
        log.error(f"[FAIL] 备份失败: {db_path.name} — {e}")
        # 清理失败的备份文件
        if backup_path.exists():
            backup_path.unlink()
        return False


def cleanup_old_backups(backup_dir: Path, retention_days: int = RETENTION_DAYS) -> int:
    """清理过期备份文件"""
    if not backup_dir.exists():
        return 0

    cutoff = datetime.now().timestamp() - retention_days * 86400
    removed = 0

    for f in backup_dir.glob("*.db"):
        if f.stat().st_mtime < cutoff:
            f.unlink()
            removed += 1
            log.info(f"🗑️ 清理过期备份: {f.name}")

    return removed


# 扫描时跳过的目录：临时库、备份目录本身（避免"备份的备份"指数膨胀）
SCAN_EXCLUDE_DIRS = {"_tmp", "_backups", "backups", "cache", "training_locks"}


def discover_all_databases() -> list[Path]:
    """递归扫描 data/ 下所有 .db 文件（不再依赖硬编码子目录清单）。

    改为全量递归的原因：DB_SUBDIRS 只覆盖 app/crawler/cattle_global/scheduler 四个目录，
    新增数据库若落在别的目录就会静默漏备份——"以为有备份、实际没跑成"正是本项目
    已有的事故模式（见 docs/architecture/health-audit-2026-09-25.md）。
    """
    all_dbs = []
    for db_file in DATA_ROOT.rglob("*.db"):
        if any(part in SCAN_EXCLUDE_DIRS for part in db_file.parts):
            continue
        all_dbs.append(db_file)
    return sorted(all_dbs)


def run_backup(dbs: list[str] | None = None) -> dict:
    """执行备份流程

    Args:
        dbs: 指定数据库文件名列表。None 时自动发现 data/ 下所有子目录的 .db 文件。
    """
    results = {"success": [], "failed": []}

    # 收集所有待备份的 .db 文件
    if dbs is not None:
        # 用户指定了文件列表，在各子目录中查找
        all_db_files = []
        for name in dbs:
            found = False
            for subdir in DB_SUBDIRS:
                db_path = DATA_ROOT / subdir / name
                if db_path.exists():
                    all_db_files.append(db_path)
                    found = True
                    break
            if not found:
                log.warning(f"数据库文件不存在，跳过: {name}")
    else:
        all_db_files = discover_all_databases()

    for db_path in all_db_files:
        # 备份到 $ART_DB_BACKUP_DIR/<db_name>/ 下，用相对路径前缀区分不同子目录
        # 找到 db_path 相对于 data/ 的父目录名
        relative_parent = db_path.parent.name  # e.g., "app", "crawler", etc.
        backup_subdir = BACKUP_DIR / relative_parent / db_path.stem
        if backup_database(db_path, backup_subdir):
            results["success"].append(f"{relative_parent}/{db_path.name}")
        else:
            results["failed"].append(f"{relative_parent}/{db_path.name}")

    # 清理过期备份（递归扫描所有备份子目录）
    removed = 0
    if BACKUP_DIR.exists():
        for backup_subdir in BACKUP_DIR.iterdir():
            if backup_subdir.is_dir():
                for db_backup_dir in backup_subdir.iterdir():
                    if db_backup_dir.is_dir():
                        removed += cleanup_old_backups(db_backup_dir)
    results["cleaned"] = removed

    log.info(f"备份完成: {len(results['success'])} 成功, {len(results['failed'])} 失败, {removed} 过期清理")
    return results


def main():
    global RETENTION_DAYS
    parser = argparse.ArgumentParser(description="SQLite 数据库定期备份")
    parser.add_argument("--all", action="store_true", help="备份所有 .db 文件（不只是核心库）")
    parser.add_argument("--dry-run", action="store_true", help="只显示将要备份的文件")
    parser.add_argument("--retention", type=int, default=RETENTION_DAYS, help=f"保留天数（默认 {RETENTION_DAYS}）")
    args = parser.parse_args()

    if args.dry_run:
        dbs = discover_all_databases()
        print("将备份以下数据库:")
        for db in dbs:
            size_mb = db.stat().st_size / 1024 / 1024 if db.exists() else 0
            print(f"  {db.parent.name}/{db.name} ({size_mb:.1f} MB)")
        return

    RETENTION_DAYS = args.retention
    dbs = CORE_DBS if not args.all else None
    run_backup(dbs)


if __name__ == "__main__":
    main()
