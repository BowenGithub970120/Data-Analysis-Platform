"""库存分析API层 - 控制器定义

定义FastAPI路由和控制器（Controller Pattern）

路由设计（统一到 DDD）：
  - /products/*    产品 CRUD
  - /warehouses/*  仓库 CRUD
  - /records/*     库存记录 CRUD
  - /scale         库存规模分析（来自 legacy routers/system/inventory.py）
  - /structure     库存结构分析（来自 legacy）
  - /location      库存区位分析（来自 legacy）
"""

from fastapi import APIRouter, Depends, HTTPException, Query

from backend.core.auth import get_current_user
from backend.core.permissions import require_perm, require_perm_async

from ..application.command_handlers import (
    InventoryCommandHandler,
    ProductCommandHandler,
    WarehouseCommandHandler,
)
from ..application.commands import (
    CreateInventoryRecordCommand,
    CreateProductCommand,
    CreateWarehouseCommand,
    DeleteInventoryRecordCommand,
    DeleteProductCommand,
    DeleteWarehouseCommand,
    SetInventoryThresholdsCommand,
    UpdateInventoryCommand,
    UpdateProductCommand,
    UpdateWarehouseCommand,
)
from ..application.queries import (
    GetInventoryRecordQuery,
    GetInventorySummaryQuery,
    GetProductQuery,
    GetWarehouseQuery,
    ListInventoryByProductQuery,
    ListInventoryByWarehouseQuery,
    ListLowStockQuery,
    ListOutOfStockQuery,
    ListProductsQuery,
    ListWarehousesQuery,
)
from ..application.query_handlers import (
    InventoryQueryHandler,
    ProductQueryHandler,
    WarehouseQueryHandler,
)
from ..domain.repositories import (
    InventoryRecordRepository,
    ProductRepository,
    WarehouseRepository,
)
from ..infrastructure.computation import (  # noqa: E402
    compute_inventory_location,
    compute_inventory_scale,
    compute_inventory_structure,
)
from .schemas import (
    InventoryRecordCreateRequest,
    InventoryRecordResponse,
    InventorySummaryResponse,
    InventoryThresholdsRequest,
    InventoryUpdateRequest,
    ProductCreateRequest,
    ProductResponse,
    ProductUpdateRequest,
    WarehouseCreateRequest,
    WarehouseResponse,
    WarehouseUpdateRequest,
)

# 创建路由器
router = APIRouter(prefix="/api/v1/inventory", tags=["inventory"], dependencies=[Depends(get_current_user)])


# ==================== 依赖注入 ====================


def get_product_repository() -> ProductRepository:
    """获取产品仓储（依赖注入）"""
    from ..infrastructure.repositories import SQLiteProductRepository

    return SQLiteProductRepository()


def get_warehouse_repository() -> WarehouseRepository:
    """获取仓库仓储（依赖注入）"""
    from ..infrastructure.repositories import SQLiteWarehouseRepository

    return SQLiteWarehouseRepository()


def get_inventory_repository() -> InventoryRecordRepository:
    """获取库存记录仓储（依赖注入）"""
    from ..infrastructure.repositories import SQLiteInventoryRecordRepository

    return SQLiteInventoryRecordRepository()


def get_product_command_handler() -> ProductCommandHandler:
    """获取产品命令处理器（依赖注入）"""
    return ProductCommandHandler(get_product_repository())


def get_warehouse_command_handler() -> WarehouseCommandHandler:
    """获取仓库命令处理器（依赖注入）"""
    return WarehouseCommandHandler(get_warehouse_repository())


def get_inventory_command_handler() -> InventoryCommandHandler:
    """获取库存记录命令处理器（依赖注入）"""
    return InventoryCommandHandler(
        get_inventory_repository(),
        get_product_repository(),
        get_warehouse_repository(),
    )


def get_product_query_handler() -> ProductQueryHandler:
    """获取产品查询处理器（依赖注入）"""
    return ProductQueryHandler(get_product_repository())


def get_warehouse_query_handler() -> WarehouseQueryHandler:
    """获取仓库查询处理器（依赖注入）"""
    return WarehouseQueryHandler(get_warehouse_repository())


def get_inventory_query_handler() -> InventoryQueryHandler:
    """获取库存记录查询处理器（依赖注入）"""
    return InventoryQueryHandler(get_inventory_repository(), get_product_repository())


# ==================== 产品API ====================


@router.post("/products", response_model=ProductResponse)
@require_perm('inventory:api:add')
def create_product(
    request: ProductCreateRequest,
    handler: ProductCommandHandler = Depends(get_product_command_handler),
):
    """创建产品"""
    command = CreateProductCommand(
        name=request.name,
        sku=request.sku,
        description=request.description,
        category=request.category,
        price=request.price,
        cost=request.cost,
    )
    product = handler.handle_create_product(command)
    return ProductResponse(**product.to_dict())


