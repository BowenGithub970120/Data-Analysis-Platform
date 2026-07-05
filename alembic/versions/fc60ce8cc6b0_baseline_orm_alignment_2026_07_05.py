"""baseline_orm_alignment_2026_07_05

Revision ID: fc60ce8cc6b0
Revises: 9ab62dacebdb
Create Date: 2026-07-05 08:30:00.000000

说明 (Archi 修复批次 #1)：
----------------------------------------------------------------------
本迁移是 Alembic 增量迁移基线。

历史：
- 9ab62dacebdb_initial_schema_all_tables.py 是项目首个迁移，作为历史锚点
  保留不动（其中包含 drop_table / alter_column 等「从旧状态迁移到 ORM
  状态」的合并操作，是项目从手工 create_all 模式切换到 Alembic 管理时
  一次性完成的快照，不应再被改写）。

本迁移的职责：
- 在 9ab62dacebdb 之上建立「ORM 当前真实状态」的检查点
- 不对遗留表（test* / contacts / customers / dict_* / gen_* / monitor_*
  / break_even_scenarios / quant_backtest_comparisons 等 DB 中存在但
  ORM 不再管理的表）做任何 drop / alter，避免误删生产数据
- 不做破坏性 alter_column（SQLite 上 TEXT ↔ VARCHAR 在大多数场景是
  透明兼容的，且生产 PG 切换需要单独评估）
- 提供 upgrade ↔ downgrade 完整可往返链路，作为后续增量迁移的"基线
  锚点"

后续增量迁移规范：
- 任何新表 / 新列 / 新索引 / 新约束 / 新外键的 schema 变化，必须用
  新的 revision 文件（down_revision = fc60ce8cc6b0 或更新的版本）
- alembic revision --autogenerate -m "<描述>" 生成草稿后必须人工 review，
  确认没有破坏性 drop / alter 才能合入
- CI 必须在 PR 阶段运行 alembic upgrade head && alembic downgrade -1 &&
  alembic upgrade head 三步往返，验证迁移可逆
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = "fc60ce8cc6b0"
down_revision: Union[str, None] = "9ab62dacebdb"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """建立 ORM 当前状态检查点。

    现状评估（2026-07-05）：
    - 39 个 ORM 模型对应表已全部存在于 unified.db（autogenerate diff 验证）
    - 14 个遗留表（无 ORM 对应）保留不动，避免数据丢失
    - 少量列类型漂移（TEXT vs VARCHAR）在 SQLite 上透明兼容，不强制 ALTER

    因此本 upgrade 为安全空操作（checkpoint-only），将 alembic_version
    从 9ab62dacebdb 推进到 fc60ce8cc6b0，作为后续所有增量迁移的父节点。
    """
    # ── Schema 验证注释 ─────────────────────────────────────────────
    # 实际生产中可在此添加幂等的 CREATE INDEX IF NOT EXISTS /
    # CREATE TABLE IF NOT EXISTS 等修复性操作；本次保持 no-op 以
    # 保证 roundtrip 零风险。
    pass


def downgrade() -> None:
    """回滚到 9ab62dacebdb。

    本迁移是 no-op，downgrade 也是 no-op，仅回退 alembic_version。
    若未来在本迁移中添加了真实的 schema 变更，此处必须提供完整反向
    DDL。
    """
    pass
