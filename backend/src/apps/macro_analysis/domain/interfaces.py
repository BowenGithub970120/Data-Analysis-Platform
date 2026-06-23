"""领域层端口接口 — 定义领域服务对外部能力的抽象契约"""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any, Protocol

import pandas as pd

from .entities import ForecastReport


class IMacroSourceRepository(ABC):
    """数据源仓储端口 — 定义数据加载和持久化契约"""

    @property
    @abstractmethod
    def dataframe(self) -> pd.DataFrame | None: ...

    @property
    @abstractmethod
    def filename(self) -> str | None: ...

    @property
    @abstractmethod
    def has_disk_copy(self) -> bool: ...

    @abstractmethod
    def load_excel_from_bytes(self, content: bytes, filename: str) -> pd.DataFrame: ...

    @abstractmethod
    def save_to_disk(self, content: bytes) -> None: ...

    @abstractmethod
    def auto_load_from_disk(self) -> bool: ...

    @abstractmethod
    def get_available_columns(self) -> list[dict]: ...


class IResultCache(ABC):
    """预测结果缓存端口 — 定义结果持久化契约"""

    @abstractmethod
    def save(self, report: ForecastReport) -> None: ...

    @abstractmethod
    def load(self) -> ForecastReport | None: ...

    @abstractmethod
    def clear_model_cache(self) -> None: ...


class IMacroForecastEngine(Protocol):
    """CPI预测引擎端口 — Protocol 类型，支持鸭子类型"""

    def load_data(self, df: pd.DataFrame, weight_df: pd.DataFrame | None = None) -> None: ...
    def eval_all_candidate(self, is_long: bool = True) -> pd.DataFrame: ...
    def train_long_model(self, end_date=None) -> None: ...
    def forecast_long_cpi(self, steps: int, exog_fut: pd.DataFrame) -> pd.DataFrame: ...
    def get_prediction(self) -> pd.DataFrame: ...
    def predict_exog_future(self, steps: int) -> pd.DataFrame: ...
    def forecast_short_single(self, step: int, exog: pd.DataFrame) -> dict: ...
    def compute_cache_key(self, extra: dict = None) -> str: ...
    def save_model_cache(self, cache_dir: str, cache_key: str) -> None: ...
    def load_model_cache(self, cache_dir: str, cache_key: str) -> bool: ...

    # 属性
    data: pd.DataFrame
    data_raw: pd.DataFrame
    food_weight: Any
    model_food_long: Any
    model_nonfood_long: Any
    train_end_date: Any
    best_long_exog: dict
    best_short_exog: dict
    long_params: dict
    short_params: dict
    train_window_months: int | None
    food_candidate: list
    nonfood_candidate: list
