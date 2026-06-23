"""期货折价现货模型 - 领域服务"""

from __future__ import annotations

from .entities import CalculationParams, SpotConvertedPoint


class FuturesDiscountService:
    """核心计算服务"""

    def calculate(
        self,
        params: CalculationParams,
        futures_data: dict[str, float],
        spot_data: dict[str, float],
        exchange_rates: dict[str, float],
    ) -> list[SpotConvertedPoint]:
        """
        计算现货折算价并与现货价对比。

        现货折算价 = 期货价 × 汇率 × (1+关税税率) × (1+增值税税率) + 资金成本 + 各项费用
        资金成本 = 年化资金成本率 × 加权占用天数 × 期货价(USD) × 汇率

        Args:
            params: 计算参数
            futures_data: {date: futures_price}
            spot_data: {date: spot_price}
            exchange_rates: {date: rate}

        Returns:
            list[SpotConvertedPoint]: 按日期排序的结果列表
        """
        if not params.is_payment_ratio_valid:
            raise ValueError("付款比例之和不等于100%，无法计算")

        funding_cost_coefficient = params.funding_cost

        # 取三个数据源的日期交集
        common_dates = sorted(set(futures_data.keys()) & set(spot_data.keys()) & set(exchange_rates.keys()))

        results = []
        for d in common_dates:
            futures_price = futures_data[d]
            spot_price = spot_data[d]
            rate = exchange_rates[d]

            tariff_factor = 1.0 + params.tariff_rate / 100.0
            vat_factor = 1.0 + params.vat_rate / 100.0
            funding_cost_absolute = futures_price * rate * funding_cost_coefficient

            converted_price = (
                futures_price * rate * tariff_factor * vat_factor + funding_cost_absolute + params.misc_fees
            )
            spread = spot_price - converted_price
            spread_rate = (spread / converted_price * 100.0) if converted_price != 0 else 0.0

            results.append(
                SpotConvertedPoint(
                    date=d,
                    futures_price=round(futures_price, 2),
                    spot_price=round(spot_price, 2),
                    exchange_rate=round(rate, 4),
                    converted_price=round(converted_price, 2),
                    spread=round(spread, 2),
                    spread_rate=round(spread_rate, 2),
                )
            )

        return results

    def get_default_params(self) -> CalculationParams:
        """获取默认参数"""
        return CalculationParams()
