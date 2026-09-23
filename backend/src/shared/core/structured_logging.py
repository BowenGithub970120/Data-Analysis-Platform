"""
结构化日志配置模块 (structlog 25.x 兼容)

使用 structlog 统一日志格式为 JSON，支持：
- 自动添加 timestamp / level / logger 字段
- 与标准 logging 完全兼容（现有 logging.getLogger() 自动走 structlog pipeline）
- Uvicorn JSON 日志输出
- APM 友好（OpenTelemetry trace_id 自动注入槽位）

用法（推荐）：
    from backend.src.shared.core.structured_logging import get_logger
    log = get_logger(__name__)
    log.info("用户登录", user_id="123", ip="1.2.3.4")

向后兼容（无需修改）：
    import logging
    logger = logging.getLogger("my_module")
    logger.info("消息")  # 自动格式化为 JSON

生产环境（APP_ENV=production）强制 JSON 格式。
"""

import logging
import sys
from datetime import datetime, timezone
from typing import Any

from backend.src.shared.core.config import settings  # noqa: E402

try:
    import structlog
    from structlog.dev import ConsoleRenderer
    from structlog.processors import JSONRenderer
    from structlog.stdlib import (
        BoundLogger,
        LoggerFactory,
        ProcessorFormatter,
        add_log_level,
        add_logger_name,
    )
except ImportError:  # pragma: no cover — 防御性导入
    structlog = None  # type: ignore[assignment]
    BoundLogger = logging.Logger  # type: ignore[assignment]
    add_log_level = add_logger_name = LoggerFactory = ProcessorFormatter = None  # type: ignore[assignment]
    ConsoleRenderer = JSONRenderer = None  # type: ignore[assignment]

# ━━━ 全局标志 ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
_IS_PRODUCTION = settings.IS_PRODUCTION
_STRUCTLOG_AVAILABLE = structlog is not None


# ━━━ 自定义 LoggerFactory（禁用 propagate）━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


class _StructlogLoggerFactory:
    """
    自定义 LoggerFactory，禁用 propagate 以避免双重输出。

    原理：
    - structlog processor chain 由 ConsoleRenderer/JSONRenderer 直接输出
    - BoundLogger._proxy_to_logger 仍会调用底层 .info(msg)
    - 禁用 propagate 后调用不上浮到 root handler，避免 ProcessorFormatter 重复渲染
    - 添加 dummy NullHandler 阻止 lastResort 兜底（lastResort 在 found==0 时触发）

    同时支持第三方 logging.getLogger() 走 bridge（通过 root handler 捕获）。
    """

    def __init__(self) -> None:
        self._factory = LoggerFactory()
        self._dummy = logging.NullHandler()

    def __call__(self, module_name: str, **kwargs: Any) -> Any:
        _logger = self._factory(module_name)
        _logger.propagate = False  # 禁用上浮，structlog 调用只走自己的 processor chain
        _logger.setLevel(logging.DEBUG)  # 避免 logging.Logger 默认 WARNING 过滤 info/warning
        _logger.addHandler(self._dummy)  # 阻止 lastResort 兜底（found>0）
        return _logger


# ━━━ 自定义 Processors ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


