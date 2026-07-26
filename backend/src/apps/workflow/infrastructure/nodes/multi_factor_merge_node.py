"""
多因子合并节点 - 将5个因子DataFrame根据symbol和date对齐合并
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
class MultiFactorMergeInputModel(BaseModel):
    factor1: object | None = Field(title="因子1", description="第一个因子DataFrame", default=None)
    factor2: object | None = Field(title="因子2", description="第二个因子DataFrame", default=None)
    factor3: object | None = Field(title="因子3", description="第三个因子DataFrame", default=None)
    factor4: object | None = Field(title="因子4", description="第四个因子DataFrame", default=None)
    factor5: object | None = Field(title="因子5", description="第五个因子DataFrame", default=None)

    model_config = {"arbitrary_types_allowed": True}


class MultiFactorMergeOutputModel(BaseModel):
    merged_factors: object = Field(title="因子值", description="包含平均因子值的合并DataFrame")

    model_config = {"arbitrary_types_allowed": True}

    @field_validator("merged_factors")
    @classmethod
    def validate_merged_factors(cls, v):
        if not isinstance(v, pd.DataFrame):
            raise ValueError("merged_factors must be a pandas DataFrame")
        return v


@work_node(name="多因子合并(5-1)", group="04-因子相关", type="general", box_color="green")
class MultiFactorMergeControl(BaseWorkNode):
    """多因子合并节点

    接收5个因子DataFrame，根据date和symbol对齐合并，计算所有因子的平均值作为合成因子。
    输出列名为: date, symbol, factor_value
    """

    @classmethod
    def input_model(cls) -> type[BaseModel] | None:
        return MultiFactorMergeInputModel

    @classmethod
    def output_model(cls) -> type[BaseModel] | None:
        return MultiFactorMergeOutputModel

    def run(self, input: BaseModel) -> BaseModel:
        try:
            factors = [
                f for f in [input.factor1, input.factor2, input.factor3, input.factor4, input.factor5] if f is not None
            ]
            if not factors:
                raise ValueError("至少需要一个因子DataFrame")

            factor_names = [f"factor{i + 1}" for i in range(len(factors))]

            self.log_info(f"开始多因子合并，共{len(factors)}个因子...")

            for i, df in enumerate(factors):
                if hasattr(df, "index") and hasattr(df.index, "names"):
                    index_info = df.index.names
                else:
                    index_info = "无索引信息"
                self.log_info(f"因子{i + 1}: 形状={df.shape}, 列={list(df.columns)}, 索引={index_info}")

            processed_factors = []

            for i, (df, new_name) in enumerate(zip(factors, factor_names, strict=False)):
                df_copy = df.copy()

                if isinstance(df_copy.index, pd.MultiIndex):
                    df_copy = df_copy.reset_index()

                if "date" not in df_copy.columns or "symbol" not in df_copy.columns:
                    raise ValueError(f"因子{i + 1}必须包含date和symbol列")

                factor_cols = [col for col in df_copy.columns if col not in ["date", "symbol"]]
                if len(factor_cols) != 1:
                    raise ValueError(f"因子{i + 1}应该只包含一个因子列，当前有{len(factor_cols)}个")

                factor_col = factor_cols[0]

                df_copy = df_copy.rename(columns={factor_col: new_name})
                df_copy["date"] = df_copy["date"].astype(str)
                df_copy["symbol"] = df_copy["symbol"].astype(str)
                df_copy = df_copy[["date", "symbol", new_name]]

                processed_factors.append(df_copy)
                self.log_info(f"处理因子{i + 1}: 重命名'{factor_col}' -> '{new_name}', 数据点数={len(df_copy)}")

            merged_df = processed_factors[0]

            for i in range(1, len(processed_factors)):
                before_merge = len(merged_df)
                merged_df = pd.merge(merged_df, processed_factors[i], on=["date", "symbol"], how="outer")
                after_merge = len(merged_df)
                self.log_info(f"合并因子{i + 1}: 合并前{before_merge}行, 合并后{after_merge}行")

            merged_df = merged_df.sort_values(["date", "symbol"]).reset_index(drop=True)

            missing_stats = {}
            actual_factor_cols = [col for col in merged_df.columns if col.startswith("factor")]
            for col in actual_factor_cols:
                missing_count = int(merged_df[col].isna().sum())
                missing_rate = float(missing_count / len(merged_df) * 100)
                missing_stats[col] = f"{missing_count}个 ({missing_rate:.1f}%)"

            self.log_info("合并前缺失值统计:")
            for col, stat in missing_stats.items():
                self.log_info(f"  {col}: {stat}")

            merged_df["factor_value"] = merged_df[actual_factor_cols].mean(axis=1, skipna=True)

            final_df = merged_df[["date", "symbol", "factor_value"]].copy()

            total_valid = int(final_df["factor_value"].notna().sum())
            total_invalid = int(final_df["factor_value"].isna().sum())

            self.log_info(f"合并完成! 最终形状: {final_df.shape}")
            self.log_info(f"有效因子值: {total_valid}个, 无效因子值: {total_invalid}个")

            if total_valid > 0:
                min_val = float(final_df["factor_value"].min())
                max_val = float(final_df["factor_value"].max())
                self.log_info(f"因子值范围: [{min_val:.4f}, {max_val:.4f}]")
            else:
                logger.warning("所有因子值都为空，无法计算范围")

            unique_combinations = final_df[["date", "symbol"]].drop_duplicates().shape[0]
            self.log_info(f"唯一的(date, symbol)组合数: {unique_combinations}")

            return MultiFactorMergeOutputModel(merged_factors=final_df)

        except Exception as e:
            logger.error(f"多因子合并失败: {str(e)}")
            raise ValueError(f"多因子合并失败: {str(e)}") from None
