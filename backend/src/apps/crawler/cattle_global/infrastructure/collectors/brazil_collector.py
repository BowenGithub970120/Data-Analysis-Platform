"""Brazil 数据采集器。

数据来源：巴西 IBGE / COMEX STAT / CEPEA 公开数据。
采集方式：SECEX REST API → 源 DB → 增量同步到目标 DB。
"""

from __future__ import annotations

import asyncio
import logging

from backend.src.apps.crawler.cattle_global.domain.entities import FetchResult
from backend.src.apps.crawler.cattle_global.domain.value_objects import DataSourceType
from backend.src.apps.crawler.cattle_global.infrastructure.base_collector import (
    BaseCollector,
    evaluate_fetch_success,
)

logger = logging.getLogger(__name__)

# 每个 Brazil 子模块的独立超时上限（秒）。
# 任一子模块超时只记 error 并继续，避免单个慢模块拖垮整体。
# 提至 300：SECEX(COMEX STAT) API 扫描量大，120s 易超时截断；IBGE 为瞬时 502 由适配器退避。
_SUBMODULE_TIMEOUT_SECONDS = 300

# SECEX 单独提额（2026-09-14）：
# SECEX 适配器为规避上游严格限流设置了 HttpClient(delay=30.0)，即**每个切片至少
# 30s**。新增一个自然月需要 34 个 NCM × 2 流向 = 68 个切片 → 约 34 分钟。
# 300s 只够跑 ~9 个切片，永远补不完一个月（本轮即 "Brazil SECEX timed out
# after 300s" → brazil 整源 FAIL）。已完成切片由 fetch_state 断点记录，
# 故提额后每轮能多推进一些，跨轮最终补齐，不会丢数据。
_SECEX_TIMEOUT_SECONDS = 900


