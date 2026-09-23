"""交易上下文 - API 控制器"""

from fastapi import APIRouter, Depends

from backend.src.apps import ROUTER_PREFIX
from backend.src.shared.core.auth import get_current_user
from backend.src.shared.core.permissions import require_perm_async

from ..application.commands import CreateOrderCommand
from ..application.queries import ListOrdersQuery, ListPositionsQuery
from ..infrastructure.repositories import InMemoryOrderRepository, InMemoryPositionRepository
from .schemas import OrderCreate, OrderResponse, PositionResponse

router = APIRouter(prefix=f"{ROUTER_PREFIX}/trading", tags=["交易"], dependencies=[Depends(get_current_user)])


def get_repos():
    return InMemoryOrderRepository(), InMemoryPositionRepository()


@router.post("/orders", response_model=OrderResponse)
@require_perm_async("trading:order:add")
async def create_order(request: OrderCreate):
    """创建订单"""
    from ..application.command_handlers import TradingCommandHandler

    order_repo, position_repo = get_repos()
    handler = TradingCommandHandler(order_repo, position_repo)

    command = CreateOrderCommand(
        symbol=request.symbol,
        side=request.side,
        order_type=request.order_type,
        quantity=request.quantity,
        price=request.price,
    )

    order = handler.handle_create_order(command)
    return OrderResponse(**order.to_dict())


@router.get("/orders", response_model=list[OrderResponse])
async def list_orders(symbol: str | None = None):
    """获取订单列表"""
    from ..application.query_handlers import TradingQueryHandler

    order_repo, position_repo = get_repos()
    handler = TradingQueryHandler(order_repo, position_repo)

    query = ListOrdersQuery(symbol=symbol)
    orders = handler.handle_list_orders(query)

    return [OrderResponse(**o.to_dict()) for o in orders]


@router.get("/positions", response_model=list[PositionResponse])
async def list_positions():
    """获取持仓列表"""
    from ..application.query_handlers import TradingQueryHandler

    order_repo, position_repo = get_repos()
    handler = TradingQueryHandler(order_repo, position_repo)

    query = ListPositionsQuery()
    positions = handler.handle_list_positions(query)

    return [
        PositionResponse(
            symbol=p.symbol,
            quantity=p.quantity,
            avg_cost=p.avg_cost,
            current_price=p.current_price,
            market_value=p.market_value,
            unrealized_pnl=p.unrealized_pnl,
            unrealized_pnl_rate=p.unrealized_pnl_rate,
        )
        for p in positions
    ]
