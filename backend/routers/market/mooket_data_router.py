"""
牧集数据 Router — 仅保留参数校验 → 调用 service → 返回结果

业务逻辑已移至 backend.services.market.mooket_data_service
"""

import json
import logging

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field

from backend.core.auth import get_current_user
from backend.core.safe_api import safe_api_call
from backend.crawlers.mooket_macro_data import MooketMacroAuthError, MooketMacroSyncService
from backend.services.market.mooket_data_service import (
    batch_delete_macro,
    batch_delete_prices,
    delete_all_macro,
    delete_macro,
    delete_price,
    get_distinct_all,
    query_macro_data,
    query_prices,
    query_products,
)
from backend.utils.db_path import get_db_path

logger = logging.getLogger(__name__)

router = APIRouter(tags=["mooket-data"], dependencies=[Depends(get_current_user)])


class BatchDeleteRequest(BaseModel):
    ids: list[int] = Field(..., min_length=1)


@router.get("/products")
def get_mooket_products(
    page: int = Query(1),
    pageSize: int = Query(20),
    keyword: str | None = Query(None),
    productCategory: str | None = Query(None),
    origin: str | None = Query(None),
    feedingMode: str | None = Query(None),
    productName: str | None = Query(None),
    skuCode: str | None = Query(None),
    sortBy: str | None = Query(None),
    sortOrder: str = Query("desc"),
):
    return query_products(
        page=page,
        page_size=pageSize,
        keyword=keyword,
        product_category=productCategory,
        origin=origin,
        feeding_mode=feedingMode,
        product_name=productName,
        sku_code=skuCode,
        sort_by=sortBy,
        sort_order=sortOrder,
    )


@router.get("/prices")
def get_mooket_prices(
    page: int = Query(1),
    pageSize: int = Query(20),
    keyword: str | None = Query(None),
    skuCode: str | None = Query(None),
    factoryCode: str | None = Query(None),
    origin: str | None = Query(None),
    feedingMode: str | None = Query(None),
    productCategory: str | None = Query(None),
    productName: str | None = Query(None),
    part: str | None = Query(None),
    priceType: str | None = Query(None),
    supplyType: str | None = Query(None),
    currencyType: str | None = Query(None),
    updatedAt: str | None = Query(None),
    startDate: str | None = Query(None),
    endDate: str | None = Query(None),
    sortBy: str | None = Query(None),
    sortOrder: str = Query("desc"),
):
    return query_prices(
        page=page,
        page_size=pageSize,
        keyword=keyword,
        sku_code=skuCode,
        factory_code=factoryCode,
        origin=origin,
        feeding_mode=feedingMode,
        product_category=productCategory,
        product_name=productName,
        part=part,
        price_type=priceType,
        supply_type=supplyType,
        currency_type=currencyType,
        updated_at=updatedAt,
        start_date=startDate,
        end_date=endDate,
        sort_by=sortBy,
        sort_order=sortOrder,
    )


@router.post("/prices/batch-delete")
def batch_delete_mooket_prices(data: BatchDeleteRequest):
    batch_delete_prices(data.ids)
    return {"message": "批量删除成功"}


@router.delete("/prices/{price_id}")
def delete_mooket_price(price_id: int):
    delete_price(price_id)
    return {"message": "删除成功"}


# ── 宏观数据删除接口 ──────────────────────────────────────────────────────────


@router.post("/macro-data/sync")
def sync_mooket_macro_data(
    keyword: str = Query(""),
    limit: int = Query(0, ge=0, le=500),
    pageSize: int = Query(500, ge=1, le=500),
    category: str = Query("", description="逗号分隔的 category 值，如 1,2,3,4,5,6,7,8；留空使用默认全品类"),
):
    cat_list: list[int] | None = None
    if category.strip():
        try:
            cat_list = [int(c.strip()) for c in category.split(",") if c.strip()]
        except ValueError:
            raise HTTPException(status_code=400, detail="category 格式错误，需为逗号分隔的整数")
    try:
        service = MooketMacroSyncService()
        return safe_api_call(
            lambda: service.sync_macro_data(keyword=keyword, limit=limit, page_size=pageSize, category=cat_list),
            error_msg="同步牧集宏观数据失败",
        )
    except MooketMacroAuthError:
        raise HTTPException(status_code=401, detail="认证失败")  # noqa: B904


