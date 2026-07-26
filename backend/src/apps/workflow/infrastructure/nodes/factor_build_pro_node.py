"""
因子构建Pro节点

调用 factor_engine.generate.FactorGenerator 构建因子数据。
与基础版相比，Pro 版额外支持 Python 类代码模式（继承 FactorBase 实现 calculate）。

支持三种编码方式：
  1. Python 类模式：在 code 字段写继承 FactorBase 的类代码
  2. 公式模式：在 code 字段写计算公式（如 "(CLOSE-REF(CLOSE,1))/REF(CLOSE,1)"）
  3. 内置模式：从内置因子库选择

支持因子方向调整（正向/负向）。

DDD 编排豁免：workflow 节点作为跨域编排层，直接导入 strategies/infrastructure
是合理的编排模式，不视为 DDD 分层违规。
"""

import json
import logging

import pandas as pd
from pydantic import BaseModel, Field, field_validator, model_validator

from backend.src.apps.strategies.infrastructure.factor_engine.generate import (
    BUILTIN_FACTOR_REGISTRY,
    ASTSandboxError,
    FactorBase,
    FactorGenerator,
    FormulaEngine,
)
from backend.src.apps.strategies.infrastructure.factor_engine.generate.ast_sandbox import (
    check_class_code,
    check_formula,
)
from backend.src.apps.workflow.infrastructure.engine.base_node import BaseWorkNode
from backend.src.apps.workflow.infrastructure.engine.ui_control import ui
from backend.src.apps.workflow.infrastructure.engine.work_node_registry import work_node
from backend.src.apps.workflow.infrastructure.nodes._factor_utils import detect_factor_cols, try_get_sample_market_data
from backend.src.apps.workflow.infrastructure.nodes._validators import validate_date_format, validate_date_range

logger = logging.getLogger(__name__)

_BUILTIN_OPTIONS = list(BUILTIN_FACTOR_REGISTRY.keys())


def _instantiate_class_code(code: str, namespace: dict | None = None) -> type[FactorBase] | None:
    """从 Python 类代码字符串中提取 FactorBase 子类并实例化

    执行代码后，查找所有 FactorBase 子类，返回第一个非 FactorBase 本身的子类。
    """

    ns = dict(namespace or {})
    ns["FactorBase"] = FactorBase
    # 注入常用算子到命名空间（类代码可能用到 RANK/MA 等）
    from backend.src.apps.strategies.infrastructure.factor_engine.operators.registry import FULL_REGISTRY

    for _name, _fn in FULL_REGISTRY.items():
        if _name not in ns:
            ns[_name] = _fn

    try:
        exec(code, ns)
    except Exception as e:
        logger.error("类代码执行失败: %s", e)
        raise ValueError(f"类代码执行失败: {e}") from e

    # 找到 FactorBase 子类
    factor_classes = []
    for obj in ns.values():
        if isinstance(obj, type) and issubclass(obj, FactorBase) and obj is not FactorBase:
            factor_classes.append(obj)

    if not factor_classes:
        raise ValueError("代码中未找到 FactorBase 子类")

    return factor_classes[0]


@ui(
    df_market={"input_type": "None"},
    code={
        "input_type": "textarea",
        "placeholder": "Python类代码 或 公式文本\n\n── Python类示例 ──\nclass MyFactor(FactorBase):\n    name = 'my_factor'\n    def calculate(self, df):\n        return (df['close'] - df['close'].shift(1)) / df['close'].shift(1)\n\n── 公式示例 ──\n(CLOSE-REF(CLOSE,1))/REF(CLOSE,1)",
    },
    code_type={
        "input_type": "combobox",
        "options": ["Python", "公式", "内置"],
        "placeholder": "编码方式",
        "allow_link": False,
    },
    builtin_names={
        "input_type": "multiselect",
        "options": _BUILTIN_OPTIONS,
        "placeholder": "选择内置因子（可多选，编码方式=内置时生效）",
        "allow_link": False,
    },
    direction={"input_type": "combobox", "options": ["正向", "负向"], "placeholder": "因子方向", "allow_link": False},
    start_date={"input_type": "date_picker", "allow_link": False},
    end_date={"input_type": "date_picker", "allow_link": False},
)
class FactorBuildProInputModel(BaseModel):
    """因子构建Pro输入"""

    df_market: object = Field(default=None, title="行情数据")
    code: str = Field(default="", title="因子代码（Python类/公式）")
    code_type: str = Field(default="Python", title="编码方式")
    builtin_names: str = Field(default="", title="内置因子（逗号分隔，编码方式=内置时生效）")
    direction: str = Field(default="正向", title="因子方向")
    start_date: str = Field(default="20250101", title="开始日期")
    end_date: str = Field(default="20250301", title="结束日期")

    model_config = {"arbitrary_types_allowed": True}

    @field_validator("df_market")
    @classmethod
    def validate_df_market(cls, v):
        if v is not None and not isinstance(v, pd.DataFrame):
            raise ValueError("df_market must be a pandas DataFrame")
        return v

    @field_validator("start_date", "end_date")
    @classmethod
    def _validate_date(cls, v):
        return validate_date_format(v)

    @model_validator(mode="after")
    def _validate_date_range(self):
        validate_date_range(self.start_date, self.end_date, max_years=3)
        return self


class FactorBuildProOutputModel(BaseModel):
    """因子构建Pro输出"""

    df_factor: object = Field(title="因子数据（date/symbol + 各因子列）")
    factor_list: str = Field(default="[]", title="因子列表（JSON）")
    build_log: str = Field(default="", title="构建日志")

    model_config = {"arbitrary_types_allowed": True}


