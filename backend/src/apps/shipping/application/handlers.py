"""应用层命令/查询处理器。

包含海运运价模块的 CQRS Handler 实现。
每个 Handler 接收命令/查询，调用仓储接口完成业务逻辑。
"""

from __future__ import annotations

import logging
from datetime import date, datetime, timezone
from typing import Any

from backend.src.apps.shipping.application.commands import CrawlCommand
from backend.src.apps.shipping.application.queries import (
    GetCrawlLogsQuery,
    GetLatestPricesQuery,
    GetPricesQuery,
    GetRankingQuery,
    GetRoutesQuery,
    GetStatsQuery,
)
from backend.src.apps.shipping.domain.entities import CrawlLog, ShippingPrice
from backend.src.apps.shipping.domain.repositories import ShippingRepository

logger = logging.getLogger(__name__)


class RouteQueryHandler:
    """航线查询处理器。"""

    def __init__(self, repository: ShippingRepository) -> None:
        self._repo = repository

    async def handle(self, query: GetRoutesQuery) -> list[dict[str, Any]]:
        """处理航线查询。

        Args:
            query: 航线查询参数

        Returns:
            航线字典列表
        """
        routes = await self._repo.get_routes(source=query.source)
        return [
            {
                "route_code": r.route_code,
                "route_name": r.route_name,
                "source": r.source,
                "origin_region": r.origin_region,
                "origin_countries": r.origin_countries,
                "destination": r.destination,
                "unit": r.unit,
            }
            for r in routes
        ]


class PriceQueryHandler:
    """运价查询处理器。"""

    def __init__(self, repository: ShippingRepository) -> None:
        self._repo = repository

    async def handle_get_prices(self, query: GetPricesQuery) -> list[dict[str, Any]]:
        """处理运价查询。

        Args:
            query: 运价查询参数

        Returns:
            运价字典列表（含关联航线信息）
        """
        return await self._repo.get_prices(
            route_ids=query.route_ids,
            date_start=query.date_start,
            date_end=query.date_end,
            source=query.source,
        )

    async def handle_get_latest(self, query: GetLatestPricesQuery) -> list[dict[str, Any]]:
        """处理最新运价查询。

        Args:
            query: 最新运价查询参数

        Returns:
            最新运价字典列表
        """
        return await self._repo.get_latest_prices(source=query.source)

    async def handle_get_ranking(self, query: GetRankingQuery) -> list[dict[str, Any]]:
        """处理涨跌幅排行查询。

        Args:
            query: 排行查询参数

        Returns:
            排行列表
        """
        return await self._repo.get_ranking(limit=query.limit, sort=query.sort)

    async def handle_get_stats(self, query: GetStatsQuery) -> dict[str, Any]:
        """处理数据概览查询。

        Args:
            query: 统计查询

        Returns:
            统计信息字典
        """
        return await self._repo.get_stats()

    async def handle_get_logs(self, query: GetCrawlLogsQuery) -> list[dict[str, Any]]:
        """处理采集日志查询。

        Args:
            query: 日志查询参数

        Returns:
            采集日志字典列表
        """
        logs = await self._repo.get_crawl_logs(source=query.source, limit=query.limit)
        return [
            {
                "source": log.source,
                "status": log.status,
                "records_count": log.records_count,
                "error_message": log.error_message,
                "crawled_at": log.crawled_at.isoformat() if log.crawled_at else None,
            }
            for log in logs
        ]


