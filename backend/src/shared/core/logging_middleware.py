"""
API 访问日志中间件
自动记录所有 API 请求和响应
"""

import json
import time
from datetime import datetime

from fastapi import Request
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.types import ASGIApp

from backend.src.shared.core.structured_logging import get_logger

logger = get_logger(__name__)


def _resolve_user_info(request: Request) -> tuple[str, str]:
    """从 JWT 认证状态解析 (user_id, user_email)。

    优先级：
    1. AuthMiddleware 注入的 request.state.user_id（JWT sub claim）
    2. request.state.current_user["sub"]（兼容旧格式）
    3. fallback → "anonymous"（未认证请求）
    """
    user_id = "anonymous"
    user_email = ""
    if hasattr(request.state, "user_id") and request.state.user_id:
        user_id = str(request.state.user_id)
    elif hasattr(request.state, "current_user") and isinstance(request.state.current_user, dict):
        sub = request.state.current_user.get("sub")
        if sub:
            user_id = str(sub)
    if user_id == "anonymous" and request.client and request.client.host:
        user_id = f"anon:{request.client.host}"
    if hasattr(request.state, "current_user") and isinstance(request.state.current_user, dict):
        user_email = request.state.current_user.get("email", "")
    return user_id, user_email


def _resolve_user_id(request: Request) -> str:
    return _resolve_user_info(request)[0]


def _prometheus_endpoint_label(path: str) -> str:
    """归一化路径为 Prometheus 标签（与 controllers.py 期望格式兼容）。"""
    import re

    parts = path.strip("/").split("/")
    normalized: list[str] = []
    for p in parts:
        if re.match(r"^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$", p):
            normalized.append(":uuid")
        elif p.isdigit():
            normalized.append(":id")
        else:
            normalized.append(p)
    return "/" + "/".join(normalized)


# 导入日志管理器
try:
    from backend.src.shared.core.logs import (
        save_api_access_log,
        save_error_log,
        save_operation_log,
        save_system_log,
    )

    LOGS_ENABLED = True
except ImportError:
    LOGS_ENABLED = False
    logger.warning("日志管理器未加载，API 访问日志不会保存")


