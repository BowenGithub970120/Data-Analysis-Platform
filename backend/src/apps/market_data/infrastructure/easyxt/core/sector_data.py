"""
EasyXT 板块数据模块
==================
提供板块/行业数据查询功能，基于 akshare 数据源。

主要功能：
- 获取所有板块列表
- 获取板块成分股
- 获取板块行情数据
- 概念板块/行业板块区分
"""

import logging
from datetime import datetime
from typing import Any

from ._compat import akshare_available, get_akshare
from .exceptions import EasyXTDataError

logger = logging.getLogger(__name__)

_ak = get_akshare()


class SectorData:
    """板块数据查询类"""

    def __init__(self):
        self._source = "akshare" if akshare_available() else "mock"
        # 缓存板块列表
        self._sectors_cache: list[dict[str, Any]] = []
        self._cache_time: datetime | None = None

    def _check_source(self):
        if not akshare_available():
            raise EasyXTDataError("akshare not available for SectorData")

    def get_all_sectors(self, sector_type: str = "all") -> list[dict[str, Any]]:
        """
        获取所有板块列表

        Args:
            sector_type: 板块类型，"concept"(概念), "industry"(行业), "all"(全部)

        Returns:
            板块列表
        """
        try:
            self._check_source()
            sectors = []

            if sector_type in ("concept", "all"):
                # 概念板块
                df_concept = _ak.stock_board_concept_name_em()
                for _, row in df_concept.iterrows():
                    sectors.append(
                        {
                            "code": str(row.get("板块代码", "")),
                            "name": str(row.get("板块名称", "")),
                            "type": "concept",
                            "change_pct": float(row.get("涨跌幅", 0) or 0),
                        }
                    )

            if sector_type in ("industry", "all"):
                # 行业板块
                df_industry = _ak.stock_board_industry_name_em()
                for _, row in df_industry.iterrows():
                    sectors.append(
                        {
                            "code": str(row.get("板块代码", "")),
                            "name": str(row.get("板块名称", "")),
                            "type": "industry",
                            "change_pct": float(row.get("涨跌幅", 0) or 0),
                        }
                    )

            return sectors
        except Exception as e:
            logger.warning("[EasyXT] get_all_sectors failed: %s", e)
            return self._mock_sectors()

    def get_sector_stocks(self, sector_name: str) -> list[dict[str, Any]]:
        """
        获取板块成分股

        Args:
            sector_name: 板块名称

        Returns:
            成分股列表
        """
        try:
            self._check_source()

            # 尝试概念板块
            df = _ak.stock_board_concept_cons_em(symbol=sector_name)

            if df is None or df.empty:
                # 尝试行业板块
                df = _ak.stock_board_industry_cons_em(symbol=sector_name)

            if df is None or df.empty:
                return []

            result = []
            for _, row in df.iterrows():
                result.append(
                    {
                        "symbol": str(row.get("代码", "")),
                        "name": str(row.get("名称", "")),
                        "close_price": float(row.get("最新价", 0) or 0),
                        "change_pct": float(row.get("涨跌幅", 0) or 0),
                        "volume": float(row.get("成交量", 0) or 0),
                        "amount": float(row.get("成交额", 0) or 0),
                    }
                )
            return result
        except Exception as e:
            logger.warning("[EasyXT] get_sector_stocks failed [%s]: %s", sector_name, e)
            return []

    def get_sector_detail(self, sector_name: str) -> dict[str, Any]:
        """
        获取板块详情

        Args:
            sector_name: 板块名称

        Returns:
            板块详情
        """
        try:
            self._check_source()

            # 获取概念板块详情
            df = _ak.stock_board_concept_hist_em(
                symbol=sector_name, period="日k", start_date="20200101", end_date=datetime.now().strftime("%Y%m%d")
            )

            if df is None or df.empty:
                return self._mock_sector_detail(sector_name)

            # 取最新数据
            row = df.iloc[-1]

            return {
                "name": sector_name,
                "type": "concept",
                "date": str(row.get("日期", "")),
                "open": float(row.get("开盘", 0) or 0),
                "close": float(row.get("收盘", 0) or 0),
                "high": float(row.get("最高", 0) or 0),
                "low": float(row.get("最低", 0) or 0),
                "volume": float(row.get("成交量", 0) or 0),
                "amount": float(row.get("成交额", 0) or 0),
                "change_pct": float(row.get("涨跌幅", 0) or 0),
            }
        except Exception as e:
            logger.warning("[EasyXT] get_sector_detail failed [%s]: %s", sector_name, e)
            return self._mock_sector_detail(sector_name)

    def get_hot_sectors(self, count: int = 10) -> list[dict[str, Any]]:
        """
        获取热门板块排行

        Args:
            count: 返回条数

        Returns:
            热门板块列表
        """
        try:
            self._check_source()
            df = _ak.stock_board_concept_name_em()

            if df is None or df.empty:
                return []

            # 按涨跌幅排序取热门
            df_sorted = df.sort_values("涨跌幅", ascending=False).head(count)

            result = []
            for _, row in df_sorted.iterrows():
                result.append(
                    {
                        "code": str(row.get("板块代码", "")),
                        "name": str(row.get("板块名称", "")),
                        "change_pct": float(row.get("涨跌幅", 0) or 0),
                        "lead_stock": str(row.get("领涨股票", "")),
                    }
                )
            return result
        except Exception as e:
            logger.warning("[EasyXT] get_hot_sectors failed: %s", e)
            return []

    def get_industry_change_rank(self, count: int = 20) -> list[dict[str, Any]]:
        """
        获取行业涨跌幅排行

        Args:
            count: 返回条数

        Returns:
            行业排行列表
        """
        try:
            self._check_source()
            df = _ak.stock_board_industry_name_em()

            if df is None or df.empty:
                return []

            # 按涨跌幅排序
            df_sorted = df.sort_values("涨跌幅", ascending=False).head(count)

            result = []
            for _, row in df_sorted.iterrows():
                result.append(
                    {
                        "code": str(row.get("板块代码", "")),
                        "name": str(row.get("板块名称", "")),
                        "change_pct": float(row.get("涨跌幅", 0) or 0),
                        "turnover_rate": float(row.get("换手率", 0) or 0),
                    }
                )
            return result
        except Exception as e:
            logger.warning("[EasyXT] get_industry_change_rank failed: %s", e)
            return []

    def _mock_sectors(self) -> list[dict[str, Any]]:
        """返回模拟板块列表"""
        return [
            {"code": "BK0001", "name": "人工智能", "type": "concept", "change_pct": 3.25},
            {"code": "BK0002", "name": "新能源汽车", "type": "concept", "change_pct": 2.15},
            {"code": "BK0003", "name": "半导体", "type": "industry", "change_pct": 1.85},
            {"code": "BK0004", "name": "白酒", "type": "industry", "change_pct": -0.95},
        ]

    def _mock_sector_detail(self, sector_name: str) -> dict[str, Any]:
        """返回模拟板块详情"""
        import random

        return {
            "name": sector_name,
            "type": "concept",
            "date": datetime.now().strftime("%Y-%m-%d"),
            "open": 1000.0,
            "close": 1025.0 + random.uniform(-50, 50),
            "high": 1035.0,
            "low": 995.0,
            "volume": 100000000,
            "amount": 1000000000,
            "change_pct": random.uniform(-3, 5),
        }


# ── 全局单例 ───────────────────────────────────────────────────────────────────
_sector_data_instance: SectorData | None = None


def get_sector_data() -> SectorData:
    """获取板块数据实例"""
    global _sector_data_instance
    if _sector_data_instance is None:
        _sector_data_instance = SectorData()
    return _sector_data_instance