def _add_timestamp(_, __: dict[str, Any], event_dict: dict) -> dict:
    """添加 ISO UTC 时间戳（毫秒精度）"""
    event_dict["timestamp"] = datetime.now(timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")
    return event_dict


def _sensitive_filter(_, __: dict[str, Any], event_dict: dict) -> dict:
    """过滤敏感字段"""
    _sensitive = {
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
        "SUPABASE_SERVICE_ROLE_KEY",
        "JWT_SECRET",
        "SUPABASE_JWT_SECRET",
    }
    for key in list(event_dict.keys()):
        if key.lower() in _sensitive:
            event_dict[key] = "[REDACTED]"
    return event_dict


def _drop_debug_in_prod(_, __: dict[str, Any], event_dict: dict) -> dict:
    """生产环境：丢弃 DEBUG 日志"""
    if _STRUCTLOG_AVAILABLE and event_dict.get("level") == "debug":
        raise structlog.DropEvent  # type: ignore[attr-defined]
    return event_dict


def _safe_remove_meta(_, __: dict[str, Any], event_dict: dict) -> dict:
    """
    安全移除 structlog 内部字段（使用 pop 避免 KeyError）。

    适用于 structlog logger 发出的 event_dict（不含 _record 等字段）。
    bridge 的 ProcessorFormatter 使用 remove_processors_meta（用 del），
    两者互不干扰：structlog 事件走这里，标准 logging 事件走 bridge。
    """
    for _key in (
        "_record",
        "_from_structlog",
        "_runtime_ms",
        "positional_args",
        "keyword_args",
    ):
        event_dict.pop(_key, None)
    return event_dict


# ━━━ Renderer Factories ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


def _make_json_renderer() -> JSONRenderer:
    """生产环境：JSON 渲染器（所有字段统一 JSON）"""
    return JSONRenderer()


def _make_console_renderer() -> ConsoleRenderer:
    """开发环境：彩色控制台渲染器（禁用内置 timestamp，使用 _add_timestamp）"""
    return ConsoleRenderer(
        colors=True,
        force_colors=True,
        timestamp_key=None,  # 使用 processor 添加的 timestamp 字段
    )


class _ConsoleRendererProcessor:
    """
    ConsoleRenderer 的写 stdout 版本。

    问题根源：ConsoleRenderer.__call__ 返回 str，但不会写 stdout。
    真正的写输出在 BoundLogger 调用 self._logger.info(str) 时发生。
    若底层 logger 有 NullHandler（阻止 lastResort），写操作被静默丢弃。

    本类作为最终 processor：主动将格式化后的字符串写入 stdout，
    然后返回空 tuple（让 logging.Logger.info() 收到空参数，不产生额外输出）。

    structlog processor 协议要求最终返回 dict/str/bytes/tuple：
    - 返回 tuple: _proxy_to_logger 传递 (*args, **kw) 给底层 logger
      → logging.Logger.info() → logging.Logger._log() → msg 为空 → 不输出
    """

    __slots__ = ("_cr",)

    def __init__(self) -> None:
        self._cr = ConsoleRenderer(
            colors=True,
            force_colors=True,
            timestamp_key=None,
        )

    def __call__(self, _: Any, __: str, event_dict: dict[str, Any]) -> tuple[tuple[str], dict[str, Any]]:
        _line = self._cr(None, "", event_dict)
        if _line:
            sys.stdout.write(_line)
            sys.stdout.write("\n")
            sys.stdout.flush()
        # 返回 (args, kwargs) 形式：self._logger.info(msg_str) — 无 kwargs
        # （event_dict 已由 ConsoleRenderer 格式化为 _line 输出到 stdout）
        return (("",), {})  # type: ignore[return-value]


class _JSONRendererProcessor:
    """
    JSONRenderer 的写 stdout 版本（原理同上）。
    """

    __slots__ = ("_jr",)

    def __init__(self) -> None:
        self._jr = JSONRenderer()

    def __call__(self, _: Any, __: str, event_dict: dict[str, Any]) -> tuple[tuple[str], dict[str, Any]]:
        _line = self._jr(None, "", event_dict)
        sys.stdout.write(_line)
        sys.stdout.write("\n")
        sys.stdout.flush()
        return (("",), {})  # type: ignore[return-value]


def _make_console_renderer_processor() -> _ConsoleRendererProcessor:
    """开发环境：主动写 stdout 的 console renderer"""
    return _ConsoleRendererProcessor()


def _make_json_renderer_processor() -> _JSONRendererProcessor:
    """生产环境：主动写 stdout 的 JSON renderer"""
    return _JSONRendererProcessor()


# ━━━ 公开 API ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


def configure_logging() -> None:
    """
    全局日志配置。

    调用时机：main.py lifespan startup（dotenv 加载后，router 注册前）。

    生产环境（APP_ENV=production）：
        - DEBUG 日志静默丢弃
        - 所有日志 JSON → stdout（Uvicorn 捕获）

    开发环境：
        - 彩色控制台格式
        - 第三方 DEBUG 提升为 INFO

    双重输出根因：
        structlog.configure(LoggerFactory()) 创建 BoundLogger，processor chain
        输出后仍调用 self._logger.info(msg)，触发 root handler ProcessorFormatter
        再次输出。修复：禁用底层 logger 的 propagate，structlog 调用只走自己的
        processor chain，第三方 logging.getLogger() 才走 root bridge。
    """
    if not _STRUCTLOG_AVAILABLE:
        logging.basicConfig(
            level=logging.DEBUG if not _IS_PRODUCTION else logging.INFO,
            format="%(asctime)s  %(levelname)-8s  [%(name)s]  %(message)s",
            datefmt="%Y-%m-%dT%H:%M:%S",
            stream=sys.stdout,
        )
        return

    # ── shared base processors（structlog 调用 + bridge foreign_pre_chain 共用）─
    # 注意：_drop_debug_in_prod 必须放在 add_log_level 之后，
    # 因为它检查 event_dict.get("level")，level 由 add_log_level 添加。
    _base: list[Any] = [
        structlog.contextvars.merge_contextvars,  # type: ignore[attr-defined]
        add_logger_name,
        _add_timestamp,
        _sensitive_filter,
        add_log_level,  # level 字段在这里被添加
    ]

    if _IS_PRODUCTION:
        _base.append(_drop_debug_in_prod)  # 在 add_log_level 之后检查 level

    # ── final renderer（主动写 stdout 版本）───────────────────────────────────
    # 注意：ConsoleRenderer/JSONRenderer 只返回字符串，不写 stdout。
    # 真正的写由 BoundLogger._proxy_to_logger → self._logger.info(str) 触发，
    # 但底层 logger 有 NullHandler + propagate=False，该调用被静默丢弃。
    # 因此改用 _ConsoleRendererProcessor/_JSONRendererProcessor：主动写 stdout，
    # 返回 event_dict 让底层 .info(event_dict) 不产生输出。
    if _IS_PRODUCTION:
        _renderer = _make_json_renderer_processor()
    else:
        _renderer = _make_console_renderer_processor()

    # ── structlog configure（禁用 propagate 避免双重输出）───────────────────
    structlog.configure(
        processors=_base + [_safe_remove_meta, _renderer],
        wrapper_class=BoundLogger,
        context_class=dict,
        logger_factory=_StructlogLoggerFactory(),
        cache_logger_on_first_use=True,
    )

    # ── bridge: 标准 logging → structlog pipeline ────────────────────────────
    # foreign_pre_chain 中的 remove_processors_meta 安全 del _record/_from_structlog
    # （仅对来自标准 logging 的 record 有效，对 structlog 发出的 event_dict 无影响）
    _bridge_pre_chain = _base + [ProcessorFormatter.remove_processors_meta]
    _handler = logging.StreamHandler(sys.stdout)
    # bridge 用标准 JSONRenderer（返回 str），ProcessorFormatter 需要 str 返回值
    _handler.setFormatter(
        ProcessorFormatter(
            foreign_pre_chain=_bridge_pre_chain,
            processors=[_make_json_renderer()],
        )
    )
    _root = logging.getLogger()
    _root.handlers.clear()
    _root.addHandler(_handler)
    _root.setLevel(logging.INFO)

    # 禁用 lastResort：propagate=False 的子 logger 仍会触发它作为兜底，
    # 导致 bridge handler 输出一份 + lastResort 输出一份（格式错误的）。
    logging.lastResort = None  # type: ignore[assignment]

    # 开发环境：抑制第三方 DEBUG
    if not _IS_PRODUCTION:
        for _lib in ("uvicorn", "httpx", "apscheduler", "watchfiles"):
            logging.getLogger(_lib).setLevel(logging.INFO)

    # SQLAlchemy 整体压到 WARNING：mapper/engine/pool/dialects 的 INFO 在开发环境全是噪音
    logging.getLogger("sqlalchemy").setLevel(logging.WARNING)


def configure_uvicorn_access() -> None:
    """
    配置 uvicorn.access 日志 → JSON → stdout。

    在 configure_logging() 之后调用。
    """
    if not _STRUCTLOG_AVAILABLE:
        return

    _handler = logging.StreamHandler(sys.stdout)
    _handler.setFormatter(
        ProcessorFormatter(
            foreign_pre_chain=[
                structlog.contextvars.merge_contextvars,  # type: ignore[attr-defined]
                add_log_level,
                _add_timestamp,
                ProcessorFormatter.remove_processors_meta,
            ],
            processors=[_make_json_renderer()],
        )
    )
    _uvicorn_access = logging.getLogger("uvicorn.access")
    _uvicorn_access.handlers.clear()
    _uvicorn_access.addHandler(_handler)
    _uvicorn_access.propagate = False


def get_logger(name: str) -> Any:
    """
    获取 structlog logger（推荐用法）。

    示例：
        log = get_logger(__name__)
        log.info("操作成功", user_id="123")
        log.warning("配额接近上限", used=95, limit=100)
        log.error("请求失败", status=500, detail="DB timeout")

    降级：若 structlog 未安装，返回标准 logging.Logger。
    """
    if not _STRUCTLOG_AVAILABLE:
        return logging.getLogger(name)
    return structlog.get_logger(name)
