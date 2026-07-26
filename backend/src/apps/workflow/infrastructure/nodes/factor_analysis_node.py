"""
因子分析节点

调用 factor_engine.analysis.FactorAnalyzer 执行完整因子分析:
IC分析 + 分组回测 + 多空组合 + IC衰减 + IC自相关 + 图表数据

输入 df_factor 需包含: date, symbol, {因子列}, {N}day_return 收益率列
输出 analysis_result 包含完整的 IC/分组/图表数据 (JSON 可序列化)

DDD 编排豁免：workflow 节点作为跨域编排层，直接导入 strategies/infrastructure
是合理的编排模式，不视为 DDD 分层违规。
"""

import json
import logging

import pandas as pd
from pydantic import BaseModel, Field, field_validator

from backend.src.apps.strategies.infrastructure.factor_engine.analysis import FactorAnalyzer
from backend.src.apps.workflow.infrastructure.nodes._factor_utils import detect_factor_cols
from backend.src.apps.workflow.infrastructure.engine.base_node import BaseWorkNode
from backend.src.apps.workflow.infrastructure.engine.ui_control import ui
from backend.src.apps.workflow.infrastructure.engine.work_node_registry import work_node

logger = logging.getLogger(__name__)


@ui(
    df_factor={"input_type": "None"},
    adjustment_cycle={
        "input_type": "combobox",
        "options": ["1", "3", "5", "10", "20", "30"],
        "placeholder": "请输入调仓周期",
        "allow_link": False,
    },
    group_number={
        "input_type": "combobox",
        "options": [str(i) for i in range(2, 21)],
        "placeholder": "请输入因子分组数量",
        "allow_link": False,
    },
    factor_direction={
        "input_type": "combobox",
        "options": ["0", "1"],
        "placeholder": "请输入因子方向(0:正向，1:负向)",
        "allow_link": False,
    },
    preprocess_outlier={
        "input_type": "combobox",
        "options": ["3std", "mad", "none"],
        "placeholder": "去极值方法",
        "allow_link": False,
    },
    preprocess_standardize={
        "input_type": "combobox",
        "options": ["zscore", "none"],
        "placeholder": "标准化方法",
        "allow_link": False,
    },
)
class FactorAnalysisInputModel(BaseModel):
    df_factor: object = Field(title="因子值")
    adjustment_cycle: str = Field(default="1", title="调仓周期")
    group_number: str = Field(default="5", title="分组数量")
    factor_direction: str = Field(default="0", title="因子方向(0:正向，1:负向)")
    preprocess_outlier: str = Field(default="3std", title="去极值方法")
    preprocess_standardize: str = Field(default="zscore", title="标准化方法")

    model_config = {"arbitrary_types_allowed": True}

    @field_validator("df_factor")
    @classmethod
    def validate_df_factor(cls, v):
        if not isinstance(v, pd.DataFrame):
            raise ValueError("df_factor must be a pandas DataFrame")
        return v


class FactorAnalysisOutputModel(BaseModel):
    analysis_result: str = Field(default="{}", title="分析结果(JSON)")
    ic_mean: str = Field(default="0", title="IC均值")
    rank_ic: str = Field(default="0", title="Rank IC")
    ic_ir: str = Field(default="0", title="ICIR")
    group_stats: str = Field(default="[]", title="分组统计")


@work_node(name="因子分析", group="04-因子相关", type="general", box_color="blue")
class FactorAnalysisControl(BaseWorkNode):
    """因子分析节点 — 调用 FactorAnalyzer 执行完整因子分析"""

    @classmethod
    def input_model(cls) -> type[BaseModel] | None:
        return FactorAnalysisInputModel

    @classmethod
    def output_model(cls) -> type[BaseModel] | None:
        return FactorAnalysisOutputModel

    def run(self, input: FactorAnalysisInputModel) -> FactorAnalysisOutputModel:
        df = input.df_factor
        period = int(input.adjustment_cycle)
        group_cnt = int(input.group_number)
        direction = int(input.factor_direction)

        # 自动检测因子列
        factor_cols = detect_factor_cols(df)
        if not factor_cols:
            logger.warning("因子分析: 没有找到数值型因子列")
            return FactorAnalysisOutputModel()

        factor_name = factor_cols[0]

        # 检查收益率列
        return_col = f"{period}day_return"
        if return_col not in df.columns:
            # 尝试生成未来收益率
            if "1day_return" in df.columns:
                return_col = "1day_return"
            else:
                logger.warning(f"因子分析: 缺少 {return_col} 收益率列")
                return FactorAnalysisOutputModel()

        # 执行分析
        analyzer = FactorAnalyzer(
            factor_name=factor_name,
            group_cnt=group_cnt,
            period=period,
            predict_direction=direction,
            preprocess_outlier=input.preprocess_outlier,
            preprocess_standardize=input.preprocess_standardize,
        )

        result = analyzer.run(df, return_col=return_col)

        if not result:
            return FactorAnalysisOutputModel()

        # 提取关键指标到顶层字段
        ic_summary = result.get("ic_summary", {})

        # 序列化完整结果 (确保 JSON 可序列化)
        try:
            result_json = json.dumps(result, ensure_ascii=False, default=str)
        except (TypeError, ValueError):
            result_json = "{}"

        try:
            group_stats_json = json.dumps(result.get("group_stats", []), ensure_ascii=False, default=str)
        except (TypeError, ValueError):
            group_stats_json = "[]"

        logger.info(
            "因子分析完成: factor=%s, IC_mean=%s, Rank_IC=%s, period=%d, groups=%d",
            factor_name,
            ic_summary.get("IC_mean"),
            ic_summary.get("Rank_IC"),
            period,
            group_cnt,
        )

        return FactorAnalysisOutputModel(
            analysis_result=result_json,
            ic_mean=str(ic_summary.get("IC_mean", 0)),
            rank_ic=str(ic_summary.get("Rank_IC", 0)),
            ic_ir=str(ic_summary.get("IC_IR", 0)),
            group_stats=group_stats_json,
        )
