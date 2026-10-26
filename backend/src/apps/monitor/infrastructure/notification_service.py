"""
通知服务层
==========

薄服务层，桥接 notification_router 和 signal_notifier 模块。

Q-P1.1 阻塞收敛（2026-10-26）：原 9 个 async 方法在事件循环内直接调
``get_sync_session()`` 做同步 DB I/O（test_notify 还含真实通知发送网络 I/O），
会阻塞整个 worker。本批把每个方法的 DB / 通知 I/O 抽成 ``_*_sync`` 同步辅助，
经 ``run_in_threadpool`` 移出事件循环。
"""

import json
import logging

from starlette.concurrency import run_in_threadpool

from backend.src.apps.monitor.infrastructure.signal_notifier.notifier import SignalNotifier
from backend.src.db.engine import get_sync_session
from backend.src.db.models.notification import NotificationConfigORM, SignalLogORM, StrategyNotificationORM

logger = logging.getLogger(__name__)

_notifier = SignalNotifier()


def _create_config_sync(user_id: str, payload: dict) -> dict:
    try:
        with get_sync_session() as db:
            config = NotificationConfigORM(
                user_id=user_id,
                name=str(payload.get("name") or "Default"),
                channels_json=json.dumps(payload.get("channels") or {}, ensure_ascii=False),
                targets_json=json.dumps(payload.get("targets") or {}, ensure_ascii=False),
            )
            db.add(config)
            db.flush()
            return {"code": 0, "data": config.to_dict(), "message": "ok"}
    except Exception as e:
        logger.error("NotificationService.create_config failed: %s", e)
        return {"code": 1, "data": None, "message": str(e)}


def _get_config_sync(user_id: str, config_id: str) -> dict:
    try:
        with get_sync_session() as db:
            config = (
                db.query(NotificationConfigORM)
                .filter(
                    NotificationConfigORM.id == config_id,
                    NotificationConfigORM.user_id == user_id,
                )
                .first()
            )
            if not config:
                return {"code": 404, "data": None, "message": "not found"}
            return {"code": 0, "data": config.to_dict(), "message": "ok"}
    except Exception as e:
        logger.error("NotificationService.get_config failed: %s", e)
        return {"code": 1, "data": None, "message": str(e)}


def _update_config_sync(user_id: str, config_id: str, payload: dict) -> dict:
    try:
        with get_sync_session() as db:
            config = (
                db.query(NotificationConfigORM)
                .filter(
                    NotificationConfigORM.id == config_id,
                    NotificationConfigORM.user_id == user_id,
                )
                .first()
            )
            if not config:
                return {"code": 404, "data": None, "message": "not found"}
            if "name" in payload:
                config.name = str(payload["name"])
            if "channels" in payload:
                config.channels_json = json.dumps(payload["channels"], ensure_ascii=False)
            if "targets" in payload:
                config.targets_json = json.dumps(payload["targets"], ensure_ascii=False)
        return {"code": 0, "data": config.to_dict(), "message": "ok"}
    except Exception as e:
        logger.error("NotificationService.update_config failed: %s", e)
        return {"code": 1, "data": None, "message": str(e)}


def _delete_config_sync(user_id: str, config_id: str) -> dict:
    try:
        with get_sync_session() as db:
            config = (
                db.query(NotificationConfigORM)
                .filter(
                    NotificationConfigORM.id == config_id,
                    NotificationConfigORM.user_id == user_id,
                )
                .first()
            )
            if not config:
                return {"code": 404, "data": None, "message": "not found"}
            db.delete(config)
        return {"code": 0, "data": None, "message": "deleted"}
    except Exception as e:
        logger.error("NotificationService.delete_config failed: %s", e)
        return {"code": 1, "data": None, "message": str(e)}


def _list_configs_sync(user_id: str) -> dict:
    try:
        with get_sync_session() as db:
            configs = db.query(NotificationConfigORM).filter(NotificationConfigORM.user_id == user_id).all()
            return {"code": 0, "data": [c.to_dict() for c in configs], "message": "ok"}
    except Exception as e:
        logger.error("NotificationService.list_configs failed: %s", e)
        return {"code": 1, "data": None, "message": str(e)}


def _bind_strategy_sync(user_id: str, strategy_id: str, config_id: str) -> dict:
    try:
        with get_sync_session() as db:
            binding = StrategyNotificationORM(
                strategy_id=strategy_id,
                notification_config_id=config_id,
            )
            db.add(binding)
        return {"code": 0, "data": None, "message": "bound"}
    except Exception as e:
        logger.error("NotificationService.bind_strategy failed: %s", e)
        return {"code": 1, "data": None, "message": str(e)}