class CrawlCommandHandler:
    """采集命令处理器。

    根据命令中的 source 选择对应的采集器，执行采集、写入数据库、记录日志。
    支持 CICFI / XSIC / FBX 三个数据源。
    """

    def __init__(self, repository: ShippingRepository) -> None:
        self._repo = repository

    async def handle(self, command: CrawlCommand) -> dict[str, Any]:
        """处理采集命令。

        完整流程：
        1. 根据 source 选择对应的 Collector
        2. 调用 collector.fetch() 获取原始数据
        3. 将原始数据转换为 ShippingPrice 实体
        4. 通过 repository.upsert_prices() 写入数据库
        5. 记录采集日志到 shipping_crawl_logs 表

        Args:
            command: 采集命令（含 source 和 triggered_by）

        Returns:
            包含采集结果摘要的字典：
                - source: 数据来源
                - status: 采集状态（SUCCESS / PARTIAL / FAILED）
                - records_count: 实际写入记录数
                - crawled_at: 采集时间
                - error_message: 错误信息（仅失败时）
                - message: 人类可读的摘要信息
        """
        source = command.source.upper()
        crawled_at = datetime.now(timezone.utc)

        logger.info(
            "[Shipping] 采集命令已接收: source=%s, triggered_by=%s",
            source,
            command.triggered_by,
        )

        # ── 1. 获取采集器 ──────────────────────────────────────────────────
        try:
            from backend.src.apps.shipping.infrastructure.collectors import get_collector

            collector = get_collector(source, self._repo)
        except ValueError as exc:
            # 采集器未实现
            error_msg = str(exc)
            logger.warning("[Shipping] %s", error_msg)
            log = CrawlLog(
                source=source,
                status="FAILED",
                records_count=0,
                error_message=error_msg,
                crawled_at=crawled_at,
            )
            await self._repo.save_crawl_log(log)
            return {
                "source": source,
                "status": "FAILED",
                "records_count": 0,
                "crawled_at": crawled_at.isoformat(),
                "error_message": error_msg,
                "message": f"采集失败: {error_msg}",
            }

        # ── 2. 执行采集 ────────────────────────────────────────────────────
        raw_data: list[dict] = []
        fetch_error: str | None = None

        try:
            raw_data = await collector.fetch()
        except Exception as exc:
            fetch_error = str(exc)
            logger.exception("[Shipping] 采集异常: source=%s", source)

        # ── 3. 转换并写入数据库 ───────────────────────────────────────────
        records_count = 0
        status = "SUCCESS"
        error_message: str | None = None

        if fetch_error:
            status = "FAILED"
            error_message = fetch_error
        elif not raw_data:
            status = "SUCCESS"  # 无新数据不算失败
            error_message = None
        else:
            try:
                records_count = await self._process_raw_data(source, raw_data)
                if records_count == 0:
                    status = "FAILED"
                    error_message = "采集到数据但无法匹配任何已知航线，请检查航线定义"
            except Exception as exc:
                status = "FAILED"
                error_message = f"数据写入失败: {exc}"
                logger.exception("[Shipping] 数据写入异常: source=%s", source)

        # ── 4. 记录采集日志 ───────────────────────────────────────────────
        log = CrawlLog(
            source=source,
            status=status,
            records_count=records_count,
            error_message=error_message,
            crawled_at=crawled_at,
        )
        await self._repo.save_crawl_log(log)

        # ── 5. 返回结果 ───────────────────────────────────────────────────
        message = (
            f"采集成功: {records_count} 条记录" if status == "SUCCESS" else f"采集失败: {error_message or '无数据'}"
        )

        logger.info(
            "[Shipping] 采集完成: source=%s, status=%s, records=%d",
            source,
            status,
            records_count,
        )

        return {
            "source": source,
            "status": status,
            "records_count": records_count,
            "crawled_at": crawled_at.isoformat(),
            "error_message": error_message,
            "message": message,
        }

    # ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
    # 私有方法
    # ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

    async def _process_raw_data(self, source: str, raw_data: list[dict]) -> int:
        """将原始采集数据转换为 ShippingPrice 实体并写入数据库。

        Args:
            source: 数据来源
            raw_data: 采集器返回的原始数据列表

        Returns:
            实际写入的记录数
        """
        # 获取该数据源的所有已知航线（用于 route_code → route_id 映射）
        routes = await self._repo.get_routes(source=source)
        route_map: dict[str, int] = {r.route_code: r.id for r in routes if r.id is not None}

        if not route_map:
            logger.warning(
                "[Shipping] 数据源 %s 在数据库中无航线定义，请先执行航线初始化",
                source,
            )
            return 0

        prices: list[ShippingPrice] = []
        skipped: int = 0

        for item in raw_data:
            route_code = item.get("route_code", "")
            if not route_code:
                skipped += 1
                continue

            route_id = route_map.get(route_code)
            if route_id is None:
                logger.debug("[Shipping] 未知航线编码 %s，跳过", route_code)
                skipped += 1
                continue

            # 解析日期
            price_date_str = item.get("price_date", "")
            try:
                price_date = date.fromisoformat(price_date_str)
            except (ValueError, TypeError):
                price_date = date.today()

            # 解析数值
            index_value = item.get("index_value")
            if index_value is None:
                skipped += 1
                continue

            try:
                index_value = float(index_value)
            except (ValueError, TypeError):
                skipped += 1
                continue

            prev_value = item.get("prev_value")
            if prev_value is not None:
                try:
                    prev_value = float(prev_value)
                except (ValueError, TypeError):
                    prev_value = None

            change_pct = item.get("change_pct")
            if change_pct is not None:
                try:
                    change_pct = float(change_pct)
                except (ValueError, TypeError):
                    change_pct = None

            prices.append(
                ShippingPrice(
                    route_id=route_id,
                    price_date=price_date,
                    index_value=index_value,
                    prev_value=prev_value,
                    change_pct=change_pct,
                )
            )

        if skipped > 0:
            logger.info("[Shipping] 跳过 %d 条无法匹配的记录", skipped)

        if not prices:
            return 0

        # 批量写入
        written = await self._repo.upsert_prices(prices)
        logger.info(
            "[Shipping] 写入 %d 条运价记录（共 %d 条原始数据）",
            written,
            len(prices),
        )

        return written
