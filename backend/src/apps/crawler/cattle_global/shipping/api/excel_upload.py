"""Excel 上传 API 端点。

提供 Excel 文件上传入口，接收 multipart/form-data 中的 .xlsx 文件，
解析后入库到 shipping_freight.db。
同时提供一键初始化接口，从服务器固定路径读取数据文件入库。
"""

from __future__ import annotations

import io
import logging
import os

import openpyxl
from fastapi import APIRouter, Depends, HTTPException, UploadFile
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from backend.src.apps.crawler.cattle_global.shipping.api.schemas import (
    ApiResponse,
    UploadResponseSchema,
)
from backend.src.apps.crawler.cattle_global.shipping.application.excel_handlers import (
    ExcelUploadHandler,
)
from backend.src.apps.crawler.cattle_global.shipping.infrastructure.repositories import (
    SqlShippingRepository,
)

logger = logging.getLogger(__name__)

# 创建独立 router（父路由注入 prefix）
excel_router = APIRouter(tags=["Shipping Excel 上传"])

# 一键入库的默认文件路径
_INIT_FILE_PATH: str = r"C:\Users\Scarcity\Desktop\beef import data.xlsx"
_INIT_SHEET_NAME: str = "海运数据"


async def _get_shipping_db() -> AsyncSession:
    """获取 shipping_freight 独立数据库的异步会话（自动 commit）。"""
    from backend.db.async_engine import get_async_db

    async for session in get_async_db("shipping_freight"):
        try:
            yield session
            await session.commit()
        except Exception as e:
            logger.exception("Unexpected error in excel_upload")

            await session.rollback()
            raise


@excel_router.post("/upload", response_model=ApiResponse)
async def upload_excel(
    file: UploadFile,
    db: AsyncSession = Depends(_get_shipping_db),
) -> ApiResponse:
    """上传 Excel 文件并入库。

    接收 .xlsx 格式的航运数据文件，自动解析并写入数据库。

    Args:
        file: 上传的 .xlsx 文件

    Returns:
        ApiResponse 包裹的 UploadResponseSchema
    """
    # 校验文件类型
    if not file.filename or not file.filename.lower().endswith(".xlsx"):
        return ApiResponse(
            success=False,
            data=None,
            error="仅支持 .xlsx 格式的 Excel 文件",
        )

    try:
        # 读取文件内容
        file_content = await file.read()

        if not file_content:
            return ApiResponse(
                success=False,
                data=None,
                error="上传的文件为空",
            )

        # 处理上传
        repo = SqlShippingRepository(db)
        handler = ExcelUploadHandler(repo)
        result = await handler.handle(file_content)

        return ApiResponse(
            success=result.success,
            data=UploadResponseSchema(
                routes_created=result.routes_created,
                records_inserted=result.records_inserted,
                scfis_inserted=result.scfis_inserted,
                errors=result.errors,
            ),
            error=None if result.success else "; ".join(result.errors),
        )

    except Exception as exc:
        logger.exception("[ExcelUpload] 上传处理异常")
        raise HTTPException(status_code=500, detail=f"Excel 上传处理失败: {exc}")


