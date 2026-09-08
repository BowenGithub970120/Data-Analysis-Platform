"""备份守卫工具（审计 R4 / P1）。

推广 faostat_adapter.backup_db() 的在线备份为通用写前守卫，落实
"破坏性写入（DELETE/DROP/REPLACE）前必须先备份"铁律。

提供：
- backup_db(db_path, tag): 在线备份 SQLite 到桌面 db_backups_audit_20260908/backups/cattle_global/post-fetch/，
  返回备份路径；失败返回 None 并记录 ERROR。
- guard_destructive_write(db_path): 装饰器，被装饰函数调用前先备份；备份失败默认
  raise（fail-closed，宁可中止也不在无备份情况下破坏数据）。

用法：
    from ...infrastructure.shared.backup_guard import backup_db
    # 在破坏性写入前：
    backup_db(db_path, "agridata_full_refresh")
"""

from __future__ import annotations

import logging
import sqlite3
from datetime import datetime
from functools import wraps
from pathlib import Path

logger = logging.getLogger(__name__)

# 备份根目录：桌面 db_backups_audit_20260908/backups/cattle_global/post-fetch/
# （原项目内 data/backups 已按用户要求移出项目，备份直接落桌面，
#   避免一键更新重建空 data/backups 目录、与已迁出历史备份割裂）
_DESKTOP = Path.home() / "Desktop"
DEFAULT_BACKUP_ROOT = _DESKTOP / "db_backups_audit_20260908" / "backups" / "cattle_global" / "post-fetch"


def backup_db(
    db_path: str | Path,
    tag: str = "destructive",
    backup_root: str | Path | None = None,
) -> str | None:
    """在线备份 SQLite（conn.backup），写入 post-fetch 目录。

    Args:
        db_path: 目标 SQLite 数据库路径（将被破坏性写入的库）
        tag: 备份标签（如 adapter 名 / 操作名）
        backup_root: 备份根目录，默认桌面 db_backups_audit_20260908/backups/cattle_global/post-fetch/

    Returns:
        备份文件绝对路径；失败返回 None。
    """
    try:
        db_p = Path(db_path)
        if not db_p.exists():
            logger.error("backup guard: source db not found: %s", db_p)
            return None
        root = Path(backup_root) if backup_root else DEFAULT_BACKUP_ROOT
        root.mkdir(parents=True, exist_ok=True)
        ts = datetime.now().strftime("%Y%m%d_%H%M%S")
        dest = root / f"{db_p.stem}_{tag}_{ts}.db"

        src_conn = sqlite3.connect(str(db_p))
        try:
            dst_conn = sqlite3.connect(str(dest))
            try:
                src_conn.backup(dst_conn)
            finally:
                dst_conn.close()
        finally:
            src_conn.close()

        if not dest.exists() or dest.stat().st_size == 0:
            logger.error("backup guard: produced empty backup file: %s", dest)
            return None
        logger.info(
            "backup guard: %s -> %s (%d bytes)",
            db_p,
            dest,
            dest.stat().st_size,
        )
        return str(dest)
    except Exception as exc:  # noqa: BLE001
        logger.error("backup guard: backup failed for %s: %s", db_path, exc)
        return None


def guard_destructive_write(
    db_path: str | Path | object,
    *,
    tag: str | None = None,
    require: bool = True,
):
    """装饰器：调用被装饰函数前先备份 db_path。

    Args:
        db_path: 固定路径，或返回路径的可调用对象（支持从函数参数解析，
                 如 lambda *a, **k: a[0] 取第一个位置参数）
        tag: 备份标签，默认函数名
        require: 备份失败是否中止（True → raise，默认；False → 仅告警继续）

    用法：
        @guard_destructive_write("/data/x.db", tag="refresh")
        def fetch_and_overwrite(...): ...
    """

    def decorator(fn):
        @wraps(fn)
        def wrapper(*args, **kwargs):
            path = db_path(*args, **kwargs) if callable(db_path) else db_path
            tag_name = tag or fn.__name__
            result = backup_db(path, tag_name)
            if result is None and require:
                raise RuntimeError(
                    f"backup guard: backup failed for {path}, aborting destructive write (铁律：先备份再写)"
                )
            return fn(*args, **kwargs)

        return wrapper

    return decorator


__all__ = ["backup_db", "guard_destructive_write", "DEFAULT_BACKUP_ROOT"]
