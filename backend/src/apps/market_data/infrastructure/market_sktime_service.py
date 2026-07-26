"""
market_sktime_service.py - 时序预测服务（Facade）
=================================================
提供时间序列预测、模型训练、脉冲分析等核心功能。

架构说明：
- 本文件为 Facade 入口，整合各子模块服务
- 子模块位于 backend/services/market_sktime/ 目录
- 所有功能已拆分到独立子模块

使用示例：
    from backend.src.apps.market_data.infrastructure.market_sktime_service import MarketSktimeService
    service = MarketSktimeService()
    result = service.analyze(...)
"""

from __future__ import annotations

from typing import Any

from backend.src.apps.market_data.infrastructure.market_sktime import (
    get_analyze_service,
    get_backtest_service,
    get_catalog_service,
    get_data_service,
    get_export_service,
    get_forecast_service,
    get_impulse_service,
    get_recommend_service,
    get_result_service,
    get_task_service,
    get_template_service,
)
from backend.src.apps.market_data.infrastructure.sktime_integration.repository import SktimeRepository


class MarketSktimeService:
    """
    时序预测服务 Facade
    ===================
    整合所有子模块，提供统一的接口。

    使用示例：
        service = MarketSktimeService()
        result = service.get_model_catalog()
        result = service.analyze(...)
    """

    def __init__(self) -> None:
        # 延迟加载子模块
        self._catalog = None
        self._data = None
        self._analyze = None
        self._forecast = None
        self._impulse = None
        self._result = None
        self._task = None
        self._template = None
        self._recommend = None
        self._export = None
        self._backtest = None
        self.repository = SktimeRepository()

    # ========== 延迟加载属性 ==========

    @property
    def catalog(self):
        """模型目录服务"""
        if self._catalog is None:
            self._catalog = get_catalog_service()
        return self._catalog

    @property
    def data(self):
        """数据获取服务"""
        if self._data is None:
            self._data = get_data_service()
        return self._data

    @property
    def forecast(self):
        """训练预测服务"""
        if self._forecast is None:
            self._forecast = get_forecast_service()
        return self._forecast

    @property
    def impulse(self):
        """脉冲分析服务"""
        if self._impulse is None:
            self._impulse = get_impulse_service()
        return self._impulse

    @property
    def result(self):
        """结果管理服务"""
        if self._result is None:
            self._result = get_result_service()
        return self._result

    @property
    def task(self):
        """任务管理服务"""
        if self._task is None:
            self._task = get_task_service()
        return self._task

    @property
    def template(self):
        """模板场景服务"""
        if self._template is None:
            self._template = get_template_service()
        return self._template

    @property
    def recommend(self):
        """概览推荐服务"""
        if self._recommend is None:
            self._recommend = get_recommend_service()
        return self._recommend

    @property
    def export(self):
        """导出服务"""
        if self._export is None:
            self._export = get_export_service()
        return self._export

    @property
    def backtest(self):
        """回测服务"""
        if self._backtest is None:
            self._backtest = get_backtest_service()
        return self._backtest

    # ========== 代理到 catalog 子模块 ==========

    def get_model_catalog(self) -> list[dict[str, Any]]:
        """获取模型目录"""
        return self.catalog.get_model_catalog()

    def get_model_list(self) -> list[dict[str, Any]]:
        """获取模型列表（别名）"""
        return self.catalog.get_model_list()

    def get_model_schema(self, model_key: str) -> dict[str, Any]:
        """获取模型 Schema"""
        return self.catalog.get_model_schema(model_key)

    def get_health_status(self) -> dict[str, Any]:
        """健康检查"""
        return self.catalog.get_health_status()

    # ========== 代理到 data 子模块 ==========

    def get_market_data(
        self, source: str, symbol: str, start_date: str, end_date: str, frequency: str
    ) -> dict[str, Any]:
        """获取市场数据"""
        return self.data.get_market_data(source, symbol, start_date, end_date, frequency)

    def get_project_series(
        self,
        source_key: str,
        field: str,
        exogenous_fields: list[str] | None,
        symbol: str | None,
        start_date: str | None,
        end_date: str | None,
        frequency: str,
    ) -> dict[str, Any]:
        """获取项目数据序列"""
        return self.data.get_project_series(
            source_key, field, exogenous_fields, symbol, start_date, end_date, frequency
        )

    def preview_project_series(
        self,
        source_key: str,
        field: str,
        exogenous_fields: list[str] | None,
        symbol: str | None,
        start_date: str | None,
        end_date: str | None,
        frequency: str,
    ) -> dict[str, Any]:
        """预览项目数据序列"""
        return self.data.preview_project_series(
            source_key, field, exogenous_fields, symbol, start_date, end_date, frequency
        )

    def test_project_source(self, source_key: str, symbol: str | None) -> dict[str, Any]:
        """测试数据源"""
        return self.data.test_project_source(source_key, symbol)

    # ========== 代理到 analyze 子模块 ==========

    def submit_analyze_task(self, **kwargs) -> dict[str, Any]:
        """提交分析任务"""
        if self._analyze is None:
            self._analyze = get_analyze_service()
        return self._analyze.submit_analyze_task(**kwargs)

    def preprocess_series(self, **kwargs) -> dict[str, Any]:
        """预处理序列"""
        if self._analyze is None:
            self._analyze = get_analyze_service()
        return self._analyze.preprocess_series(**kwargs)

    def analyze(self, **kwargs) -> dict[str, Any]:
        """执行分析"""
        if self._analyze is None:
            self._analyze = get_analyze_service()
        return self._analyze.analyze(**kwargs)

    # ========== 代理到 forecast 子模块 ==========

    def train_model(self, **kwargs) -> dict[str, Any]:
        """训练模型"""
        return self.forecast.train_model(**kwargs)

    def predict(self, **kwargs) -> dict[str, Any]:
        """预测"""
        return self.forecast.predict(**kwargs)

    def build_forecast_interval_payload(self, prediction_result: dict[str, Any]) -> dict[str, Any] | None:
        """构建预测区间载荷"""
        return self.forecast.build_forecast_interval_payload(prediction_result)

    def build_default_scenarios(self, prediction_result: dict[str, Any]) -> list[dict[str, Any]]:
        """构建默认场景"""
        return self.forecast.build_default_scenarios(prediction_result)

    # ========== 代理到 impulse 子模块 ==========

    def impulse_analysis(self, **kwargs) -> dict[str, Any]:
        """脉冲分析"""
        return self.impulse.impulse_analysis(**kwargs)

    # ========== 代理到 result 子模块 ==========

    def get_result(self, result_id: str) -> dict[str, Any]:
        """获取结果"""
        return self.result.get_result(result_id)

    def build_chart_payload(self, prediction_id: str) -> dict[str, Any]:
        """构建图表载荷"""
        return self.result.build_chart_payload(prediction_id)

    def export_result_artifact(self, result_id: str, artifact_key: str) -> dict[str, Any]:
        """导出结果工件"""
        return self.export.export_result_artifact(result_id, artifact_key)

    def build_version_payloads(self, **kwargs) -> list[dict[str, Any]]:
        """构建版本载荷"""
        return self.result.build_version_payloads(**kwargs)

    def list_versions(self, result_id: str) -> list[dict[str, Any]]:
        """列出版本"""
        return self.result.list_versions(result_id)

    def update_version(
        self, result_id: str, version_id: str, payload: dict[str, Any], request_context: dict[str, Any] | None = None
    ) -> dict[str, Any]:
        """更新版本"""
        return self.result.update_version(result_id, version_id, payload)

    def build_bias_reviews(self, **kwargs) -> list[dict[str, Any]]:
        """构建偏差审查"""
        return self.result.build_bias_reviews(**kwargs)

    def list_bias_reviews(self, result_id: str) -> list[dict[str, Any]]:
        """列出偏差审查"""
        return self.result.list_bias_reviews(result_id)

    def update_bias_review(
        self, review_id: str, payload: dict[str, Any], request_context: dict[str, Any] | None = None
    ) -> dict[str, Any]:
        """更新偏差审查"""
        return self.result.update_bias_review(review_id, payload)

    # ========== 代理到 task 子模块 ==========

    def get_task(self, task_id: str) -> dict[str, Any]:
        """获取任务"""
        return self.task.get_task(task_id)

    # ========== 代理到 template 子模块 ==========

    def list_templates(self, request_context: dict[str, Any] | None = None) -> list[dict[str, Any]]:
        """列出模板"""
        return self.template.list_templates(request_context)

    def list_impulse_scenarios(self, request_context: dict[str, Any] | None = None) -> list[dict[str, Any]]:
        """列出脉冲场景"""
        return self.template.list_impulse_scenarios(request_context)

    def save_impulse_scenario(self, **kwargs) -> dict[str, Any]:
        """保存脉冲场景"""
        return self.template.save_impulse_scenario(**kwargs)

    def save_template(self, **kwargs) -> dict[str, Any]:
        """保存模板"""
        return self.template.save_template(**kwargs)

    # ========== 代理到 recommend 子模块 ==========

    def get_overview(self) -> dict[str, Any]:
        """获取概览"""
        return self.recommend.get_overview()

    def recommend_models_by_scenario(self, **kwargs) -> dict[str, Any]:
        """按场景推荐模型"""
        return self.recommend.recommend_models_by_scenario(**kwargs)


# 向后兼容：保持原有类名
MarketSktimeFacade = MarketSktimeService

# 单例实例（供路由使用）
market_sktime_service = MarketSktimeService()
