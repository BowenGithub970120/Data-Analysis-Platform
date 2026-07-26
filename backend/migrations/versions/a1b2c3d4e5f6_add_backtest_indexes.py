"""添加回测模块数据库索引

Revision ID: a1b2c3d4e5f6
Revises: fc60ce8cc6b0
Create Date: 2025-01-01

按要求为 quant_backtests, quant_backtest_orders, quant_backtest_positions 表添加索引。

注意：本迁移的 down_revision 已从 None 修正为 alembic 主线最新迁移 fc60ce8cc6b0，
     以消除独立迁移链，统一到 alembic/versions/ 管理的主线中。
"""

from alembic import op

# revision identifiers, used by Alembic.
revision = "a1b2c3d4e5f6"
down_revision = "fc60ce8cc6b0"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # ### 为 quant_backtests 表添加索引 ###

    # 索引1: idx_quant_backtests_strategy_status (strategy_id, status)
    op.create_index("idx_quant_backtests_strategy_status", "quant_backtests", ["strategy_id", "status"], unique=False)

    # 索引2: idx_quant_backtests_created_at (created_at)
    op.create_index("idx_quant_backtests_created_at", "quant_backtests", ["created_at"], unique=False)

    # 索引3: idx_quant_backtests_status_created (status, created_at)
    op.create_index("idx_quant_backtests_status_created", "quant_backtests", ["status", "created_at"], unique=False)

    # ### 为 quant_backtest_orders 表添加索引 ###

    # 索引4: idx_quant_backtest_orders_backtest_side (backtest_id, side)
    op.create_index(
        "idx_quant_backtest_orders_backtest_side", "quant_backtest_orders", ["backtest_id", "side"], unique=False
    )

    # 索引5: idx_quant_backtest_orders_stock_status (stock_code, status)
    op.create_index(
        "idx_quant_backtest_orders_stock_status", "quant_backtest_orders", ["stock_code", "status"], unique=False
    )

    # 索引6: idx_quant_backtest_orders_backtest_created (backtest_id, created_at)
    op.create_index(
        "idx_quant_backtest_orders_backtest_created",
        "quant_backtest_orders",
        ["backtest_id", "created_at"],
        unique=False,
    )

    # ### 为 quant_backtest_positions 表添加索引 ###

    # 索引7: idx_quant_backtest_positions_backtest (backtest_id)
    op.create_index("idx_quant_backtest_positions_backtest", "quant_backtest_positions", ["backtest_id"], unique=False)

    # 索引8: idx_quant_backtest_positions_stock (stock_code)
    op.create_index("idx_quant_backtest_positions_stock", "quant_backtest_positions", ["stock_code"], unique=False)


def downgrade() -> None:
    # ### 删除 quant_backtests 表的索引 ###
    op.drop_index("idx_quant_backtests_strategy_status", table_name="quant_backtests")
    op.drop_index("idx_quant_backtests_created_at", table_name="quant_backtests")
    op.drop_index("idx_quant_backtests_status_created", table_name="quant_backtests")

    # ### 删除 quant_backtest_orders 表的索引 ###
    op.drop_index("idx_quant_backtest_orders_backtest_side", table_name="quant_backtest_orders")
    op.drop_index("idx_quant_backtest_orders_stock_status", table_name="quant_backtest_orders")
    op.drop_index("idx_quant_backtest_orders_backtest_created", table_name="quant_backtest_orders")

    # ### 删除 quant_backtest_positions 表的索引 ###
    op.drop_index("idx_quant_backtest_positions_backtest", table_name="quant_backtest_positions")
    op.drop_index("idx_quant_backtest_positions_stock", table_name="quant_backtest_positions")
