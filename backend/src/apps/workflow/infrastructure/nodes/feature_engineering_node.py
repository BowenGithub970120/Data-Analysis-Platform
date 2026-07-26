"""
特征工程节点

桥接说明：
  原始依赖 panda_plugins.internal.models.common_models.FeatureModel
  已替换为 backend.src.apps.workflow.infrastructure.nodes.models.common_models.FeatureModel

  此节点仅构建 FeatureModel 数据结构，不执行指标计算。
  指标计算桥接待接入当前项目的指标计算模块。
"""

from pydantic import BaseModel, Field

from backend.src.apps.workflow.infrastructure.nodes.models.common_models import FeatureModel
from backend.src.apps.workflow.infrastructure.engine.base_node import BaseWorkNode
from backend.src.apps.workflow.infrastructure.engine.ui_control import ui
from backend.src.apps.workflow.infrastructure.engine.work_node_registry import work_node


@ui(
    label={
        "input_type": "text_field",
        "placeholder": "Please enter label",
        "allow_link": False,
    }
)
class FeatureInputModel(BaseModel):
    formulas: str = Field(default="", title="特征公式")
    label: str = Field(default="", title="标签公式")


class FeatureOutputModel(BaseModel):
    feature_model: FeatureModel = Field(default="", title="特征工程")


@work_node(name="特征工程构建（旧）", group="02-特征工程", type="general", box_color="brown")
class FeatureEngineeringNode(BaseWorkNode):
    @classmethod
    def input_model(cls) -> type[BaseModel] | None:
        return FeatureInputModel

    @classmethod
    def output_model(cls) -> type[BaseModel] | None:
        return FeatureOutputModel

    def run(self, input: BaseModel) -> type[BaseModel] | None:
        feature_model = FeatureModel(features=input.formulas, label=input.label)
        return FeatureOutputModel(feature_model=feature_model)
