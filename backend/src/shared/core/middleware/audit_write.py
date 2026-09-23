"""全局写方法审计中间件 — 语义化审计钩子之下的兜底层

安全设计§审计要求"业务关键操作"可追溯（who/when/what/result/ip）。
语义化钩子（iam.* / easyxt.trade.* / crawler fetch_all / paper order）覆盖
关键路径后，本中间件兜底记录**所有**写方法请求（POST/PUT/DELETE/PATCH），
确保未接语义钩子的端点（字典/数据管理/上传等）同样留痕。

去重说明：已接语义钩子的端点会同时产生一条 ``http.write`` 记录——语义记录
带业务 detail，兜底记录保证全覆盖，动作名不同、用途互补，不算重复。

插入位置：注册在 AuthMiddleware / RequestIdMiddleware 之后（执行序更靠内），
响应阶段写入审计时 request.state.user_id / request.state.request_id 已就绪。

开关：环境变量 ``AUDIT_WRITE_MIDDLEWARE=0`` 关闭（默认开启）。
"""

from __future__ import annotations

import logging
import os

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import Response

from backend.src.shared.core.audit import audit_from_request

logger = logging.getLogger(__name__)

_WRITE_METHODS = {"POST", "PUT", "DELETE", "PATCH"}
_DENY_STATUSES = {401, 403}


def _audit_write_enabled() -> bool:
    raw = os.getenv("AUDIT_WRITE_MIDDLEWARE")
    if raw is None:
        return True
    return raw.strip().lower() not in ("0", "false", "no", "off")


def _result_for(status: int) -> str:
    if status < 400:
        return "ok"
    if status in _DENY_STATUSES:
        return "denied"
    return "failed"


class AuditWriteMiddleware(BaseHTTPMiddleware):
    """写方法审计兜底层：不阻断请求，审计写入失败不影响响应。"""

    async def dispatch(self, request: Request, call_next):  # type: ignore[override]
        response: Response | None = None
        try:
            response = await call_next(request)
            return response
        finally:
            if response is not None and request.method in _WRITE_METHODS and _audit_write_enabled():
                try:
                    audit_from_request(
                        request,
                        "http.write",
                        resource=request.url.path,
                        result=_result_for(response.status_code),
                    )
                except Exception:  # noqa: BLE001 — 审计失败绝不影响主流程
                    logger.exception("AuditWriteMiddleware audit failed")
