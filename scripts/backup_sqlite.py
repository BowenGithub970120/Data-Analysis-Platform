#!/usr/bin/env python3
"""
SQLite 数据库定期备份脚本

用法：
  # 手动备份
  python scripts/backup_sqlite.py

  # 定时备份（配合 cron / APScheduler）
  python scripts/backup_sqlite.py --schedule

备份策略：
  - 每日增量备份核心 .db 文件到 backup/ 目录
  - 保留最近 7 天备份，自动清理过期文件
  - 使用 SQLite .backup API 确保一致性
"""

import argparse
import logging
import sqlite3
from datetime import datetime
from pathlib import Path

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
log = logging.getLogger(__name__)

# 项目根目录
PROJECT_ROOT = Path(__file__).resolve().parent.parent
DB_DIR = PROJECT_ROOT / "database" / "data"
BACKUP_DIR = PROJECT_ROOT / "database" / "backups"

# 核心数据库（必须备份）
CORE_DBS = ["unified.db"]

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


def run_backup(dbs: list[str] | None = None) -> dict:
    """执行备份流程"""
    target_dbs = dbs or CORE_DBS
    results = {"success": [], "failed": []}

    # 也扫描 DB_DIR 下的其他 .db 文件
    all_db_files = []
    for name in target_dbs:
        db_path = DB_DIR / name
        if db_path.exists():
            all_db_files.append(db_path)

    # 备份 DB_DIR 下所有 .db 文件（如果指定了 --all）
    if dbs is None:
        for db_path in DB_DIR.glob("*.db"):
            if db_path not in all_db_files:
                all_db_files.append(db_path)

    for db_path in all_db_files:
        backup_subdir = BACKUP_DIR / db_path.stem
        if backup_database(db_path, backup_subdir):
            results["success"].append(db_path.name)
        else:
            results["failed"].append(db_path.name)

    # 清理过期备份
    removed = cleanup_old_backups(BACKUP_DIR)
    results["cleaned"] = removed

    log.info(f"备份完成: {len(results['success'])} 成功, {len(results['failed'])} 失败, {removed} 过期清理")
    return results


def main():
    parser = argparse.ArgumentParser(description="SQLite 数据库定期备份")
    parser.add_argument("--all", action="store_true", help="备份所有 .db 文件（不只是核心库）")
    parser.add_argument("--dry-run", action="store_true", help="只显示将要备份的文件")
    parser.add_argument("--retention", type=int, default=RETENTION_DAYS, help=f"保留天数（默认 {RETENTION_DAYS}）")
    args = parser.parse_args()

    if args.dry_run:
        dbs = list(DB_DIR.glob("*.db")) if args.all else [DB_DIR / d for d in CORE_DBS]
        print("将备份以下数据库:")
        for db in dbs:
            size_mb = db.stat().st_size / 1024 / 1024 if db.exists() else 0
            print(f"  {db.name} ({size_mb:.1f} MB)")
        return

    dbs = None if args.all else CORE_DBS
    global RETENTION_DAYS
    RETENTION_DAYS = args.retention
    run_backup(dbs)


if __name__ == "__main__":
    main()
