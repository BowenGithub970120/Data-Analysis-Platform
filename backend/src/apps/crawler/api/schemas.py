"""爬虫领域 - Pydantic schemas"""

from typing import Any

from pydantic import BaseModel, Field

# ==================== 文章 schemas ====================


class ArticleResponse(BaseModel):
    """文章响应"""

    id: int | None = None
    title: str = ""
    content: str = ""
    source: str = ""
    url: str = ""
    publishTime: str | None = None
    category: str = ""
    productType: str = ""
    crawledAt: str = ""
    metadata: dict[str, Any] = Field(default_factory=dict)


class ArticleCreateRequest(BaseModel):
    """创建文章请求"""

    title: str
    content: str
    source: str
    url: str
    publishTime: str | None = None
    category: str = ""
    productType: str = ""
    metadata: dict[str, Any] | None = None


class ArticleUpdateRequest(BaseModel):
    """更新文章请求"""

    title: str | None = None
    content: str | None = None
    source: str | None = None
    url: str | None = None
    publishTime: str | None = None
    category: str | None = None
    productType: str | None = None
    metadata: dict[str, Any] | None = None


class ArticleListResponse(BaseModel):
    """文章列表响应"""

    data: list[ArticleResponse]
    total: int = 0
    page: int = 1
    pageSize: int = 20


class ArticleDeleteResponse(BaseModel):
    """删除文章响应"""

    success: bool = True


class ArticleBatchDeleteRequest(BaseModel):
    """批量删除文章请求"""

    ids: list[int]


class ArticleBatchDeleteResponse(BaseModel):
    """批量删除文章响应"""

    success: bool = True
    deleted: int = 0


# ==================== 爬取任务 schemas ====================


class CrawlTaskResponse(BaseModel):
    """爬取任务响应"""

    id: int | None = None
    name: str = ""
    source: str = ""
    status: str = "pending"
    config: dict[str, Any] = Field(default_factory=dict)
    createdAt: str = ""
    updatedAt: str = ""


class CrawlTaskCreateRequest(BaseModel):
    """创建爬取任务请求"""

    name: str
    source: str
    config: dict[str, Any] | None = None


class CrawlTaskStatusUpdateRequest(BaseModel):
    """更新任务状态请求"""

    status: str
    error: str | None = None


class CrawlTaskListResponse(BaseModel):
    """爬取任务列表响应"""

    success: bool = True
    data: list[CrawlTaskResponse]


# ==================== 数据源 schemas ====================


class DataSourceResponse(BaseModel):
    """数据源响应"""

    id: int | None = None
    name: str = ""
    url: str = ""
    sourceType: str = "web"
    enabled: bool = True
    lastCrawled: str | None = None


class DataSourceCreateRequest(BaseModel):
    """创建数据源请求"""

    name: str
    url: str
    sourceType: str = "web"
    enabled: bool = True


class DataSourceUpdateRequest(BaseModel):
    """更新数据源请求"""

    name: str | None = None
    url: str | None = None
    sourceType: str | None = None
    enabled: bool | None = None


class DataSourceListResponse(BaseModel):
    """数据源列表响应"""

    success: bool = True
    data: list[DataSourceResponse]


# ==================== 通用 schemas ====================


class SourcesResponse(BaseModel):
    """来源列表响应"""

    success: bool = True
    data: list[str]


class FilterOptionsResponse(BaseModel):
    """筛选选项响应"""

    success: bool = True
    data: dict[str, Any]


class StatsResponse(BaseModel):
    """统计信息响应"""

    success: bool = True
    data: dict[str, Any]


# ==================== 爬虫进程管理 schemas ====================

VALID_CRAWLER_NAMES = {
    "roujiaosuo",
    "beeftochina",
    "mooket",
    "mooket_macro",
    "niuxiaohao",
    "wechat_price",
    "wechat_miniapp",
}


class ConfigUpdateRequest(BaseModel):
    """更新爬虫配置请求"""

    config: dict[str, Any]


class CrawlerConfigResponse(BaseModel):
    """爬虫配置响应"""

    data: dict[str, Any]


class CrawlerStatusItem(BaseModel):
    """单爬虫状态"""

    running: bool = False
    state: str | None = None
    currentSpider: str | None = None
    currentCategory: str | None = None
    totalSpiders: int | None = None
    completedSpiders: int | None = None
    progressPercent: int | None = None
    lastRun: str | None = None
    lastResult: dict[str, Any] | None = None
    startError: str | None = None
    message: str | None = None