@excel_router.post("/init", response_model=ApiResponse)
async def init_shipping_data(
    db: AsyncSession = Depends(_get_shipping_db),
) -> ApiResponse:
    """一键入库：从服务器固定路径读取 Excel，清空旧数据后重新导入。

    读取 C:\\Users\\Scarcity\\Desktop\\beef import data.xlsx 中的
    "海运数据" sheet，解析后全量替换数据库中的 shipping 数据。

    入库前会清空 shipping_prices、scfis_futures、shipping_routes 三张表，
    确保数据一致性和幂等性。

    Returns:
        ApiResponse 包裹的 UploadResponseSchema
    """
    # ── 1. 检查文件是否存在 ──────────────────────────────────────────
    if not os.path.isfile(_INIT_FILE_PATH):
        error_msg = f"初始化文件不存在: {_INIT_FILE_PATH}"
        logger.error("[ShippingInit] %s", error_msg)
        return ApiResponse(success=False, data=None, error=error_msg)

    # ── 2. 读取文件，定位"海运数据" sheet ──────────────────────────
    try:
        workbook = openpyxl.load_workbook(_INIT_FILE_PATH, data_only=True)
    except Exception as exc:
        error_msg = f"无法打开 Excel 文件: {exc}"
        logger.exception("[ShippingInit] 打开文件失败")
        return ApiResponse(success=False, data=None, error=error_msg)

    if _INIT_SHEET_NAME not in workbook.sheetnames:
        workbook.close()
        error_msg = (
            f"文件中未找到 '{_INIT_SHEET_NAME}' sheet。"
            f"可用 sheet: {', '.join(workbook.sheetnames) if workbook.sheetnames else '(无)'}"
        )
        logger.error("[ShippingInit] %s", error_msg)
        return ApiResponse(success=False, data=None, error=error_msg)

    logger.info(
        "[ShippingInit] 读取 sheet '%s' (sheets 总数: %d)",
        _INIT_SHEET_NAME,
        len(workbook.sheetnames),
    )

    # ── 3. 将目标 sheet 导出为临时 BytesIO xlsx ────────────────────
    target_ws = workbook[_INIT_SHEET_NAME]

    if target_ws.max_row < 5 or target_ws.max_column < 2:
        workbook.close()
        error_msg = (
            f"Sheet '{_INIT_SHEET_NAME}' 数据不足："
            f"行={target_ws.max_row}，列={target_ws.max_column}"
        )
        logger.error("[ShippingInit] %s", error_msg)
        return ApiResponse(success=False, data=None, error=error_msg)

    # 创建只含目标 sheet 的临时 workbook，通过 BytesIO 传递给 handler
    temp_wb = openpyxl.Workbook()
    temp_ws = temp_wb.active
    if temp_ws is not None:
        temp_ws.title = _INIT_SHEET_NAME

    # 逐行逐列复制数据
    for row in target_ws.iter_rows(
        min_row=1,
        max_row=target_ws.max_row,
        max_col=target_ws.max_column,
    ):
        for cell in row:
            temp_ws.cell(row=cell.row, column=cell.column, value=cell.value)

    workbook.close()

    # 写入 BytesIO
    temp_buffer = io.BytesIO()
    try:
        temp_wb.save(temp_buffer)
        temp_buffer.seek(0)
        file_content = temp_buffer.read()
    finally:
        temp_wb.close()

    logger.info(
        "[ShippingInit] 已将 sheet '%s' 导出为临时 xlsx (%d bytes)",
        _INIT_SHEET_NAME,
        len(file_content),
    )

    # ── 4. 清空旧数据（DELETE 三张表） ──────────────────────────────
    try:
        repo = SqlShippingRepository(db)
        await db.execute(text("DELETE FROM shipping_prices"))
        await db.execute(text("DELETE FROM scfis_futures"))
        await db.execute(text("DELETE FROM shipping_routes"))
        await db.flush()
        logger.info("[ShippingInit] 已清空旧数据 (shipping_prices, scfis_futures, shipping_routes)")
    except Exception as exc:
        logger.exception("[ShippingInit] 清空旧数据失败")
        raise HTTPException(status_code=500, detail=f"清空旧数据失败: {exc}")

    # ── 5. 调用 ExcelUploadHandler 执行入库 ──────────────────────────
    try:
        handler = ExcelUploadHandler(repo)
        result = await handler.handle(file_content)

        logger.info(
            "[ShippingInit] 入库完成: routes=%d, prices=%d, scfis=%d, errors=%d",
            result.routes_created,
            result.records_inserted,
            result.scfis_inserted,
            len(result.errors),
        )

        return ApiResponse(
            success=result.success,
            data=UploadResponseSchema(
                routes_created=result.routes_created,
                records_inserted=result.records_inserted,
                scfis_inserted=result.scfis_inserted,
                errors=result.errors,
            ),
            error=None if result.success else "; ".join(result.errors),
        )

    except Exception as exc:
        logger.exception("[ShippingInit] 入库处理异常")
        raise HTTPException(status_code=500, detail=f"一键入库处理失败: {exc}")
