"""三国（墨西哥 / 巴拉圭 / 南非）牛肉出口适配器的共享基类。

审计发现 #9 的最小化去重重构（ADR-0009 选项 A）：
- 原三国 fetch 主体 ~95% 复制粘贴，本模块将其收敛为模板方法 `fetch()`；
- 三国差异（DDL、表名、URL、reporter M49、回退文案、日志前缀）抽象为
  纯数据 `CountryAdapterConfig`；
- 各国模块降为「config 数据类 + 顶层瘦包装函数」。
- SA 独有的 `value_zar → value_usd` 历史列迁移，通过默认 no-op 钩子
  `_post_schema_setup()` 承载，仅 SouthAfricaAdapter 覆写（避免 metaclass /
  工厂 / 注册表等用户反感的过度设计）。

`fetch()` 逻辑逐字节等价复刻原三国 fetch 主体，仅将字面量替换为 self.config 字段。
"""

from __future__ import annotations

import logging
import os
import sqlite3
from dataclasses import dataclass
from pathlib import Path
from typing import Any, ClassVar

import aiohttp

from backend.src.apps.crawler.cattle_global.infrastructure.shared.incremental_utils import (
    get_last_date,
    record_fetch_meta,
    should_skip_api_call,
)
from backend.src.shared.core.ssrf import guarded_session


@dataclass(frozen=True)
class CountryAdapterConfig:
    """某国牛肉适配器所需的全部纯数据（无行为）。

    schema（DDL）作为数据留在各国模块，通过本配置传入，保证透明。
    """

    module_name: str  # 如 "mexico_senasica"，固化传给 should_skip_api_call / record_fetch_meta
    log_module_prefix: str  # 如 "Mexico SENASICA"（skip/should_skip/record_fetch_meta 日志前缀）
    country_name: str  # 如 "Mexico"（comtrade 缺失 warning / 投影 debug / fetch complete 前缀）
    source_label: str  # 如 "SIAP"（本地屠宰错误日志的 "<country> <label>" 前缀）
    slaughter_ddl: str
    exports_ddl: str
    slaughter_table: str
    exports_table: str
    geo_column: str  # "state" / "" / "province"
    env_url_var: str  # 如 "MEXICO_SIAP_DATA_URL"
    candidate_urls: list[str]
    reporter_m49: int  # 484 / 600 / 710
    fallback_message: str


