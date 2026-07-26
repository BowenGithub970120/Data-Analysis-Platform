"""
EasyXT 龙虎榜数据模块
====================
提供龙虎榜数据查询功能，基于 akshare 数据源。

主要功能：
- 每日龙虎榜查询
- 个股历史龙虎榜
- 机构席位分析
- 营业部席位分析
- 热门席位分析
"""

import logging
from datetime import datetime, timedelta
from typing import Any

from ._compat import akshare_available, get_akshare
from .exceptions import EasyXTDataError

logger = logging.getLogger(__name__)

_ak = get_akshare()


class DragonTigerData:
    """龙虎榜数据查询类"""

    def __init__(self):
        self._source = "akshare" if akshare_available() else "mock"

    def _check_source(self):
        if not akshare_available():
            raise EasyXTDataError("akshare not available for DragonTiger data")

    def get_daily_list(self, date: str | None = None) -> list[dict[str, Any]]:
        """
        获取每日龙虎榜数据

        Args:
            date: 日期字符串，格式 YYYY-MM-DD，默认为最新日期

        Returns:
            龙虎榜数据列表
        """
        try:
            self._check_source()
            if date:
                df = _ak.stock_lhb_detail_em(date=date)
            else:
                df = _ak.stock_lhb_detail_em()

            result = []
            for _, row in df.iterrows():
                result.append(
                    {
                        "date": str(row.get("日期", "")),
                        "code": str(row.get("代码", "")),
                        "name": str(row.get("名称", "")),
                        "close_price": float(row.get("收盘价", 0) or 0),
                        "change_pct": float(row.get("涨跌幅", 0) or 0),
                        "reason": str(row.get("上榜原因", "")),
                        "buy_amount": float(row.get("龙虎榜买入金额", 0) or 0),
                        "sell_amount": float(row.get("龙虎榜卖出金额", 0) or 0),
                        "net_amount": float(row.get("龙虎榜净买入额", 0) or 0),
                        "amount": float(row.get("成交额", 0) or 0),
                    }
                )
            return result
        except Exception as e:
            logger.warning("[EasyXT] get_daily_list failed: %s, returning mock data", e)
            return self._mock_daily_list(date)

    def get_stock_history(
        self, stock_code: str, start_date: str | None = None, end_date: str | None = None, count: int = 10
    ) -> list[dict[str, Any]]:
        """
        获取个股历史龙虎榜数据

        Args:
            stock_code: 股票代码
            start_date: 开始日期
            end_date: 结束日期
            count: 返回条数

        Returns:
            历史龙虎榜数据列表
        """
        try:
            self._check_source()
            # 格式化股票代码
            if not stock_code.endswith(".SH") and not stock_code.endswith(".SZ"):
                if stock_code.startswith("6"):
                    stock_code = f"{stock_code}.SH"
                else:
                    stock_code = f"{stock_code}.SZ"

            # 使用 akshare 的个股龙虎榜接口
            df = _ak.stock_lhb_detail_daily_em(
                symbol=stock_code,
                start_date=start_date or (datetime.now() - timedelta(days=90)).strftime("%Y%m%d"),
                end_date=end_date or datetime.now().strftime("%Y%m%d"),
            )

            result = []
            for _, row in df.head(count).iterrows():
                result.append(
                    {
                        "date": str(row.get("日期", "")),
                        "code": str(row.get("代码", "")),
                        "name": str(row.get("名称", "")),
                        "close_price": float(row.get("收盘价", 0) or 0),
                        "change_pct": float(row.get("涨跌幅", 0) or 0),
                        "reason": str(row.get("上榜原因", "")),
                        "buy_amount": float(row.get("龙虎榜买入金额", 0) or 0),
                        "sell_amount": float(row.get("龙虎榜卖出金额", 0) or 0),
                    }
                )
            return result
        except Exception as e:
            logger.warning("[EasyXT] get_stock_history failed: %s", e)
            return []

    def get_institutional_rank(self, date: str | None = None, top_n: int = 50) -> list[dict[str, Any]]:
        """
        获取机构席位龙虎榜排行

        Args:
            date: 日期
            top_n: 返回前N条

        Returns:
            机构席位排行列表
        """
        try:
            self._check_source()
            df = _ak.stock_lhb_jgzz_sina(date=date or datetime.now().strftime("%Y%m%d"))

            result = []
            for _, row in df.head(top_n).iterrows():
                result.append(
                    {
                        "date": str(row.get("日期", "")),
                        "code": str(row.get("代码", "")),
                        "name": str(row.get("名称", "")),
                        "close_price": float(row.get("收盘价", 0) or 0),
                        "change_pct": float(row.get("涨跌幅", 0) or 0),
                        "buy_amount": float(row.get("机构买入", 0) or 0),
                        "sell_amount": float(row.get("机构卖出", 0) or 0),
                        "net_amount": float(row.get("机构净买", 0) or 0),
                    }
                )
            return result
        except Exception as e:
            logger.warning("[EasyXT] get_institutional_rank failed: %s", e)
            return []

    def get_broker_rank(self, date: str | None = None, top_n: int = 30) -> list[dict[str, Any]]:
        """
        获取营业部席位龙虎榜排行

        Args:
            date: 日期
            top_n: 返回前N条

        Returns:
            营业部席位排行列表
        """
        try:
            self._check_source()
            df = _ak.stock_lhb_yybph_em(date=date or datetime.now().strftime("%Y%m%d"))

            result = []
            for _, row in df.head(top_n).iterrows():
                result.append(
                    {
                        "date": str(row.get("日期", "")),
                        "broker": str(row.get("营业部", "")),
                        "buy_count": int(row.get("买入次数", 0) or 0),
                        "sell_count": int(row.get("卖出次数", 0) or 0),
                        "net_amount": float(row.get("净买额", 0) or 0),
                    }
                )
            return result
        except Exception as e:
            logger.warning("[EasyXT] get_broker_rank failed: %s", e)
            return []

    def analyze_stock(self, stock_code: str, days: int = 30) -> dict[str, Any]:
        """
        分析个股龙虎榜统计

        Args:
            stock_code: 股票代码
            days: 统计天数

        Returns:
            统计结果字典
        """
        history = self.get_stock_history(stock_code, count=days)

        if not history:
            return {
                "code": stock_code,
                "total_count": 0,
                "avg_change_pct": 0,
                "total_buy_amount": 0,
                "total_sell_amount": 0,
            }

        return {
            "code": stock_code,
            "total_count": len(history),
            "avg_change_pct": sum(h["change_pct"] for h in history) / len(history),
            "total_buy_amount": sum(h["buy_amount"] for h in history),
            "total_sell_amount": sum(h["sell_amount"] for h in history),
            "history": history[:5],  # 最近5条
        }

    def _mock_daily_list(self, date: str | None) -> list[dict[str, Any]]:
        """返回模拟数据用于测试"""
        return [
            {
                "date": date or datetime.now().strftime("%Y-%m-%d"),
                "code": "000001",
                "name": "平安银行",
                "close_price": 12.50,
                "change_pct": 5.23,
                "reason": "日涨幅偏离值达7%",
                "buy_amount": 123456789.0,
                "sell_amount": 98765432.0,
                "net_amount": 24691357.0,
                "amount": 500000000.0,
            },
            {
                "date": date or datetime.now().strftime("%Y-%m-%d"),
                "code": "600519",
                "name": "贵州茅台",
                "close_price": 1850.00,
                "change_pct": -3.21,
                "reason": "日跌幅偏离值达7%",
                "buy_amount": 87654321.0,
                "sell_amount": 150000000.0,
                "net_amount": -62345679.0,
                "amount": 800000000.0,
            },
        ]


# ── 全局单例 ───────────────────────────────────────────────────────────────────
_dragon_tiger_instance: DragonTigerData | None = None


def get_dragon_tiger() -> DragonTigerData:
    """获取龙虎榜数据实例"""
    global _dragon_tiger_instance
    if _dragon_tiger_instance is None:
        _dragon_tiger_instance = DragonTigerData()
    return _dragon_tiger_instance
