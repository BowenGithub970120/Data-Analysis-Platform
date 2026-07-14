"""宏观分析 Pydantic 请求/响应模型"""

from pydantic import BaseModel, Field


class SarimaxParamsSchema(BaseModel):
    p: int = Field(2, ge=0, le=5)
    d: int = Field(1, ge=0, le=2)
    q: int = Field(0, ge=0, le=5)
    P: int = Field(1, ge=0, le=2)
    D: int = Field(0, ge=0, le=2)
    Q: int = Field(1, ge=0, le=2)
    s: int = Field(12, ge=1, le=52)


class MacroRuntimeConfigRequest(BaseModel):
    mode: str = Field("auto", pattern="^(auto|manual)$")
    forecast_type: str = Field("long", pattern="^(long|short)$")
    data_source_mode: str = Field("upload", pattern="^(upload|database)$")
    database_table: str | None = None

    long_food_order: SarimaxParamsSchema = Field(default_factory=SarimaxParamsSchema)
    long_food_seasonal: SarimaxParamsSchema = Field(default_factory=lambda: SarimaxParamsSchema(P=1, D=0, Q=1, s=12))
    long_nonfood_order: SarimaxParamsSchema = Field(default_factory=lambda: SarimaxParamsSchema(p=1, d=0, q=1))
    long_nonfood_seasonal: SarimaxParamsSchema = Field(default_factory=lambda: SarimaxParamsSchema(P=1, D=1, Q=1, s=12))
    short_food_order: SarimaxParamsSchema = Field(default_factory=lambda: SarimaxParamsSchema(p=2, d=0, q=1))
    short_food_seasonal: SarimaxParamsSchema = Field(default_factory=lambda: SarimaxParamsSchema(P=1, D=0, Q=1, s=12))
    short_nonfood_order: SarimaxParamsSchema = Field(default_factory=lambda: SarimaxParamsSchema(p=1, d=1, q=1))
    short_nonfood_seasonal: SarimaxParamsSchema = Field(
        default_factory=lambda: SarimaxParamsSchema(P=1, D=0, Q=1, s=12)
    )

    long_food_exog: list[str] = Field(
        default_factory=lambda: ["spring_pre", "spring_dur", "spring_post", "veg_l3", "pork_l3"]
    )
    long_nonfood_exog: list[str] = Field(
        default_factory=lambda: ["spring_pre", "spring_dur", "spring_post", "crb_l1", "pmi_l1"]
    )
    short_food_exog: list[str] = Field(
        default_factory=lambda: ["spring_pre", "spring_dur", "spring_post", "veg_l1", "pork_l3"]
    )
    short_nonfood_exog: list[str] = Field(
        default_factory=lambda: ["spring_pre", "spring_dur", "spring_post", "crude_l1", "pmi_l1"]
    )

    forecast_steps: int = Field(12, ge=1, le=36)
    adf_alpha: float = Field(0.05, ge=0.01, le=0.10)
    granger_maxlag: int = Field(12, ge=1, le=24)
    granger_alpha: float = Field(0.1, ge=0.05, le=0.20)
    food_weight: float = Field(30.0, ge=0.0, le=100.0)
    # 训练窗口（单位：月）；0 或 null 表示使用全部历史数据；否则仅用最近 N 个月
    train_window_months: int | None = Field(None, ge=0, le=360)
    # 食品子项建模模式："sub_synthesis"=方案A（子项加权合成），"sub_exog"=方案B（子项预测值作为外生变量）
    food_sub_mode: str = Field("hybrid", pattern="^(hybrid|sub_synthesis|sub_exog|staged|hw_synthesis)$")


class ForecastPointSchema(BaseModel):
    date: str
    actual: float | None = None
    fitted: float | None = None
    forecast: float | None = None
    lower: float | None = None
    upper: float | None = None
    food_ring: float | None = None
    nonfood_ring: float | None = None
    actual_direction: str | None = None
    pred_direction: str | None = None
    direction_correct: bool | None = None


class YoYPointSchema(BaseModel):
    date: str
    yoy: float | None = None


class ModelMetricsSchema(BaseModel):
    rmse: float | None = None
    mae: float | None = None
    mape: float | None = None
    direction_accuracy: float | None = None


class CandidateRankingSchema(BaseModel):
    rank: int
    food_exog: str
    nonfood_exog: str
    rmse_mean: float
    rmse_std: float
    direction_accuracy: float


class CoefficientRowSchema(BaseModel):
    parameter: str
    value: float
    std_error: float
    p_value: float
    significance: str


class SubItemForecastPointSchema(BaseModel):
    """单个食品子项某月的预测点"""

    date: str
    sub_item: str
    actual: float | None = None
    fitted: float | None = None
    forecast: float | None = None


class SubItemMetricsSchema(BaseModel):
    """子项评估指标"""

    sub_item: str
    rmse: float | None = None
    direction_accuracy: float | None = None
    valid_count: int = 0


class ForecastReportResponse(BaseModel):
    forecast: list[ForecastPointSchema] = []
    cpi_yoy: list[YoYPointSchema] = []
    metrics: ModelMetricsSchema | None = None
    candidate_rankings: list[CandidateRankingSchema] | None = None
    best_long_exog: list[str] | None = None
    best_short_exog: list[str] | None = None
    food_model_coefficients: list[CoefficientRowSchema] = []
    nonfood_model_coefficients: list[CoefficientRowSchema] = []
    annual_growth: float | None = None
    sub_item_forecasts: list[SubItemForecastPointSchema] = []
    sub_item_metrics: list[SubItemMetricsSchema] | None = None
    direction_accuracy: float | None = None
    valid_count: int = 0


class SourceConfigResponse(BaseModel):
    data_source_mode: str = "upload"
    uploaded_filename: str | None = None
    row_count: int | None = None
    column_count: int | None = None


class AvailableColumnResponse(BaseModel):
    col_key: str
    col_label: str
    dtype: str = "float64"
