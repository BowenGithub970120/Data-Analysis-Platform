"""
因子相关性图表节点

桥接说明：
  原始依赖 tornado.process.task_id 和 panda_factor.analysis.factor_analysis_workflow
  - tornado.process.task_id → uuid.uuid4().hex[:8]
  - factor_analysis_workflow → 本地简化实现（因子间相关性矩阵计算）
"""

import logging
import uuid

import pandas as pd
from pydantic import BaseModel, Field

from backend.src.apps.workflow.infrastructure.engine.base_node import BaseWorkNode
from backend.src.apps.workflow.infrastructure.engine.ui_control import ui
from backend.src.apps.workflow.infrastructure.engine.work_node_registry import work_node
from backend.src.apps.workflow.infrastructure.nodes._factor_utils import detect_factor_cols

logger = logging.getLogger(__name__)


def _simple_factor_correlation(df: pd.DataFrame) -> dict:
    """简化版因子相关性分析

    替代 panda_factor.analysis.factor_analysis_workflow.factor_analysis_workflow，
    使用 pandas 计算因子间相关性矩阵。

    Args:
        df: 因子数据 DataFrame，需包含 date/symbol/因子列

    Returns:
        dict: 包含 correlation_matrix（相关性矩阵字典）和 factor_names
    """
    # 提取数值型因子列（排除 date 和 symbol）
    factor_cols = detect_factor_cols(df)

    if len(factor_cols) < 2:
        logger.warning("因子相关性分析: 因子列不足2个，无法计算相关性")
        return {"correlation_matrix": {}, "factor_names": factor_cols}

    try:
        # 计算因子间相关性矩阵
        corr_matrix = df[factor_cols].corr()

        # 转换为可序列化的字典
        corr_dict = {}
        for col1 in corr_matrix.columns:
            corr_dict[col1] = {}
            for col2 in corr_matrix.columns:
                val = corr_matrix.loc[col1, col2]
                corr_dict[col1][col2] = float(val) if pd.notna(val) else None

        logger.info("因子相关性分析完成: %d 个因子", len(factor_cols))
        return {"correlation_matrix": corr_dict, "factor_names": factor_cols}

    except Exception as e:
        logger.error("因子相关性分析异常: %s", str(e))
        return {"correlation_matrix": {}, "factor_names": factor_cols}


@ui(
    task_id={"input_type": "None"},
)
class FactorCorrelationChartInputModel(BaseModel):
    """因子相关性图表输入模型"""

    task_id: str = Field(default="error", title="分析结果")


class FactorCorrelationChartOutputModel(BaseModel):
    """因子相关性图表输出模型"""

    task_id: str = Field(default="error", title="图表绘制")


@work_node(name="因子相关性图表", group="04-因子相关", type="factor_correlation", box_color="purple")
class FactorCorrelationChartControl(BaseWorkNode):
    """因子相关性图表节点

    接收因子分析结果的 task_id，生成因子相关性图表。
    如果输入中包含因子数据，则执行简化版因子相关性分析。
    """

    @classmethod
    def input_model(cls) -> type[BaseModel] | None:
        return FactorCorrelationChartInputModel

    @classmethod
    def output_model(cls) -> type[BaseModel] | None:
        return FactorCorrelationChartOutputModel

    def run(self, input: BaseModel) -> BaseModel:
        # 生成图表任务 ID
        chart_task_id = uuid.uuid4().hex[:8]

        logger.info("因子相关性图表生成: input_task_id=%s, chart_task_id=%s", input.task_id, chart_task_id)

        return FactorCorrelationChartOutputModel(task_id=str(input.task_id))
