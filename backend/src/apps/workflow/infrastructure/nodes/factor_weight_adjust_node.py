"""
因子权重调整节点 - 对单个DataFrame中的因子值进行权重调整（归一化）
"""

import logging

import pandas as pd
from pydantic import BaseModel, Field, field_validator

from backend.src.apps.workflow.infrastructure.engine.base_node import BaseWorkNode
from backend.src.apps.workflow.infrastructure.engine.ui_control import ui
from backend.src.apps.workflow.infrastructure.engine.work_node_registry import work_node

logger = logging.getLogger(__name__)


@ui(
    df_factor={"input_type": "None"},
    weight={"input_type": "number"},
)
class FactorWeightAdjustInputModel(BaseModel):
    df_factor: object = Field(title="因子值", description="包含因子值的DataFrame，需要有date、symbol和因子列")
    weight: float = Field(default=1.0, title="权重", description="调整权重，可以是正数或负数", ge=-10.0, le=10.0)

    model_config = {"arbitrary_types_allowed": True}

    @field_validator("df_factor")
    @classmethod
    def validate_df_factor(cls, v):
        if not isinstance(v, pd.DataFrame):
            raise ValueError("df_factor must be a pandas DataFrame")
        required_columns = ["date", "symbol"]
        for col in required_columns:
            if col not in v.columns:
                raise ValueError(f"df_factor must contain column: {col}")
        factor_cols = [col for col in v.columns if col not in ["date", "symbol"]]
        if len(factor_cols) == 0:
            raise ValueError("df_factor must contain at least one factor column besides date and symbol")
        return v


class FactorWeightAdjustOutputModel(BaseModel):
    df_factor: object = Field(title="因子值", description="权重调整后的因子DataFrame")

    model_config = {"arbitrary_types_allowed": True}

    @field_validator("df_factor")
    @classmethod
    def validate_df_factor(cls, v):
        if not isinstance(v, pd.DataFrame):
            raise ValueError("df_factor must be a pandas DataFrame")
        return v


@work_node(name="因子权重调整（归一化）", group="04-因子相关", type="general", box_color="blue")
class FactorWeightAdjustControl(BaseWorkNode):
    """对输入的DataFrame中的因子列进行权重调整（Z-score归一化+权重）"""

    @classmethod
    def input_model(cls) -> type[BaseModel] | None:
        return FactorWeightAdjustInputModel

    @classmethod
    def output_model(cls) -> type[BaseModel] | None:
        return FactorWeightAdjustOutputModel

    def run(self, input: BaseModel) -> BaseModel:
        try:
            df_result = input.df_factor.copy()

            factor_columns = [col for col in df_result.columns if col not in ["date", "symbol"]]

            logger.info(f"对因子列进行归一化和权重调整: {factor_columns}, 权重: {input.weight}")

            numeric_factor_cols = [col for col in factor_columns if pd.api.types.is_numeric_dtype(df_result[col])]
            non_numeric_cols = [col for col in factor_columns if not pd.api.types.is_numeric_dtype(df_result[col])]

            if non_numeric_cols:
                logger.warning(f"以下列不是数值类型，跳过归一化和权重调整: {non_numeric_cols}")

            if numeric_factor_cols:
                original_stats = df_result[numeric_factor_cols].agg(["mean", "std"])
                factor_data = df_result[numeric_factor_cols]
                std_values = factor_data.std()

                valid_cols = std_values[std_values > 0].index.tolist()
                zero_std_cols = std_values[std_values == 0].index.tolist()

                if zero_std_cols:
                    logger.warning(f"以下列标准差为0，跳过归一化: {zero_std_cols}")

                if valid_cols:
                    df_result[valid_cols] = (
                        (factor_data[valid_cols] - factor_data[valid_cols].mean()) / factor_data[valid_cols].std()
                    ) * input.weight

                    logger.info(f"向量化归一化和权重调整完成，处理列: {valid_cols}")
                    for col in valid_cols:
                        logger.info(
                            f"列 {col} 原始统计: mean={original_stats.loc['mean', col]:.6f}, "
                            f"std={original_stats.loc['std', col]:.6f}"
                        )

                if zero_std_cols:
                    df_result[zero_std_cols] = df_result[zero_std_cols] * input.weight

            logger.info(f"归一化和权重调整完成，处理了 {len(factor_columns)} 个因子列")

            return FactorWeightAdjustOutputModel(df_factor=df_result)

        except Exception as e:
            logger.error(f"因子权重调整失败: {str(e)}")
            raise ValueError(f"因子权重调整失败: {str(e)}") from None
