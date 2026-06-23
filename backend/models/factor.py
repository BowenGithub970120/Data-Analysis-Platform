"""
Factor 业务域 - Model 层
==========================
Pydantic 请求和响应模型定义。

从 routers/quant/factor_schemas.py 迁移至此处，
原文件保留 re-export 以保持向后兼容。
"""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field


class PriceItem(BaseModel):
    date: str = Field(..., description="日期 YYYY-MM-DD")
    asset: str = Field(..., description="资产代码，如 000001.SZ")
    close: float = Field(..., description="收盘价")


class FactorItem(BaseModel):
    date: str = Field(..., description="日期 YYYY-MM-DD")
    asset: str = Field(..., description="资产代码")
    factor: float = Field(..., description="因子值")


class TearSheetRequest(BaseModel):
    prices: list[PriceItem]
    factors: list[FactorItem]
    quantiles: int = Field(default=5, ge=2, le=10)
    periods: list[int] = Field(default=[1, 5, 10])
    demeaned: bool = True
    group_adjust: bool = False
    zero_aware: bool = False


class SingleTearSheetRequest(BaseModel):
    """单标的 Tear Sheet 请求 — 后端自动构建截面"""

    symbol: str = Field(..., min_length=1, description="主标的代码，如 000001.SZ")
    period: str = Field(default="1d", description="K线周期")
    count: int = Field(default=250, ge=60, le=1000, description="K线长度")
    factor_name: str = Field(default="alpha001", description="因子名称")
    forward_days: int = Field(default=5, ge=1, le=60, description="前向收益天数")
    quantiles: int = Field(default=5, ge=2, le=10, description="分位数")
    periods: list[int] = Field(default=[1, 5, 10], description="前向收益期数（日）")
    source: str | None = Field(default="akshare", description="数据源")
    n_peers: int = Field(default=30, ge=5, le=100, description="自动构建截面时的对标标数量")


class RealFactorSeriesRequest(BaseModel):
    symbols: list[str] = Field(..., min_length=2, max_length=50, description="多资产代码列表")
    period: str = Field(default="1d", description="K线周期")
    count: int = Field(default=250, ge=60, le=1000, description="K线长度")
    factor_name: str = Field(..., min_length=1, description="因子名称，如 alpha001")
    source: str | None = Field(default="akshare", description="数据源：xtquant / akshare")


class MultiFactor(BaseModel):
    """单个因子的数据 + 元信息"""

    name: str = Field(..., min_length=1, max_length=100, description="因子名称")
    factors: list[FactorItem] = Field(..., description="该因子的截面数据")
    weight: float | None = Field(None, ge=0.0, le=1.0, description="权重（None 则自动）")


class MultiFactorRequest(BaseModel):
    """多因子组合分析请求"""

    prices: list[PriceItem] = Field(..., description="价格数据（多资产截面）")
    factors: list[MultiFactor] = Field(..., min_length=2, max_length=10, description="2-10 个因子")
    method: str = Field("equal", description="组合方法：equal（等权）/ ir（IC IR加权）/ custom（自定义权重）")
    quantiles: int = Field(5, ge=2, le=10, description="分位数")
    periods: list[int] = Field([1, 5, 10], description="前向收益期数")
    demeaned: bool = True
    group_adjust: bool = False
    zero_aware: bool = False


class CorrelationRequest(BaseModel):
    factors: list[MultiFactor] = Field(..., min_length=2, max_length=10, description="参与相关性分析的因子")
    method: Literal["spearman", "pearson"] = Field("spearman", description="相关系数方法")


class OrthogonalRequest(BaseModel):
    """因子正交化分析请求"""

    target_factor: str = Field(..., description="目标因子名称")
    control_factors: list[str] = Field(..., min_length=1, max_length=10, description="控制因子列表")
    symbols: list[str] = Field(..., min_length=2, max_length=50, description="标的列表")
    period: str = Field(default="1d", description="K线周期")
    count: int = Field(default=250, ge=60, le=1000)
    source: str | None = Field(default="akshare")
    method: Literal["ols", "gruca"] = Field(default="ols", description="正交化方法")
    quantiles: int = Field(default=5, ge=2, le=10)


class ExportPDFRequest(BaseModel):
    factor_name: str = Field(..., min_length=1)
    symbol: str = Field(..., min_length=1)
    period: str = Field(..., min_length=1)
    ic_stats: dict | None = None
    factor_stats: list[dict] | None = None
    ic_series: list[float] | None = None


