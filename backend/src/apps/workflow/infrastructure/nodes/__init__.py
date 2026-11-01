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
``GET /api/workflow/nodes`` 返回 ``data: []``（HTTP 200，故契约测试仍判绿）。
本文件即为该断裂的修复点。

容错策略（有意为之，权衡见 ADR-055 Consequences）
------------------------------------------------
- 单个节点模块 import 失败分两类：
  * **缺可选重依赖**（lightgbm_node / mtl_factor_build_node / mtl_nn_node 缺
    torch/lightgbm）→ 环境差异，记入 ``MISSING_OPTIONAL_NODES`` 并打 **WARNING**
    + 安装提示，不打 traceback。这类节点在画布中不会出现，但属预期内行为。
  * **其余异常**（语法/API 变更等真实代码问题）→ 记入 ``FAILED_NODE_MODULES``
    并打 **ERROR** + traceback，确保不被缺依赖的噪音淹没。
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

# 因**缺第三方重依赖**而失败的模块：模块名 → 异常摘要。
#
# 为什么单独记一份：缺 torch/lightgbm 属于**环境差异**而非代码缺陷。这类节点在本机未装
# ML 运行时时应「优雅缺席」，不该每次启动都喷 ERROR + 完整 traceback —— 真正在装配期
# 出错的模块（语法/API 变更）会被淹没在同一批 ERROR 里，运维无法分辨。
# 与 BUILTIN_NODE_MODULES 的差集才是真正需要告警的部分。
MISSING_OPTIONAL_NODES: dict[str, str] = {}

# 依赖缺失时降级为 WARNING 的节点（这些节点的第三方依赖不在本项目 requirements 里）。
# 覆盖本机实测会失败的 5 个 ML 节点：依赖 lightgbm / torch / tensorflow 等重运行时，
# 缺装属于「环境差异」而非代码缺陷，不应每次启动喷 ERROR + traceback。
OPTIONAL_DEPENDENCY_MODULES: frozenset[str] = frozenset(
    {
        "lightgbm_node",  # 依赖 lightgbm
        "mtl_factor_build_node",  # 依赖 lightgbm / torch
        "mtl_nn_node",  # 依赖 torch
        "ml_gru_node",  # 依赖 tensorflow
        "ml_lstm_node",  # 依赖 tensorflow
    }
)

_INSTALL_HINT: dict[str, str] = {
    "lightgbm_node": "pip install lightgbm",
    "mtl_factor_build_node": "pip install lightgbm torch",
    "mtl_nn_node": "pip install torch",
    "ml_gru_node": "pip install tensorflow",
    "ml_lstm_node": "pip install tensorflow",
}

# 判定为「依赖缺失」的异常类型（非这类异常说明是代码问题，仍按 ERROR 处理）
_MISSING_DEP_EXC = frozenset({"ModuleNotFoundError", "ImportError"})


def _register_builtin_nodes() -> None:
    """显式 import 全部内置节点模块，触发 @work_node 注册。"""
    for module_name in BUILTIN_NODE_MODULES:
        try:
            importlib.import_module(f"{__name__}.{module_name}")
        except Exception as exc:  # noqa: BLE001 - 单节点失败不应拖垮整个域
            FAILED_NODE_MODULES[module_name] = f"{type(exc).__name__}: {exc}"

            if type(exc).__name__ in _MISSING_DEP_EXC and module_name in OPTIONAL_DEPENDENCY_MODULES:
                # 缺可选依赖：环境差异，WARNING + 安装提示，不打 traceback
                MISSING_OPTIONAL_NODES[module_name] = f"{type(exc).__name__}: {exc}"
                hint = _INSTALL_HINT.get(module_name, "")
                logger.warning(
                    "[workflow.nodes] 节点 %s 因缺少可选依赖不可用（环境差异，非代码缺陷）。"
                    "该节点在画布中不会出现。如需启用请安装依赖：%s",
                    module_name,
                    hint,
                )
                continue

            # 其余异常视为真实装配错误：ERROR + traceback，确保不被噪音淹没
            logger.error(
                "[workflow.nodes] 节点模块 import 失败（该节点将不可用）: %s — %s",
                module_name,
                exc,
                exc_info=True,
            )


_register_builtin_nodes()

__all__ = ["BUILTIN_NODE_MODULES", "FAILED_NODE_MODULES", "MISSING_OPTIONAL_NODES"]
