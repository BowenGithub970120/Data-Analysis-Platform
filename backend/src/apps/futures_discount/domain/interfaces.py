"""期货折价现货模型 - 仓库接口"""

from __future__ import annotations

from abc import ABC, abstractmethod

from .entities import CalculationParams, SpotConvertedPoint


class IFuturesDiscountRepository(ABC):
    """数据仓库接口"""

    @abstractmethod
    def get_data_sources(self, supply_type: str) -> list[str]:
        """获取指定供货类型的数据来源列表"""
        ...

    @abstractmethod
    def get_origins(self, supply_type: str, data_sources: list[str] | None = None) -> list[str]:
        """获取指定供货类型的产地列表"""
        ...

    @abstractmethod
    def get_parts(self, supply_type: str, origin: str, data_sources: list[str] | None = None) -> list[str]:
        """获取指定产地+供货类型的部位列表"""
        ...

    @abstractmethod
    def get_factory_codes(
        self,
        supply_type: str,
        origin: str,
        part: str,
        data_sources: list[str] | None = None,
    ) -> list[str]:
        """获取指定产地+部位+供货类型的厂号列表"""
        ...

    @abstractmethod
    def get_futures_prices(
        self,
        origin: str,
        part: str,
        percentile: float,
        start_date: str,
        end_date: str,
        data_sources: list[str] | None = None,
    ) -> dict[str, float]:
        """获取期货价格（指定百分位），返回 {date_str: price}"""
        ...

    @abstractmethod
    def get_spot_prices(
        self,
        origin: str,
        part: str,
        percentile: float,
        start_date: str,
        end_date: str,
        data_sources: list[str] | None = None,
        factory_code: str | None = None,
    ) -> dict[str, float]:
        """获取现货价格（指定百分位，必孚+牧集取并集），返回 {date_str: price}"""
        ...

    @abstractmethod
    def get_exchange_rates(self, start_date: str, end_date: str) -> dict[str, float]:
        """从牧集宏观数据获取美元兑人民币汇率，返回 {date_str: rate}"""
        ...


class IFuturesDiscountService(ABC):
    """计算服务接口"""

    @abstractmethod
    def calculate(
        self,
        params: CalculationParams,
        futures_data: dict[str, float],
        spot_data: dict[str, float],
        exchange_rates: dict[str, float],
    ) -> list[SpotConvertedPoint]:
        """执行折算计算"""
        ...
