"""
ML多因子构建节点

移植自 panda_plugins.internal.ml_multi_factor_build_node.py
改动：
  - 装饰器注册：@work_node("ml_multi_factor_build", ...)
  - 导入路径适配：backend.src.apps.workflow.infrastructure.engine.*
  - 去掉 get_factors/MacroFactor 依赖：从 input.data (DataFrame) 获取预测数据
  - 去掉 MTLNNModelWrapper 依赖（未安装）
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
class MLMultiFactorBuildInputModel(BaseModel):
    """ML多因子构建输入模型"""

    model1: MLModel = Field(title="机器学习模型1")
    data1: pd.DataFrame = Field(
        default=None,
        title="模型1预测数据",
        description="模型1对应的预测数据DataFrame",
    )
    model2: MLModel | None = Field(title="机器学习模型2", default=None)
    data2: pd.DataFrame | None = Field(
        default=None,
        title="模型2预测数据",
        description="模型2对应的预测数据DataFrame",
    )
    model3: MLModel | None = Field(title="机器学习模型3", default=None)
    data3: pd.DataFrame | None = Field(
        default=None,
        title="模型3预测数据",
        description="模型3对应的预测数据DataFrame",
    )
    model4: MLModel | None = Field(title="机器学习模型4", default=None)
    data4: pd.DataFrame | None = Field(
        default=None,
        title="模型4预测数据",
        description="模型4对应的预测数据DataFrame",
    )
    model5: MLModel | None = Field(title="机器学习模型5", default=None)
    data5: pd.DataFrame | None = Field(
        default=None,
        title="模型5预测数据",
        description="模型5对应的预测数据DataFrame",
    )
    start_date: str = Field(default="20250101", title="因子回测开始时间")
    end_date: str = Field(default="20250301", title="因子回测结束时间")

    model_config = {"arbitrary_types_allowed": True}

    @field_validator("start_date", "end_date")
    @classmethod
    def _validate_date(cls, v):
        return validate_date_format(v)

    @model_validator(mode="after")
    def _validate_date_range(self):
        validate_date_range(self.start_date, self.end_date, max_years=3)
        return self


class MLMultiFactorBuildOutputModel(BaseModel):
    """ML多因子构建输出模型"""

    factor: Any = Field(default=None, title="复合因子值")

    model_config = ConfigDict(arbitrary_types_allowed=True)

    @field_validator("factor")
    def validate_factor(cls, v):
        if v is not None and not isinstance(v, pd.DataFrame):
            raise ValueError("factor must be a pandas DataFrame")
        return v


@work_node(
    name="ML多因子构建",
    group="07-ML模型",
    type="general",
    box_color="blue",
)
class MLMultiFactorBuildControl(BaseWorkNode):
    """ML多因子构建节点

    加载多个训练好的 ML 模型，对各自对应的预测数据分别进行因子预测，
    然后按加权方式合成复合因子。
    支持 xgboost、lightgbm、randomforest、svm 模型类型。
    """

    @classmethod
    def input_model(cls) -> type[BaseModel] | None:
        return MLMultiFactorBuildInputModel

    @classmethod
    def output_model(cls) -> type[BaseModel] | None:
        return MLMultiFactorBuildOutputModel

    def run(self, input: MLMultiFactorBuildInputModel) -> MLMultiFactorBuildOutputModel:
        """使用多个模型进行多因子预测和加权合成

        Args:
            input: MLMultiFactorBuildInputModel，包含多个模型和数据

        Returns:
            MLMultiFactorBuildOutputModel: 包含复合因子值
        """
        # 收集有效的模型-数据对
        model_data_pairs = []
        for i in range(1, 6):
            model = getattr(input, f"model{i}", None)
            data = getattr(input, f"data{i}", None)
            if model is not None and data is not None:
                df = data
                if not isinstance(df, pd.DataFrame):
                    df = pd.DataFrame(df)
                if not df.empty:
                    model_data_pairs.append((model, df))

        if not model_data_pairs:
            raise ValueError("至少需要提供一个有效的模型-数据对")

        res = pd.DataFrame()

        for i, (ml_model, df) in enumerate(model_data_pairs):
            # 加载模型
            model = self._load_model(ml_model)

            self.log_info(f"模型{i + 1}开始预测计算")

            # 获取特征列（除了label列之外的所有列）
            feature_cols = [col for col in df.columns if col != "label"]

            # 创建权重列
            df = df.copy()
            df[f"weight{i + 1}"] = np.nan

            # 使用前一天的数据预测当天的值
            X_pred = df[feature_cols].shift(1).iloc[1:]

            # 批量预测
            predictions = model.predict(X_pred)

            # 将预测结果填入对应日期
            df.iloc[1:, df.columns.get_loc(f"weight{i + 1}")] = predictions

            # 检查是否有 factor1 列（原逻辑兼容）
            if "factor1" in df.columns:
                df = df.rename(columns={"factor1": f"factor{i + 1}"})
            else:
                # 如果没有 factor 列，创建一个占位列
                df[f"factor{i + 1}"] = 1.0

            self.log_info(f"模型{i + 1}预测计算完成")

            # 将多级索引转换为列并只保留需要的列
            if isinstance(df.index, pd.MultiIndex):
                keep_cols = ["date", "symbol", f"weight{i + 1}", f"factor{i + 1}"]
                available_cols = [c for c in keep_cols if c in df.reset_index().columns]
                df_out = df.reset_index()[available_cols]
            else:
                keep_cols = [f"weight{i + 1}", f"factor{i + 1}"]
                df_out = df.reset_index()
                available_cols = [c for c in keep_cols if c in df_out.columns]
                if "date" in df_out.columns:
                    available_cols = ["date"] + available_cols
                if "symbol" in df_out.columns:
                    available_cols = ["symbol"] + [c for c in available_cols if c != "symbol"]
                    available_cols = ["date"] + [c for c in available_cols if c not in ("date",)]
                    available_cols.insert(0, "date") if "date" not in available_cols else None
                df_out = df_out[available_cols]

            if res.empty:
                res = df_out
            else:
                merge_cols = [c for c in ["date", "symbol"] if c in res.columns and c in df_out.columns]
                if merge_cols:
                    res = pd.merge(res, df_out, on=merge_cols, how="outer")
                else:
                    res = pd.concat([res, df_out], axis=1)

        # 计算加权因子值
        weight_cols = [col for col in res.columns if col.startswith("weight")]
        factor_cols = [col for col in res.columns if col.startswith("factor")]

        # 初始化values列为0
        res["values"] = 0

        # 计算每个因子与权重的乘积之和
        for w_col, f_col in zip(weight_cols, factor_cols, strict=False):
            res["values"] += res[w_col] * res[f_col]

        # 只保留需要的列
        keep_cols = [c for c in ["date", "symbol", "values"] if c in res.columns]
        res = res[keep_cols]

        return MLMultiFactorBuildOutputModel(factor=res)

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