@work_node(name="因子构建Pro", group="04-因子相关", type="general", box_color="blue")
class FactorBuildProControl(BaseWorkNode):
    """综合因子构建Pro节点 — Python类 + 公式 + 内置三模式 + 方向调整"""

    @classmethod
    def input_model(cls) -> type[BaseModel] | None:
        return FactorBuildProInputModel

    @classmethod
    def output_model(cls) -> type[BaseModel] | None:
        return FactorBuildProOutputModel

    def run(self, input: FactorBuildProInputModel) -> FactorBuildProOutputModel:
        # ── 获取行情数据 ──────────────────────────────────────────────
        df_market = input.df_market
        if df_market is None or (isinstance(df_market, pd.DataFrame) and df_market.empty):
            df_market = try_get_sample_market_data()
            if df_market is None or df_market.empty:
                logger.warning("因子构建Pro: df_market 为空且无法获取样本数据")
                return FactorBuildProOutputModel(
                    df_factor=pd.DataFrame(),
                    factor_list="[]",
                    build_log="行情数据为空，无法构建因子。请连接上游行情节点或确保 QMT 在线。",
                )

        # ── 按编码方式构建因子 ──────────────────────────────────────────
        build_log_parts = []
        df_factor = pd.DataFrame()

        if input.code_type == "Python":
            df_factor = self._build_from_class(input.code, df_market)
            build_log_parts.append("模式: Python类")

        elif input.code_type == "公式":
            df_factor = self._build_from_formula(input.code, df_market)
            build_log_parts.append("模式: 公式")

        elif input.code_type == "内置":
            builtin_names = [n.strip() for n in (input.builtin_names or "").replace("，", ",").split(",") if n.strip()]
            df_factor = self._build_from_builtins(builtin_names, df_market)
            build_log_parts.append(f"模式: 内置({len(builtin_names)}个)")

        else:
            # 尝试自动检测：如果有换行且含 class → Python，否则当公式
            code = input.code.strip()
            if code.startswith("class "):
                df_factor = self._build_from_class(code, df_market)
                build_log_parts.append("模式: Python类(自动)")
            else:
                df_factor = self._build_from_formula(code, df_market)
                build_log_parts.append("模式: 公式(自动)")

        # ── 因子方向调整 ──────────────────────────────────────────────
        if input.direction == "负向" and df_factor is not None and not df_factor.empty:
            factor_cols = detect_factor_cols(df_factor)
            for col in factor_cols:
                df_factor[col] = df_factor[col] * -1
            build_log_parts.append("方向: 负向(×-1)")

        # ── 校验输出 ──────────────────────────────────────────────────
        if df_factor is None or df_factor.empty:
            return FactorBuildProOutputModel(
                df_factor=pd.DataFrame(),
                factor_list="[]",
                build_log="构建结果为空 | " + " | ".join(build_log_parts),
            )

        factor_cols = detect_factor_cols(df_factor)
        build_log_parts.append(f"输出: {len(df_factor)}行 × {len(factor_cols)}因子")

        logger.info("因子构建Pro完成: %s", " | ".join(build_log_parts))

        return FactorBuildProOutputModel(
            df_factor=df_factor,
            factor_list=json.dumps(factor_cols, ensure_ascii=False),
            build_log=" | ".join(build_log_parts),
        )

    # ── 构建策略 ──────────────────────────────────────────────────────

    @staticmethod
    def _build_from_class(code: str, df_market: pd.DataFrame) -> pd.DataFrame:
        """Python 类模式：实例化 FactorBase 子类并运行"""
        if not code.strip():
            raise ValueError("类代码为空")

        # AST 安全检查
        try:
            check_class_code(code)
        except (ASTSandboxError, SyntaxError) as e:
            raise ValueError(f"类代码安全检查失败: {e}") from e

        # 实例化并执行
        factor_cls = _instantiate_class_code(code)
        factor_instance = factor_cls()
        result = factor_instance.calculate(df_market)

        if isinstance(result, pd.Series):
            col_name = getattr(factor_cls, "name", None) or factor_cls.__name__
            result = result.to_frame(name=col_name)

        # 保留 meta 列
        if isinstance(result, pd.DataFrame) and not result.empty:
            meta_cols = ["date", "symbol"]
            for col in meta_cols:
                if col in df_market.columns and col not in result.columns:
                    result[col] = df_market[col].values[: len(result)]

        return result

    @staticmethod
    def _build_from_formula(formula: str, df_market: pd.DataFrame) -> pd.DataFrame:
        """公式模式：通过 FormulaEngine 解析执行"""
        if not formula.strip():
            raise ValueError("公式为空")

        # AST 安全检查
        from backend.src.apps.strategies.infrastructure.factor_engine.operators.registry import FULL_REGISTRY

        try:
            check_formula(formula, allowed_names=set(FULL_REGISTRY.keys()))
        except (ASTSandboxError, SyntaxError) as e:
            raise ValueError(f"公式安全检查失败: {e}") from e

        engine = FormulaEngine()
        return engine.eval(df_market, formula, "custom_factor")

    @staticmethod
    def _build_from_builtins(builtin_names: list[str], df_market: pd.DataFrame) -> pd.DataFrame:
        """内置因子模式：通过 FactorGenerator 生成"""
        if not builtin_names:
            raise ValueError("未选择内置因子")

        gen = FactorGenerator(formulas=[], names=[], builtin_names=builtin_names)
        return gen.run(df_market)
