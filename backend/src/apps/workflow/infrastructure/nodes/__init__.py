"""
backend.src.apps.workflow.infrastructure.nodes — 内置工作流节点
============================================================

包含所有内置工作流节点的实现。节点通过 @work_node 装饰器自动注册到 ALL_WORK_NODES。

装配契约（ADR-055）
------------------
**注册路径唯一**：本模块显式 import 全部节点模块，import 副作用触发 ``@work_node``
装饰器写入 ``ALL_WORK_NODES``。这是**唯一**的内置节点注册路径。

历史故障（2026-10-25 架构审计 v2 P0-1）：此前本包只有 docstring、无任何 import，
而 ``engine/node_loader.py`` 扫描的是早已不存在的 ``backend/modules/work_nodes``，
于是生产运行时 ``ALL_WORK_NODES`` 恒为空——41 个节点实现（≈4,780 行）全部不可达，
``GET /api/v1/workflow/nodes`` 返回 ``data: []``（HTTP 200，故契约测试仍判绿）。
本文件即为该断裂的修复点。

容错策略（有意为之，权衡见 ADR-055 Consequences）
------------------------------------------------
- 单个节点模块 import 失败（缺 lightgbm/torch 等重依赖）→ **记录并继续**，
  记入 ``FAILED_NODE_MODULES`` 并打 ERROR 日志（带 traceback）。
- 注册表整体为空 → 由 ``work_node_registry.ensure_nodes_registered()`` 在启动期
  **raise**（宁可启动失败，也不要让用户对着空画布发呆）。
- 注册表部分缺失 → 不 raise，但契约测试断言节点数下限（≥30），回归在测试期暴露。
"""

import importlib
import logging

logger = logging.getLogger(__name__)

# 内置节点模块清单（显式、确定性、可 grep）
BUILTIN_NODE_MODULES: tuple[str, ...] = (
    "backtest_future_node",
    "backtest_result_node",
    "backtest_stock_node",
    "code_node",
    "factor_analysis_chart_node",
    "factor_analysis_node",
    "factor_build_node",
    "factor_build_pro_node",
    "factor_correlation_calculation_node",
    "factor_correlation_chart_node",
    "factor_ic_calculation_node",
    "factor_preprocess_node",
    "factor_to_group_node",
    "factor_weight_adjust_node",
    "factor_weight_calc_node",
    "feature_engineering_build_node",
    "feature_engineering_node",
    "formula_node",
    "lightgbm_node",
    "merge_lists",
    "merge_to_list",
    "ml_factor_build_node",
    "ml_gru_node",
    "ml_lstm_node",
    "ml_multi_factor_build_node",
    "ml_xgboost_node",
    "mtl_factor_build_node",
    "mtl_nn_node",
    "multi_factor_merge_node",
    "pca_factor_node",
    "randomforest_node",
    "read_csv_node",
    "save_csv_node",
    "spearman_factor_node",
    "svm_node",
    "xgboost_reg_node",
)

# import 失败的模块：模块名 → 异常摘要（供启动日志与测试断言使用）
FAILED_NODE_MODULES: dict[str, str] = {}


def _register_builtin_nodes() -> None:
    """显式 import 全部内置节点模块，触发 @work_node 注册。"""
    for module_name in BUILTIN_NODE_MODULES:
        try:
            importlib.import_module(f"{__name__}.{module_name}")
        except Exception as exc:  # noqa: BLE001 - 单节点失败不应拖垮整个域
            FAILED_NODE_MODULES[module_name] = f"{type(exc).__name__}: {exc}"
            logger.error(
                "[workflow.nodes] 节点模块 import 失败（该节点将不可用）: %s — %s",
                module_name,
                exc,
                exc_info=True,
            )


_register_builtin_nodes()

__all__ = ["BUILTIN_NODE_MODULES", "FAILED_NODE_MODULES"]
