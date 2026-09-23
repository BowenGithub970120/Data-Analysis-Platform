"""
统一错误处理模块

提供结构化业务错误码、分类异常体系和 FastAPI 全局异常处理器。

增强现有 exceptions.py（不替换），补充：
- 细粒度错误码（按域分组 1xxx/2xxx/3xxx/4xxx）
- BizError 异常基类（含 code + message + status_code）
- 全局异常处理器（自动注入 request_id + 结构化日志）

用法：
    from backend.src.shared.core.errors import BizError, ErrorCode

    # 抛出业务错误
    raise BizError(ErrorCode.NOT_FOUND, "策略不存在")

    # 自定义错误码
    raise BizError(ErrorCode("9999"), "自定义错误", status_code=400)

    # 全局异常处理器已自动注册，无需手动处理
"""

from backend.src.shared.common.db_path import get_db_path

# 日志数据库路径（monitor.py 依赖）
LOGS_DB_PATH = get_db_path("logs.db")
