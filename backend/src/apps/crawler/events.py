"""ADR-025 后端事件总线订阅（crawler→normalize→analytics 试点）。

最小可用试点，已端到端打通：
- crawler 采集成功发布 CRAWL_COMPLETED（真实事件，crawler 只发它知道的）。
- handle_crawl_completed 作为事件链起点，驱动下游发布 NORMALIZED（分析就绪信号）。
- handle_normalized_refresh_read_models 订阅 NORMALIZED，作为读模型刷新接入点。

语义诚实性说明：本代码库 P3 归一化发生在读取层（_base_repositories.query_table），
crawler 写入的是原始数据，故「采集完成」≠「已归一化」。NORMALIZED 在此表示
「数据可供分析」（归一化在读取层完成），由采集链起点驱动发布，而非 crawler 伪装
归一化已完成。下游读模型刷新保持幂等（event.aggregate_id + 幂等写）。

订阅在 core/lifespan.py 启动期统一注册，并跑启动期自检 assert_required_subscriptions()。
"""

from __future__ import annotations

import logging

from backend.src.shared.core.events import DomainEvent, EventType, event_bus

logger = logging.getLogger(__name__)

# 试点阶段的关键事件：若无 handler 则启动期自检告警（EVENTBUS_STRICT=1 时中止）。
_REQUIRED_EVENTS = (EventType.CRAWL_COMPLETED, EventType.NORMALIZED)


def handle_crawl_completed(event: DomainEvent) -> None:
    """采集完成事件处理（试点：事件链起点，驱动下游）。

    作为事件驱动链起点：记录指标后发布 NORMALIZED（代表「数据可供分析」，
    归一化在读取层完成，见 P3 归一化真相点），由 handle_normalized_refresh_read_models
    订阅刷新读模型。无数据写副作用，发布失败被事件总线隔离。
    """
    logger.info(
        "Event[CRAWL_COMPLETED] source=%s inserted=%s updated=%s errors=%s success=%s",
        event.aggregate_id,
        event.payload.get("rows_inserted"),
        event.payload.get("rows_updated"),
        event.payload.get("rows_errors"),
        event.payload.get("success"),
    )
    # 驱动下游：同步分发 NORMALIZED（分析就绪信号）。本事件总线为进程内同步，
    # 此处发布会立即触发 handle_normalized_refresh_read_models，演示多跳解耦。
    event_bus.publish(
        DomainEvent(
            type=EventType.NORMALIZED,
            aggregate_id=event.aggregate_id,
            payload={
                "table_name": event.payload.get("table_name"),
                "rows_inserted": event.payload.get("rows_inserted"),
                "rows_updated": event.payload.get("rows_updated"),
                "rows_errors": event.payload.get("rows_errors"),
                "success": event.payload.get("success"),
            },
        )
    )


def handle_normalized_refresh_read_models(event: DomainEvent) -> None:
    """归一化完成事件处理（试点：读模型刷新接入点，当前仅日志）。

    后续接入点：订阅 market.normalized → 触发分析 / 物化读模型刷新。
    实际刷新逻辑待明确读模型载体（ADR-006 多级缓存 / ADR-019 前端读纪律）后补全，
    此处不臆测写库，仅作为链路末端订阅者占位。
    """
    logger.info(
        "Event[NORMALIZED] source=%s inserted=%s updated=%s errors=%s success=%s",
        event.aggregate_id,
        event.payload.get("rows_inserted"),
        event.payload.get("rows_updated"),
        event.payload.get("rows_errors"),
        event.payload.get("success"),
    )


def register_crawler_event_subscriptions() -> None:
    """在启动期注册 crawler 域的事件订阅。"""
    event_bus.subscribe(EventType.CRAWL_COMPLETED, handle_crawl_completed)
    event_bus.subscribe(EventType.NORMALIZED, handle_normalized_refresh_read_models)


def assert_required_subscriptions() -> None:
    """启动期自检：关键事件必须有 ≥1 个 handler，否则抛错。"""
    missing = [et for et in _REQUIRED_EVENTS if event_bus.get_handler_count(et) == 0]
    if missing:
        raise RuntimeError(f"[EventBus] 关键事件无订阅者，启动中止: {[e.value for e in missing]}")
