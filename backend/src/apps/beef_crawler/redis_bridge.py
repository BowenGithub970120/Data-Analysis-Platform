"""
Redis 进度桥接模块

子进程通过 Redis Pub/Sub 实时发布爬取进度，
主进程订阅后经 SocketIO 广播给前端。

频道设计：
  crawl:progress   - 文章爬虫进度（article_scheduler 子进程写）
  monitor:progress - 监听爬虫进度（monitor_scheduler 子进程写）

消息格式：JSON 字符串
"""

from __future__ import annotations

import json
import logging
import os
import threading

logger = logging.getLogger(__name__)

# Redis 连接配置（Memurai / Redis 默认本地 6379）
REDIS_HOST = os.getenv("REDIS_HOST", "127.0.0.1")
REDIS_PORT = int(os.getenv("REDIS_PORT", "6379"))
REDIS_DB = int(os.getenv("REDIS_DB", "0"))

CHANNEL_CRAWL_PROGRESS = "crawl:progress"
CHANNEL_MONITOR_PROGRESS = "monitor:progress"

# ─── Redis 客户端（惰性初始化，失败时优雅降级）─────────────────────────

_redis_client = None
_redis_lock = threading.Lock()
_redis_ok = None  # None=未检测, True=可用, False=不可用


def _get_client():
    """获取 Redis 客户端（线程安全，失败时返回 None）"""
    global _redis_client, _redis_ok
    if _redis_ok is False:
        return None
    if _redis_client is not None:
        return _redis_client
    with _redis_lock:
        if _redis_client is not None:
            return _redis_client
        try:
            import redis

            r = redis.Redis(
                host=REDIS_HOST,
                port=REDIS_PORT,
                db=REDIS_DB,
                socket_connect_timeout=2,
                socket_timeout=2,
                decode_responses=True,
            )
            r.ping()
            _redis_client = r
            _redis_ok = True
            logger.info(f"[RedisBridge] 连接成功 {REDIS_HOST}:{REDIS_PORT}")
        except Exception as e:
            _redis_ok = False
            logger.warning(f"[RedisBridge] Redis 不可用，进度推送降级为 SQLite 轮询: {e}")
    return _redis_client


def is_available() -> bool:
    """检查 Redis 是否可用"""
    return _get_client() is not None


# ─── 发布（子进程调用）────────────────────────────────────────────────


def publish(channel: str, data: dict) -> bool:
    """
    向指定频道发布消息。
    子进程中调用，发布失败时静默忽略（不影响爬取主流程）。
    """
    client = _get_client()
    if client is None:
        return False
    try:
        client.publish(channel, json.dumps(data, ensure_ascii=False))
        return True
    except Exception as e:
        logger.debug(f"[RedisBridge] publish 失败: {e}")
        return False


def publish_crawl_progress(data: dict) -> bool:
    """发布文章爬虫进度"""
    return publish(CHANNEL_CRAWL_PROGRESS, data)


def publish_monitor_progress(data: dict) -> bool:
    """发布监听爬虫进度"""
    return publish(CHANNEL_MONITOR_PROGRESS, data)


# ─── 订阅（主进程后台线程调用）───────────────────────────────────────


