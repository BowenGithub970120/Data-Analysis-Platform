"""
market_sktime/__init__.py - 子模块统一导出
=========================================
提供所有子服务的实例，并管理依赖注入。
"""

from __future__ import annotations

from backend.src.apps.market_data.infrastructure.market_sktime.analyze import SktimeAnalyzeService
from backend.src.apps.market_data.infrastructure.market_sktime.backtest import SktimeBacktestService
from backend.src.apps.market_data.infrastructure.market_sktime.catalog import SktimeCatalogService
from backend.src.apps.market_data.infrastructure.market_sktime.data import SktimeDataService
from backend.src.apps.market_data.infrastructure.market_sktime.diagnostics import SktimeDiagnosticsService
from backend.src.apps.market_data.infrastructure.market_sktime.export import SktimeExportService
from backend.src.apps.market_data.infrastructure.market_sktime.forecast import SktimeForecastService
from backend.src.apps.market_data.infrastructure.market_sktime.impulse import SktimeImpulseService
from backend.src.apps.market_data.infrastructure.market_sktime.recommend import SktimeRecommendService
from backend.src.apps.market_data.infrastructure.market_sktime.registry import (
    TASK_EXECUTOR,
    TASK_REGISTRY,
    ModelRecord,
    store,
)
from backend.src.apps.market_data.infrastructure.market_sktime.result import SktimeResultService
from backend.src.apps.market_data.infrastructure.market_sktime.task import SktimeTaskService
from backend.src.apps.market_data.infrastructure.market_sktime.template import SktimeTemplateService
from backend.src.apps.market_data.infrastructure.market_sktime.utils import SktimeUtilsService

# 创建服务实例（延迟注入依赖）
_utils = SktimeUtilsService()
_registry = SktimeCatalogService()
_data = SktimeDataService()
_forecast = SktimeForecastService(_registry, _utils)
_impulse = SktimeImpulseService(_forecast)
_result = SktimeResultService(_forecast, None)  # task_service 稍后注入
_task = SktimeTaskService(_result)
_result._task = _task  # 注入循环依赖
_export = SktimeExportService(_result)
_recommend = SktimeRecommendService(_utils)
_backtest = SktimeBacktestService(_forecast)
_diagnostics = SktimeDiagnosticsService(_utils)
_analyze = SktimeAnalyzeService()

# 注入 analyze 的依赖
_analyze._utils = _utils
_analyze._forecast_service = _forecast
_analyze._recommend_service = _recommend
_analyze._backtest_service = _backtest
_analyze._diagnostics_service = _diagnostics
_analyze._result_service = _result


def get_catalog_service() -> SktimeCatalogService:
    """获取模型目录服务"""
    return _registry


def get_data_service() -> SktimeDataService:
    """获取数据服务"""
    return _data


def get_forecast_service() -> SktimeForecastService:
    """获取训练预测服务"""
    return _forecast


def get_impulse_service() -> SktimeImpulseService:
    """获取脉冲分析服务"""
    return _impulse


def get_result_service() -> SktimeResultService:
    """获取结果管理服务"""
    return _result


def get_task_service() -> SktimeTaskService:
    """获取任务管理服务"""
    return _task


def get_template_service() -> SktimeTemplateService:
    """获取模板场景服务"""
    return SktimeTemplateService()


def get_recommend_service() -> SktimeRecommendService:
    """获取推荐服务"""
    return _recommend


def get_export_service() -> SktimeExportService:
    """获取导出服务"""
    return _export


def get_backtest_service() -> SktimeBacktestService:
    """获取回测服务"""
    return _backtest


def get_diagnostics_service() -> SktimeDiagnosticsService:
    """获取诊断服务"""
    return _diagnostics


def get_analyze_service() -> SktimeAnalyzeService:
    """获取分析服务"""
    return _analyze


def get_utils_service() -> SktimeUtilsService:
    """获取工具服务"""
    return _utils


__all__ = [
    "SktimeAnalyzeService",
    "SktimeBacktestService",
    "SktimeCatalogService",
    "SktimeDataService",
    "SktimeDiagnosticsService",
    "SktimeExportService",
    "SktimeForecastService",
    "SktimeImpulseService",
    "SktimeRecommendService",
    "SktimeResultService",
    "SktimeTaskService",
    "SktimeTemplateService",
    "SktimeUtilsService",
    "ModelRecord",
    "TASK_REGISTRY",
    "TASK_EXECUTOR",
    "store",
    "get_catalog_service",
    "get_data_service",
    "get_forecast_service",
    "get_impulse_service",
    "get_result_service",
    "get_task_service",
    "get_template_service",
    "get_recommend_service",
    "get_export_service",
    "get_backtest_service",
    "get_diagnostics_service",
    "get_analyze_service",
    "get_utils_service",
]
