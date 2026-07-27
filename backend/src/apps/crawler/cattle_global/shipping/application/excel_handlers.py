"""Excel 上传处理器。

处理 Excel 文件上传的完整流程：
  1. 调用 excel_parser 解析文件
  2. 遍历每个指标，通过 indicator_registry 查找元数据
  3. 检查/创建航线（shipping_routes）
  4. 普通指标 → upsert shipping_prices
  5. SCFIS 指标 → upsert scfis_futures
  6. 返回上传结果摘要
"""

from __future__ import annotations

import logging
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import date

from backend.src.apps.crawler.cattle_global.shipping.domain.entities import (
    ShippingPrice,
    ShippingRoute,
)
from backend.src.apps.crawler.cattle_global.shipping.infrastructure.excel_parser import (
    ParsedExcelData,
    parse_excel,
)
from backend.src.apps.crawler.cattle_global.shipping.infrastructure.indicator_registry import (
    IndicatorMeta,
    lookup,
)
from backend.src.apps.crawler.cattle_global.shipping.infrastructure.repositories import (
    SqlShippingRepository,
)

logger = logging.getLogger(__name__)


@dataclass
class UploadResponse:
    """Excel 上传响应。

    Attributes:
        success: 是否成功
        routes_created: 新建航线数
        records_inserted: 插入/更新的运价记录数
        scfis_inserted: 插入/更新的 SCFIS 期货记录数
        errors: 错误信息列表
    """

    success: bool = True
    routes_created: int = 0
    records_inserted: int = 0
    scfis_inserted: int = 0
    errors: list[str] = field(default_factory=list)