class ProgressSubscriber:
    """
    在后台线程中订阅 Redis 频道，收到消息后调用回调函数。
    主进程启动时创建，负责把子进程进度推送到 SocketIO。
    """

    def __init__(self, channels: list, callback):
        self._channels = channels
        self._callback = callback
        self._thread: threading.Thread | None = None
        self._stop_event = threading.Event()
        self._pubsub = None

    def start(self) -> bool:
        """启动订阅线程，返回是否成功"""
        client = _get_client()
        if client is None:
            logger.warning("[RedisBridge] Redis 不可用，跳过订阅")
            return False
        try:
            self._pubsub = client.pubsub(ignore_subscribe_messages=True)
            self._pubsub.subscribe(*self._channels)
            self._stop_event.clear()
            self._thread = threading.Thread(
                target=self._listen_loop,
                daemon=True,
                name="redis-progress-subscriber",
            )
            self._thread.start()
            logger.info(f"[RedisBridge] 已订阅频道: {self._channels}")
            return True
        except Exception as e:
            logger.error(f"[RedisBridge] 订阅失败: {e}")
            return False

    def stop(self):
        """停止订阅线程"""
        self._stop_event.set()
        if self._pubsub:
            try:
                self._pubsub.unsubscribe()
                self._pubsub.close()
            except Exception as _exc:
                logger.exception("Suppressed error in redis_bridge")
                pass

    def _listen_loop(self):
        """监听循环（在后台线程中运行）"""
        logger.info("[RedisBridge] 订阅线程启动")
        while not self._stop_event.is_set():
            try:
                msg = self._pubsub.get_message(timeout=1.0)
                if msg and msg.get("type") == "message":
                    channel = msg["channel"]
                    try:
                        data = json.loads(msg["data"])
                    except (json.JSONDecodeError, TypeError):
                        continue
                    try:
                        self._callback(channel, data)
                    except Exception as cb_err:
                        logger.debug(f"[RedisBridge] 回调异常: {cb_err}")
            except Exception as e:
                if not self._stop_event.is_set():
                    logger.warning(f"[RedisBridge] 订阅异常，1s 后重试: {e}")
                    self._stop_event.wait(1.0)
        logger.info("[RedisBridge] 订阅线程退出")


# ─── 全局订阅器实例（由 run_server.py 初始化）────────────────────────

_subscriber: ProgressSubscriber | None = None


def start_subscriber(socketio) -> bool:
    """
    启动全局进度订阅器，将 Redis 消息转发给 SocketIO。
    在 Flask 应用启动后调用一次。
    """
    global _subscriber

    def _on_message(channel: str, data: dict):
        # 同时更新 SQLite（保持轮询兼容）
        try:
            from beef_crawler import database as db

            if channel == CHANNEL_CRAWL_PROGRESS:
                event = data.get("event")
                spider_name = data.get("spider")
                if event == "spider_start" and spider_name:
                    db.update_crawl_progress_start_spider(spider_name)
                elif event == "spider_finish" and spider_name:
                    db.update_crawl_progress_finish_spider(
                        spider_name,
                        data.get("items", 0),
                        data.get("error", ""),
                    )
                elif event == "crawl_finish":
                    db.finish_crawl_progress()
            elif channel == CHANNEL_MONITOR_PROGRESS:
                spider_key = data.get("spider_key")
                if spider_key:
                    from backend.src.apps.beef_crawler.db_modules.monitor_db import update_monitor_progress

                    update_monitor_progress(
                        spider_key,
                        running=data.get("running", True),
                        progress=data.get("progress", 0),
                        current_page=data.get("current_page", 0),
                        total_pages=data.get("total_pages", 0),
                    )
        except Exception as e:
            logger.debug(f"[RedisBridge] SQLite 更新失败: {e}")

        # 通过 SocketIO 广播
        if socketio is not None:
            try:
                from backend.src.apps.beef_crawler.websocket_service import (
                    broadcast_crawl_progress,
                    broadcast_monitor_status,
                )

                if channel == CHANNEL_CRAWL_PROGRESS:
                    broadcast_crawl_progress(data)
                elif channel == CHANNEL_MONITOR_PROGRESS:
                    broadcast_monitor_status(data)
            except Exception as e:
                logger.debug(f"[RedisBridge] SocketIO 广播失败: {e}")

    _subscriber = ProgressSubscriber(
        channels=[CHANNEL_CRAWL_PROGRESS, CHANNEL_MONITOR_PROGRESS],
        callback=_on_message,
    )
    return _subscriber.start()


def stop_subscriber():
    """停止全局订阅器（服务关闭时调用）"""
    global _subscriber
    if _subscriber:
        _subscriber.stop()
        _subscriber = None
