"""
安全异常处理辅助函数。

提供统一的异常捕获 → 日志记录 → 安全响应模式，
避免在各 router 中反复编写 try/except + detail=str(e) 泄露内部错误。
"""

import logging
from typing import Any

from fastapi import HTTPException

logger = logging.getLogger(__name__)


def safe_api_call(
    fn,
    *,
    error_msg: str = "操作失败",
    status_code: int = 500,
    reraise: tuple[type[Exception], ...] = (HTTPException,),
) -> Any:
    """执行函数，捕获异常并返回安全的 HTTP 错误响应。

    用法::

        @router.get("/api/foo")
        def get_foo():
            return safe_api_call(lambda: my_service.get_foo())

        @router.get("/api/bar/{id}")
        def get_bar(id: str):
            return safe_api_call(lambda: my_service.get_bar(id), error_msg="查询Bar失败")
    """
    try:
        return fn()
    except reraise:
        raise
    except Exception as exc:
        logger.error(f"{error_msg}: {exc}", exc_info=True)
        raise HTTPException(status_code=status_code, detail=error_msg) from exc
