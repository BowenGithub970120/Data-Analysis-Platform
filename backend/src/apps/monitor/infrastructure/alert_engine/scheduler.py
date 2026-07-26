"""
量化告警 APScheduler 调度器
============================
定时检查告警规则，触发条件满足时调用通知器发送消息。

Author: AI Assistant
"""

from __future__ import annotations

import asyncio
import logging
from collections.abc import Callable

logger = logging.getLogger(__name__)


class AlertScheduler:
    """
    告警调度器。

    用法：
        scheduler = AlertScheduler(rule_loader, metric_fetcher, notifier)
        scheduler.start()
    """

    def __init__(
        self,
        rule_loader: Callable,
        metric_fetcher: Callable,
        notifier,
        interval_seconds: int = 60,
    ):
        """
        :param rule_loader: 异步函数，返回 list[rule_dict]
        :param metric_fetcher: 异步函数(rule) -> float，返回当前指标值
        :param notifier: Notifier 实例
        :param interval_seconds: 检查间隔（秒）
        """
        self._rule_loader = rule_loader
        self._metric_fetcher = metric_fetcher
        self._notifier = notifier
        self._interval = interval_seconds
        self._running = False
        self._task: asyncio.Task | None = None

    def start(self):
        """启动调度器（在 lifespan context 中调用）。"""
        if not self._running:
            self._running = True
            self._task = asyncio.create_task(self._loop())
            logger.info("AlertScheduler 已启动，检查间隔: %ds", self._interval)

    def stop(self):
        """停止调度器。"""
        self._running = False
        if self._task:
            self._task.cancel()
            self._task = None
        logger.info("AlertScheduler 已停止")

    async def _loop(self):
        """主调度循环。兼容同步和异步 rule_loader。"""
        import asyncio

        from backend.src.apps.monitor.infrastructure.alert_engine.rule_evaluator import RuleEvaluator

        while self._running:
            try:
                # 兼容同步/异步 rule_loader
                if asyncio.iscoroutinefunction(self._rule_loader):
                    rules = await self._rule_loader()
                else:
                    rules = self._rule_loader()

                for rule in rules:
                    if not rule.get("enabled", True):
                        continue
                    try:
                        current_val = await self._metric_fetcher(rule)
                        if current_val is None:
                            continue
                        triggered = RuleEvaluator.evaluate(rule, current_val)
                        if triggered:
                            message = RuleEvaluator.build_alert_message(rule, current_val)
                            channels = rule.get("channels", ["email"])
                            await self._notifier.send(channels, message, title=rule.get("name", "告警"))
                            logger.info("告警触发: %s, 当前值=%.4f", rule.get("name"), current_val)
                    except (TypeError, ValueError, KeyError) as e:
                        logger.warning("规则 %s 评估异常: %s", rule.get("name"), e)
            except Exception as e:
                logger.error("AlertScheduler 循环异常: %s", e)

            await asyncio.sleep(self._interval)
