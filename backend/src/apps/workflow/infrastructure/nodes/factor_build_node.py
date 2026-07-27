"""
因子构建节点

调用 factor_engine.generate.FactorGenerator 构建因子数据。

支持三种输入模式：
  1. 公式模式：在 formulas 字段填写换行分隔的计算公式（如 "(CLOSE-REF(CLOSE,1))/REF(CLOSE,1)"）
  2. 内置模式：在 builtin_names 字段填写内置因子名（如 "momentum_1d,volatility_20d"）
  3. 混合模式：同时填写 formulas 和 builtin_names

输入 df_market 需包含行情数据（date / symbol / close 等列）。
输出 df_factor 包含 date / symbol + 各因子列，供下游节点（预处理/分析）使用。

DDD 编排豁免：workflow 节点作为跨域编排层，直接导入 strategies/infrastructure
是合理的编排模式，不视为 DDD 分层违规。
"""

import json
import logging

import pandas as pd
from pydantic import BaseModel, Field, field_validator

from backend.src.apps.strategies.infrastructure.factor_engine.generate import (
    BUILTIN_FACTOR_REGISTRY,
    ASTSandboxError,
    FactorGenerator,
)
from backend.src.apps.workflow.infrastructure.engine.base_node import BaseWorkNode
from backend.src.apps.workflow.infrastructure.engine.ui_control import ui
from backend.src.apps.workflow.infrastructure.engine.work_node_registry import work_node
from backend.src.apps.workflow.infrastructure.nodes._factor_utils import detect_factor_cols, try_get_sample_market_data

logger = logging.getLogger(__name__)

_BUILTIN_OPTIONS = list(BUILTIN_FACTOR_REGISTRY.keys())


@ui(
    df_market={"input_type": "None"},
    formulas={
        "input_type": "textarea",
        "placeholder": "每行一个公式，如:\n(CLOSE-REF(CLOSE,1))/REF(CLOSE,1)\nRANK(VOLUME)/RANK(CLOSE)",
    },
    factor_names={"input_type": "textarea", "placeholder": "与公式一一对应的因子名（每行一个），留空则自动命名"},
    builtin_names={
        "input_type": "multiselect",
        "options": _BUILTIN_OPTIONS,
        "placeholder": "选择内置因子（可多选）",
        "allow_link": False,
    },
)
class FactorBuildInputModel(BaseModel):
    """因子构建输入"""

    df_market: object = Field(default=None, title="行情数据")
    formulas: str = Field(default="", title="因子公式（每行一个）")
    factor_names: str = Field(default="", title="因子名称（每行一个，可选）")
    builtin_names: str = Field(default="", title="内置因子（逗号分隔）")

    model_config = {"arbitrary_types_allowed": True}

    @field_validator("df_market")
    @classmethod
    def validate_df_market(cls, v):
        if v is not None and not isinstance(v, pd.DataFrame):
            raise ValueError("df_market must be a pandas DataFrame")
        return v


class FactorBuildOutputModel(BaseModel):
    """因子构建输出"""

    df_factor: object = Field(title="因子数据（date/symbol + 各因子列）")
    factor_list: str = Field(default="[]", title="因子列表（JSON）")
    build_log: str = Field(default="", title="构建日志")

    model_config = {"arbitrary_types_allowed": True}


@work_node(name="因子构建", group="04-因子相关", type="general", box_color="blue")
class FactorBuildControl(BaseWorkNode):
    """因子构建节点 — 支持公式模式 + 内置因子 + 混合模式"""

    @classmethod
    def input_model(cls) -> type[BaseModel] | None:
        return FactorBuildInputModel

    @classmethod
    def output_model(cls) -> type[BaseModel] | None:
        return FactorBuildOutputModel

    def run(self, input: FactorBuildInputModel) -> FactorBuildOutputModel:
        # ── 解析输入 ──────────────────────────────────────────────────
        formulas = [line.strip() for line in (input.formulas or "").splitlines() if line.strip()]
        names = [line.strip() for line in (input.factor_names or "").splitlines() if line.strip()]
        builtin_names = [n.strip() for n in (input.builtin_names or "").replace("，", ",").split(",") if n.strip()]

        if not formulas and not builtin_names:
            logger.warning("因子构建节点: 未指定公式或内置因子，返回空")
            return FactorBuildOutputModel(
                df_factor=pd.DataFrame(),
                factor_list="[]",
                build_log="未指定公式或内置因子",
            )

        # ── 获取行情数据 ──────────────────────────────────────────────
        df_market = input.df_market
        if df_market is None or (isinstance(df_market, pd.DataFrame) and df_market.empty):
            df_market = try_get_sample_market_data()
            if df_market is None or df_market.empty:
                logger.warning("因子构建节点: df_market 为空且无法获取样本数据，返回空")
                return FactorBuildOutputModel(
                    df_factor=pd.DataFrame(),
                    factor_list="[]",
                    build_log="行情数据为空，无法构建因子。请连接上游行情节点或确保 QMT 在线。",
                )

        # ── 安全检查公式 ──────────────────────────────────────────────
        from backend.src.apps.strategies.infrastructure.factor_engine.generate.ast_sandbox import check_formula
        from backend.src.apps.strategies.infrastructure.factor_engine.operators.registry import FULL_REGISTRY

        safe_formulas = []
        skip_formulas = []
        for formula in formulas:
            try:
                check_formula(formula, allowed_names=set(FULL_REGISTRY.keys()))
                safe_formulas.append(formula)
            except (ASTSandboxError, SyntaxError) as e:
                logger.warning("公式安全检查失败，跳过: %s — %s", formula[:60], e)
                skip_formulas.append(formula)

        if skip_formulas:
            logger.warning("跳过 %d 个不安全公式: %s", len(skip_formulas), skip_formulas)

        # ── 构建因子 ──────────────────────────────────────────────────
        gen = FactorGenerator(
            formulas=safe_formulas,
            names=names if len(names) == len(safe_formulas) else None,
            builtin_names=builtin_names,
        )

        try:
            df_factor = gen.run(df_market)
        except Exception as e:
            logger.error("因子构建失败: %s", e)
            return FactorBuildOutputModel(
                df_factor=pd.DataFrame(),
                factor_list="[]",
                build_log=f"因子构建失败: {e}",
            )

        # ── 整理输出 ──────────────────────────────────────────────────
        factor_cols = detect_factor_cols(df_factor)

        build_log_parts = []
        if safe_formulas:
            build_log_parts.append(f"公式因子: {len(safe_formulas)} 个")
        if builtin_names:
            build_log_parts.append(f"内置因子: {len(builtin_names)} 个")
        if skip_formulas:
            build_log_parts.append(f"跳过不安全公式: {len(skip_formulas)} 个")
        build_log_parts.append(f"输出: {len(df_factor)} 行 × {len(factor_cols)} 因子")

        build_log = " | ".join(build_log_parts)
        logger.info("因子构建节点完成: %s", build_log)

        return FactorBuildOutputModel(
            df_factor=df_factor,
            factor_list=json.dumps(factor_cols, ensure_ascii=False),
            build_log=build_log,
        )
