"""期货折价现货模型 - 命令处理器"""

from __future__ import annotations

import logging

from ..domain.entities import FuturesDiscountResult
from ..domain.interfaces import IFuturesDiscountRepository, IFuturesDiscountService
from .commands import CalculateCommand

logger = logging.getLogger(__name__)


def _forward_fill(data: dict[str, float], date_range: list[str]) -> dict[str, float]:
    """向前填充缺失日期的数据：如果某天无数据，使用最近的前一天数据

    Args:
        data: {date_str: value} 原始数据
        date_range: 完整日期范围（升序）

    Returns:
        填充后的 {date_str: value}
    """
    if not data:
        return {}
    sorted_dates = sorted(data.keys())
    prev_val = None
    result: dict[str, float] = {}
    for d in date_range:
        if d in sorted_dates:
            prev_val = data[d]
        if prev_val is not None:
            result[d] = prev_val
    return result


class FuturesDiscountCommandHandler:
    def __init__(self, service: IFuturesDiscountService, repository: IFuturesDiscountRepository):
        self._service = service
        self._repo = repository

    def handle_calculate(self, cmd: CalculateCommand) -> FuturesDiscountResult:
        p = cmd.params
        logger.info(
            "执行折算计算: futures=%s/%s (p%g) spot=%s/%s (p%g) %s~%s",
            p.futures_origin,
            p.futures_part,
            p.futures_percentile,
            p.spot_origin,
            p.spot_part,
            p.spot_percentile,
            cmd.start_date,
            cmd.end_date,
        )

        # 获取原始数据
        futures_raw = self._repo.get_futures_prices(
            p.futures_origin,
            p.futures_part,
            p.futures_percentile,
            cmd.start_date,
            cmd.end_date,
            p.futures_data_sources,
        )
        spot_raw = self._repo.get_spot_prices(
            p.spot_origin,
            p.spot_part,
            p.spot_percentile,
            cmd.start_date,
            cmd.end_date,
            p.spot_data_sources,
            p.spot_factory_code or None,
        )
        exchange_raw = self._repo.get_exchange_rates(cmd.start_date, cmd.end_date)

        # 以三源实际日期的并集为范围，不补齐无数据的日历空白
        all_dates = sorted(set(futures_raw.keys()) | set(spot_raw.keys()) | set(exchange_raw.keys()))

        # 向前填充空缺日期的数值
        futures_data = _forward_fill(futures_raw, all_dates)
        spot_data = _forward_fill(spot_raw, all_dates)
        exchange_rates = _forward_fill(exchange_raw, all_dates)

        points = self._service.calculate(cmd.params, futures_data, spot_data, exchange_rates)

        avg_spread = sum(p.spread for p in points) / len(points) if points else 0.0
        avg_spread_rate = sum(p.spread_rate for p in points) / len(points) if points else 0.0

        return FuturesDiscountResult(
            points=points,
            avg_spread=round(avg_spread, 2),
            avg_spread_rate=round(avg_spread_rate, 2),
        )
