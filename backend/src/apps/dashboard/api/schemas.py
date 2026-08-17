"""Dashboard 聚合只读层 - Pydantic schemas（响应契约）。

dashboard 是 BFF 聚合层，响应结构松散（各数据源字段可选、失败返回 null），
故用宽松类型（dict[str, Any] / Optional）描述契约，不强制 response_model 校验。
"""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field


class DashboardOverview(BaseModel):
    """仪表盘概览响应（聚合 strategy/paper_trade/backtest/notification）"""

    strategies: dict[str, Any] = Field(default_factory=dict)
    paper_trading: dict[str, Any] = Field(default_factory=dict)
    backtest: dict[str, Any] = Field(default_factory=dict)
    alerts: dict[str, Any] = Field(default_factory=dict)
    recent_alerts: list[Any] = Field(default_factory=list)
    system_health: dict[str, Any] = Field(default_factory=dict)


class ConsoleKpi(BaseModel):
    """Console 大屏 KPI 单项"""

    value: float | None = None
    unit: str = ""
    yoy_pct: float | None = None
    yoy_direction: str | None = None
    source: str = ""
    year: str | None = None
    note: str | None = None


class ConsoleKpiSet(BaseModel):
    """Console 大屏 5 个核心 KPI"""

    global_production: ConsoleKpi = Field(default_factory=ConsoleKpi)
    global_trade: ConsoleKpi = Field(default_factory=ConsoleKpi)
    china_import: ConsoleKpi = Field(default_factory=ConsoleKpi)
    cpi_forecast: ConsoleKpi = Field(default_factory=ConsoleKpi)
    live_cattle_index: ConsoleKpi = Field(default_factory=ConsoleKpi)


class ConsoleMapItem(BaseModel):
    """Console 大屏地图气泡数据"""

    country: str = ""
    country_id: str = ""
    country_cn: str = ""
    iso_code: str = ""
    production: float | None = None
    production_unit: str = "百万吨"
    lat: float = 0.0
    lng: float = 0.0


class ConsoleSummary(BaseModel):
    """Console 大屏摘要响应"""

    kpi: ConsoleKpiSet = Field(default_factory=ConsoleKpiSet)
    map_data: list[ConsoleMapItem] = Field(default_factory=list)