@router.get("/products", response_model=list[ProductResponse])
def list_products(
    skip: int = 0,
    limit: int = 100,
    category: str = None,
    search: str = None,
    handler: ProductQueryHandler = Depends(get_product_query_handler),
):
    """列出产品"""
    query = ListProductsQuery(skip=skip, limit=limit, category=category, search=search)
    products = handler.handle_list_products(query)
    return [ProductResponse(**p.to_dict()) for p in products]


@router.get("/products/{product_id}", response_model=ProductResponse)
def get_product(
    product_id: str,
    handler: ProductQueryHandler = Depends(get_product_query_handler),
):
    """获取产品详情"""
    query = GetProductQuery(product_id=product_id)
    product = handler.handle_get_product(query)
    if not product:
        raise HTTPException(status_code=404, detail="Product not found")
    return ProductResponse(**product.to_dict())


@router.put("/products/{product_id}", response_model=ProductResponse)
@require_perm('inventory:api:edit')
def update_product(
    product_id: str,
    request: ProductUpdateRequest,
    handler: ProductCommandHandler = Depends(get_product_command_handler),
):
    """更新产品"""
    command = UpdateProductCommand(
        product_id=product_id,
        name=request.name,
        description=request.description,
        category=request.category,
        price=request.price,
        cost=request.cost,
        sku=request.sku,
    )
    product = handler.handle_update_product(command)
    return ProductResponse(**product.to_dict())


@router.delete("/products/{product_id}")
@require_perm('inventory:api:delete')
def delete_product(
    product_id: str,
    handler: ProductCommandHandler = Depends(get_product_command_handler),
):
    """删除产品"""
    command = DeleteProductCommand(product_id=product_id)
    success = handler.handle_delete_product(command)
    if not success:
        raise HTTPException(status_code=404, detail="Product not found")
    return {"success": True, "message": "Product deleted successfully"}


# ==================== 仓库API ====================


@router.post("/warehouses", response_model=WarehouseResponse)
@require_perm('inventory:api:add')
def create_warehouse(
    request: WarehouseCreateRequest,
    handler: WarehouseCommandHandler = Depends(get_warehouse_command_handler),
):
    """创建仓库"""
    command = CreateWarehouseCommand(
        name=request.name,
        location=request.location,
        capacity=request.capacity,
        manager=request.manager,
        contact=request.contact,
    )
    warehouse = handler.handle_create_warehouse(command)
    return WarehouseResponse(**warehouse.to_dict())


@router.get("/warehouses", response_model=list[WarehouseResponse])
def list_warehouses(
    skip: int = 0,
    limit: int = 100,
    enabled_only: bool = False,
    handler: WarehouseQueryHandler = Depends(get_warehouse_query_handler),
):
    """列出仓库"""
    query = ListWarehousesQuery(skip=skip, limit=limit, enabled_only=enabled_only)
    warehouses = handler.handle_list_warehouses(query)
    return [WarehouseResponse(**w.to_dict()) for w in warehouses]


@router.get("/warehouses/{warehouse_id}", response_model=WarehouseResponse)
def get_warehouse(
    warehouse_id: str,
    handler: WarehouseQueryHandler = Depends(get_warehouse_query_handler),
):
    """获取仓库详情"""
    query = GetWarehouseQuery(warehouse_id=warehouse_id)
    warehouse = handler.handle_get_warehouse(query)
    if not warehouse:
        raise HTTPException(status_code=404, detail="Warehouse not found")
    return WarehouseResponse(**warehouse.to_dict())


@router.put("/warehouses/{warehouse_id}", response_model=WarehouseResponse)
@require_perm('inventory:api:edit')
def update_warehouse(
    warehouse_id: str,
    request: WarehouseUpdateRequest,
    handler: WarehouseCommandHandler = Depends(get_warehouse_command_handler),
):
    """更新仓库"""
    command = UpdateWarehouseCommand(
        warehouse_id=warehouse_id,
        name=request.name,
        location=request.location,
        capacity=request.capacity,
        manager=request.manager,
        contact=request.contact,
        enabled=request.enabled,
    )
    warehouse = handler.handle_update_warehouse(command)
    return WarehouseResponse(**warehouse.to_dict())


@router.delete("/warehouses/{warehouse_id}")
@require_perm('inventory:api:delete')
def delete_warehouse(
    warehouse_id: str,
    handler: WarehouseCommandHandler = Depends(get_warehouse_command_handler),
):
    """删除仓库"""
    command = DeleteWarehouseCommand(warehouse_id=warehouse_id)
    success = handler.handle_delete_warehouse(command)
    if not success:
        raise HTTPException(status_code=404, detail="Warehouse not found")
    return {"success": True, "message": "Warehouse deleted successfully"}


