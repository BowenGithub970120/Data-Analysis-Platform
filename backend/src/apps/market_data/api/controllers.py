"""市场数据上下文 - API 控制器

命名约定：
  - market_data_router: 市场数据 CRUD（/api/v1/market-data/data/*）
  - 与 market_product_router（/api/v1/market-data/products/*）共享 prefix，路径不冲突
"""

# ── router 注册元信息（声明式配置，被 router_registry 消费）──
__router_meta__ = {
    "market_data_router": {"domain": "MarketData"},
}

from datetime import date

from fastapi import APIRouter, Depends

from backend.src.apps import ROUTER_PREFIX
from backend.src.shared.core.auth import get_current_user
from backend.src.shared.core.permissions import require_perm_async

from ..application.commands import SaveMarketDataCommand
from ..application.queries import ListMarketDataQuery
from ..domain.services import MarketDataService
from ..infrastructure.repositories import InMemoryMarketDataRepository, InMemorySymbolRepository
from .schemas import (
    LatestPriceResponse,
    MarketDataCreate,
    MarketDataResponse,
)

market_data_router = APIRouter(
    prefix=f"{ROUTER_PREFIX}/market-data/data", tags=["市场数据"], dependencies=[Depends(get_current_user)]
)


# 依赖注入（简化版）
def get_repos():
    return InMemoryMarketDataRepository(), InMemorySymbolRepository()


@market_data_router.post("", response_model=MarketDataResponse)
@require_perm_async("market_data:api:add")
async def create_market_data(request: MarketDataCreate):
    """创建市场数据"""
    data_repo, symbol_repo = get_repos()

    command = SaveMarketDataCommand(
        symbol=request.symbol,
        asset_type=request.asset_type,
        trade_date=request.trade_date,
        open=request.open,
        high=request.high,
        low=request.low,
        close=request.close,
        volume=request.volume,
        amount=request.amount,
        data_source=request.data_source,
    )

    from ..application.command_handlers import MarketDataCommandHandler

    handler = MarketDataCommandHandler(data_repo, symbol_repo)
    data = handler.handle_save_market_data(command)

    return MarketDataResponse(
        id=data.id,
        symbol=data.symbol,
        asset_type=data.asset_type.value,
        trade_date=data.trade_date,
        open=data.open,
        high=data.high,
        low=data.low,
        close=data.close,
        volume=data.volume,
        amount=data.amount,
        change=data.change,
        change_rate=data.change_rate,
        is_up=data.is_up,
        data_source=data.data_source.value,
        created_at=data.created_at,
    )


@market_data_router.get("/{symbol}", response_model=list[MarketDataResponse])
async def get_market_data_list(
    symbol: str,
    start_date: date,
    end_date: date,
):
    """获取市场数据列表"""
    data_repo, symbol_repo = get_repos()
    service = MarketDataService(data_repo, symbol_repo)

    query = ListMarketDataQuery(
        symbol=symbol,
        start_date=start_date,
        end_date=end_date,
    )

    from ..application.query_handlers import MarketDataQueryHandler

    handler = MarketDataQueryHandler(data_repo, symbol_repo, service)
    data_list = handler.handle_list_market_data(query)

    return [
        MarketDataResponse(
            id=data.id,
            symbol=data.symbol,
            asset_type=data.asset_type.value,
            trade_date=data.trade_date,
            open=data.open,
            high=data.high,
            low=data.low,
            close=data.close,
            volume=data.volume,
            amount=data.amount,
            change=data.change,
            change_rate=data.change_rate,
            is_up=data.is_up,
            data_source=data.data_source.value,
            created_at=data.created_at,
        )
        for data in data_list
    ]


@market_data_router.get("/price/{symbol}", response_model=LatestPriceResponse)
async def get_latest_price(symbol: str):
    """获取最新价格"""
    data_repo, symbol_repo = get_repos()
    service = MarketDataService(data_repo, symbol_repo)

    price = service.get_latest_price(symbol)

    return LatestPriceResponse(symbol=symbol, price=price)
