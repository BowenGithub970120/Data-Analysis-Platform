"""ADR-025 后端事件总线订阅（crawler→normalize→analytics 试点）。

当前为最小可用试点：订阅 CRAWL_COMPLETED 并记录指标，验证事件总线在真实
采集链路中端到端打通。归一化 / 分析侧的副作用 handler（刷新读模型等）作为
后续接入点，保持幂等（用 event.aggregate_id / request_id + 幂等写）。

订阅在 core/lifespan.py 启动期统一注册，并跑启动期自检
assert_required_subscriptions()。
"""

from __future__ import annotations

import logging

from backend.core.events import DomainEvent, EventType, event_bus

logger = logging.getLogger(__name__)

# 试点阶段的关键事件：若无 handler 则启动期自检告警（EVENTBUS_STRICT=1 时中止）。
_REQUIRED_EVENTS = (EventType.CRAWL_COMPLETED,)


def handle_crawl_completed(event: DomainEvent) -> None:
    """采集完成事件处理（试点：仅日志 + 指标，无数据副作用）。

    后续接入点：订阅 market.normalized → 触发分析 / 读模型刷新。
    """
    logger.info(
        "Event[CRAWL_COMPLETED] source=%s inserted=%s updated=%s errors=%s success=%s",
        event.aggregate_id,
        event.payload.get("rows_inserted"),
        event.payload.get("rows_updated"),
        event.payload.get("rows_errors"),
        event.payload.get("success"),
    )


def register_crawler_event_subscriptions() -> None:
    """在启动期注册 crawler 域的事件订阅。"""
    event_bus.subscribe(EventType.CRAWL_COMPLETED, handle_crawl_completed)


def assert_required_subscriptions() -> None:
    """启动期自检：关键事件必须有 ≥1 个 handler，否则抛错。"""
    missing = [et for et in _REQUIRED_EVENTS if event_bus.get_handler_count(et) == 0]
    if missing:
        raise RuntimeError(f"[EventBus] 关键事件无订阅者，启动中止: {[e.value for e in missing]}")
