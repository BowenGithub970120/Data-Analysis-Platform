# ADR-001: Schema 管理策略 —— 以 `create_all` + 漂移检测为真相源

## Status
Accepted（2026-08-21）

## Context
审计发现 `alembic/versions` 仅 2 个迁移，而 `backend/src/infrastructure/database/database.py` 在启动时
`Base.metadata.create_all` 自动建表，`start_simple.py` 从不运行 `alembic upgrade`。
即迁移形同虚设，schema 真相来自 ORM + `create_all`；既有表 ALTER 不会自动落地，存在 schema drift 风险
（新增列不会进入已存在的表）。

## Decision
- **官方认定 `create_all` + 应用层补齐列为 schema 真相源**（可逆、低成本，契合小团队现状）。
- 在 `Database.create_tables()` 之后新增 `_check_schema_drift()`（`database.py:52-83`）：
  比对 `Base.metadata.tables` 与 `inspect()` 实际库表列，对「ORM 有而库表缺」的列输出 `WARNING`
  （含表名.列名清单），提示需要手动迁移。检测自身被 `try/except` 兜底，**绝不阻断启动**。
- 中央 DB 的 `init_db()`（`backend/db/engine.py:209`）本就含 `_ensure_missing_columns()` 自动
  `ALTER TABLE ADD COLUMN` 补齐缺失列——与应用层漂移检测互补，形成「自动补齐 + 启动告警」双保险。
- alembic 保留但不作为主路径；后续若需要跨环境受控迁移，再评估启用（见 Consequences）。

## 增补（2026-08-21 晚）：alembic 已归档停用

复核发现 alembic 实为「死代码」：根 `alembic/` 2 个迁移 + `backend/migrations/` 1 个孤儿迁移 +
`scripts/alembic_runner.py`，全部无运行时引用（CI / `start_simple.py` / pre-commit 均不调用），
与 `create_all` 真相源相悖，且双迁移树容易误导新人。

- **处置**：完整备份至 `data/backups/alembic_archive_2026-08-21/`（env.py + 2 迁移 + 1 孤儿迁移 +
  alembic.ini + alembic_runner.py，共 8 文件，校验通过）后从仓库移除。
- **现状**：`create_all` + `_check_schema_drift()` + `_ensure_missing_columns()` 为唯一 schema 真相源。
- **未来恢复路径**：若需受控迁移，从备份目录恢复 `alembic/` + `alembic.ini` 即可重建基线链
  （`9ab62dacebdb` → `fc60ce8cc6b0` → `a1b2c3d4e5f6`）。
- **旧迁移记录**：两处历史迁移（`9ab62dacebdb_initial_schema_all_tables.py` 40784B /
  `fc60ce8cc6b0_baseline_orm_alignment_2026_07_05.py`）仅作 schema 演进参考，不再执行。

## Consequences
- 容易：启动即可见 schema drift，不再静默失配。
- 容易：无需维护 alembic 迁移文件即可加列（开发期）。
- 更难：生产环境多实例并发部署时，`create_all` 非原子迁移，需依赖 `_ensure_missing_columns`
  的幂等 ALTER；重大结构变更（删列/改类型）仍需人工脚本。
- 权衡：放弃了 alembic 提供的「受控、可回滚迁移」能力，换取小团队开发期零摩擦。若团队扩张或
  需要回滚保障，应回退到 alembic 主路径（恢复备份即可）。