@router.delete("/macro-data")
def delete_all_mooket_macro(confirm: str = Query(...)):
    if confirm != "YES":
        raise HTTPException(status_code=400, detail="Missing confirm=YES")
    delete_all_macro(confirm)
    return {"message": "All macro data cleared"}


@router.delete("/macro-data/{macro_id}")
def delete_mooket_macro(macro_id: int):
    delete_macro(macro_id)
    return {"message": "Deleted"}


@router.post("/macro-data/batch-delete")
def batch_delete_mooket_macro(data: BatchDeleteRequest):
    batch_delete_macro(data.ids)
    return {"message": f"Batch deleted {len(data.ids)} rows"}


@router.get("/distinct-all")
def get_mooket_distinct_all():
    return get_distinct_all()


@router.get("/macro-data")
def get_mooket_macro_data(
    page: int = Query(1),
    pageSize: int = Query(20),
    keyword: str | None = Query(None),
    factorName: str | None = Query(None),
    categoryPath: str | None = Query(None),
    productCategory: str | None = Query(None),
    unit: str | None = Query(None),
    priceType: str | None = Query(None),
    date: str | None = Query(None),
    startDate: str | None = Query(None),
    endDate: str | None = Query(None),
    sortBy: str | None = Query(None),
    sortOrder: str = Query("desc"),
):
    return query_macro_data(
        page=page,
        page_size=pageSize,
        keyword=keyword,
        factor_name=factorName,
        category_path=categoryPath,
        product_category=productCategory,
        unit=unit,
        price_type=priceType,
        date=date,
        start_date=startDate,
        end_date=endDate,
        sort_by=sortBy,
        sort_order=sortOrder,
    )


# ── 登录管理 API ─────────────────────────────────────────────────────────────────


class MooketSmsLoginRequest(BaseModel):
    phone: str = Field(..., min_length=11, max_length=11)
    sms_code: str = Field(..., min_length=4, max_length=6)


@router.post("/login/sms")
def mooket_sms_login(data: MooketSmsLoginRequest):
    """
    短信验证码登录牧集。
    前端需先调用 /api/mooket-data/login/request-sms 发送验证码，
    等待用户输入验证码后再调用此接口完成登录。
    """
    from backend.crawlers.mooket_crawler import MooketReloginRequired

    try:
        return safe_api_call(lambda: _sms_login_inner(data.phone, data.sms_code), error_msg="短信登录失败")
    except MooketReloginRequired:
        raise HTTPException(status_code=401, detail="认证失败")  # noqa: B904


def _sms_login_inner(phone, sms_code):
    from backend.crawlers.mooket_crawler import MooketCrawler

    crawler = MooketCrawler(phone=phone, sms_code=sms_code)
    crawler.login_and_save_auth(phone=phone, sms_code=sms_code)
    return {"success": True, "message": "登录成功，认证数据已保存"}


class RequestSmsResponse(BaseModel):
    message: str
    session_id: str | None = None


@router.post("/login/request-sms", response_model=RequestSmsResponse)
def mooket_request_sms(phone: str = ""):
    """
    请求发送短信验证码（保持浏览器会话供后续验证使用）。
    返回 session_id，前端需在 subsequent /api/mooket-data/login/complete-sms 调用中传入。
    """
    from backend.crawlers.mooket_crawler import MooketReloginRequired

    if not phone:
        raise HTTPException(status_code=400, detail="手机号不能为空")
    try:
        return safe_api_call(lambda: _request_sms_inner(phone), error_msg="请求短信验证码失败")
    except MooketReloginRequired:
        raise HTTPException(status_code=401, detail="需要重新登录")  # noqa: B904


def _request_sms_inner(phone):
    from backend.crawlers.mooket_crawler import MooketCrawler

    crawler = MooketCrawler(phone=phone, request_sms=True)
    session_id = crawler.create_login_session_and_request_sms(phone)
    return RequestSmsResponse(
        message="验证码已发送，请在页面输入验证码后调用 complete-sms 接口",
        session_id=session_id,
    )


