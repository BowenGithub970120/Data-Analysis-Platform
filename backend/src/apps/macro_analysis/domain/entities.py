"""宏观分析领域实体"""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class SarimaxParams:
    p: int = 2
    d: int = 1
    q: int = 0
    P: int = 1
    D: int = 0
    Q: int = 1
    s: int = 12

    def to_order(self) -> tuple[int, int, int]:
        return (self.p, self.d, self.q)

    def to_seasonal_order(self) -> tuple[int, int, int, int]:
        return (self.P, self.D, self.Q, self.s)


@dataclass
class MacroForecastConfig:
    """CPI预测运行配置"""

    mode: str = "auto"  # "auto" | "manual"
    forecast_type: str = "long"  # "long" | "short" — 长期/短期预测逻辑
    data_source_mode: str = "upload"  # "upload" | "database"
    database_table: str | None = None

    long_food_order: SarimaxParams = field(default_factory=SarimaxParams)
    long_food_seasonal: SarimaxParams = field(default_factory=lambda: SarimaxParams(P=1, D=0, Q=1, s=12))
    long_nonfood_order: SarimaxParams = field(default_factory=lambda: SarimaxParams(p=1, d=0, q=1))
    long_nonfood_seasonal: SarimaxParams = field(default_factory=lambda: SarimaxParams(P=1, D=1, Q=1, s=12))
    short_food_order: SarimaxParams = field(default_factory=lambda: SarimaxParams(p=2, d=0, q=1))
    short_food_seasonal: SarimaxParams = field(default_factory=lambda: SarimaxParams(P=1, D=0, Q=1, s=12))
    short_nonfood_order: SarimaxParams = field(default_factory=lambda: SarimaxParams(p=1, d=1, q=1))
    short_nonfood_seasonal: SarimaxParams = field(default_factory=lambda: SarimaxParams(P=1, D=0, Q=1, s=12))

    long_food_exog: list[str] = field(
        default_factory=lambda: ["spring_pre", "spring_dur", "spring_post", "veg_l3", "pork_l3"]
    )
    long_nonfood_exog: list[str] = field(
        default_factory=lambda: ["spring_pre", "spring_dur", "spring_post", "crb_l1", "pmi_l1"]
    )
    short_food_exog: list[str] = field(
        default_factory=lambda: ["spring_pre", "spring_dur", "spring_post", "veg_l1", "pork_l3"]
    )
    short_nonfood_exog: list[str] = field(
        default_factory=lambda: ["spring_pre", "spring_dur", "spring_post", "crude_l1", "pmi_l1"]
    )

    forecast_steps: int = 12
    adf_alpha: float = 0.05
    granger_maxlag: int = 12
    granger_alpha: float = 0.1
    food_weight: float = 30.0
    # 训练窗口：None/0 表示使用全部历史数据；否则用最近 N 个月
    train_window_months: int | None = None
    # 食品子项建模模式："hybrid"（SARIMAX+HW混合默认） / "sub_synthesis"（SARIMAX方案A） / "sub_exog"（方案B） / "staged"（分阶段） / "hw_synthesis"（deprecated）
    food_sub_mode: str = "hybrid"


@dataclass
class ForecastPoint:
    date: str
    actual: float | None = None
    fitted: float | None = None
    forecast: float | None = None
    lower: float | None = None
    upper: float | None = None
    # 食品CPI / 非食品CPI 环比（预测期专用）
    food_ring: float | None = None
    nonfood_ring: float | None = None
    # 方向判断（仅当 actual 和 forecast 均非 None 时有效）
    #   "up": 环比 > 0, "down": 环比 < 0, "flat": 环比 = 0
    actual_direction: str | None = None
    pred_direction: str | None = None
    direction_correct: bool | None = None


@dataclass
class YoYPoint:
    date: str
    yoy: float | None = None


@dataclass
class ModelMetrics:
    rmse: float | None = None
    mae: float | None = None
    mape: float | None = None
    direction_accuracy: float | None = None


@dataclass
class CandidateRanking:
    rank: int
    food_exog: str
    nonfood_exog: str
    rmse_mean: float
    rmse_std: float
    direction_accuracy: float


@dataclass
class CoefficientRow:
    parameter: str
    value: float
    std_error: float
    p_value: float
    significance: str


@dataclass
class SubItemForecastPoint:
    """单个食品子项某月的预测点"""

    date: str
    sub_item: str
    actual: float | None = None
    fitted: float | None = None
    forecast: float | None = None


@dataclass
class SubItemMetrics:
    """子项评估指标"""

    sub_item: str
    rmse: float | None = None
    direction_accuracy: float | None = None
    valid_count: int = 0


@dataclass
class ForecastReport:
    forecast: list[ForecastPoint] = field(default_factory=list)
    cpi_yoy: list[YoYPoint] = field(default_factory=list)
    metrics: ModelMetrics | None = None
    candidate_rankings: list[CandidateRanking] | None = None
    best_long_exog: list[str] | None = None
    best_short_exog: list[str] | None = None
    food_model_coefficients: list[CoefficientRow] = field(default_factory=list)
    nonfood_model_coefficients: list[CoefficientRow] = field(default_factory=list)
    annual_growth: float | None = None
    sub_item_forecasts: list[SubItemForecastPoint] = field(default_factory=list)
    sub_item_metrics: list[SubItemMetrics] | None = None

    def to_dict(self) -> dict:
        """序列化为纯字典，用于 JSON 持久化"""
        from dataclasses import asdict

        return asdict(self)

    @classmethod
    def from_dict(cls, d: dict) -> "ForecastReport":
        """从字典反序列化 ForecastReport"""
        return cls(
            forecast=[ForecastPoint(**p) for p in d.get("forecast", [])],
            cpi_yoy=[YoYPoint(**p) for p in d.get("cpi_yoy", [])],
            metrics=ModelMetrics(**d["metrics"]) if d.get("metrics") else None,
            candidate_rankings=[CandidateRanking(**r) for r in d.get("candidate_rankings") or []],
            best_long_exog=d.get("best_long_exog"),
            best_short_exog=d.get("best_short_exog"),
            food_model_coefficients=[CoefficientRow(**r) for r in d.get("food_model_coefficients", [])],
            nonfood_model_coefficients=[CoefficientRow(**r) for r in d.get("nonfood_model_coefficients", [])],
            annual_growth=d.get("annual_growth"),
            sub_item_forecasts=[SubItemForecastPoint(**p) for p in d.get("sub_item_forecasts", [])],
            sub_item_metrics=[SubItemMetrics(**m) for m in d.get("sub_item_metrics") or []],
        )