class ExcelUploadHandler:
    """Excel 上传命令处理器。

    接收文件字节内容，完成解析→注册→入库的完整流程。
    """

    def __init__(self, repository: SqlShippingRepository) -> None:
        """初始化处理器。

        Args:
            repository: 仓储实现实例
        """
        self._repo = repository

    async def handle(self, file_content: bytes) -> UploadResponse:
        """处理 Excel 上传。

        Args:
            file_content: Excel 文件的字节内容

        Returns:
            UploadResponse 包含处理结果摘要
        """
        response = UploadResponse()

        # ── 1. 解析 Excel ────────────────────────────────────────────
        try:
            parsed: ParsedExcelData = parse_excel(file_content)
        except Exception as exc:
            response.success = False
            response.errors.append(f"Excel 解析失败: {exc}")
            logger.exception("[ExcelUpload] 解析失败")
            return response

        if not parsed.dates:
            response.success = False
            response.errors.append("Excel 文件中无有效日期数据")
            return response

        # ── 2. 批量查询所有已知航线（缓存 route_code → route） ──────
        known_routes_list = await self._repo.get_routes()
        known_routes: dict[str, ShippingRoute] = {r.route_code: r for r in known_routes_list}

        # ── 3. 分类指标 ────────────────────────────────────────────
        # 普通指标 → prices; SCFIS → scfis_futures
        normal_indicators: dict[str, IndicatorMeta] = {}
        scfis_indicators: dict[str, IndicatorMeta] = {}
        unknown_names: list[str] = []

        for indicator_name in parsed.indicators.keys():
            meta = lookup(indicator_name)
            if meta is None:
                unknown_names.append(indicator_name)
                continue
            if meta.source == "SCFIS":
                scfis_indicators[indicator_name] = meta
            else:
                normal_indicators[indicator_name] = meta

        if unknown_names:
            logger.info(
                "[ExcelUpload] %d 个未注册指标将被跳过: %s",
                len(unknown_names),
                ", ".join(unknown_names[:10]),
            )

        # ── 4. 确保航线存在（创建缺失的航线） ──────────────────────
        routes_created = 0
        all_route_codes = {meta.route_code for meta in normal_indicators.values()}

        for route_code in all_route_codes:
            if route_code not in known_routes:
                # 找到任意一个使用该 route_code 的 meta 来获取详细信息
                meta_for_route = next(
                    (meta for meta in normal_indicators.values() if meta.route_code == route_code),
                    None,
                )
                if meta_for_route is None:
                    continue

                route = ShippingRoute(
                    route_code=route_code,
                    route_name=route_code.replace(":", " "),
                    source=meta_for_route.source,
                    origin_region=meta_for_route.origin_region,
                    origin_countries='["China"]'
                    if meta_for_route.origin_region == "China"
                    else f'["{meta_for_route.origin_region}"]',
                    destination=meta_for_route.destination,
                    unit=meta_for_route.unit,
                )
                created = await self._repo.insert_route(route)
                known_routes[route_code] = created
                routes_created += 1
                logger.debug("[ExcelUpload] 新建航线: %s", route_code)

        # 也检查 SCFIS 不需要 shipping_routes 但记录一下
        for route_code in {meta.route_code for meta in scfis_indicators.values()}:
            if route_code not in known_routes:
                # SCFIS 不写入 shipping_routes，但记录
                logger.debug("[ExcelUpload] SCFIS 指标 %s 不需要航线注册", route_code)

        response.routes_created = routes_created

        # ── 5. 处理普通指标 → ShippingPrice ─────────────────────────
        if normal_indicators:
            prices: list[ShippingPrice] = []
            for indicator_name, meta in normal_indicators.items():
                route = known_routes.get(meta.route_code)
                if route is None or route.id is None:
                    response.errors.append(f"航线不存在且创建失败: {meta.route_code}")
                    continue

                values = parsed.indicators[indicator_name]
                for i, val in enumerate(values):
                    if val is None:
                        continue
                    prices.append(
                        ShippingPrice(
                            route_id=route.id,
                            price_date=parsed.dates[i],
                            index_value=val,
                        )
                    )

            if prices:
                records_inserted = await self._repo.upsert_prices(prices)
                response.records_inserted = records_inserted
                logger.info("[ExcelUpload] 写入 %d 条运价记录", records_inserted)

        # ── 6. 处理 SCFIS 指标 → scfis_futures ─────────────────────
        if scfis_indicators:
            scfis_data = await self._build_scfis_futures(parsed, scfis_indicators)
            if scfis_data:
                scfis_inserted = await self._repo.upsert_scfis_futures(scfis_data)
                response.scfis_inserted = scfis_inserted
                logger.info("[ExcelUpload] 写入 %d 条 SCFIS 期货记录", scfis_inserted)

        # ── 7. 汇总 ────────────────────────────────────────────────
        if response.errors:
            response.success = len(response.errors) < 10  # 少量错误仍视为成功
            logger.warning("[ExcelUpload] 完成但有 %d 个错误", len(response.errors))

        return response

    # ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
    # 私有方法
    # ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

    async def _build_scfis_futures(
        self,
        parsed: ParsedExcelData,
        scfis_indicators: dict[str, IndicatorMeta],
    ) -> list[dict[str, object]]:
        """将解析出的 SCFIS 指标列合并为 scfis_futures 行。

        Excel 中 SCFIS 按列分布：
          - Col 143: 期货收盘价(活跃):SCFIS欧线  → close
          - Col 144: 期货结算价(活跃):SCFIS欧线  → settle
          - Col 145: 期货成交量(活跃):SCFIS欧线  → volume
          - Col 146: 期货持仓量(活跃):SCFIS欧线  → open_interest
          - Col 147: 期货收盘价(连续):SCFIS欧线  → 另一条 contract_type='continuous'

        需要按日期合并：同一日期的 active 合约各字段合并为一行。

        Returns:
            scfis_futures 字典列表，每个 dict 包含 trade_date/open/high/low/close/settle/volume/open_interest/contract_type
        """
        # 按 contract_type 和日期组织数据
        # key = (date, contract_type) → dict of field values
        grouped: dict[tuple[date, str], dict[str, float | int]] = defaultdict(
            lambda: {"open": 0.0, "high": 0.0, "low": 0.0, "close": 0.0, "settle": 0.0, "volume": 0, "open_interest": 0}
        )

        for indicator_name, meta in scfis_indicators.items():
            values = parsed.indicators.get(indicator_name, [])
            if not values:
                continue

            # 解析 contract_type 和字段名
            route_code = meta.route_code  # e.g. "SCFIS:活跃:收盘价" or "SCFIS:连续:收盘价"
            parts = route_code.split(":")
            if len(parts) < 3:
                continue
            contract_type = "active" if parts[1] == "活跃" else "continuous"
            field_name = parts[2]  # 收盘价/结算价/成交量/持仓量

            for i, val in enumerate(values):
                if val is None:
                    continue
                dt = parsed.dates[i]
                key = (dt, contract_type)

                if field_name == "收盘价":
                    grouped[key]["close"] = float(val)
                elif field_name == "结算价":
                    grouped[key]["settle"] = float(val)
                elif field_name == "成交量":
                    grouped[key]["volume"] = int(val)
                elif field_name == "持仓量":
                    grouped[key]["open_interest"] = int(val)

        # 转换为 upsert 所需的 dict 列表
        result: list[dict[str, object]] = []
        for (dt, contract_type), fields in sorted(grouped.items()):
            close_val = fields["close"]
            # open/high/low 均填 close（Excel 只有收盘价）
            result.append(
                {
                    "trade_date": dt,
                    "open": close_val,
                    "high": close_val,
                    "low": close_val,
                    "close": close_val,
                    "settle": fields.get("settle") or None,
                    "volume": int(fields.get("volume", 0)),
                    "open_interest": int(fields.get("open_interest", 0)),
                    "contract_type": contract_type,
                }
            )

        return result
