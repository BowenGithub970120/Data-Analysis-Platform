"""
因子集合器节点 - 将多个因子DataFrame合并到一个DataFrame中
"""

import logging

import pandas as pd
from pydantic import BaseModel, Field, field_validator

from backend.src.apps.workflow.infrastructure.engine.base_node import BaseWorkNode
from backend.src.apps.workflow.infrastructure.engine.ui_control import ui
from backend.src.apps.workflow.infrastructure.engine.work_node_registry import work_node

logger = logging.getLogger(__name__)


@ui(
    factor1={"input_type": "None"},
    factor2={"input_type": "None"},
    factor3={"input_type": "None"},
    factor4={"input_type": "None"},
    factor5={"input_type": "None"},
)
class FactorToGroupInputModel(BaseModel):
    factor1: object | None = Field(title="因子/因子组1", description="第一个因子DataFrame", default=None)
    factor2: object | None = Field(title="因子/因子组2", description="第二个因子DataFrame", default=None)
    factor3: object | None = Field(title="因子/因子组3", description="第三个因子DataFrame", default=None)
    factor4: object | None = Field(title="因子/因子组4", description="第四个因子DataFrame", default=None)
    factor5: object | None = Field(title="因子/因子组5", description="第五个因子DataFrame", default=None)

    model_config = {"arbitrary_types_allowed": True}


class FactorToGroupOutputModel(BaseModel):
    merged_factors: object = Field(title="因子组", description="合并后的DataFrame")

    model_config = {"arbitrary_types_allowed": True}

    @field_validator("merged_factors")
    @classmethod
    def validate_merged_factors(cls, v):
        if not isinstance(v, pd.DataFrame):
            raise ValueError("merged_factors must be a pandas DataFrame")
        return v


@work_node(name="因子集合器", group="04-因子相关", type="general", box_color="green")
class FactorToGroupControl(BaseWorkNode):
    """将多个因子DataFrame合并到一个DataFrame中"""

    @classmethod
    def input_model(cls) -> type[BaseModel] | None:
        return FactorToGroupInputModel

    @classmethod
    def output_model(cls) -> type[BaseModel] | None:
        return FactorToGroupOutputModel

    def run(self, input: BaseModel) -> BaseModel:
        try:
            factors = [
                f for f in [input.factor1, input.factor2, input.factor3, input.factor4, input.factor5] if f is not None
            ]

            if not factors:
                raise ValueError("至少需要一个因子或因子组 DataFrame")

            self.log_info(f"开始因子合并，共{len(factors)}个因子/因子组...")

            for i, df in enumerate(factors):
                if hasattr(df, "index") and hasattr(df.index, "names"):
                    index_info = df.index.names
                else:
                    index_info = "无索引信息"
                self.log_info(f"因子{i + 1}: 形状={df.shape}, 列={list(df.columns)}, 索引={index_info}")

            processed_factors = []
            factor_count = 1

            for df in factors:
                df_copy = df.copy()

                if isinstance(df_copy.index, pd.MultiIndex):
                    df_copy = df_copy.reset_index()

                if "date" not in df_copy.columns or "symbol" not in df_copy.columns:
                    raise ValueError(f"因子{factor_count}必须包含 date 和 symbol 列")

                factor_cols = [col for col in df_copy.columns if col not in ["date", "symbol"]]

                if len(factor_cols) < 1:
                    raise ValueError(f"因子{factor_count}应该至少包含一个因子列，当前有{len(factor_cols)}个")

                for col in factor_cols:
                    df_copy = df_copy.rename(columns={col: f"factor{factor_count}"})
                    df_copy["date"] = df_copy["date"].astype(str)
                    df_copy["symbol"] = df_copy["symbol"].astype(str)
                    self.log_info(
                        f"处理因子{factor_count}: 重命名'{col}' -> 'factor{factor_count}', 数据点数={len(df_copy)}"
                    )
                    factor_count += 1

                processed_factors.append(df_copy)

            merged_df = processed_factors[0]

            for i in range(1, len(processed_factors)):
                before_merge = len(merged_df)
                merged_df = pd.merge(merged_df, processed_factors[i], on=["date", "symbol"], how="outer")
                after_merge = len(merged_df)
                self.log_info(f"合并因子{i + 1}: 合并前{before_merge}行, 合并后{after_merge}行")

            merged_df = merged_df.sort_values(["date", "symbol"]).reset_index(drop=True)
            self.log_info(f"合并完成! 最终形状: {merged_df.shape}")

            unique_combinations = merged_df[["date", "symbol"]].drop_duplicates().shape[0]
            self.log_info(f"唯一的 (date, symbol) 组合数: {unique_combinations}")

            return FactorToGroupOutputModel(merged_factors=merged_df)

        except Exception as e:
            logger.error(f"因子合并失败: {str(e)}")
            raise ValueError(f"因子合并失败: {str(e)}") from None
