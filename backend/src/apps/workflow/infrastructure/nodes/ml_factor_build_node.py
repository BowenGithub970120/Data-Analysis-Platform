"""
ML因子构建节点

移植自 panda_plugins.internal.ml_factor_build_node.py
改动：
  - 装饰器注册：@work_node("ml_factor_build", ...)
  - 导入路径适配：backend.src.apps.workflow.infrastructure.engine.*
  - 去掉 get_factors/MacroFactor 依赖：从 input.data (DataFrame) 获取预测数据
  - 去掉 MTLNNModelWrapper/LSTMModelWrapper/GRUModelWrapper 依赖（未安装）
  - 保留 xgboost + lightgbm + sklearn 依赖
  - SVMModelWrapper 从 svm_node 导入
"""

import logging
from typing import Any

import numpy as np
import pandas as pd
from joblib import load as joblib_load
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from backend.src.apps.workflow.infrastructure.engine.base_node import BaseWorkNode
from backend.src.apps.workflow.infrastructure.engine.ui_control import ui
from backend.src.apps.workflow.infrastructure.engine.work_node_registry import work_node
from backend.src.apps.workflow.infrastructure.nodes._validators import validate_date_format, validate_date_range
from backend.src.apps.workflow.infrastructure.nodes.models.common_models import MLModel
from backend.src.apps.workflow.infrastructure.nodes.svm_node import SVMModelWrapper

logger = logging.getLogger(__name__)


@ui(
    data={"input_type": "None"},
)
class MLFactorBuildInputModel(BaseModel):
    """ML因子构建输入模型"""

    model: MLModel = Field(title="机器学习模型")
    data: pd.DataFrame = Field(
        default=None,
        title="预测数据",
        description="包含特征列和label列的DataFrame，由前序节点传入",
    )
    start_date: str = Field(default="20250101", title="开始时间")
    end_date: str = Field(default="20250301", title="结束时间")

    model_config = {"arbitrary_types_allowed": True}

    @field_validator("start_date", "end_date")
    @classmethod
    def _validate_date(cls, v):
        return validate_date_format(v)

    @model_validator(mode="after")
    def _validate_date_range(self):
        validate_date_range(self.start_date, self.end_date, max_years=3)
        return self


class MLFactorBuildOutputModel(BaseModel):
    """ML因子构建输出模型"""

    factor: Any = Field(default=None, title="因子值")

    model_config = ConfigDict(arbitrary_types_allowed=True)

    @field_validator("factor")
    def validate_factor(cls, v):
        if v is not None and not isinstance(v, pd.DataFrame):
            raise ValueError("factor must be a pandas DataFrame")
        return v


@work_node(
    name="ML因子构建",
    group="07-ML模型",
    type="general",
    box_color="blue",
)
class MLFactorBuildControl(BaseWorkNode):
    """ML因子构建节点

    加载训练好的 ML 模型，使用前序节点传入的预测数据进行因子预测。
    支持 xgboost、lightgbm、randomforest、svm 模型类型。
    """

    @classmethod
    def input_model(cls) -> type[BaseModel] | None:
        return MLFactorBuildInputModel

    @classmethod
    def output_model(cls) -> type[BaseModel] | None:
        return MLFactorBuildOutputModel

    def run(self, input: MLFactorBuildInputModel) -> MLFactorBuildOutputModel:
        """使用训练好的模型进行因子预测

        Args:
            input: MLFactorBuildInputModel，包含模型和数据

        Returns:
            MLFactorBuildOutputModel: 包含因子预测值
        """
        # 从前序节点获取 DataFrame
        df = input.data
        if not isinstance(df, pd.DataFrame):
            df = pd.DataFrame(df) if df is not None else None

        if df is None or df.empty:
            raise ValueError("预测数据不能为空，请确保前序节点已正确输出数据")

        self.log_info(f"模型类型: {input.model.model_type}")

        # 根据模型类型加载对应的模型
        model = self._load_model(input.model)
        self.log_info("模型加载完成")

        # 准备数据
        df = df.copy()

        # 获取特征列（除了label列之外的所有列）
        feature_cols = [col for col in df.columns if col != "label"]

        # 创建预测结果列
        df["value"] = np.nan

        # 使用前一天的数据预测当天的值
        X_pred = df[feature_cols].shift(1).iloc[1:]

        # 批量预测
        predictions = model.predict(X_pred)

        # 将预测结果填入对应日期
        df.iloc[1:, df.columns.get_loc("value")] = predictions

        self.log_info("预测计算完成")

        # 将多级索引转换为列并只保留需要的列
        if isinstance(df.index, pd.MultiIndex):
            df = df.reset_index()[["date", "symbol", "value"]]
        else:
            # 如果没有多级索引，保留已有列
            result_cols = [c for c in ["date", "symbol", "value"] if c in df.columns]
            df = df.reset_index()[result_cols] if result_cols else df[["value"]]

        return MLFactorBuildOutputModel(factor=df)

    @staticmethod
    def _load_model(model_info: MLModel):
        """根据模型类型加载模型

        Args:
            model_info: MLModel 包含模型路径和类型

        Returns:
            加载的模型对象
        """
        import lightgbm as lgb
        from xgboost import XGBRegressor

        if model_info.model_type == "xgboost":
            model = XGBRegressor()
            model.load_model(model_info.model_path)
            return model
        elif model_info.model_type == "lightgbm":
            model = lgb.Booster(model_file=model_info.model_path)
            return model
        elif model_info.model_type == "randomforest":
            model = joblib_load(model_info.model_path)
            return model
        elif model_info.model_type == "svm":
            model = SVMModelWrapper.load(model_info.model_path)
            return model
        else:
            raise ValueError(f"不支持的模型类型: {model_info.model_type}")