# ==================== 库存记录API ====================


@router.get("/records", response_model=list[InventoryRecordResponse])
def list_inventory_records(
    product_id: str = None,
    warehouse_id: str = None,
    low_stock: bool = False,
    keyword: str = None,
    handler: InventoryQueryHandler = Depends(get_inventory_query_handler),
):
    """列出库存记录（通用查询，支持按产品/仓库/低库存筛选）"""
    if low_stock:
        query = ListLowStockQuery(warehouse_id=warehouse_id)
        records = handler.handle_list_low_stock(query)
    elif product_id:
        query = ListInventoryByProductQuery(product_id=product_id)
        records = handler.handle_list_inventory_by_product(query)
    elif warehouse_id:
        query = ListInventoryByWarehouseQuery(warehouse_id=warehouse_id)
        records = handler.handle_list_inventory_by_warehouse(query)
    else:
        # 返回空列表或全部记录（受 limit 限制）
        query = ListProductsQuery(skip=0, limit=100, category=None, search=keyword)
        records = []
    return [InventoryRecordResponse(**r.to_dict()) for r in records]


@router.post("/records", response_model=InventoryRecordResponse)
@require_perm('inventory:api:add')
def create_inventory_record(
    request: InventoryRecordCreateRequest,
    handler: InventoryCommandHandler = Depends(get_inventory_command_handler),
):
    """创建库存记录"""
    command = CreateInventoryRecordCommand(
        product_id=request.productId,
        warehouse_id=request.warehouseId,
        quantity=request.quantity,
        min_quantity=request.minQuantity,
        max_quantity=request.maxQuantity,
    )
    record = handler.handle_create_inventory_record(command)
    return InventoryRecordResponse(**record.to_dict())


@router.get("/records/{record_id}", response_model=InventoryRecordResponse)
def get_inventory_record(
    record_id: str,
    handler: InventoryQueryHandler = Depends(get_inventory_query_handler),
):
    """获取库存记录详情"""
    query = GetInventoryRecordQuery(record_id=record_id)
    record = handler.handle_get_inventory_record(query)
    if not record:
        raise HTTPException(status_code=404, detail="Inventory record not found")
    return InventoryRecordResponse(**record.to_dict())


@router.put("/records/{record_id}", response_model=InventoryRecordResponse)
@require_perm('inventory:api:edit')
def update_inventory(
    record_id: str,
    request: InventoryUpdateRequest,
    handler: InventoryCommandHandler = Depends(get_inventory_command_handler),
):
    """更新库存（入库/出库/调整）"""
    command = UpdateInventoryCommand(
        record_id=record_id,
        action=request.action,
        quantity=request.quantity,
    )
    record = handler.handle_update_inventory(command)
    return InventoryRecordResponse(**record.to_dict())


@router.put("/records/{record_id}/thresholds", response_model=InventoryRecordResponse)
@require_perm('inventory:api:edit')
def set_inventory_thresholds(
    record_id: str,
    request: InventoryThresholdsRequest,
    handler: InventoryCommandHandler = Depends(get_inventory_command_handler),
):
    """设置库存阈值"""
    command = SetInventoryThresholdsCommand(
        record_id=record_id,
        min_quantity=request.minQuantity,
        max_quantity=request.maxQuantity,
    )
    record = handler.handle_set_inventory_thresholds(command)
    return InventoryRecordResponse(**record.to_dict())


@router.delete("/records/{record_id}")
@require_perm('inventory:api:delete')
def delete_inventory_record(
    record_id: str,
    handler: InventoryCommandHandler = Depends(get_inventory_command_handler),
):
    """删除库存记录"""
    command = DeleteInventoryRecordCommand(record_id=record_id)
    success = handler.handle_delete_inventory_record(command)
    if not success:
        raise HTTPException(status_code=404, detail="Inventory record not found")
    return {"success": True, "message": "Inventory record deleted successfully"}


@router.get("/products/{product_id}/records", response_model=list[InventoryRecordResponse])
def list_inventory_by_product(
    product_id: str,
    handler: InventoryQueryHandler = Depends(get_inventory_query_handler),
):
    """列出指定产品的所有库存记录"""
    query = ListInventoryByProductQuery(product_id=product_id)
    records = handler.handle_list_inventory_by_product(query)
    return [InventoryRecordResponse(**r.to_dict()) for r in records]


@router.get("/warehouses/{warehouse_id}/records", response_model=list[InventoryRecordResponse])
def list_inventory_by_warehouse(
    warehouse_id: str,
    handler: InventoryQueryHandler = Depends(get_inventory_query_handler),
):
    """列出指定仓库的所有库存记录"""
    query = ListInventoryByWarehouseQuery(warehouse_id=warehouse_id)
    records = handler.handle_list_inventory_by_warehouse(query)
    return [InventoryRecordResponse(**r.to_dict()) for r in records]


