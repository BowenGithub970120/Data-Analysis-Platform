"""
特征工程构建节点

桥接说明：
  原始依赖 common.utils.index_calculate.get_factors
  已替换为本地桥接实现：从 input.data 获取因子 DataFrame。
"""

import logging

import pandas as pd
from pydantic import BaseModel, Field, field_validator, model_validator

from backend.src.apps.workflow.infrastructure.engine.base_node import BaseWorkNode
from backend.src.apps.workflow.infrastructure.engine.ui_control import ui
from backend.src.apps.workflow.infrastructure.engine.work_node_registry import work_node
from backend.src.apps.workflow.infrastructure.nodes._validators import validate_date_format, validate_date_range
from backend.src.apps.workflow.infrastructure.nodes.models.common_models import FeatureModel

logger = logging.getLogger(__name__)


def _get_factors_bridge(feature_model: FeatureModel, start_date: str, end_date: str) -> pd.DataFrame:
    """特征因子获取桥接函数

    替代 common.utils.index_calculate.get_factors。
    待接入当前项目的指标计算模块。

    Args:
        feature_model: 特征模型，包含 features 和 label 定义
        start_date: 开始日期
        end_date: 结束日期

    Returns:
        因子 DataFrame
    """
    logger.info(
        "特征因子桥接: features=%s, label=%s, start_date=%s, end_date=%s",
        feature_model.features,
        feature_model.label,
        start_date,
        end_date,
    )
    logger.warning("特征因子桥接: get_factors 尚未接入，返回空 DataFrame")
    return pd.DataFrame()


@ui(
    start_date={"input_type": "date_picker"},
    end_date={"input_type": "date_picker"},
)
class FeatureInputBuildModel(BaseModel):
    """特征工程构建输入模型"""

    formulas: str = Field(default="", title="特征")
    label: str = Field(default="", title="标签")
    start_date: str = Field(default="20250101", title="开始时间")
    end_date: str = Field(default="20250301", title="结束时间")

    @field_validator("start_date", "end_date")
    @classmethod
    def _validate_date(cls, v):
        return validate_date_format(v)

    @model_validator(mode="after")
    def _validate_date_range(self):
        validate_date_range(self.start_date, self.end_date, max_years=3)
        return self


class FeatureOutputBuildModel(BaseModel):
    """特征工程构建输出模型"""

    factor: pd.DataFrame = Field(..., title="特征值")
    feature_model: FeatureModel = Field(default="", title="特征工程")

    model_config = {"arbitrary_types_allowed": True}


@work_node(name="特征工程构建", group="02-特征工程", type="general", box_color="brown")
class FeatureEngineeringBuildNode(BaseWorkNode):
    """特征工程构建节点

    根据用户指定的特征公式和标签定义，
    构建特征工程模型并生成特征因子数据。
    """

    @classmethod
    def input_model(cls) -> type[BaseModel] | None:
        return FeatureInputBuildModel

    @classmethod
    def output_model(cls) -> type[BaseModel] | None:
        return FeatureOutputBuildModel

    def run(self, input: BaseModel) -> type[BaseModel] | None:
        # 构建特征模型
        feature_model = FeatureModel(features=input.formulas, label=input.label)

        # 获取因子数据
        factor = _get_factors_bridge(feature_model, input.start_date, input.end_date)

        logger.info(
            "特征工程构建完成: features=%s, label=%s",
            feature_model.features,
            feature_model.label,
        )

        return FeatureOutputBuildModel(factor=factor, feature_model=feature_model)