class CompleteSmsRequest(BaseModel):
    session_id: str
    sms_code: str


@router.post("/login/complete-sms")
def mooket_complete_sms(data: CompleteSmsRequest):
    """完成短信验证码登录（使用已创建的会话）"""
    from backend.crawlers.mooket_crawler import MooketReloginRequired

    try:
        return safe_api_call(lambda: _complete_sms_inner(data.session_id, data.sms_code), error_msg="完成短信登录失败")
    except MooketReloginRequired:
        raise HTTPException(status_code=401, detail="验证码错误或会话已过期")  # noqa: B904
    except KeyError:
        raise HTTPException(status_code=404, detail="会话不存在或已过期，请重新请求验证码")  # noqa: B904


def _complete_sms_inner(session_id, sms_code):
    from backend.crawlers.mooket_crawler import MooketCrawler

    crawler = MooketCrawler()
    return crawler.complete_login_session(session_id, sms_code)


class QrcodeLoginResponse(BaseModel):
    session_id: str
    scan_url: str
    uuid: str


@router.post("/login/qrcode", response_model=QrcodeLoginResponse)
def mooket_qrcode_login():
    """
    创建微信扫码登录会话，返回扫码 URL。
    前端将此 URL 显示为二维码，用户扫码后轮询 /qrcode/poll 状态。
    """
    return safe_api_call(lambda: _qrcode_login_inner(), error_msg="创建扫码会话失败")


def _qrcode_login_inner():
    from backend.crawlers.mooket_crawler import MooketCrawler

    crawler = MooketCrawler()
    result = crawler.create_qrcode_session()
    return QrcodeLoginResponse(
        session_id=result["session_id"],
        scan_url=result["scan_url"],
        uuid=result["uuid"],
    )


class QrcodePollResponse(BaseModel):
    status: int
    message: str
    logged_in: bool


@router.get("/login/qrcode/poll")
def mooket_qrcode_poll(session_id: str):
    """
    轮询扫码登录状态。
    status: 0=未扫码, 1=已扫码待确认, 2=已确认(登录成功), 3=过期
    logged_in: True 表示登录成功
    """
    return safe_api_call(lambda: _qrcode_poll_inner(session_id), error_msg="轮询扫码状态失败")


def _qrcode_poll_inner(session_id):
    from backend.crawlers.mooket_crawler import MooketCrawler

    crawler = MooketCrawler()
    return crawler.poll_qrcode_status(session_id)


@router.get("/login/status")
def mooket_login_status():
    """
    检查当前牧集登录状态。
    基于保存的认证数据判断是否有效。
    """
    from pathlib import Path

    auth_file: Path = Path(get_db_path("mooket_auth.json"))
    if not auth_file.exists():
        return {"logged_in": False, "message": "无认证数据，需要登录"}

    try:
        auth_data = json.loads(auth_file.read_text(encoding="utf-8"))
        captured_at = auth_data.get("captured_at", "未知")
        cookie_count = len(auth_data.get("cookies", []))
        ls_count = len(auth_data.get("localStorage", {}))
        return {
            "logged_in": True,
            "message": "有认证数据",
            "captured_at": captured_at,
            "cookie_count": cookie_count,
            "localStorage_count": ls_count,
        }
    except (json.JSONDecodeError, OSError) as e:
        logger.warning("读取牧集认证数据失败: %s", e)
        return {"logged_in": False, "message": "读取认证数据失败"}


@router.delete("/login/qrcode/{session_id}")
def mooket_qrcode_close(session_id: str):
    """关闭扫码登录会话"""
    from backend.crawlers.mooket_crawler import MooketCrawler

    crawler = MooketCrawler()
    crawler.close_qrcode_session(session_id)
    return {"message": "会话已关闭"}


@router.delete("/login/auth")
def mooket_delete_auth():
    """删除保存的认证数据（强制重新登录）"""
    from pathlib import Path

    auth_file: Path = Path(get_db_path("mooket_auth.json"))
    if auth_file.exists():
        auth_file.unlink()
    return {"message": "认证数据已删除"}
