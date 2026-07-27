"""
策略回测结果节点

桥接说明：
  原始依赖 tornado.process.task_id 和 panda_factor.analysis.factor_analysis_workflow
  已移除 tornado 依赖，移除未使用的 factor_analysis_workflow 导入。
  此节点仅传递 task_id，不执行实际分析。
"""

import logging

from pydantic import BaseModel, Field

from backend.src.apps.workflow.infrastructure.engine.base_node import BaseWorkNode
from backend.src.apps.workflow.infrastructure.engine.ui_control import ui
from backend.src.apps.workflow.infrastructure.engine.work_node_registry import work_node

logger = logging.getLogger(__name__)


@ui(
    task_id={"input_type": "None"},
)
class BackTestResultInputModel(BaseModel):
    task_id: str = Field(default="error", title="回测任务")


class BackTestResultOutputModel(BaseModel):
    task_id: str = Field(default="error", title="图表绘制")


@work_node(name="策略回测结果", group="05-回测相关", type="backtest_result", box_color="purple")
class BackTestResultControl(BaseWorkNode):
    """策略回测结果节点，接收回测任务ID并传递"""

    @classmethod
    def input_model(cls) -> type[BaseModel] | None:
        return BackTestResultInputModel

    @classmethod
    def output_model(cls) -> type[BaseModel] | None:
        return BackTestResultOutputModel

    def run(self, input: BaseModel) -> BaseModel:
        return BackTestResultOutputModel(task_id=str(input.task_id))
