"""海运运价模块 —— Pydantic 请求/响应 DTO。

所有 API 请求和响应的 Pydantic Schema 定义在此处。
遵循项目约定：使用 camelCase 字段命名。

响应模型：
  - RouteResponse: 航线信息
  - PriceResponse: 运价数据（含关联航线信息）
  - LatestPriceResponse: 最新运价
  - CrawlLogResponse: 采集日志
  - StatsResponse: 数据概览

请求模型：
  - PriceQueryParams: 运价查询参数
  - RankingQueryParams: 涨跌幅排行参数
"""

from __future__ import annotations

from pydantic import BaseModel, Field

# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 航线响应
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


class RouteResponse(BaseModel):
    """航线信息响应。"""

    route_code: str = Field(..., description="航线编码（唯一标识）")
    route_name: str = Field(..., description="航线名称")
    source: str = Field(..., description="数据来源: CICFI/XSIC/FBX/WCI/SEARATES/BDI")
    origin_region: str = Field(..., description="起运地区")
    origin_countries: str = Field(..., description="起运国家列表（JSON数组字符串）")
    destination: str = Field(..., description="目的港/目的地")
    unit: str = Field(..., description="运价单位")


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 运价响应
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


class PriceResponse(BaseModel):
    """运价数据响应（含关联航线信息）。"""

    route_id: int = Field(..., description="航线ID")
    route_code: str = Field(..., description="航线编码")
    route_name: str = Field(..., description="航线名称")
    source: str = Field(..., description="数据来源")
    price_date: str = Field(..., description="运价日期 (YYYY-MM-DD)")
    index_value: float = Field(..., description="运价指数值")
    prev_value: float | None = Field(None, description="前一期运价指数值")
    change_pct: float | None = Field(None, description="变化百分比")
    unit: str = Field(..., description="运价单位")


class LatestPriceResponse(BaseModel):
    """最新运价响应（每条航线的最新一条记录）。"""

    route_id: int = Field(..., description="航线ID")
    route_code: str = Field(..., description="航线编码")
    route_name: str = Field(..., description="航线名称")
    source: str = Field(..., description="数据来源")
    price_date: str = Field(..., description="运价日期 (YYYY-MM-DD)")
    index_value: float = Field(..., description="运价指数值")
    prev_value: float | None = Field(None, description="前一期运价指数值")
    change_pct: float | None = Field(None, description="变化百分比")
    unit: str = Field(..., description="运价单位")


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 采集日志响应
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


class CrawlLogResponse(BaseModel):
    """采集日志响应。"""

    source: str = Field(..., description="采集来源")
    status: str = Field(..., description="采集状态: SUCCESS/PARTIAL/FAILED")
    records_count: int = Field(..., description="采集记录数")
    error_message: str | None = Field(None, description="错误信息")
    crawled_at: str = Field(..., description="采集执行时间")


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 统计概览响应
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


class SourceStats(BaseModel):
    """单个数据源的统计汇总。"""

    source: str = Field(..., description="数据来源")
    route_count: int = Field(0, description="该来源的航线数")
    price_count: int = Field(0, description="该来源的运价记录数")
    latest_date: str | None = Field(None, description="最新数据日期")
    last_crawl: str | None = Field(None, description="最近采集时间")
    last_status: str | None = Field(None, description="最近采集状态")


class StatsResponse(BaseModel):
    """数据概览响应。"""

    total_routes: int = Field(0, description="航线总数")
    total_records: int = Field(0, description="运价记录总数")
    latest_crawl: str | None = Field(None, description="最近一次采集时间")
    sources: list[SourceStats] = Field(default_factory=list, description="各数据源统计汇总")


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 请求模型
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


class PriceQueryParams(BaseModel):
    """运价查询请求参数。"""

    route_ids: str | None = Field(None, description="航线ID列表（逗号分隔，如 '1,2,3'）")
    date_start: str | None = Field(None, description="开始日期 (YYYY-MM-DD)")
    date_end: str | None = Field(None, description="结束日期 (YYYY-MM-DD)")
    source: str | None = Field(None, description="按数据来源筛选")


class RankingQueryParams(BaseModel):
    """涨跌幅排行请求参数。"""

    limit: int = Field(10, ge=1, le=100, description="返回条数上限")
    sort: str = Field("desc", description="排序方向: asc（涨幅最小）/ desc（涨幅最大）")
