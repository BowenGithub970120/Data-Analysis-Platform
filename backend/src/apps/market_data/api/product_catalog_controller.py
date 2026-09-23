"""
市场数据 Router (分层架构版)

迁移自 market_data_router.py，采用 Router -> Service -> Repository 分层架构。
遵循架构决策 ADR-003：分层架构演进

职责：
1. HTTP 请求/响应处理
2. 参数验证
3. 认证检查
4. 调用 Service 层执行业务逻辑

所有数据访问逻辑委托给 ProductService 层。
"""

import contextlib
import logging

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import StreamingResponse
from pydantic import BaseModel

from backend.src.apps.market_data.infrastructure.market import ProductService
from backend.src.shared.common.computation_cache import get_cache_manager
from backend.src.shared.core.auth import get_current_user
from backend.src.shared.schemas.market import (
    BatchDeleteRequest,
    ProductCreate,
    ProductUpdate,
)

logger = logging.getLogger(__name__)

# ── 缓存装饰器（模块级，CacheManager 可能未注入）─────────────────────────
_cache = get_cache_manager()


class _NoopCache:
    """空缓存：当 CacheManager 未注入时的降级实现"""

    enabled = False

    def async_cached(self, ttl=300):
        def decorator(func):
            return func

        return decorator

    def get(self, *args, **kwargs):
        return None

    def set(self, *args, **kwargs):
        return False


cache_manager = _cache if _cache is not None else _NoopCache()

market_product_router = APIRouter(prefix="/api/v1/market-data", tags=["market-data"])

# ── Response Schemas ────────────────────────────────────────────────────────────


class ProductListResponse(BaseModel):
    """产品列表响应"""

    data: list[dict]
    total: int
    page: int
    pageSize: int
    totalPages: int


class AggregatedDataResponse(BaseModel):
    """聚合数据响应"""

    data: list[dict]
    total_series: int
    total_points: int
    filters_applied: dict


class BatchDeleteResponse(BaseModel):
    """批量删除响应"""

    message: str


class DeleteResponse(BaseModel):
    """删除响应"""

    message: str


# ─────────────────────────────────────────────────────────────────────────────
# Service 实例管理（支持依赖注入）
# ─────────────────────────────────────────────────────────────────────────────

_service_instance: ProductService | None = None


def get_product_service() -> ProductService:
    """获取 ProductService 实例（支持单例）"""
    global _service_instance
    if _service_instance is None:
        _service_instance = ProductService()
    return _service_instance


# ─────────────────────────────────────────────────────────────────────────────
# API 端点
# ─────────────────────────────────────────────────────────────────────────────


@market_product_router.get("/products", response_model=ProductListResponse)
@cache_manager.async_cached(ttl=300)
async def get_products(
    page: int = Query(1, ge=1, description="页码"),
    page_size: int = Query(20, alias="pageSize", ge=1, le=10000, description="每页条数"),
    keyword: str | None = Query(None, description="关键词搜索"),
    product_name: str | None = Query(None, alias="productName", description="产品名称"),
    factory_number: str | None = Query(None, alias="factoryNumber", description="厂号"),
    category: str | None = Query(None, description="产品分类"),
    supply_type: str | None = Query(None, alias="supplyType", description="供货类型"),
    location: str | None = Query(None, description="产地"),
    warehouse: str | None = Query(None, description="仓库"),
    price_min: float | None = Query(None, alias="priceMin", description="最低价格"),
    price_max: float | None = Query(None, alias="priceMax", description="最高价格"),
    quantity_min: float | None = Query(None, alias="quantityMin", description="最小数量"),
    quantity_max: float | None = Query(None, alias="quantityMax", description="最大数量"),
    start_date: str | None = Query(None, alias="startDate", description="开始日期"),
    end_date: str | None = Query(None, alias="endDate", description="结束日期"),
    sort_by: str | None = Query(None, alias="sortBy", description="排序字段"),
    sort_order: str = Query("desc", alias="sortOrder", description="排序方向"),
    _user: dict = Depends(get_current_user),
    _service: ProductService = Depends(get_product_service),
):
    """
    分页查询产品列表

    支持多维度筛选、分页、排序。
    """
    from backend.src.shared.schemas.market import ProductQuery

    query = ProductQuery(
        page=page,
        page_size=page_size,
        keyword=keyword,
        product_name=product_name,
        factory_number=factory_number,
        category=category,
        supply_type=supply_type,
        location=location,
        warehouse=warehouse,
        price_min=price_min,
        price_max=price_max,
        quantity_min=quantity_min,
        quantity_max=quantity_max,
        start_date=start_date,
        end_date=end_date,
        sort_by=sort_by,
        sort_order=sort_order,
    )

    result = _service.list_products(query)

    if not result["success"]:
        raise HTTPException(status_code=500, detail=result.get("error", "查询失败"))

    return {
        "data": result["data"],
        "total": result["total"],
        "page": result["page"],
        "pageSize": result["pageSize"],
        "totalPages": result["totalPages"],
    }


