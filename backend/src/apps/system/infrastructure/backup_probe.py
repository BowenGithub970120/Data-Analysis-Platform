"""数据库备份新鲜度探针（Phase 1 可观测性地基，对应 ADR-050）

为什么存在：
  回答"如果现在要恢复，备份有多新鲜"(RPO 可观测)。备份机制自 2026-10-19 起
  已常态化：真相源在 ``~/Desktop/ART-db-backups``（每日滚动，7 天保留，
  由 ``run_backup`` 三层下降清理），本模块扫描该目录找最新 .db 判断新鲜度。

设计克制：
  - 纯函数、无副作用、不触碰任何 .db 内容(只读 mtime)。
  - 不依赖第三方库。
  - 目录由环境变量 ``ART_DB_BACKUP_DIR`` 指定，默认 ``~/Desktop/ART-db-backups``
    （与 j05_canary_check / weekly_check 等脚本同源）。
  - 目录不存在/为空 → 返回 ``unknown`` 并附明确病因——探针对缺口如实汇报，
    而不是假装健康。
"""

from __future__ import annotations

import os
import time
from pathlib import Path

ENV_BACKUP_DIR = "ART_DB_BACKUP_DIR"
ENV_RPO_HOURS = "ART_BACKUP_RPO_HOURS"

#: 默认备份根目录（2026-10-19 迁出仓库后的真相源，与运维脚本同源）。
DEFAULT_BACKUP_DIR = Path.home() / "Desktop" / "ART-db-backups"


def _newest_db(backup_dir: Path) -> tuple[Path | None, float]:
    """返回 (最新 .db 路径, 其 mtime)；无则 (None, 0.0)。忽略 -wal/-shm 伴生文件。"""
    newest: Path | None = None
    newest_mtime = 0.0
    for p in backup_dir.rglob("*.db"):
        if p.name.endswith((".db-wal", ".db-shm")):
            continue
        try:
            m = p.stat().st_mtime
        except OSError:
            continue
        if newest is None or m > newest_mtime:
            newest = p
            newest_mtime = m
    return newest, newest_mtime


def _count_dbs(backup_dir: Path) -> int:
    return sum(1 for p in backup_dir.rglob("*.db") if not p.name.endswith((".db-wal", ".db-shm")))


def compute_backup_freshness(
    backup_dir: str | os.PathLike | None = None,
    rpo_hours: float | None = None,
) -> dict:
    """计算数据库备份新鲜度。

    返回结构（所有分支字段齐全，便于探针直接透传）：
      - status: "ok" | "degraded" | "unknown"
      - reason / message: 非 ok 时的病因（unknown 用于"无备份"，degraded 用于"过期"）
      - backup_dir / rpo_hours / latest_backup / latest_backup_age_hours / within_rpo / db_count
    """
    if backup_dir is None:
        backup_dir = os.getenv(ENV_BACKUP_DIR) or str(DEFAULT_BACKUP_DIR)
    backup_dir = Path(backup_dir)

    if rpo_hours is None:
        try:
            rpo_hours = float(os.getenv(ENV_RPO_HOURS, "24"))
        except ValueError:
            rpo_hours = 24.0

    if not backup_dir.exists() or not backup_dir.is_dir():
        return {
            "status": "unknown",
            "reason": "backup_dir_missing",
            "message": f"未配置数据库备份目录或目录不存在: {backup_dir}",
            "backup_dir": str(backup_dir),
            "rpo_hours": rpo_hours,
            "latest_backup": None,
            "latest_backup_age_hours": None,
            "within_rpo": None,
            "db_count": 0,
        }

    newest, mtime = _newest_db(backup_dir)
    db_count = _count_dbs(backup_dir)
    if newest is None:
        return {
            "status": "unknown",
            "reason": "no_db_backup",
            "message": "备份目录存在，但未发现任何 .db 备份文件",
            "backup_dir": str(backup_dir),
            "rpo_hours": rpo_hours,
            "latest_backup": None,
            "latest_backup_age_hours": None,
            "within_rpo": None,
            "db_count": db_count,
        }

    now = time.time()
    age_hours = (now - mtime) / 3600.0
    within = age_hours <= rpo_hours
    return {
        "status": "ok" if within else "degraded",
        "reason": None if within else "backup_stale",
        "message": None if within else f"最新备份已 {age_hours:.1f}h 前，超出 RPO {rpo_hours:.0f}h",
        "backup_dir": str(backup_dir),
        "rpo_hours": rpo_hours,
        "latest_backup": str(newest),
        "latest_backup_age_hours": round(age_hours, 2),
        "within_rpo": within,
        "db_count": db_count,
    }
