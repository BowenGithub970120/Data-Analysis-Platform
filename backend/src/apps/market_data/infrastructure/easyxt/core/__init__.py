"""
EasyXT 核心库适配模块
====================
将 EasyXT 的 QMT API 封装能力非侵入式地集成到现有项目中。

此包提供：
- QMT/xtquant API 的轻量级封装
- 统一的数据获取接口
- 标准化的交易接口（需要 xtquant 环境）
- 高级交易功能（条件单、批量下单、风控）
- 龙虎榜数据
- 资金流向分析
- 板块数据
- 实盘策略框架

使用方式：
    # 统一入口（推荐）
    from backend.easyxt_core import EasyXT
    client = EasyXT()
    data = client.get_kline("000001.SZ", "1d", count=100)

    # 简版入口
    from backend.easyxt_core import EasyXTClient, DataAPI
    client = EasyXTClient()
    data = client.data.get_market_data("000001.SZ", "1d", count=100)

    # 龙虎榜数据
    from backend.src.apps.market_data.infrastructure.easyxt.core.dragon_tiger import DragonTigerData
    dt = DragonTigerData()
    data = dt.get_daily_list()

    # 资金流向
    from backend.src.apps.market_data.infrastructure.easyxt.core.money_flow import MoneyFlowData
    mf = MoneyFlowData()
    data = mf.get_stock_money_flow("000001.SZ")

注意：
    - 交易相关功能需要安装 xtquant，详见 requirements_easyxt.txt
    - 不安装 xtquant 时，仅可用数据查询的模拟/备用数据源模式
"""

from backend.src.apps.market_data.infrastructure.easyxt.core.api import (  # 统一 API 入口（EasyXTClient 是别名）
    EasyXT,
    EasyXTClient,
)
from backend.src.apps.market_data.infrastructure.easyxt.core.data_api import DataAPI

# 新增模块导出
from backend.src.apps.market_data.infrastructure.easyxt.core.dragon_tiger import DragonTigerData, get_dragon_tiger
from backend.src.apps.market_data.infrastructure.easyxt.core.exceptions import (
    EasyXTConnectionError,
    EasyXTDataError,
    EasyXTError,
    EasyXTTradeError,
)
from backend.src.apps.market_data.infrastructure.easyxt.core.money_flow import MoneyFlowData, get_money_flow
from backend.src.apps.market_data.infrastructure.easyxt.core.sector_data import SectorData, get_sector_data
from backend.src.apps.market_data.infrastructure.easyxt.core.trade_api import OrderSide, OrderType, TradeAPI
from backend.src.apps.market_data.infrastructure.easyxt.core.utils import (
    format_symbol,
    parse_period,
    safe_float,
    safe_int,
)

__version__ = "1.3.0"
__all__ = [
    # 统一入口
    "EasyXT",
    # 客户端
    "EasyXTClient",
    # 数据API
    "DataAPI",
    # 交易API
    "TradeAPI",
    "OrderType",
    "OrderSide",
    # 工具函数
    "format_symbol",
    "parse_period",
    "safe_float",
    "safe_int",
    # 异常
    "EasyXTError",
    "EasyXTConnectionError",
    "EasyXTDataError",
    "EasyXTTradeError",
    # 龙虎榜
    "DragonTigerData",
    "get_dragon_tiger",
    # 资金流向
    "MoneyFlowData",
    "get_money_flow",
    # 板块数据
    "SectorData",
    "get_sector_data",
]
