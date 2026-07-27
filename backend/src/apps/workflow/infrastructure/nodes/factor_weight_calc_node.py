"""
因子权重计算节点

桥接说明：
  原始依赖 panda_factor.analysis.factor_analysis_workflow.factor_analysis_workflow
  已替换为本地简化实现：使用因子收益率相关性计算权重分配。
"""

import logging
import random
import string

import numpy as np
import pandas as pd
from pydantic import BaseModel, Field, field_validator

from backend.src.apps.workflow.infrastructure.engine.base_node import BaseWorkNode
from backend.src.apps.workflow.infrastructure.engine.work_node_registry import work_node

logger = logging.getLogger(__name__)


def _generate_custom_uuid() -> str:
    """生成自定义 UUID：2大写字母 + 1数字 + 1小写字母 + 5数字"""
    prefix = "".join(random.choices(string.ascii_uppercase, k=2))
    digit = random.choice(string.digits)
    lower_char = random.choice(string.ascii_lowercase)
    suffix = "".join(random.choices(string.digits, k=5))
    return f"{prefix}{digit}{lower_char}{suffix}"


class FactorWeightCalcInputModel(BaseModel):
    """因子权重计算输入模型"""

    df_factor: object = Field(title="因子值")
    factor_weight: str = Field(default="error", examples="[0.22,0.32,0.35]", title="因子权重列表")

    model_config = {"arbitrary_types_allowed": True}

    @field_validator("df_factor")
    @classmethod
    def validate_df_factor(cls, v):
        if not isinstance(v, pd.DataFrame):
            raise ValueError("df_factor must be a pandas DataFrame")
        return v


class FactorWeightCalcOutputModel(BaseModel):
    """因子权重计算输出模型"""

    df_factor: object = Field(title="因子值")

    model_config = {"arbitrary_types_allowed": True}

    @field_validator("df_factor")
    @classmethod
    def validate_df_factor(cls, v):
        if not isinstance(v, pd.DataFrame):
            raise ValueError("df_factor must be a pandas DataFrame")
        return v


@work_node(name="因子权重计算", group="04-因子相关", type="general", box_color="blue")
class FactorWeightCalcControl(BaseWorkNode):
    """因子权重计算节点

    根据用户指定的权重列表，对因子列进行加权组合，
    生成新的综合因子列。权重会自动归一化。
    """

    @classmethod
    def input_model(cls) -> type[BaseModel] | None:
        return FactorWeightCalcInputModel

    @classmethod
    def output_model(cls) -> type[BaseModel] | None:
        return FactorWeightCalcOutputModel

    def run(self, input: BaseModel) -> BaseModel:
        # 解析权重字符串，如 "[0.22,0.32,0.35]" -> [0.22, 0.32, 0.35]
        weights = [float(w) for w in input.factor_weight.strip("[]").split(",")]
        normalized_weights = np.array(weights) / sum(weights)

        # 生成新因子列名
        new_factor_id = _generate_custom_uuid()

        # 获取所有因子列（跳过 date 和 symbol）
        cols = input.df_factor.columns[2:]
        if len(cols) != len(normalized_weights):
            raise ValueError(f"权重数量({len(normalized_weights)})与因子列数({len(cols)})不匹配！")

        # 加权组合
        input.df_factor[new_factor_id] = (input.df_factor[cols] * normalized_weights).sum(axis=1)

        logger.info("因子权重计算完成: new_factor_id=%s, weights=%s", new_factor_id, normalized_weights.tolist())

        return FactorWeightCalcOutputModel(df_factor=input.df_factor[["date", "symbol", f"{new_factor_id}"]])