@router.get("/alerts/low-stock", response_model=list[InventoryRecordResponse])
def list_low_stock(
    warehouse_id: str = None,
    handler: InventoryQueryHandler = Depends(get_inventory_query_handler),
):
    """列出低库存记录"""
    query = ListLowStockQuery(warehouse_id=warehouse_id)
    records = handler.handle_list_low_stock(query)
    return [InventoryRecordResponse(**r.to_dict()) for r in records]


@router.get("/alerts/out-of-stock", response_model=list[InventoryRecordResponse])
def list_out_of_stock(
    warehouse_id: str = None,
    handler: InventoryQueryHandler = Depends(get_inventory_query_handler),
):
    """列出缺货记录"""
    query = ListOutOfStockQuery(warehouse_id=warehouse_id)
    records = handler.handle_list_out_of_stock(query)
    return [InventoryRecordResponse(**r.to_dict()) for r in records]


@router.get("/stats")
def get_inventory_stats(
    warehouse_id: str = None,
    handler: InventoryQueryHandler = Depends(get_inventory_query_handler),
):
    """获取库存统计（/stats 别名，复用 /summary 逻辑）"""
    query = GetInventorySummaryQuery(warehouse_id=warehouse_id)
    summary = handler.handle_get_inventory_summary(query)
    low_stock = handler.handle_list_low_stock(ListLowStockQuery(warehouse_id=warehouse_id))
    return {
        "total_products": summary.get("total_products", 0),
        "total_quantity": summary.get("total_quantity", 0),
        "low_stock_count": len(low_stock),
        "total_value": summary.get("total_value", 0),
    }


@router.get("/records/low-stock", response_model=list[InventoryRecordResponse])
def list_low_stock_alias(
    warehouse_id: str = None,
    handler: InventoryQueryHandler = Depends(get_inventory_query_handler),
):
    """低库存预警（/records/low-stock 别名，兼容前端调用）"""
    query = ListLowStockQuery(warehouse_id=warehouse_id)
    records = handler.handle_list_low_stock(query)
    return [InventoryRecordResponse(**r.to_dict()) for r in records]


@router.get("/summary", response_model=InventorySummaryResponse)
def get_inventory_summary(
    warehouse_id: str = None,
    handler: InventoryQueryHandler = Depends(get_inventory_query_handler),
):
    """获取库存汇总"""
    query = GetInventorySummaryQuery(warehouse_id=warehouse_id)
    summary = handler.handle_get_inventory_summary(query)
    return InventorySummaryResponse(**summary)


# ==================== 库存分析 API（来自 legacy） ====================


@router.get("/overview")
def get_inventory_overview(
    warehouse_id: str = None,
    handler: InventoryQueryHandler = Depends(get_inventory_query_handler),
):
    """获取库存概览（汇总 + 告警统计）"""
    query = GetInventorySummaryQuery(warehouse_id=warehouse_id)
    summary = handler.handle_get_inventory_summary(query)
    low_stock = handler.handle_list_low_stock(ListLowStockQuery(warehouse_id=warehouse_id))
    out_of_stock = handler.handle_list_out_of_stock(ListOutOfStockQuery(warehouse_id=warehouse_id))
    return {
        "summary": summary,
        "alerts": {
            "low_stock_count": len(low_stock),
            "out_of_stock_count": len(out_of_stock),
        },
    }


@router.get("/scale")
def api_inventory_scale(
    start_date: str = Query(None),
    end_date: str = Query(None),
    data_type: str = Query("weight"),
):
    """获取库存规模数据（分析图表）"""
    return compute_inventory_scale(start_date, end_date, data_type)


@router.get("/structure")
def api_inventory_structure(
    start_date: str = Query(None),
    end_date: str = Query(None),
    data_type: str = Query("weight"),
    pie_filter: str = Query("品类"),
    column_filter: str = Query("客户"),
    selected_series: str = Query("全部"),
    turnover_filter: str = Query("品类"),
    age_trend_filter: str = Query("业务类型"),
):
    """获取库存结构数据（分析图表）"""
    return compute_inventory_structure(
        start_date, end_date, data_type, pie_filter, column_filter, selected_series, turnover_filter, age_trend_filter
    )


@router.get("/location")
def api_inventory_location(
    start_date: str = Query(None),
    end_date: str = Query(None),
    data_type: str = Query("weight"),
    filter_col: str = Query("port"),
):
    """获取库存区位数据（分析图表）"""
    return compute_inventory_location(start_date, end_date, data_type, filter_col)
