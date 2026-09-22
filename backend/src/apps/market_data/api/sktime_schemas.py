"""Sktime 市场时序预测 —— 请求/响应模型（自 legacy routers/sktime/sktime_schema 迁入 body，DDD 子域）。

路径前缀 /api/v1/market-sktime 与原 legacy 路由保持一致，避免破坏前端调用。
"""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field, field_validator


class SktimeModelInfo(BaseModel):
    key: str
    label: str
    description: str
    category: str = "general"
    supports_auto_tune: bool = True
    supports_exogenous: bool = False
    recommended_for: list[str] = Field(default_factory=list)
    quick_start_params: dict[str, Any] = Field(default_factory=dict)
    scenario_tags: list[str] = Field(default_factory=list)
    preferred_sample_range: dict[str, int] = Field(default_factory=dict)


class SktimePreprocessRequest(BaseModel):
    dataset_name: str = Field(..., min_length=1)
    series_name: str = Field(..., min_length=1)
    timestamps: list[str] = Field(..., min_length=3)
    values: list[float] = Field(..., min_length=3)
    frequency: str = Field(default="M")
    fill_method: str = Field(default="interpolate")
    difference_order: int = Field(default=0, ge=0, le=2)


class SktimeTrainRequest(BaseModel):
    dataset_name: str = Field(..., min_length=1)
    series_name: str = Field(..., min_length=1)
    timestamps: list[str] = Field(..., min_length=6)
    values: list[float] = Field(..., min_length=6)
    model_name: str
    frequency: str = Field(default="M")
    forecast_horizon: int = Field(default=6, ge=1, le=36)
    tune: bool = True
    exogenous: list[dict[str, Any]] | None = None
    hyperparams: dict[str, Any] = Field(default_factory=dict)


class SktimePredictRequest(BaseModel):
    model_id: str = Field(..., min_length=1)
    horizon: int = Field(default=6, ge=1, le=36)
    future_exogenous: list[dict[str, Any]] | None = None


class SktimeImpulseRequest(BaseModel):
    model_id: str = Field(..., min_length=1)
    horizon: int = Field(default=6, ge=1, le=36)
    shock_name: str = Field(default="外生冲击")
    shock_type: str = Field(default="percent")
    shock_value: float = Field(default=0.05)
    shock_field: str | None = None
    shock_strategy: str = Field(default="all")
    shock_periods: list[int] = Field(default_factory=list)
    future_exogenous: list[dict[str, Any]] | None = None

    @field_validator("shock_strategy")
    @classmethod
    def validate_shock_strategy(cls, value: str) -> str:
        normalized = str(value or "all").strip().lower()
        allowed = {"all", "first", "front_n", "custom"}
        if normalized not in allowed:
            raise ValueError("shock_strategy 仅支持 all / first / front_n / custom")
        return normalized

    @field_validator("shock_periods")
    @classmethod
    def validate_shock_periods(cls, value: list[int]) -> list[int]:
        cleaned: list[int] = []
        for item in value:
            step = int(item)
            if step < 1:
                raise ValueError("shock_periods 中的期数必须从 1 开始")
            if step not in cleaned:
                cleaned.append(step)
        return cleaned


class SktimeImpulseScenarioSaveRequest(BaseModel):
    name: str = Field(..., min_length=1)
    model_key: str = Field(..., min_length=1)
    visibility: str = Field(default="private")
    params: dict[str, Any] = Field(default_factory=dict)


class SktimeChartRequest(BaseModel):
    prediction_id: str = Field(..., min_length=1)


class SktimeAnalyzeRequest(BaseModel):
    dataset_name: str = Field(..., min_length=1)
    series_name: str = Field(..., min_length=1)
    timestamps: list[str] = Field(..., min_length=6)
    values: list[float] = Field(..., min_length=6)
    model_key: str = Field(..., min_length=1)
    frequency: str = Field(default="M")
    forecast_horizon: int = Field(default=6, ge=1, le=36)
    params: dict[str, Any] = Field(default_factory=dict)
    exogenous: list[dict[str, Any]] | None = None
    backtest_config: dict[str, Any] | None = None
    benchmark_model_keys: list[str] = Field(default_factory=list)
    model_keys: list[str] = Field(default_factory=list)
    seasonality_detected: bool | None = None


class SktimeTemplateSaveRequest(BaseModel):
    name: str = Field(..., min_length=1)
    model_key: str = Field(..., min_length=1)
    params: dict[str, Any] = Field(default_factory=dict)
    visibility: str = Field(default="private")


class SktimeVersionUpdateRequest(BaseModel):
    version_label: str | None = None
    adopted: bool | None = None
    note: str | None = None


class SktimeBiasReviewUpdateRequest(BaseModel):
    actual_value: float | None = None
    root_causes: list[str] = Field(default_factory=list)
    notes: str | None = None
    improvement_actions: list[str] = Field(default_factory=list)


class SktimeProjectSeriesRequest(BaseModel):
    source_key: str = Field(..., min_length=1)
    field: str = Field(..., min_length=1)
    exogenous_fields: list[str] = Field(default_factory=list)
    symbol: str | None = None
    start_date: str | None = None
    end_date: str | None = None
    frequency: str = Field(default="M")


class SktimeProjectSeriesPreviewResponse(BaseModel):
    valid: bool
    message: str
    frequency: str
    row_count: int
    min_rows: int
    start: str | None = None
    end: str | None = None
    duplicate_count: int = 0
    invalid_time_count: int = 0
    invalid_value_count: int = 0
    irregular_gap_count: int = 0
    regularity_ratio: float | None = None
    warnings: list[str] = Field(default_factory=list)
    blocking_warnings: list[str] = Field(default_factory=list)
    checklist: list[dict[str, Any]] = Field(default_factory=list)
    points: list[dict[str, Any]] = Field(default_factory=list)


class SktimeProjectSourceTestRequest(BaseModel):
    source_key: str = Field(..., min_length=1)
    symbol: str | None = None


class SktimeMarketDataRequest(BaseModel):
    source: str = Field(..., min_length=1)
    symbol: str = Field(..., min_length=1)
    start_date: str = Field(..., min_length=1)
    end_date: str = Field(..., min_length=1)
    frequency: str = Field(default="D")