class BrazilCollector(BaseCollector):
    """巴西牛肉产业数据采集器。

    采集 IBGE 屠宰量、牛生皮收购量、CEPEA 价格指数、
    COMEX STAT 出口数据等。
    """

    source_name: str = "brazil"
    source_type: DataSourceType = DataSourceType.API
    _update_frequency: str = "daily"

    # 2026-09-14: 整源预算需容纳 SECEX(900s) + CEPEA/IBGE/IPEA/B3(约 480s)，
    # 否则 base_collector 默认 600s 会先截断，SECEX 提额失效。
    _fetch_timeout: int = 1500

    _TABLES: list[str] = [
        "b3_bgi_futures",
        "cepea_precos",
        "ibge_slaughter_monthly",
        "ibge_slaughter_state",
        "ibge_cattle_hides",
        "ipea_abate12_abpebo12",
        "ipea_abate12_abpebv12",
        "ipea_abate12_abpeno12",
        "ipea_abate12_abpeva12",
        "ipea_abate12_abqubo12",
        "ipea_abate12_abqubv12",
        "ipea_abate12_abquno12",
        "ipea_abate12_abquva12",
        "ipea_deral12_prbgo12",
        "ipea_ifs12_beefb12",
        "secex_trade",
        "b3_beef_stocks",
    ]

    async def _fetch_external(self, full_refresh: bool = False) -> FetchResult:
        """从 SECEX API + CEPEA + B3 + IBGE + IPEA 拉取巴西数据并写入源 DB。

        每个子模块用 asyncio.wait_for 限制独立超时（120s），
        单个子模块超时只记 error 并继续，不拖垮整体。
        """
        from backend.src.apps.crawler.cattle_global.infrastructure.adapters.brazil_cepea import (
            fetch_brazil_b3_futures,
            fetch_brazil_b3_futures_monthly,
            fetch_brazil_cepea,
        )
        from backend.src.apps.crawler.cattle_global.infrastructure.adapters.brazil_ibge import fetch_brazil_ibge
        from backend.src.apps.crawler.cattle_global.infrastructure.adapters.brazil_ipea import fetch_brazil_ipea
        from backend.src.apps.crawler.cattle_global.infrastructure.adapters.brazil_secex import fetch_brazil_secex

        total_inserted = 0
        total_skipped = 0
        total_errors = 0

        async def _run_submodule(name: str, coro, timeout: int | None = None) -> dict:
            """运行单个 Brazil 子模块，超时视为失败（不影响后续子模块）。

            Args:
                name: 子模块名（用于日志）
                coro: 子模块的协程对象
                timeout: 覆盖默认子模块超时（秒）；None 使用 _SUBMODULE_TIMEOUT_SECONDS。

            Returns:
                与子模块返回结构一致的 {"inserted", "skipped", "errors"}
            """
            limit = timeout if timeout is not None else _SUBMODULE_TIMEOUT_SECONDS
            try:
                return await asyncio.wait_for(coro, timeout=limit)
            except asyncio.TimeoutError:
                logger.error(
                    "Brazil %s timed out after %ds",
                    name,
                    limit,
                )
                return {"inserted": 0, "skipped": 0, "errors": 1}
            except Exception as e:
                logger.exception("Brazil %s fetch failed: %s", name, e)
                return {"inserted": 0, "skipped": 0, "errors": 1}

        # SECEX
        result = await _run_submodule(
            "SECEX",
            fetch_brazil_secex(self._source_db_path, full_refresh=full_refresh),
            timeout=_SECEX_TIMEOUT_SECONDS,
        )
        total_inserted += result["inserted"]
        total_skipped += result["skipped"]
        total_errors += result["errors"]

        # CEPEA (活牛价格 + 饲料价格)
        result = await _run_submodule(
            "CEPEA",
            fetch_brazil_cepea(self._source_db_path, full_refresh=full_refresh),
        )
        total_inserted += result["inserted"]
        total_skipped += result["skipped"]
        total_errors += result["errors"]

        # B3 活牛期货（BGIc1 连续合约，Investing.com）
        result = await _run_submodule(
            "B3 futures",
            fetch_brazil_b3_futures(self._source_db_path, full_refresh=full_refresh),
        )
        total_inserted += result["inserted"]
        total_skipped += result["skipped"]
        total_errors += result["errors"]

        # B3 活牛期货（12 个逐月合约，R/rb3 从 B3 官方 Pesquisa Pregão 采集）
        result = await _run_submodule(
            "B3 futures monthly (rb3)",
            fetch_brazil_b3_futures_monthly(self._source_db_path, full_refresh=full_refresh),
        )
        total_inserted += result["inserted"]
        total_skipped += result["skipped"]
        total_errors += result["errors"]

        # IBGE (牛屠宰 + 猪屠宰)
        result = await _run_submodule(
            "IBGE",
            fetch_brazil_ibge(self._source_db_path, full_refresh=full_refresh),
        )
        total_inserted += result["inserted"]
        total_skipped += result["skipped"]
        total_errors += result["errors"]

        # B3 牛肉上市企业股价
        from backend.src.apps.crawler.cattle_global.infrastructure.adapters.b3_beef_stocks_adapter import (
            fetch_b3_beef_stocks,
        )

        result = await _run_submodule(
            "B3 beef stocks",
            fetch_b3_beef_stocks(self._source_db_path, full_refresh=full_refresh),
        )
        total_inserted += result["inserted"]
        total_skipped += result["skipped"]
        total_errors += result["errors"]

        # IPEA (价格/屠宰指数)
        result = await _run_submodule(
            "IPEA",
            fetch_brazil_ipea(self._source_db_path, full_refresh=full_refresh),
        )
        total_inserted += result["inserted"]
        total_skipped += result["skipped"]
        total_errors += result["errors"]

        _success, _success_msg = evaluate_fetch_success(
            inserted=total_inserted,
            skipped=total_skipped,
            errors=total_errors,
            full_refresh=full_refresh,
            is_first_fetch=self._is_first_fetch(),
            source_name=self.source_name,
        )
        return FetchResult(
            source_name=self.source_name,
            table_name="external",
            rows_inserted=total_inserted,
            rows_skipped=total_skipped,
            rows_errors=total_errors,
            success=_success,
            error_message=_success_msg,
        )
