"""迁移树（ADR-036：**唯一允许建表的地方**）。

目录约定 / 安全姿态 / 库键消歧规则见同目录 ``README.md``；实现见 :mod:`.runner`。

⚠️ 本目录**允许出现 DDL**，这是唯一豁免 —— ``backend_gate.py`` 的 DDL 规则把
``migrations`` 从扫描范围里排除，正是因为"建表权收归 migrations/"这条决策本身。
业务代码里出现 ``CREATE/ALTER/DROP TABLE`` 仍会被门禁阻断（基线只减不增）。

⚠️ **绝不允许在启动时自动执行迁移**。导入本模块不会碰任何库；只有
``runner.main`` 带 ``--apply`` 时才会写。这条有测试锁死（``check_not_auto_wired``）。
"""

from backend.src.db.migrations.runner import (
    MIGRATIONS_ROOT,
    DbPlan,
    Discovery,
    Migration,
    MigrationError,
    apply_db,
    checksum_of,
    db_key_to_path,
    discover,
    normalize_db_arg,
    path_to_db_key,
    plan_db,
    split_statements,
)

__all__ = [
    "MIGRATIONS_ROOT",
    "DbPlan",
    "Discovery",
    "Migration",
    "MigrationError",
    "apply_db",
    "checksum_of",
    "db_key_to_path",
    "discover",
    "normalize_db_arg",
    "path_to_db_key",
    "plan_db",
    "split_statements",
]
