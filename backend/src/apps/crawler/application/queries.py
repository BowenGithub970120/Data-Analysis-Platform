"""爬虫领域 - CQRS Queries"""

from dataclasses import dataclass


@dataclass
class GetArticlesQuery:
    """获取文章列表查询"""

    keyword: str = ""
    source: str = ""
    category: str = ""
    product_type: str = ""
    page: int = 1
    page_size: int = 20
    sort_by: str = "publish_time"
    order: str = "desc"
    date_from: str = ""
    date_to: str = ""


@dataclass
class GetArticleByIdQuery:
    """根据ID获取文章查询"""

    article_id: int


@dataclass
class GetSourcesQuery:
    """获取所有来源查询"""

    pass


@dataclass
class GetFilterOptionsQuery:
    """获取筛选选项查询"""

    pass


@dataclass
class GetStatsQuery:
    """获取统计信息查询"""

    pass


@dataclass
class GetCrawlTasksQuery:
    """获取爬取任务列表查询"""

    status: str | None = None


@dataclass
class GetCrawlTaskByIdQuery:
    """根据ID获取任务查询"""

    task_id: int


@dataclass
class GetDataSourcesQuery:
    """获取数据源列表查询"""

    enabled_only: bool = False


@dataclass
class GetDataSourceByIdQuery:
    """根据ID获取数据源查询"""

    source_id: int