class LoggingMiddleware(BaseHTTPMiddleware):
    """API 访问日志中间件"""

    def __init__(self, app: ASGIApp, enable_logging: bool = True):
        super().__init__(app)
        self.enable_logging = enable_logging and LOGS_ENABLED

        # 不记录日志的路径（避免循环记录）
        self.exclude_paths = ["/api/logs/", "/health", "/docs", "/openapi.json", "/favicon.ico"]

        # 不记录操作审计的路径（系统内部操作、敏感操作）
        self.exclude_operation_paths = [
            "/api/logs",  # 日志查询本身
            "/api/operation-logs",  # 操作日志查询
            "/api/system-logs",  # 系统日志查询
            "/api/login-logs",  # 登录日志查询
            "/api/online-users",  # 在线用户
            "/api/health",
            "/api/cache",  # 缓存操作
        ]

        # HTTP 方法到操作类型的映射
        self.method_to_operation = {
            "POST": "创建",
            "PUT": "更新",
            "PATCH": "部分更新",
            "DELETE": "删除",
        }

        # 路径到模块名称的映射
        self.path_to_module = {
            "strategy": "策略管理",
            "backtest": "回测管理",
            "factor": "因子分析",
            "paper": "模拟交易",
            "gateway": "Gateway管理",
            "alert": "告警管理",
            "performance": "绩效分析",
            "comparison": "对比分析",
            "market": "市场数据",
            "system": "系统管理",
            "monitor": "系统监控",
            "user": "用户管理",
            "department": "部门管理",
            "role": "角色管理",
            "dict": "字典管理",
            "profit": "收益分析",
            "break-even": " BreakEven分析",
            "report": "报表管理",
            "crawler": "爬虫管理",
            "articles": "文章管理",
            "beef": "牛肉数据",
        }

        # /api/* 路径映射（DDD 模块）
        self.path_to_module_v1 = {
            "market-data": "市场数据",
            "trading": "实盘交易",
            "business": "业务分析",
            "customer": "客户分析",
            "data-center": "数据中心",
            "crawler": "爬虫管理",
            "quant-strategy": "量化策略",
            "quant-analysis": "量化分析",
            "backtest": "回测管理",
            "experiment": "实验管理",
            "workflow": "工作流",
            "insight": "市场洞察",
            "sktime": "时序预测",
            "profit-analysis": "收益分析",
            "articles": "文章管理",
            "beef": "牛肉数据",
            "gateway": "网关管理",
            "alert": "告警管理",
            "performance": "绩效分析",
            "comparison": "对比分析",
            "report": "报表管理",
            "llm": "LLM 管理",
            "notification": "通知管理",
            "code-generator": "代码生成",
        }

    def should_log(self, path: str) -> bool:
        """判断是否应该记录日志"""
        if not self.enable_logging:
            return False

        # 检查是否在排除列表中
        return all(not path.startswith(exclude_path) for exclude_path in self.exclude_paths)

    def should_log_operation(self, path: str, method: str) -> bool:
        """判断是否应该记录操作审计日志"""
        if not self.enable_logging:
            return False
        if method not in ("POST", "PUT", "PATCH", "DELETE"):
            return False
        return all(not path.startswith(exclude_path) for exclude_path in self.exclude_operation_paths)

    def _infer_operation_info(self, path: str, method: str) -> tuple[str, str]:
        """从路径和 HTTP 方法推断操作模块和描述"""
        # 提取路径中的第一段作为模块
        parts = path.strip("/").split("/")
        module = "未知模块"
        desc = ""

        for i, part in enumerate(parts):
            found = False
            for mapping in (self.path_to_module, self.path_to_module_v1):
                if part in mapping:
                    module = mapping[part]
                    found = True
                    break
            if found:
                if i + 1 < len(parts):
                    resource = parts[i + 1]
                    if resource not in ("list", "detail", "create", "update", "delete", "search", "query"):
                        desc = f"ID: {resource}"
                break

        # 添加 HTTP 方法描述
        operation_type = self.method_to_operation.get(method, method)
        desc = f"{operation_type} {module}" + (f" ({desc})" if desc else "")

        return module, desc

    async def dispatch(self, request: Request, call_next):
        """处理请求并记录日志"""
        # 记录开始时间
        start_time = time.time()

        # 获取请求信息
        method = request.method
        path = request.url.path

        # 判断是否需要记录日志
        should_log = self.should_log(path)

        # 获取请求体（仅对 POST/PUT/PATCH 请求）
        # 注意：Starlette 的 BaseHTTPMiddleware 内部已对 body 做了缓存，
        # 调用 request.body() 不会消费底层 receive，下游路由可正常读取。
        request_body = None
        if should_log and method in ["POST", "PUT", "PATCH"]:
            try:
                body_bytes = await request.body()
                if body_bytes:
                    raw_body = json.loads(body_bytes.decode("utf-8", errors="replace"))
                    _SENSITIVE_KEYS = {
                        "password",
                        "passwd",
                        "token",
                        "access_token",
                        "refresh_token",
                        "secret",
                        "api_key",
                        "apikey",
                        "authorization",
                        "cookie",
                        "encryption_key",
                        "private_key",
                        "credential",
                    }

                    def _mask_sensitive(obj):
                        if isinstance(obj, dict):
                            return {
                                k: "***" if k.lower() in _SENSITIVE_KEYS else _mask_sensitive(v) for k, v in obj.items()
                            }
                        if isinstance(obj, list):
                            return [_mask_sensitive(i) for i in obj]
                        return obj

                    request_body = _mask_sensitive(raw_body)
            except (json.JSONDecodeError, UnicodeDecodeError):
                pass  # 非 JSON 请求体（如文件上传），跳过记录
            except Exception as e:
                logger.debug(f"无法解析请求体: {e}")

        # 执行请求
        response = None
        error_message = None
        status_code = 500

        try:
            response = await call_next(request)
            status_code = response.status_code
        except Exception as e:
            from fastapi import HTTPException as FastAPIHTTPException
            from starlette.responses import JSONResponse

            # HTTPException：直接构建响应返回，不要 re-raise！
            # re-raise 会让 Starlette 把它当未处理异常转成 500
            if isinstance(e, FastAPIHTTPException):
                logger.debug(f"[认证] {method} {path} - {e.status_code}: {e.detail}")
                return JSONResponse(
                    status_code=e.status_code, content={"detail": e.detail}, headers=getattr(e, "headers", None) or {}
                )

            # 非 HTTPException 的真实错误才记录
            error_message = str(e)
            logger.error(f"请求处理失败: {method} {path} - {e}")

            # 记录错误日志
            if LOGS_ENABLED:
                try:
                    save_error_log(
                        {
                            "timestamp": datetime.now().isoformat(),
                            "level": "ERROR",
                            "module": "api",
                            "error_type": type(e).__name__,
                            "error_message": str(e),
                            "request_path": path,
                            "user_id": _resolve_user_info(request)[0],
                        }
                    )
                except Exception as log_error:
                    logger.error(f"保存错误日志失败: {log_error}")

            raise

        # 计算响应时间
        response_time = (time.time() - start_time) * 1000  # 转换为毫秒

        # 记录 API 访问日志
        if should_log:
            try:
                # 获取用户信息（从 JWT 认证状态）
                user_id, user_email = _resolve_user_info(request)
                ip_address = request.client.host if request.client else None
                user_agent = request.headers.get("User-Agent")

                # 保存日志
                save_api_access_log(
                    {
                        "timestamp": datetime.now().isoformat(),
                        "method": method,
                        "path": path,
                        "status_code": status_code,
                        "response_time": round(response_time, 2),
                        "user_id": user_id,
                        "ip_address": ip_address,
                        "user_agent": user_agent,
                        "request_body": request_body,
                        "error_message": error_message,
                    }
                )

                # 记录 Prometheus HTTP 指标（对齐 backend/core/metrics.py 中的指标名）
                try:
                    from backend.src.shared.core.metrics import (
                        HTTP_REQUEST_DURATION_SECONDS,
                        HTTP_REQUEST_LATENCY_SUMMARY,
                        HTTP_REQUESTS_TOTAL,
                        SLOW_REQUESTS,
                    )

                    _ep = _prometheus_endpoint_label(path)
                    _st = str(status_code)
                    HTTP_REQUESTS_TOTAL.labels(method=method, endpoint=_ep, status_code=_st).inc()
                    HTTP_REQUEST_LATENCY_SUMMARY.labels(method=method, endpoint=_ep).observe(response_time / 1000.0)
                    # V0.4 / R3：补记 Histogram 桶。
                    # 此前中间件只记 Counter + Summary，导致 http_request_duration_seconds_bucket
                    # 恒为空 → M-02（查询类 P95）在生产侧永远取不到分桶数据。
                    # Python prometheus_client 的 Summary 不导出 quantile 标签，
                    # P95 只能由 Histogram 桶经 histogram_quantile 插值得到。
                    HTTP_REQUEST_DURATION_SECONDS.labels(method=method, endpoint=_ep).observe(response_time / 1000.0)
                    if response_time >= 1000:
                        sev = "critical" if response_time >= 10000 else ("error" if response_time >= 5000 else "warn")
                        SLOW_REQUESTS.labels(method=method, endpoint=_ep, severity=sev).inc()
                except Exception:
                    pass

                # 记录系统日志（4xx/5xx 错误）
                if LOGS_ENABLED and status_code >= 400:
                    _log_level = "error" if status_code >= 500 else "warning"
                    save_system_log(
                        {
                            "log_level": _log_level,
                            "log_type": "middleware",
                            "module": "api",
                            "message": f"{method} {path} → {status_code} ({response_time:.0f}ms)",
                            "request_id": getattr(request.state, "request_id", None),
                            "user_id": user_id,
                            "ip_address": ip_address,
                        }
                    )

                # 控制台输出（简化版）
                status_emoji = "[OK]" if status_code < 400 else "[FAIL]"
                logger.info(f"{status_emoji} {method} {path} - {status_code} - {response_time:.0f}ms")
            except Exception as e:
                logger.error(f"保存 API 访问日志失败: {e}")

        # 记录操作审计日志（仅对写操作）
        should_log_op = self.should_log_operation(path, method)
        if should_log_op and status_code < 400:  # 只记录成功的写操作
            try:
                operation_module, operation_desc = self._infer_operation_info(path, method)
                user_id, user_email = _resolve_user_info(request)
                ip_address = request.client.host if request.client else None

                save_operation_log(
                    {
                        "timestamp": datetime.now().isoformat(),
                        "user_id": user_id,
                        "user_name": user_email or user_id,
                        "operation_type": self.method_to_operation.get(method, method),
                        "operation_module": operation_module,
                        "operation_desc": operation_desc,
                        "target_type": path.split("/")[-1] if path else None,
                        "ip_address": ip_address,
                        "status": "success" if status_code < 400 else "failed",
                    }
                )
            except Exception as e:
                logger.debug(f"保存操作审计日志失败: {e}")

        return response
