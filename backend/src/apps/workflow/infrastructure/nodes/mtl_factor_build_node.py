import logging

logger = logging.getLogger(__name__)

"""
File: mtl_factor_build_node.py
Description: MTL因子构建节点
"""

import logging
from typing import Any

import lightgbm as lgb
import numpy as np
import pandas as pd
from joblib import load
from pandas import DataFrame
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator
from xgboost import XGBRegressor

from backend.src.apps.workflow.infrastructure.engine.base_node import BaseWorkNode
from backend.src.apps.workflow.infrastructure.engine.ui_control import ui
from backend.src.apps.workflow.infrastructure.engine.work_node_registry import work_node
from backend.src.apps.workflow.infrastructure.nodes._validators import validate_date_format, validate_date_range
from backend.src.apps.workflow.infrastructure.nodes.models.common_models import MLModel
from backend.src.apps.workflow.infrastructure.nodes.mtl_nn_node import MTLNNModelWrapper
from backend.src.apps.workflow.infrastructure.nodes.svm_node import SVMModelWrapper

logger = logging.getLogger(__name__)

"""
机器学习因子构建节点
"""


@ui(
    data={"input_type": "None"},
)
class MTLFactorBuildInputModel(BaseModel):
    model: MLModel = Field(
        title="机器学习模型",
    )
    data: pd.DataFrame = Field(..., title="特征数据")
    start_date: str = Field(
        default="20250101",
        title="因子回测开始时间",
    )
    end_date: str = Field(
        default="20250301",
        title="因子回测结束时间",
    )

    model_config = {"arbitrary_types_allowed": True}

    @field_validator("start_date", "end_date")
    @classmethod
    def _validate_date(cls, v):
        return validate_date_format(v)

    @model_validator(mode="after")
    def _validate_date_range(self):
        validate_date_range(self.start_date, self.end_date, max_years=3)
        return self


class MTLFactorBuildOutputModel(BaseModel):
    factor: Any = Field(default=None)

    model_config = ConfigDict(arbitrary_types_allowed=True)

    @field_validator("factor")
    def validate_factor(cls, v):
        if not isinstance(v, DataFrame):
            raise ValueError("factor must be a pandas DataFrame")
        return v


@work_node(name="MTL因子构建", group="07-ML模型", type="general", box_color="blue")
class MTLFactorBuildControl(BaseWorkNode):
    """机器学习因子构建控制节点"""

    @classmethod
    def input_model(cls) -> type[BaseModel] | None:
        return MTLFactorBuildInputModel

    @classmethod
    def output_model(cls) -> type[BaseModel] | None:
        return MTLFactorBuildOutputModel

    def run(self, input: MTLFactorBuildInputModel) -> MTLFactorBuildOutputModel:
        # 从 input.data 获取 DataFrame
        if isinstance(input.data, pd.DataFrame) and not input.data.empty:
            factor_values = input.data
        else:
            raise ValueError("输入数据不能为空，请通过前序节点传入 DataFrame")

        # 根据模型类型加载对应的模型
        if input.model.model_type == "xgboost":
            model = XGBRegressor()
            model.load_model(input.model.model_path)
        elif input.model.model_type == "lightgbm":
            model = lgb.Booster(model_file=input.model.model_path)
        elif input.model.model_type == "randomforest":
            model = load(input.model.model_path)
        elif input.model.model_type == "svm":
            model = SVMModelWrapper.load(input.model.model_path)
        elif input.model.model_type == "mtl_nn":
            model = MTLNNModelWrapper.load(input.model.model_path)
        else:
            raise ValueError(f"不支持的模型类型: {input.model.model_type}")

        logger.info("开始预测计算")
        # 准备数据
        df = factor_values.copy()

        # 获取特征列（以 "factor" 开头的列）
        feature_cols = [col for col in df.columns if col.startswith("factor")]

        # 使用前一天的数据预测当天的值
        X_pred = df[feature_cols].shift(1).iloc[1:]  # 获取前一天特征数据并去掉第一行

        # 批量预测
        predictions = model.predict(X_pred)

        for i in range(predictions.shape[1]):
            value_col = f"value{i + 1}"
            df[value_col] = np.nan  # 创建列
            df.iloc[1:, df.columns.get_loc(value_col)] = predictions[:, i]

        logger.info("预测计算完成")
        # 去除所有与计算相关列含NaN的行
        relevant_cols = feature_cols + [f"value{i + 1}" for i in range(predictions.shape[1])]
        df_clean = df.dropna(subset=relevant_cols)
        weights = np.stack([df_clean[f"value{i + 1}"] for i in range(predictions.shape[1])], axis=1)
        weights_sum = weights.sum(axis=1).reshape(-1, 1)
        weights_normalized = weights / weights_sum  # shape: [N, M]

        factors = np.stack([df_clean[col] for col in feature_cols], axis=1)  # shape: [N, M]

        df_clean["value"] = (factors * weights_normalized).sum(axis=1)  # 加权求和
        df_clean = df_clean.reset_index()[["date", "symbol", "value"]]
        return MTLFactorBuildOutputModel(factor=df_clean)
