"""
WebSocket 服务 - 实时同步爬取状态

flask_socketio 为可选依赖。
未安装时，所有广播调用静默降级（不抛异常），前端通过轮询 API 获取状态。
"""

from __future__ import annotations

import logging
import os

logger = logging.getLogger(__name__)

# ─── 可选导入 flask_socketio ──────────────────────────────────────────
# 顶层导入失败会导致整个 backend 模块无法加载，
# 因此在这里延迟导入，缺失时 gracefully degrade。
try:
    from flask_socketio import SocketIO, emit, join_room, leave_room

    _SOCKETIO_AVAILABLE = True
except ImportError:
    _SOCKETIO_AVAILABLE = False
    logger.warning(
        "flask_socketio 未安装，WebSocket 实时推送功能不可用，"
        "前端将使用 HTTP 轮询获取状态。"
        "如需启用，请运行: pip install flask-socketio"
    )
    # 提供兼容的 stub，避免代码到处都是 if 判断
    SocketIO = None  # type: ignore[assignment]
    emit = None  # type: ignore[assignment]
    join_room = None  # type: ignore[assignment]
    leave_room = None  # type: ignore[assignment]

# ─── 全局实例 ─────────────────────────────────────────────────────────
socketio: object | None = None  # type: ignore[assignment]

# 房间名称
CRAWL_ROOM = "crawl_status"
MONITOR_ROOM = "monitor_status"


def init_socketio(app):
    """初始化 SocketIO（必须先安装 flask-socketio）"""
    global socketio
    if not _SOCKETIO_AVAILABLE:
        logger.warning("[SocketIO] flask_socketio 不可用，跳过初始化")
        return None

    try:
        from flask_socketio import SocketIO as _SocketIO

        # 从环境变量读取 CORS 白名单，逗号分隔，默认为空（仅同源）
        _cors_origins = os.getenv("CORS_ALLOWED_ORIGINS", "")
        _cors_allowed = (
            [origin.strip() for origin in _cors_origins.split(",") if origin.strip()] if _cors_origins else []
        )
        logger.info(f"[SocketIO] CORS 允许的来源: {_cors_allowed or '仅同源'}")
        # 配置 CORS 和传输方式，确保与 socket.io-client 4.x 兼容
        socketio = _SocketIO(
            app,
            cors_allowed_origins=_cors_allowed or "127.0.0.1",
            async_mode="threading",
            engineio_logger=False,  # 减少 Engine.IO 日志
            logger=False,  # 关闭 Socket.IO 日志，减少刷屏
            ping_timeout=60,  # 心跳超时（秒）
            ping_interval=25,  # 心跳间隔（秒）
        )
        _register_handlers(socketio)
        logger.info("[SocketIO] 初始化完成")

        # ── APScheduler 定时任务恢复（防止服务重启后任务丢失）─────────────
        try:
            from beef_crawler import database as _db

            from backend.src.apps.beef_crawler.schedulers import article_scheduler as _sched

            # 清理可能残留的爬取状态（服务异常停止时 running=True 未重置）
            _db.finish_crawl_progress()
            # 从数据库恢复调度器配置并启动
            _cfg = _db.get_scheduler_config()
            _sched.start_scheduler(_cfg["enabled"], _cfg["interval_hours"])
            logger.info(
                f"[SocketIO] 定时任务已恢复: {'ON' if _cfg['enabled'] else 'OFF'} (间隔 {_cfg['interval_hours']}h)"
            )
        except Exception as _e:
            logger.warning(f"[SocketIO] 定时任务恢复失败: {_e}，将在后续手动启动")

        return socketio
    except Exception as e:
        logger.error(f"[SocketIO] 初始化失败: {e}，降级为轮询模式")
        return None


def _register_handlers(_socketio):
    """注册 SocketIO 事件处理器（仅在可用时调用）"""
    if not _SOCKETIO_AVAILABLE:
        return

    from flask import request

    @_socketio.on("connect")
    def handle_connect():
        logger.info(f"[SocketIO] 客户端连接: {request.sid}")
        join_room(CRAWL_ROOM)
        join_room(MONITOR_ROOM)
        emit("connected", {"data": "Connected to server"})

    @_socketio.on("disconnect")
    def handle_disconnect():
        logger.info(f"[SocketIO] 客户端断开: {request.sid}")
        leave_room(CRAWL_ROOM)
        leave_room(MONITOR_ROOM)

    @_socketio.on("join_crawl_room")
    def handle_join_crawl_room():
        join_room(CRAWL_ROOM)
        emit("joined", {"room": CRAWL_ROOM})

    @_socketio.on("join_monitor_room")
    def handle_join_monitor_room():
        join_room(MONITOR_ROOM)
        emit("joined", {"room": MONITOR_ROOM})


# ─── 广播函数（始终安全调用，缺失模块时静默忽略）──────────────────────


def broadcast_crawl_status(status: dict):
    """广播爬取状态到所有客户端"""
    if socketio is not None:
        try:
            socketio.emit("crawl_status", status, room=CRAWL_ROOM)
        except Exception as e:
            # 记录但不再递归抛出，避免日志刷屏
            logger.debug(f"[SocketIO] 广播爬取状态失败（已降级）: {e}")


def broadcast_crawl_progress(progress: dict):
    """广播爬取进度到所有客户端"""
    if socketio is not None:
        try:
            socketio.emit("crawl_progress", progress, room=CRAWL_ROOM)
        except Exception as e:
            logger.debug(f"[SocketIO] 广播爬取进度失败（已降级）: {e}")


def broadcast_monitor_status(status: dict):
    """广播监听状态到所有客户端"""
    if socketio is not None:
        try:
            socketio.emit("monitor_status", status, room=MONITOR_ROOM)
        except Exception as e:
            logger.debug(f"[SocketIO] 广播监听状态失败（已降级）: {e}")
