"""`assert_schema_version` —— 双写开关期（**G03**）的版本哨兵。

## G03 是什么（ADR-036 的中间态）

G04 逐库把建表点迁进 `migrations/` 之后、业务代码删掉 DDL 之前，有一个**双写开关期**：
业务代码的 `CREATE TABLE IF NOT EXISTS` **保留**（保底：谁先跑谁定 schema 的现状行为不变），
同时迁移框架已经开始管这些库。这个中间态的风险是**两边漂移**——
迁移目录说该库应该是第 5 版，库里 `schema_migrations` 停在第 3 版，而业务代码又在偷偷建新表。

`assert_schema_version` 就是这个中间态的**哨兵**：对比「库的记账版本」与「迁移目录的最新版本」，
**默认只 warn 不 raise**（G03 语义：双写期内不阻断任何启动/请求），`strict=True` 才升级为异常
（终态用，G04 全部迁完后由调用方按需启用）。

## 用法

    from backend.src.db.migrations.schema_version import assert_schema_version

    report = assert_schema_version("app/base_data")        # 只 warn
    assert_schema_version("app/base_data", strict=True)    # 终态：不一致即抛

返回 :class:`SchemaVersionReport`，状态机：

======================  ==========================================================
status                  含义
======================  ==========================================================
``no_db``               库文件不存在（还没建库 —— 正常，交给迁移/业务代码）
``not_in_scope``        迁移树里没有该库键的目录（该库未纳入 G04，跳过）
``not_adopted``         迁移目录有文件，但库里没有 `schema_migrations`（迁了没跑）
``behind``              库的记账版本落后于迁移目录（有未应用迁移）
``ahead``               库的记账版本**超过**迁移目录（迁移文件被删了？响亮告警）
``in_sync``             一致
======================  ==========================================================

本模块**只读**（不写库、不执行迁移），失败信息必须能直接指导下一步（跑哪条命令）。
"""

from __future__ import annotations

import logging
import sqlite3
from dataclasses import dataclass, field
from pathlib import Path

from backend.src.db.migrations.runner import (
    ACCOUNTING_TABLE,
    MIGRATIONS_ROOT,
    MigrationError,
    db_key_to_path,
    discover,
)

logger = logging.getLogger(__name__)

#: 需要 warn 的状态（G03 语义：全部只 warn；strict 时才 raise）。
WARN_STATUSES = frozenset({"not_adopted", "behind", "ahead"})


@dataclass
class SchemaVersionReport:
    """`assert_schema_version` 的结果。"""

    db_key: str
    db_path: Path
    status: str
    applied_max: str | None = None
    dir_max: str | None = None
    pending_count: int = 0
    warnings: list[str] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return self.status in ("in_sync", "not_in_scope", "no_db")

    def hint(self) -> str:
        """给操作者的下一步指引（必须可执行，不能只说"不一致"）。"""
        if self.status == "not_adopted":
            return (
                f"迁移目录已有 {self.dir_max} 但库未应用 —— 跑 "
                f"`python backend/scripts/migrate.py --apply --db {self.db_path.as_posix()}`"
                "（先不带 --apply 空跑看计划）"
            )
        if self.status == "behind":
            return (
                f"库停在 {self.applied_max}，迁移目录最新 {self.dir_max}（待应用 {self.pending_count} 条）—— "
                "同上，先空跑再 --apply"
            )
        if self.status == "ahead":
            return (
                f"库的记账（{self.applied_max}）超过迁移目录（{self.dir_max}）—— "
                "迁移文件可能被删/改名：已应用迁移不可变，恢复文件而不是清记账"
            )
        return ""


def check_schema_version(
    db_key: str,
    *,
    data_dir: Path | None = None,
    migrations_root: Path | None = None,
) -> SchemaVersionReport:
    """只读对比「库的记账版本」与「迁移目录的最新版本」。不写任何东西。"""
    root = migrations_root or MIGRATIONS_ROOT
    db_path = db_key_to_path(db_key, data_dir)
    report = SchemaVersionReport(db_key=db_key, db_path=db_path, status="in_sync")

    discovery = discover(root)
    if discovery.issues:
        report.status = "dir_broken"
        report.warnings.extend(discovery.issues)
        return report
    migrations = discovery.migrations.get(db_key, [])
    if not migrations:
        report.status = "not_in_scope"
        return report
    report.dir_max = max(m.version for m in migrations)

    if not db_path.exists():
        report.status = "no_db"
        return report

    conn = sqlite3.connect(f"file:{db_path.as_posix()}?mode=ro", uri=True, isolation_level=None)
    try:
        has_table = conn.execute(
            "SELECT 1 FROM sqlite_master WHERE type='table' AND name=?", (ACCOUNTING_TABLE,)
        ).fetchone()
        if not has_table:
            report.status = "not_adopted"
            report.pending_count = len(migrations)
            return report
        applied = {row[0] for row in conn.execute(f"SELECT version FROM {ACCOUNTING_TABLE}")}
    finally:
        conn.close()

    report.applied_max = max(applied) if applied else None
    report.pending_count = len([m for m in migrations if m.version not in applied])
    if report.applied_max is None:
        report.status = "not_adopted"
    elif report.applied_max < report.dir_max:
        report.status = "behind"
    elif report.applied_max > report.dir_max:
        report.status = "ahead"
    else:
        report.status = "in_sync"
    return report


def assert_schema_version(
    db_key: str,
    *,
    strict: bool = False,
    data_dir: Path | None = None,
    migrations_root: Path | None = None,
) -> SchemaVersionReport:
    """G03 哨兵：版本不一致时 **默认只 warn**（双写开关期不阻断任何东西）。

    ``strict=True`` → `behind` / `not_adopted` / `ahead` 升级为 :class:`MigrationError`
    （终态语义，G04 全部迁完后由调用方按需启用）。
    """
    report = check_schema_version(db_key, data_dir=data_dir, migrations_root=migrations_root)
    if report.status in WARN_STATUSES:
        hint = report.hint()
        message = (
            f"[schema_version] {report.db_key}：{report.status}（库 {report.applied_max} / 目录 {report.dir_max}）"
        )
        if strict:
            raise MigrationError(f"{message}。{hint}")
        logger.warning("%s。%s", message, hint)
    return report


__all__ = ["SchemaVersionReport", "assert_schema_version", "check_schema_version"]