class BaseCountryAdapter:
    """统一「下载并落库」流程的共享模板方法实现。

    子类通过覆写 `_post_schema_setup` 注入独有逻辑（目前仅 SA 需要）。
    logger 由各国瘦模块以 `logging.getLogger(__name__)` 传入，保证日志
    provenance（文件名/模块名）与原模块一致。
    """

    _COMTRADE_SNAPSHOT_ENABLED: ClassVar[bool] = True

    def __init__(self, config: CountryAdapterConfig, logger: logging.Logger) -> None:
        self.config = config
        self.logger = logger

    def _post_schema_setup(self, conn: sqlite3.Connection) -> None:
        """DDL 创建 commit 之后、24h 增量跳过检查之前执行的钩子。

        基类默认 no-op；SouthAfricaAdapter 覆写以完成历史列迁移。
        """
        pass

    async def _fetch_local_slaughter(
        self,
        session: Any,
        conn: sqlite3.Connection,
        proxy_url: str | None,
    ) -> tuple[int, int, int]:
        """本土源屠宰数据抽取钩子（模板方法）。

        基类默认走共享 fetch_local_slaughter（CSV/XLSX 真实下载解析）；
        ParaguayAdapter 覆写为 SENACSA Google Sheets 拉取。
        """
        from backend.src.apps.crawler.cattle_global.infrastructure.shared.local_slaughter import (
            fetch_local_slaughter,
        )

        urls = [
            u
            for u in [
                os.environ.get(self.config.env_url_var),
                *self.config.candidate_urls,
            ]
            if u
        ]
        return await fetch_local_slaughter(
            session=session,
            conn=conn,
            table=self.config.slaughter_table,
            geo_column=self.config.geo_column,
            candidate_urls=urls,
            proxy_url=proxy_url,
            source_label=self.config.source_label,
        )

    def _purge_non_source_rows(self, conn: sqlite3.Connection, table: str, source_label: str) -> None:
        """单源保证（指令①：不混源）。

        真实本土源(SIAP/SENACSA/DAFF)成功入库后，删除本屠宰表中所有非本源的行
        （如墨西哥 DB 中既有的 FAOSTAT 占位种子），确保该字段只反映单一数据源，
        避免「同一字段混合多个数据源」导致图表口径混乱。
        """
        try:
            conn.execute(
                f"DELETE FROM {table} WHERE source IS NULL OR source != ?",
                (source_label,),
            )
            conn.commit()
            self.logger.info(
                "%s: 已清除 %s 中非本源(≠%s)的占位/旧数据", self.config.log_module_prefix, table, source_label
            )
        except Exception as exc:  # noqa: BLE001
            self.logger.debug("%s: purge non-source rows failed: %s", self.config.log_module_prefix, exc)

    async def fetch(self, source_db_path: str, full_refresh: bool = False) -> dict[str, Any]:
        """从各国公开数据源拉取牛产业数据（模板方法）。

        逐字节等价复刻原三国 fetch 主体，仅将字面量替换为 self.config 字段。
        """
        from .config import _load_env

        _load_env()
        proxy_url: str | None = os.environ.get("PROXY_HTTP") or os.environ.get("HTTP_PROXY") or None

        db_path = Path(source_db_path)
        db_path.parent.mkdir(parents=True, exist_ok=True)

        conn = sqlite3.connect(str(db_path))
        conn.execute("PRAGMA foreign_keys=ON")
        conn.execute("PRAGMA journal_mode=WAL")
        conn.execute("PRAGMA synchronous=OFF")

        ins: int = 0
        skp: int = 0
        err: int = 0
        # 首次抓取标记：由下方「写入前采样」赋值。默认 False（保守），
        # 保证即便采样因异常未执行，success 判定也不会误伤增量场景。
        is_first_fetch: bool = False

        try:
            conn.execute(self.config.slaughter_ddl)
            conn.execute(self.config.exports_ddl)
            conn.commit()

            # 写入前采样：两张业务表此刻都为空 → 本次属首次抓取。
            # 供 evaluate_fetch_success 的「静默掉数据」守卫使用（必须在写入前采样，
            # 否则写入成功后表非空，就永远判不出首次）。
            try:
                row = conn.execute(f"SELECT EXISTS(SELECT 1 FROM {self.config.slaughter_table} LIMIT 1)").fetchone()
                slaughter_exists = bool(row[0]) if row and row[0] is not None else False
                row = conn.execute(f"SELECT EXISTS(SELECT 1 FROM {self.config.exports_table} LIMIT 1)").fetchone()
                exports_exists = bool(row[0]) if row and row[0] is not None else False
                is_first_fetch = not (slaughter_exists or exports_exists)
            except Exception as exc:
                self.logger.debug(
                    "%s: first-fetch probe failed, assuming not-first: %s",
                    self.config.log_module_prefix,
                    exc,
                )
                is_first_fetch = False

            # 子类钩子：SA 在此完成 value_zar→value_usd 迁移；其余国 no-op。
            # 时机：DDL commit 之后、24h 增量跳过检查之前（与原适配器一致）。
            self._post_schema_setup(conn)

            # ── 增量检查：24 小时内已获取则整体跳过 ──
            if not full_refresh:
                try:
                    if should_skip_api_call(conn, self.config.module_name, min_interval_hours=24):
                        self.logger.info("%s: skipped due to recent fetch (< 24h)", self.config.log_module_prefix)
                        return {
                            "inserted": 0,
                            "skipped": 1,
                            "errors": 0,
                            "success": True,
                            "error_message": None,
                        }
                except Exception as exc:
                    self.logger.debug(
                        "%s: should_skip_api_call error, fallback to full fetch: %s",
                        self.config.log_module_prefix,
                        exc,
                    )

            timeout = aiohttp.ClientTimeout(total=60)
            headers: dict[str, str] = {
                "User-Agent": "cattle-global/1.0",
                "Accept": "application/json",
            }

            async with guarded_session(headers=headers, timeout=timeout) as session:
                l_ins = 0  # 本土源屠宰写入计数，用于「本土源 0 行但出口成功」的静默成功告警
                # ━━ 本土源真实抽取（模板方法钩子，Paraguay 覆写为 SENACSA Sheets）━━
                try:
                    l_ins, l_skp, l_err = await self._fetch_local_slaughter(
                        session=session,
                        conn=conn,
                        proxy_url=proxy_url,
                    )
                    ins += l_ins
                    skp += l_skp
                    err += l_err
                    # 单源保证（指令①：不混源）：真实本土源成功入库后，清除本表中非本源行
                    # （如墨西哥 DB 中既有的 FAOSTAT 占位种子），避免同一字段混合多个数据源。
                    if l_ins > 0:
                        self._purge_non_source_rows(conn, self.config.slaughter_table, self.config.source_label)
                except Exception as exc:  # noqa: BLE001
                    self.logger.debug(
                        "%s %s local slaughter fetch error: %s",
                        self.config.country_name,
                        self.config.source_label,
                        exc,
                    )
                    err += 1

                # ━━ 出口数据：直连 UN Comtrade（由本国适配器触发抓取，非读过期快照投影）━━
                # 延迟导入 backend.src.shared.core.config / comtrade_adapter / comtrade_exports，避免循环依赖。
                if self._COMTRADE_SNAPSHOT_ENABLED:
                    try:
                        from backend.src.apps.crawler.cattle_global.infrastructure.adapters.comtrade_adapter import (
                            fetch_comtrade_by_partner,
                        )
                        from backend.src.apps.crawler.cattle_global.infrastructure.shared.comtrade_exports import (
                            materialize_country_exports_from_comtrade,
                        )
                        from backend.src.shared.core.config import settings

                        comtrade_db = settings.DB_PATHS.get("comtrade")
                        if comtrade_db:
                            # 直连 UN Comtrade：fetch_comtrade_by_partner 是规范、带重试/代理的
                            # 客户端，由本国适配器触发，写入权威库 cattle_comtrade.db 后物化进 exports 表。
                            await fetch_comtrade_by_partner(
                                str(comtrade_db),
                                year=None,
                                countries=[self.config.reporter_m49],
                            )
                            p_ins, p_skp, p_err = materialize_country_exports_from_comtrade(
                                reporter_m49=self.config.reporter_m49,
                                country_conn=conn,
                                comtrade_db_path=str(comtrade_db),
                                table=self.config.exports_table,
                                value_column="value_usd",
                            )
                            ins += p_ins
                            skp += p_skp
                            err += p_err
                        else:
                            self.logger.warning("%s: 未找到 comtrade DB 路径，跳过出口抓取", self.config.country_name)
                            err += 1
                    except Exception as exc:  # noqa: BLE001
                        self.logger.debug("%s Comtrade 直连抓取失败: %s", self.config.country_name, exc)
                        err += 1

            # ── 记录获取元数据（出口 + 本土屠宰，避免监控盲区）──
            try:
                last = get_last_date(conn, self.config.exports_table, "date")
                record_fetch_meta(conn, self.config.module_name, last_date=last)
            except Exception as exc:
                self.logger.debug("%s: record_fetch_meta failed: %s", self.config.log_module_prefix, exc)
            try:
                last_s = get_last_date(conn, self.config.slaughter_table, "date")
                record_fetch_meta(conn, f"{self.config.module_name}_slaughter", last_date=last_s)
            except Exception as exc:
                self.logger.debug("%s: record_fetch_meta(slaughter) failed: %s", self.config.log_module_prefix, exc)

        finally:
            conn.close()

        self.logger.info(
            "%s fetch complete: inserted=%d, skipped=%d, errors=%d",
            self.config.country_name,
            ins,
            skp,
            err,
        )
        # 静默成功告警（2026-09-08 修复）：本土源(SIAP/SENACSA/DAFF)返回 0 行但
        # Comtrade 出口成功时，整体 success=True 会掩盖「屠宰表未被更新」的事实。
        # 显式告警，避免用户误以为屠宰数据已刷新。
        if l_ins == 0:
            self.logger.warning(
                "%s: 本土源(%s)返回 0 行——%s 表本次未被更新（官方源未配置/不可达/为 HTML 索引页）。"
                "出口数据可能已正常更新，但屠宰量/存栏等本土字段仍为旧值。",
                self.config.country_name,
                self.config.source_label,
                self.config.slaughter_table,
            )
        # 成功判定（2026-08-29 统一走共享 helper，取代 `err == 0`）：
        # - errors > 0 → 失败；
        # - 增量场景下 0 新增 = 上游无新数据，属正常，仍判成功（不应误报，
        #   此语义由 2026-08-28 三国适配器确立）；
        # - fullRefresh / 首次抓取 0 写入 → 失败（静默掉数据守卫）。
        # 返回 dict 的 key 与语义保持不变，仅 success/error_message 的计算口径统一。
        # 延迟导入避免与 base_collector 的循环依赖（同 _load_env 的写法）。
        from backend.src.apps.crawler.cattle_global.infrastructure.base_collector import (
            evaluate_fetch_success,
        )

        success, helper_msg = evaluate_fetch_success(
            inserted=ins,
            skipped=skp,
            errors=err,
            full_refresh=full_refresh,
            is_first_fetch=is_first_fetch,
            source_name=self.config.module_name,
        )
        # 失败且一行未写时保留既有的 fallback_message 文案（公开契约不变）
        msg = self.config.fallback_message if (not success and ins == 0) else helper_msg
        return {
            "inserted": ins,
            "skipped": skp,
            "errors": err,
            "success": success,
            "error_message": msg,
        }