def _unbind_strategy_sync(user_id: str, strategy_id: str, config_id: str) -> dict:
    try:
        with get_sync_session() as db:
            binding = (
                db.query(StrategyNotificationORM)
                .filter(
                    StrategyNotificationORM.strategy_id == strategy_id,
                    StrategyNotificationORM.notification_config_id == config_id,
                )
                .first()
            )
            if binding:
                db.delete(binding)
        return {"code": 0, "data": None, "message": "unbound"}
    except Exception as e:
        logger.error("NotificationService.unbind_strategy failed: %s", e)
        return {"code": 1, "data": None, "message": str(e)}


def _list_signal_logs_sync(user_id: str, strategy_id: str | None, limit: int, offset: int) -> dict:
    try:
        with get_sync_session() as db:
            query = db.query(SignalLogORM).filter(SignalLogORM.user_id == user_id)
            if strategy_id:
                query = query.filter(SignalLogORM.strategy_id == strategy_id)
            query = query.order_by(SignalLogORM.created_at.desc())
            total = query.count()
            rows = query.offset(offset).limit(limit).all()
            return {"code": 0, "data": {"total": total, "items": [r.to_dict() for r in rows]}, "message": "ok"}
    except Exception as e:
        logger.error("NotificationService.list_signal_logs failed: %s", e)
        return {"code": 1, "data": None, "message": str(e)}


def _test_notify_sync(user_id: str, config_id: str) -> dict:
    """测试通知发送：DB 查配置 + 真实通知发送网络 I/O，整体移出事件循环。"""
    try:
        with get_sync_session() as db:
            config = (
                db.query(NotificationConfigORM)
                .filter(
                    NotificationConfigORM.id == config_id,
                    NotificationConfigORM.user_id == user_id,
                )
                .first()
            )
            if not config:
                return {"code": 404, "data": None, "message": "not found"}
            channels = json.loads(config.channels_json or "{}")
            targets = json.loads(config.targets_json or "{}")

        result = _notifier.send_profile_test_notifications(
            user_id=user_id,
            channels=list(channels.keys()) if isinstance(channels, dict) else channels,
            targets=targets,
        )
        return {"code": 0, "data": result, "message": "ok"}
    except Exception as e:
        logger.error("NotificationService.test_notify failed: %s", e)
        return {"code": 1, "data": None, "message": str(e)}


class NotificationService:
    """通知服务"""

    async def create_config(self, user_id: str, payload: dict) -> dict:
        """创建通知配置"""
        logger.info("NotificationService.create_config: user_id=%s", user_id)
        return await run_in_threadpool(_create_config_sync, user_id, payload)

    async def get_config(self, user_id: str, config_id: str) -> dict:
        """获取通知配置详情"""
        logger.info("NotificationService.get_config: user_id=%s, config_id=%s", user_id, config_id)
        return await run_in_threadpool(_get_config_sync, user_id, config_id)

    async def update_config(self, user_id: str, config_id: str, payload: dict) -> dict:
        """更新通知配置"""
        logger.info("NotificationService.update_config: user_id=%s, config_id=%s", user_id, config_id)
        return await run_in_threadpool(_update_config_sync, user_id, config_id, payload)

    async def delete_config(self, user_id: str, config_id: str) -> dict:
        """删除通知配置"""
        logger.info("NotificationService.delete_config: user_id=%s, config_id=%s", user_id, config_id)
        return await run_in_threadpool(_delete_config_sync, user_id, config_id)

    async def list_configs(self, user_id: str) -> dict:
        """列出用户的通知配置"""
        logger.info("NotificationService.list_configs: user_id=%s", user_id)
        return await run_in_threadpool(_list_configs_sync, user_id)

    async def bind_strategy(self, user_id: str, strategy_id: str, config_id: str) -> dict:
        """绑定策略到通知配置"""
        logger.info(
            "NotificationService.bind_strategy: user_id=%s, strategy_id=%s, config_id=%s",
            user_id,
            strategy_id,
            config_id,
        )
        return await run_in_threadpool(_bind_strategy_sync, user_id, strategy_id, config_id)

    async def unbind_strategy(self, user_id: str, strategy_id: str, config_id: str) -> dict:
        """解绑策略与通知配置"""
        logger.info(
            "NotificationService.unbind_strategy: user_id=%s, strategy_id=%s, config_id=%s",
            user_id,
            strategy_id,
            config_id,
        )
        return await run_in_threadpool(_unbind_strategy_sync, user_id, strategy_id, config_id)

    async def list_signal_logs(
        self, user_id: str, strategy_id: str | None = None, limit: int = 50, offset: int = 0
    ) -> dict:
        """列出信号日志"""
        logger.info("NotificationService.list_signal_logs: user_id=%s, strategy_id=%s", user_id, strategy_id)
        return await run_in_threadpool(_list_signal_logs_sync, user_id, strategy_id, limit, offset)

    async def test_notify(self, user_id: str, config_id: str) -> dict:
        """测试通知发送"""
        logger.info("NotificationService.test_notify: user_id=%s, config_id=%s", user_id, config_id)
        return await run_in_threadpool(_test_notify_sync, user_id, config_id)