class UnifiedAnalysisRequest(BaseModel):
    """统一分析请求（智能路由）"""

    mode: Literal["single", "multi", "correlation", "orthogonal"] = Field(..., description="分析模式")

    # 单因子分析参数
    symbol: str | None = Field(None, description="主标的代码（mode=single 时必填）")
    factor_name: str | None = Field(None, description="因子名称（mode=single 时必填）")
    period: str = Field(default="1d", description="K线周期")
    count: int = Field(default=250, ge=60, le=1000, description="K线长度")
    n_peers: int = Field(default=30, ge=5, le=100, description="截面标的数量")

    # 多因子分析参数
    prices: list[PriceItem] | None = Field(None, description="价格数据（mode=multi 时必填）")
    factors: list[MultiFactor] | None = Field(None, description="因子列表（mode=multi/correlation 时必填）")
    method: str = Field(default="equal", description="组合方法：equal/ir/custom")

    # 正交化参数
    target_factor: str | None = Field(None, description="目标因子（mode=orthogonal 时必填）")
    control_factors: list[str] | None = Field(None, description="控制因子列表（mode=orthogonal 时必填）")
    symbols: list[str] | None = Field(None, description="标的列表（mode=orthogonal 时必填）")
    orthogonal_method: Literal["ols", "gruca"] = Field(default="ols", description="正交化方法")

    # 通用参数
    quantiles: int = Field(default=5, ge=2, le=10, description="分位数")
    periods: list[int] = Field(default=[1, 5, 10], description="前向收益期数")
    source: str | None = Field(default="akshare", description="数据源")
    demeaned: bool = True
    group_adjust: bool = False
    zero_aware: bool = False


# ── 因子编辑器请求/响应模型 ────────────────────────────────────────────────────


class FactorDefinitionRequest(BaseModel):
    """因子定义创建/更新请求"""

    name: str = Field(..., min_length=1, max_length=100)
    description: str = Field(default="")
    category: str = Field(default="custom")
    code_type: str = Field(default="公式")  # Python / 公式 / builtin
    code: str = Field(default="")
    direction: str = Field(default="正向")
    asset_class: str = Field(default="stock")
    tags: list[str] = Field(default_factory=list)
    builtin_name: str | None = Field(default=None)


class TestFormulaRequest(BaseModel):
    """因子公式测试请求（增强版）"""

    formula: str = Field(..., min_length=1, description="因子公式表达式 或 Python 类代码")
    asset_class: str = Field(default="stock", description="资产类型：stock/future/option")
    code_type: str = Field(default="公式", description="代码类型：公式 / Python")


class ValidationDetail(BaseModel):
    """校验错误详情（结构化）"""

    rule_id: str
    severity: Literal["error", "warning"]
    node_type: str = ""
    node_repr: str = ""
    line: int = 1
    column: int = 0
    message: str
    suggestion: str | None = None


class TestFormulaResult(BaseModel):
    """因子公式测试结果（增强版）"""

    valid: bool
    error: str | None = None
    validation_errors: list[ValidationDetail] = []
    ic_mean: float | None = None
    icir: float | None = None
    ic_win_rate: float | None = None
    sample_size: int | None = None
    factor_stats: dict | None = None


# ── 因子编辑规则模型 ──────────────────────────────────────────────────────────


class EditingRule(BaseModel):
    """单条编辑规则"""

    name: str
    severity: Literal["error", "warning", "info"]
    message: str
    suggestion: str | None = None


class ParamSpec(BaseModel):
    """算子参数规格"""

    name: str
    type: str
    required: bool = True
    default: str | None = None
    description: str = ""


class OperatorSpec(BaseModel):
    """算子规格"""

    name: str
    syntax: str
    parameters: list[ParamSpec]
    return_type: str = "Series"
    category: str
    level: int = 0
    description: str
    example: str = ""


class ColumnSpec(BaseModel):
    """数据列规格"""

    name: str
    type: str = "Series[float]"
    description: str = ""


class ConstantSpec(BaseModel):
    """常量规格"""

    name: str
    type: str = "float"
    value: str = ""


class TypeRule(BaseModel):
    """类型规则"""

    rule: str
    message: str
    check_method: Literal["runtime", "static"] = "runtime"


class ClassSpec(BaseModel):
    """类结构规格"""

    base_class: str
    required_methods: list[str]
    compute_signature: str = ""


class FormulaRules(BaseModel):
    """公式模式编辑规则"""

    allowed_operators: list[OperatorSpec]
    allowed_columns: list[ColumnSpec]
    allowed_constants: list[ConstantSpec]
    forbidden_patterns: list[EditingRule]
    type_rules: list[TypeRule]


class PythonRules(BaseModel):
    """Python模式编辑规则"""

    allowed_imports: list[str]
    forbidden_imports: list[EditingRule]
    required_class_structure: ClassSpec
    allowed_base_methods: list[str]
    forbidden_builtins: list[EditingRule]
    output_type_rule: TypeRule


class EditingRulesResponse(BaseModel):
    """编辑规则完整响应"""

    formula: FormulaRules
    python: PythonRules
