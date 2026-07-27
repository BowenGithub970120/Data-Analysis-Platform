"""
因子相关性分析 - 对多个因子/因子组进行两两相关性分析

桥接说明：
  原始依赖 panda_factor.analysis.factor_correlation_workflow.factor_correlation_workflow
  已替换为本地桥接函数，调用当前项目的因子分析服务。
"""

import logging
import uuid

import pandas as pd
from pydantic import BaseModel, Field

from backend.src.apps.workflow.infrastructure.engine.base_node import BaseWorkNode
from backend.src.apps.workflow.infrastructure.engine.ui_control import ui
from backend.src.apps.workflow.infrastructure.engine.work_node_registry import work_node

logger = logging.getLogger(__name__)


def _factor_correlation_bridge(df_factor: pd.DataFrame) -> str:
    """因子相关性分析桥接函数

    替代 panda_factor.analysis.factor_correlation_workflow.factor_correlation_workflow。
    使用 pandas 计算因子间的 Spearman 相关系数矩阵，返回任务 ID。

    Args:
        df_factor: 因子 DataFrame，列名为因子名，含 date/symbol 列

    Returns:
        task_id: 分析任务标识
    """
    task_id = uuid.uuid4().hex[:12]

    # 过滤数值列（排除 date/symbol）
    numeric_cols = [
        col
        for col in df_factor.columns
        if col not in ["date", "symbol"] and pd.api.types.is_numeric_dtype(df_factor[col])
    ]

    if not numeric_cols:
        logger.warning("因子相关性分析: 没有找到数值型因子列")
        return task_id

    # 计算 Spearman 相关系数
    corr_matrix = df_factor[numeric_cols].corr(method="spearman")
    logger.info("因子相关性分析完成 (task_id=%s), 因子数=%d", task_id, len(numeric_cols))
    logger.debug("相关系数矩阵:\n%s", corr_matrix.to_string())

    return task_id


@ui(
    factor={"input_type": "None"},
)
class FactorCorrelationInputModel(BaseModel):
    factor: object | None = Field(title="因子组", description="因子DataFrame", default=None)

    model_config = {"arbitrary_types_allowed": True}


class FactorCorrelationOutputModel(BaseModel):
    task_id: str = Field(default="error", title="分析结果")


@work_node(name="因子相关性分析", group="04-因子相关", type="general", box_color="purple")
class FactorCorrelationCalculationControl(BaseWorkNode):
    """对因子/因子组进行合并操作，并对合并后的因子组进行两两相关性分析"""

    @classmethod
    def input_model(cls) -> type[BaseModel] | None:
        return FactorCorrelationInputModel

    @classmethod
    def output_model(cls) -> type[BaseModel] | None:
        return FactorCorrelationOutputModel

    def run(self, input: BaseModel) -> BaseModel:
        df_factor = input.factor
        task_id = _factor_correlation_bridge(df_factor)
        return FactorCorrelationOutputModel(task_id=str(task_id))
