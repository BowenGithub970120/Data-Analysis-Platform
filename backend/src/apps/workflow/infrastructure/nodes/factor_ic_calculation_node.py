"""
因子IC计算节点

调用 factor_engine.analysis 执行 IC 分析:
IC / Rank IC / ICIR / t-stat / p-value / P(IC>0.02) / P(IC<-0.02) / 单调性

输入 df_factor 需包含: date, symbol, {因子列}, {N}day_return 收益率列
输出 ic_summary 包含完整 IC 统计指标

DDD 编排豁免：workflow 节点作为跨域编排层，直接导入 strategies/infrastructure
是合理的编排模式，不视为 DDD 分层违规。
"""

import json
import logging

import pandas as pd
from pydantic import BaseModel, Field, field_validator

from backend.src.apps.strategies.infrastructure.factor_engine.analysis import (
    calc_ic_decay,
    calc_ic_series,
    calc_ic_summary,
    calc_pct_lag,
)
from backend.src.apps.workflow.infrastructure.engine.base_node import BaseWorkNode
from backend.src.apps.workflow.infrastructure.engine.ui_control import ui
from backend.src.apps.workflow.infrastructure.engine.work_node_registry import work_node
from backend.src.apps.workflow.infrastructure.nodes._factor_utils import detect_factor_cols

logger = logging.getLogger(__name__)


@ui(
    df_factor={"input_type": "None"},
    adjustment_cycle={
        "input_type": "combobox",
        "options": ["1", "3", "5", "10", "20", "30"],
        "placeholder": "请输入调仓周期",
        "allow_link": False,
    },
    factor_direction={
        "input_type": "combobox",
        "options": ["0", "1"],
        "placeholder": "请输入因子方向(0:正向，1:负向)",
        "allow_link": False,
    },
    run_ic_decay={
        "input_type": "combobox",
        "options": ["true", "false"],
        "placeholder": "是否计算IC衰减",
        "allow_link": False,
    },
)
class FactorICCalculationInputModel(BaseModel):
    df_factor: object = Field(title="因子值")
    adjustment_cycle: str = Field(default="1", title="调仓周期")
    factor_direction: str = Field(default="0", title="因子方向(0:正向，1:负向)")
    run_ic_decay: str = Field(default="true", title="是否计算IC衰减")

    model_config = {"arbitrary_types_allowed": True}

    @field_validator("df_factor")
    @classmethod
    def validate_df_factor(cls, v):
        if not isinstance(v, pd.DataFrame):
            raise ValueError("df_factor must be a pandas DataFrame")
        return v


class FactorICCalculationOutputModel(BaseModel):
    ic_summary: str = Field(default="{}", title="IC统计指标(JSON)")
    ic_mean: str = Field(default="0", title="IC均值")
    rank_ic: str = Field(default="0", title="Rank IC均值")
    ic_ir: str = Field(default="0", title="ICIR")
    t_stat: str = Field(default="0", title="t统计量")
    p_value: str = Field(default="0", title="p值")
    ic_decay: str = Field(default="null", title="IC衰减数据(JSON)")


@work_node(name="因子IC计算", group="04-因子相关", type="general", box_color="blue")
class FactorICCalculationControl(BaseWorkNode):
    """因子IC计算节点 — 调用 factor_engine 计算 IC 统计指标"""

    @classmethod
    def input_model(cls) -> type[BaseModel] | None:
        return FactorICCalculationInputModel

    @classmethod
    def output_model(cls) -> type[BaseModel] | None:
        return FactorICCalculationOutputModel

    def run(self, input: FactorICCalculationInputModel) -> FactorICCalculationOutputModel:
        df = input.df_factor.copy()
        period = int(input.adjustment_cycle)
        direction = int(input.factor_direction)

        # 自动检测因子列
        factor_cols = detect_factor_cols(df)
        if not factor_cols:
            logger.warning("因子IC计算: 没有找到数值型因子列")
            return FactorICCalculationOutputModel()

        factor_name = factor_cols[0]

        if direction == 1:
            df[factor_name] = -df[factor_name]

        # 检查收益率列
        return_col = f"{period}day_return"
        if return_col not in df.columns:
            if "1day_return" in df.columns:
                return_col = "1day_return"
            else:
                logger.warning(f"因子IC计算: 缺少 {return_col} 收益率列")
                return FactorICCalculationOutputModel()

        # 计算 IC 序列
        ic_df = calc_ic_series(df, factor_name, return_col)
        ic_summary = calc_ic_summary(ic_df, factor_name)

        # IC 衰减
        ic_decay_result = None
        if input.run_ic_decay == "true":
            max_lag_col = "returns_lag20"
            if max_lag_col not in df.columns:
                df = calc_pct_lag(df, return_col, max_lag=20)
            ic_decay_df = calc_ic_decay(df, factor_name, max_lag=20)
            if not ic_decay_df.empty:
                ic_decay_result = ic_decay_df.to_dict(orient="records")

        # 序列化
        try:
            ic_summary_json = json.dumps(ic_summary, ensure_ascii=False, default=str)
        except (TypeError, ValueError):
            ic_summary_json = "{}"

        try:
            ic_decay_json = json.dumps(ic_decay_result, ensure_ascii=False, default=str) if ic_decay_result else "null"
        except (TypeError, ValueError):
            ic_decay_json = "null"

        logger.info(
            "因子IC计算完成: factor=%s, IC_mean=%.4f, Rank_IC=%.4f, period=%d",
            factor_name,
            ic_summary.get("IC_mean", 0),
            ic_summary.get("Rank_IC", 0),
            period,
        )

        return FactorICCalculationOutputModel(
            ic_summary=ic_summary_json,
            ic_mean=str(ic_summary.get("IC_mean", 0)),
            rank_ic=str(ic_summary.get("Rank_IC", 0)),
            ic_ir=str(ic_summary.get("IC_IR", 0)),
            t_stat=str(ic_summary.get("t_stat", 0)),
            p_value=str(ic_summary.get("p_value", "")),
            ic_decay=ic_decay_json,
        )