@market_product_router.get("/distinct-all", response_model=dict)
@cache_manager.async_cached(ttl=300)
async def get_distinct_all(
    _user: dict = Depends(get_current_user),
    _service: ProductService = Depends(get_product_service),
):
    """获取所有可筛选字段的去重值"""
    result = _service.get_distinct_options()

    if not result["success"]:
        raise HTTPException(status_code=500, detail=result.get("error"))

    return result["data"]


_ALLOWED_DISTINCT_FIELDS = {"厂号", "产品名称", "产品分类", "供货类型", "产地", "仓库"}


@market_product_router.get("/distinct/{field}", response_model=list[str])
@cache_manager.async_cached(ttl=300)
async def get_distinct_field(
    field: str,
    _user: dict = Depends(get_current_user),
    _service: ProductService = Depends(get_product_service),
):
    """获取指定字段的去重值"""
    if field not in _ALLOWED_DISTINCT_FIELDS:
        raise HTTPException(
            status_code=422,
            detail=f"不支持的字段 '{field}'，允许的字段: {', '.join(sorted(_ALLOWED_DISTINCT_FIELDS))}",
        )

    try:
        result = _service.get_distinct_field(field)
    except Exception as e:
        logger.error(f"获取去重字段 '{field}' 失败: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"查询去重字段 '{field}' 失败: {e}") from e

    if not result.get("success"):
        raise HTTPException(status_code=500, detail=result.get("error", "查询去重字段失败"))

    return result.get("data", [])


@market_product_router.get("/statistics", response_model=dict)
@cache_manager.async_cached(ttl=300)
async def get_statistics(
    _user: dict = Depends(get_current_user),
    _service: ProductService = Depends(get_product_service),
):
    """获取产品统计信息"""
    result = _service.get_statistics()

    if not result["success"]:
        raise HTTPException(status_code=500, detail=result.get("error"))

    return result["data"]


@market_product_router.get("/aggregated", response_model=AggregatedDataResponse)
def get_aggregated_data(
    start_date: str | None = Query(None, alias="startDate", description="开始日期 YYYY-MM-DD"),
    end_date: str | None = Query(None, alias="endDate", description="结束日期 YYYY-MM-DD"),
    factory_number: str | None = Query(None, alias="factoryNumber", description="厂号"),
    product_name: str | None = Query(None, alias="productName", description="产品名称"),
    category: str | None = Query(None, description="产品分类"),
    supply_type: str | None = Query(None, alias="supplyType", description="供货类型"),
    location: str | None = Query(None, description="产地"),
    warehouse: str | None = Query(None, description="仓库"),
    group_by: str = Query("date", description="分组字段: date/factory/product/all"),
    _user: dict = Depends(get_current_user),
    _service: ProductService = Depends(get_product_service),
):
    """
    获取聚合后的市场数据（用于图表展示）

    优势：
    - 后端直接返回聚合结果，减少网络传输
    - 前端只需渲染聚合后的数据
    - 支持按日期、厂号、产品等多种维度聚合
    """
    from backend.src.shared.schemas.market import ProductQuery

    # 校验 group_by 参数
    _VALID_GROUP_BY = {"date", "factory", "product", "all"}
    if group_by not in _VALID_GROUP_BY:
        raise HTTPException(
            status_code=422,
            detail=f"不支持的 group_by 值 '{group_by}'，允许的值: {', '.join(sorted(_VALID_GROUP_BY))}",
        )

    query = ProductQuery(
        start_date=start_date,
        end_date=end_date,
        factory_number=factory_number,
        product_name=product_name,
        category=category,
        supply_type=supply_type,
        location=location,
        warehouse=warehouse,
    )

    try:
        result = _service.get_aggregated_data(query, group_by)
    except Exception as e:
        logger.error(f"获取聚合数据失败: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail="获取聚合数据失败，请检查数据源配置") from e

    if not result["success"]:
        error_msg = result.get("error", "未知错误")
        # 数据源文件不存在 → 503
        if "文件不存在" in str(error_msg):
            raise HTTPException(status_code=503, detail=error_msg)
        raise HTTPException(status_code=500, detail=error_msg)

    return {
        "data": result.get("data", []),
        "total_series": result.get("total_series", 0),
        "total_points": result.get("total_points", 0),
        "filters_applied": result.get("filters_applied", {}),
    }


@market_product_router.get("/export")
def export_products(
    ids: str | None = Query(None, description="逗号分隔的 ID 列表"),
    keyword: str | None = Query(None),
    product_name: str | None = Query(None, alias="productName"),
    factory_number: str | None = Query(None, alias="factoryNumber"),
    category: str | None = Query(None),
    supply_type: str | None = Query(None, alias="supplyType"),
    location: str | None = Query(None),
    warehouse: str | None = Query(None),
    price_min: float | None = Query(None, alias="priceMin"),
    price_max: float | None = Query(None, alias="priceMax"),
    quantity_min: float | None = Query(None, alias="quantityMin"),
    quantity_max: float | None = Query(None, alias="quantityMax"),
    start_date: str | None = Query(None, alias="startDate"),
    end_date: str | None = Query(None, alias="endDate"),
    sort_by: str | None = Query(None, alias="sortBy"),
    sort_order: str = Query("desc"),
    _user: dict = Depends(get_current_user),
    _service: ProductService = Depends(get_product_service),
):
    """
    导出产品数据为 CSV 文件（后端生成）

    优势：
    - 后端直接生成 CSV 文件，前端只需下载
    - 使用流式响应，避免占用大量内存
    - 支持导出选中行或所有符合条件的数据
    """
    from backend.src.shared.schemas.market import ProductQuery

    # 解析 IDs
    id_list = None
    if ids:
        with contextlib.suppress(ValueError):
            id_list = [int(id.strip()) for id in ids.split(",") if id.strip()]

    query = ProductQuery(
        keyword=keyword,
        product_name=product_name,
        factory_number=factory_number,
        category=category,
        supply_type=supply_type,
        location=location,
        warehouse=warehouse,
        price_min=price_min,
        price_max=price_max,
        quantity_min=quantity_min,
        quantity_max=quantity_max,
        start_date=start_date,
        end_date=end_date,
        sort_by=sort_by,
        sort_order=sort_order,
    )

    try:
        csv_generator, filename, record_count = _service.export_products(query, id_list)

        logger.info(f"Exporting {record_count} products to CSV: {filename}")

        # RFC 6266: filename* 需要 URL 编码（支持中文文件名）
        from urllib.parse import quote as _url_quote

        encoded_filename = _url_quote(filename)

        # 包装生成器，捕获流式传输期间的错误并记录日志
        def safe_csv_generator():
            try:
                yield from csv_generator
            except Exception as stream_err:
                logger.error(f"CSV stream error: {stream_err}", exc_info=True)
                raise

        return StreamingResponse(
            safe_csv_generator(),
            media_type="text/csv; charset=utf-8",
            headers={
                "Content-Disposition": f"attachment; filename*=UTF-8''{encoded_filename}",
            },
        )
    except Exception as e:
        logger.error(f"Export failed: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"导出失败: {e}") from e


@market_product_router.post("/products")
def create_product(
    data: ProductCreate,
    _user: dict = Depends(get_current_user),
    _service: ProductService = Depends(get_product_service),
):
    """创建产品"""
    result = _service.create_product(data)

    if not result.success:
        raise HTTPException(status_code=400, detail=result.error)

    return {"id": result.product_id, **result.data}


@market_product_router.post("/products/batch-delete", response_model=BatchDeleteResponse)
def batch_delete_products(
    data: BatchDeleteRequest,
    _user: dict = Depends(get_current_user),
    _service: ProductService = Depends(get_product_service),
):
    """批量删除产品"""
    result = _service.batch_delete_products(data.ids)

    if not result["success"]:
        raise HTTPException(status_code=400, detail=result.get("error"))

    return {"message": result["message"]}


@market_product_router.get("/products/{product_id}")
def get_product(
    product_id: int,
    _user: dict = Depends(get_current_user),
    _service: ProductService = Depends(get_product_service),
):
    """获取产品详情"""
    product = _service.get_product(product_id)

    if not product:
        raise HTTPException(status_code=404, detail="产品不存在")

    return product


@market_product_router.put("/products/{product_id}")
def update_product(
    product_id: int,
    data: ProductUpdate,
    _user: dict = Depends(get_current_user),
    _service: ProductService = Depends(get_product_service),
):
    """更新产品"""
    result = _service.update_product(product_id, data)

    if result.not_found:
        raise HTTPException(status_code=404, detail="产品不存在")

    if not result.success:
        raise HTTPException(status_code=400, detail=result.error)

    return {"id": result.product_id, **result.data}


@market_product_router.delete("/products/{product_id}", response_model=DeleteResponse)
def delete_product(
    product_id: int,
    _user: dict = Depends(get_current_user),
    _service: ProductService = Depends(get_product_service),
):
    """删除产品"""
    result = _service.delete_product(product_id)

    if not result.success:
        if "不存在" in (result.error or ""):
            raise HTTPException(status_code=404, detail=result.error)
        raise HTTPException(status_code=400, detail=result.error)

    return {"message": "删除成功"}
