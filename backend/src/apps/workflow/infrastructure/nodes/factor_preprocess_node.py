"""
因子预处理节点

调用 factor_engine.preprocess 执行因子预处理管线:
去极值 → 标准化 → 中性化

输入 df_factor 需包含: date, symbol, {因子列}
可选列: total_mv (市值中性化), industry (行业中性化)

DDD 编排豁免：workflow 节点作为跨域编排层，直接导入 strategies/infrastructure
是合理的编排模式，不视为 DDD 分层违规。
"""

import logging

import pandas as pd
from pydantic import BaseModel, Field, field_validator

from backend.src.apps.strategies.infrastructure.factor_engine.preprocess import quick_preprocess
from backend.src.apps.workflow.infrastructure.engine.base_node import BaseWorkNode
from backend.src.apps.workflow.infrastructure.engine.ui_control import ui
from backend.src.apps.workflow.infrastructure.engine.work_node_registry import work_node
from backend.src.apps.workflow.infrastructure.nodes._factor_utils import PREPROCESS_SKIP_COLS, detect_factor_cols

logger = logging.getLogger(__name__)


@ui(
    df_factor={"input_type": "None"},
    outlier_method={
        "input_type": "combobox",
        "options": ["3std", "mad", "none"],
        "placeholder": "去极值方法",
        "allow_link": False,
    },
    standardize_method={
        "input_type": "combobox",
        "options": ["zscore", "none"],
        "placeholder": "标准化方法",
        "allow_link": False,
    },
    neutralize_market={
        "input_type": "combobox",
        "options": ["false", "true"],
        "placeholder": "市值中性化",
        "allow_link": False,
    },
    neutralize_industry={
        "input_type": "combobox",
        "options": ["false", "true"],
        "placeholder": "行业中性化",
        "allow_link": False,
    },
)
class FactorPreprocessInputModel(BaseModel):
    df_factor: object = Field(title="因子值")
    outlier_method: str = Field(default="3std", title="去极值方法")
    standardize_method: str = Field(default="zscore", title="标准化方法")
    neutralize_market: str = Field(default="false", title="市值中性化")
    neutralize_industry: str = Field(default="false", title="行业中性化")

    model_config = {"arbitrary_types_allowed": True}

    @field_validator("df_factor")
    @classmethod
    def validate_df_factor(cls, v):
        if not isinstance(v, pd.DataFrame):
            raise ValueError("df_factor must be a pandas DataFrame")
        return v


class FactorPreprocessOutputModel(BaseModel):
    df_factor: object = Field(title="预处理后的因子值")
    preprocess_log: str = Field(default="", title="预处理日志")

    model_config = {"arbitrary_types_allowed": True}


@work_node(name="因子预处理", group="04-因子相关", type="general", box_color="green")
class FactorPreprocessControl(BaseWorkNode):
    """因子预处理节点 — 去极值→标准化→中性化"""

    @classmethod
    def input_model(cls) -> type[BaseModel] | None:
        return FactorPreprocessInputModel

    @classmethod
    def output_model(cls) -> type[BaseModel] | None:
        return FactorPreprocessOutputModel

    def run(self, input: FactorPreprocessInputModel) -> FactorPreprocessOutputModel:
        df = input.df_factor.copy()

        # 自动检测因子列
        factor_list = detect_factor_cols(df, exclude=PREPROCESS_SKIP_COLS)
        if not factor_list:
            logger.warning("因子预处理: 没有找到数值型因子列")
            return FactorPreprocessOutputModel(df_factor=df, preprocess_log="无因子列可处理")

        # 构建中性化选项
        neutralize = []
        if input.neutralize_market == "true" and "total_mv" in df.columns:
            neutralize.append("market_value")
        if input.neutralize_industry == "true" and "industry" in df.columns:
            neutralize.append("industry")

        # 执行预处理
        df_result = quick_preprocess(
            df,
            factor_list,
            outlier=input.outlier_method,
            standardize=input.standardize_method,
            neutralize=neutralize if neutralize else None,
        )

        log_parts = []
        if input.outlier_method != "none":
            log_parts.append(f"去极值({input.outlier_method})")
        if input.standardize_method != "none":
            log_parts.append(f"标准化({input.standardize_method})")
        if neutralize:
            log_parts.append(f"中性化({'+'.join(neutralize)})")

        preprocess_log = " → ".join(log_parts) if log_parts else "无预处理"
        logger.info("因子预处理完成: %s, 因子=%s", preprocess_log, factor_list)

        return FactorPreprocessOutputModel(
            df_factor=df_result,
            preprocess_log=preprocess_log,
        )
