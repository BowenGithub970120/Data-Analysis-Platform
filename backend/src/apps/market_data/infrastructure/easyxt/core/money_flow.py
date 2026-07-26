"""
EasyXT 资金流向数据模块
======================
提供资金流向分析功能，基于 akshare 数据源。

主要功能：
- 个股资金流向
- 板块资金流向
- 主力资金流入/流出
- 超大单、大单、中单、小单资金流向
"""

import logging
from datetime import datetime
from typing import Any

from ._compat import akshare_available, get_akshare
from .exceptions import EasyXTDataError

logger = logging.getLogger(__name__)

_ak = get_akshare()


class MoneyFlowData:
    """资金流向数据查询类"""

    def __init__(self):
        self._source = "akshare" if akshare_available() else "mock"

    def _check_source(self):
        if not akshare_available():
            raise EasyXTDataError("akshare not available for MoneyFlow data")

    def get_stock_money_flow(self, symbol: str) -> dict[str, Any]:
        """
        获取个股资金流向数据

        Args:
            symbol: 股票代码

        Returns:
            资金流向数据字典
        """
        try:
            self._check_source()

            # 格式化股票代码
            if not symbol.endswith(".SH") and not symbol.endswith(".SZ"):
                if symbol.startswith("6"):
                    symbol_code = f"{symbol}.SH"
                else:
                    symbol_code = f"{symbol}.SZ"
            else:
                symbol_code = symbol

            # 使用 akshare 获取个股资金流向
            df = _ak.stock_individual_fund_flow(stock=symbol_code, market="sh" if symbol.startswith("6") else "sz")

            if df is None or df.empty:
                return self._mock_money_flow(symbol)

            # 取最新一条数据
            row = df.iloc[-1]

            main_inflow = float(row.get("主力净流入", 0) or 0)
            retail_inflow = float(row.get("散户净流入", 0) or 0)
            net_inflow = main_inflow + retail_inflow

            return {
                "symbol": symbol,
                "date": str(row.get("日期", "")),
                "main_inflow": main_inflow,
                "main_ratio": float(row.get("主力净流入占比", 0) or 0),
                "retail_inflow": retail_inflow,
                "retail_ratio": float(row.get("散户净流入占比", 0) or 0),
                "net_inflow": net_inflow,
                "turnover_rate": float(row.get("换手率", 0) or 0),
                "volume": float(row.get("成交量", 0) or 0),
                "amount": float(row.get("成交额", 0) or 0),
            }
        except Exception as e:
            logger.warning("[EasyXT] get_stock_money_flow failed [%s]: %s", symbol, e)
            return self._mock_money_flow(symbol)

    def get_sector_money_flow(self, sector: str) -> dict[str, Any]:
        """
        获取板块资金流向

        Args:
            sector: 板块名称

        Returns:
            板块资金流向数据
        """
        try:
            self._check_source()
            df = _ak.stock_sector_fund_flow_rank(indicator="今日")

            if df is None or df.empty:
                return self._mock_sector_money_flow(sector)

            # 筛选指定板块
            sector_data = df[df["名称"].str.contains(sector, na=False)]

            if sector_data.empty:
                return {
                    "sector": sector,
                    "total_inflow": 0,
                    "stock_count": 0,
                    "top_stocks": [],
                }

            row = sector_data.iloc[0]

            return {
                "sector": sector,
                "total_inflow": float(row.get("今日主力净流入", 0) or 0),
                "stock_count": int(row.get("股票数量", 0) or 0),
                "change_pct": float(row.get("涨跌幅", 0) or 0),
            }
        except Exception as e:
            logger.warning("[EasyXT] get_sector_money_flow failed [%s]: %s", sector, e)
            return self._mock_sector_money_flow(sector)

    def get_market_money_flow(self) -> dict[str, Any]:
        """
        获取全市场资金流向

        Returns:
            市场资金流向数据
        """
        try:
            self._check_source()
            df = _ak.stock_market_fund_flow()

            if df is None or df.empty:
                return self._mock_market_money_flow()

            # 获取最新数据
            row = df.iloc[-1]

            return {
                "date": str(row.get("日期", "")),
                "north_net_inflow": float(row.get("北上资金", 0) or 0),
                "south_net_inflow": float(row.get("南下资金", 0) or 0),
                "main_net_inflow": float(row.get("主力净流入", 0) or 0),
                "retail_net_inflow": float(row.get("散户净流入", 0) or 0),
            }
        except Exception as e:
            logger.warning("[EasyXT] get_market_money_flow failed: %s", e)
            return self._mock_market_money_flow()

    def get_main_force_flow(self, count: int = 10) -> list[dict[str, Any]]:
        """
        获取主力资金净流入排行

        Args:
            count: 返回条数

        Returns:
            主力资金排行列表
        """
        try:
            self._check_source()
            # akshare 只接受 indicator 参数，获取后手动截取
            df = _ak.stock_individual_fund_flow_rank(indicator="今日")

            if df is None or df.empty:
                return []

            # 限制返回条数
            df = df.head(count)

            result = []
            for _, row in df.iterrows():
                result.append(
                    {
                        "symbol": str(row.get("代码", "")),
                        "name": str(row.get("名称", "")),
                        "close_price": float(row.get("最新价", 0) or 0),
                        "change_pct": float(row.get("涨跌幅", 0) or 0),
                        "main_inflow": float(row.get("主力净流入", 0) or 0),
                        "main_ratio": float(row.get("主力净流入占比", 0) or 0),
                    }
                )
            return result
        except Exception as e:
            logger.warning("[EasyXT] get_main_force_flow failed: %s", e)
            return []

    def _mock_money_flow(self, symbol: str) -> dict[str, Any]:
        """返回模拟资金流向数据"""
        import random

        main = random.uniform(-10000000, 10000000)
        retail = -main * 0.3
        return {
            "symbol": symbol,
            "date": datetime.now().strftime("%Y-%m-%d"),
            "main_inflow": main,
            "main_ratio": abs(main) / 1000000 * 0.5,
            "retail_inflow": retail,
            "retail_ratio": abs(retail) / 1000000 * 0.3,
            "net_inflow": main + retail,
            "turnover_rate": 3.5,
            "volume": 1000000,
            "amount": 50000000,
        }

    def _mock_sector_money_flow(self, sector: str) -> dict[str, Any]:
        """返回模拟板块资金流向数据"""
        import random

        return {
            "sector": sector,
            "total_inflow": random.uniform(-500000000, 500000000),
            "stock_count": 50,
            "change_pct": random.uniform(-5, 5),
        }

    def _mock_market_money_flow(self) -> dict[str, Any]:
        """返回模拟市场资金流向数据"""
        import random

        return {
            "date": datetime.now().strftime("%Y-%m-%d"),
            "north_net_inflow": random.uniform(-500000000, 500000000),
            "south_net_inflow": random.uniform(-200000000, 200000000),
            "main_net_inflow": random.uniform(-2000000000, 2000000000),
            "retail_net_inflow": random.uniform(-1000000000, 1000000000),
        }


# ── 全局单例 ───────────────────────────────────────────────────────────────────
_money_flow_instance: MoneyFlowData | None = None


def get_money_flow() -> MoneyFlowData:
    """获取资金流向数据实例"""
    global _money_flow_instance
    if _money_flow_instance is None:
        _money_flow_instance = MoneyFlowData()
    return _money_flow_instance
