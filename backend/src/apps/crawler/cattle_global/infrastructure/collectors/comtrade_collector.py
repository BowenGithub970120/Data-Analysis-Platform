"""Comtrade 数据采集器。

数据来源：UN Comtrade 国际贸易数据库。
采集方式：UN Comtrade API v2 → 源 DB → 增量同步到目标 DB。
"""

from __future__ import annotations

import logging

from backend.src.apps.crawler.cattle_global.domain.entities import FetchResult
from backend.src.apps.crawler.cattle_global.domain.value_objects import DataSourceType
from backend.src.apps.crawler.cattle_global.infrastructure.base_collector import (
    BaseCollector,
    evaluate_fetch_success,
)

logger = logging.getLogger(__name__)


class ComtradeCollector(BaseCollector):
    """UN Comtrade 贸易数据采集器。

    采集全球牛肉及相关产品的进出口贸易数据。
    HS 编码：0102（活牛）、0201（鲜/冷藏牛肉）、0202（冻牛肉）、
           020610/020621/020622/020629（牛杂碎）、410120（生牛皮）、
           040110…040690（牛乳制品）、160250（牛肉制品）、051110（牛精液）。
    注：2026-09-18 起弃用 4 位跨物种标题码 0206/4101/040x，改用牛专属 6 位码。
    """

    source_name: str = "comtrade"
    source_type: DataSourceType = DataSourceType.API
    _update_frequency: str = "monthly:15"

    _TABLES: list[str] = [
        "comtrade_trade",
        "comtrade_trade_by_partner",
    ]

    # 2026-09-14: 本源切片量大（16 国 × 27 年）。即便已改为 cmdCode/flowCode
    # 批量（切片数 9504 → 432），单请求仍受匿名端点约 1 req/s 的限流约束，
    # 冷启动全量约需 20-30 分钟。BaseCollector 默认 _fetch_timeout=600s 会在
    # 中途截断并判 FAIL（本轮即 600s FAIL）。已完成切片写入 fetch_state 可续跑，
    # 故提额只是"一次多跑一些"，不破坏幂等性。
    _fetch_timeout: int = 3600

    async def _fetch_external(self, full_refresh: bool = False) -> FetchResult:
        """从 UN Comtrade API 拉取贸易数据并写入规范权威库 cattle_comtrade.db。

        仅负责填充权威库（服务 fas_gats 等下游）。三国 exports 表改由各国适配器
        在自身 fetch() 中直连 fetch_comtrade_by_partner 抓取并物化（见
        infrastructure/shared/comtrade_exports.py + shared/country_adapter_base.py），
        避免"读过期权威库快照投影"的二手链路。
        """
        from backend.src.apps.crawler.cattle_global.infrastructure.adapters.comtrade_adapter import (
            fetch_comtrade,
            fetch_comtrade_by_partner,
        )

        try:
            result = await fetch_comtrade(self._source_db_path, full_refresh=full_refresh)
            # 刷新 3 国（M49: 484/600/710）的 by-partner 权威数据，填充规范权威库
            # cattle_comtrade.db（服务 fas_gats 等下游）。三国 exports 表改由各国适配器
            # 自身 fetch() 直连抓取并物化，此处不再投影。失败不影响主流程（non-fatal）。
            try:
                await fetch_comtrade_by_partner(self._source_db_path, countries=[484, 600, 710])
            except Exception as e:  # noqa: BLE001
                logger.warning("Comtrade by-partner refresh (MX/PRY/ZAF) failed: %s", e)
            _success, _success_msg = evaluate_fetch_success(
                inserted=result.get("inserted", 0),
                skipped=result.get("skipped", 0),
                errors=result.get("errors", 0),
                full_refresh=full_refresh,
                is_first_fetch=self._is_first_fetch(),
                source_name=self.source_name,
            )
            return FetchResult(
                source_name=self.source_name,
                table_name="external",
                rows_inserted=result["inserted"],
                rows_skipped=result["skipped"],
                rows_errors=result["errors"],
                success=_success,
                error_message=_success_msg,
            )
        except Exception as e:
            logger.exception("Comtrade fetch failed: %s", e)
            return self._error_result(e, table_name="external")