class CrawlerStatusResponse(BaseModel):
    """爬虫状态响应"""

    data: dict[str, CrawlerStatusItem]


class CrawlerStatsItem(BaseModel):
    """单爬虫统计"""

    total: int = 0
    today: int = 0
    lastUpdate: str | None = None


class CrawlerStatsResponse(BaseModel):
    """爬虫统计响应"""

    data: dict[str, CrawlerStatsItem]


class CrawlerLogsResponse(BaseModel):
    """爬虫日志响应"""

    data: list[str]


class StartCrawlerRequest(BaseModel):
    """启动爬虫请求"""

    catid: list[int] | None = None  # 肉交所分类ID列表
    start_date: str | None = None  # 必孚开始日期 YYYY-MM-DD
    end_date: str | None = None  # 必孚结束日期
    phone: str | None = None  # 牧集登录手机号
    sms_code: str | None = None  # 牧集登录验证码
    request_sms: bool | None = None  # 牧集请求发送验证码
    product_category: str | None = None  # 牧集产品分类（牛/猪，空=全部）
    keyword: str | None = None  # 牧集宏观数据关键词
    limit: int | None = None  # 牧集宏观数据同步指标数
    page_size: int | None = None  # 牧集宏观数据单指标记录数 / 小程序单页数量
    category: list[int] | None = None  # 牧集宏观数据指标分类ID列表
    miniapp_id: str | None = None  # 小程序爬虫：小程序ID，如 'cokuai'
    max_pages: int | None = None  # 小程序爬虫：最大翻页数
    max_records: int | None = None  # 牛小号爬虫：最大记录数（0=不限制）
    incremental: bool | None = None  # 小程序爬虫：是否增量爬取
    accounts: list[str] | None = None  # 公众号价格爬虫：公众号 gh_id 列表
    keywords: list[str] | None = None  # 公众号价格爬虫：关键词列表


class MooketAuthStatusResponse(BaseModel):
    """牧集认证状态响应"""

    has_auth: bool = False
    captured_at: str | None = None
    has_local_storage: bool = False
    has_cookies: bool = False


class MooketSmsRequest(BaseModel):
    """牧集短信请求"""

    phone: str


class MooketManualLoginRequest(BaseModel):
    """牧集手动登录请求"""

    phone: str = ""
    login_mode: str = "sms"


class MooketLoginVerifyRequest(BaseModel):
    """牧集登录验证请求"""

    session_id: str = ""
    sms_code: str = ""


class MooketQrcodeStatusResponse(BaseModel):
    """牧集二维码扫码状态响应"""

    running: bool = False
    status: str | None = None
    message: str | None = None
    uuid: str | None = None
    updated_at: str | None = None


class MooketQrcodeImageResponse(BaseModel):
    """牧集二维码图片响应"""

    image: str  # base64 encoded image


class MooketOpenBrowserResponse(BaseModel):
    """牧集打开浏览器响应"""

    success: bool = True
    message: str = ""


class MooketCaptureResponse(BaseModel):
    """牧集扫码捕获响应"""

    success: bool = True
    has_local_storage: bool = False
    has_cookies: bool = False


class MooketLoginConfirmResponse(BaseModel):
    """牧集登录确认响应"""

    success: bool = True
    message: str = ""


class MooketSmsResponse(BaseModel):
    """牧集短信响应"""

    success: bool = True
    message: str = ""


class MooketQrcodeLoginResponse(BaseModel):
    """牧集二维码登录响应"""

    success: bool = True
    uuid: str | None = None
    status: str = "waiting"
    error_msg: str | None = None


class MooketManualLoginResponse(BaseModel):
    """牧集手动登录响应"""

    success: bool = True
    message: str = ""


class MooketLoginVerifyResponse(BaseModel):
    """牧集登录验证响应"""

    success: bool = True
    message: str = ""


# ── Cattle Global 脚本白名单 ────────────────────────────────────────────────────

VALID_CATTLE_GLOBAL_SCRIPTS = frozenset(
    {
        "run_all",
        "acquire_all",
        "europe",
        "canada",
        "new_zealand",
        "comtrade",
        "australia",
        "argentina",
        "climate",
        "drought",
        "spei",
        "agro_climate",
        "state_climate",
        "fao",
        "oecd",
        "nass",
        "owid",
    }
)
