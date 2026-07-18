"""全球供需平衡表 Admin Handler(2026-07-11 新增)。

职责:
- 封装所有 infrastructure 层调用
- 供 api/balance_sheet_admin.py 调用
- 不包含业务规则,只做编排和适配

DDD 分层:
  api/balance_sheet_admin.py → application/handlers/balance_sheet_admin_handler.py → infrastructure/
"""

from __future__ import annotations

import logging
from typing import Any

from backend.src.apps.crawler.cattle_global.infrastructure.db.global_psd_db import (
    get_db_path,
    init_schema,
)
from backend.src.apps.crawler.cattle_global.infrastructure.db.global_psd_repository import (
    GlobalPsdRepository,
)
from backend.src.apps.crawler.cattle_global.infrastructure.db.usda_psd_puller import (
    ConfigurationError,
    UsdaPsdPuller,
)

logger = logging.getLogger(__name__)


class BalanceSheetAdminHandler:
    """全球供需平衡表 Admin 操作处理器。

    封装所有 infrastructure 层调用,保持 api 层纯粹。
    """

    def __init__(self) -> None:
        self._puller: UsdaPsdPuller | None = None
        self._repo: GlobalPsdRepository | None = None

    # ━━━ 内部懒加载 ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

    def _get_puller(self) -> UsdaPsdPuller:
        """懒加载 UsdaPsdPuller 实例。"""
        if self._puller is None:
            self._puller = UsdaPsdPuller()
        return self._puller

    def _get_repo(self) -> GlobalPsdRepository:
        """懒加载 GlobalPsdRepository 实例。"""
        if self._repo is None:
            self._repo = GlobalPsdRepository()
        return self._repo

    # ━━━ 操作方法 ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

    async def trigger_pull(
        self,
        trigger: str = "admin",
        countries: list[str] | None = None,
    ) -> dict[str, Any]:
        """手动触发拉取 10 国(非中国)USDA FAS PS&D 数据。

        Args:
            trigger: 触发来源标签('admin' / 'manual' / 'cli')
            countries: ISO 代码子集,None=全 10 国(非中国)

        Returns:
            拉取结果字典,包含 log_id / status / country_results 等字段

        Raises:
            ConfigurationError: API key 未配置时抛出
        """
        init_schema()
        puller = self._get_puller()
        return await puller.pull_all(trigger=trigger, countries=countries)

    def get_status(self) -> dict[str, Any]:
        """查询最近拉取状态 + 全局概览。

        Returns:
            {
                "latest": dict | None,       # 最近一条拉取日志
                "summary": dict,             # 全球总览(total_records / countries_with_data / last_fetched)
                "db_path": str,              # DB 文件路径
                "api_key_configured": bool,  # USDA FAS API key 是否已配置
            }
        """
        import os

        init_schema()
        repo = self._get_repo()
        latest = repo.get_latest_pull_log()
        summary = repo.get_all_summary()

        api_key = os.environ.get("USDA_FAS_API_KEY", "").strip()
        api_key_configured = bool(api_key)

        return {
            "latest": latest,
            "summary": summary,
            "db_path": str(get_db_path()),
            "api_key_configured": api_key_configured,
        }

    def get_logs(self, limit: int = 20) -> list[dict[str, Any]]:
        """查询最近 N 条拉取日志。

        Args:
            limit: 返回条数上限(默认 20)

        Returns:
            拉取日志列表(降序)
        """
        init_schema()
        repo = self._get_repo()
        return repo.get_pull_log(limit=limit)

    def get_country_summary(self, iso_code: str) -> dict[str, Any]:
        """查询某国数据概览。

        Args:
            iso_code: ISO 国家代码(如 'AU')

        Returns:
            {"iso": str, "total": int, "years": int, "attributes": int, "last_fetched": str | None}

        Raises:
            ValueError: 国家不在目标列表中
        """
        init_schema()
        repo = self._get_repo()
        countries = {c["iso_code"] for c in repo.list_countries()}
        if iso_code not in countries:
            raise ValueError(f"Country '{iso_code}' not in target list")
        summary = repo.get_count_summary(iso_code)
        return {"iso": iso_code, **summary}

    def get_configuration_error_type(self) -> type[Exception]:
        """返回 ConfigurationError 类型,供 api 层做异常匹配。

        Returns:
            ConfigurationError 类型
        """
        return ConfigurationError
