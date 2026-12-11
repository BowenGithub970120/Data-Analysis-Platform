"""
Scrapy 项目配置

重要说明：
  本项目通过 scrapy_runner.py 在 Flask 进程内启动 Scrapy 爬虫，
  不使用标准 scrapy crawl 命令行方式运行。
"""

# ── 项目标识 ──────────────────────────────────────────────────
BOT_NAME = "beef_cattle_spider"
SPIDER_MODULES = ["backend.src.apps.industry_news_crawler.infrastructure.spiders.industry_news_project.spiders"]
NEWSPIDER_MODULE = "backend.src.apps.industry_news_crawler.infrastructure.spiders.industry_news_project.spiders"

# ── 礼貌爬取 ─────────────────────────────────────────────────
# 全局下载延迟（秒），各 Spider 可在 custom_settings 中覆盖
DOWNLOAD_DELAY = 1.5
RANDOMIZE_DOWNLOAD_DELAY = True  # 实际延迟在 0.5x ~ 1.5x 之间随机

# 并发请求数（Scrapy 异步 Twisted 架构，可适当放大）
CONCURRENT_REQUESTS = 4
CONCURRENT_REQUESTS_PER_DOMAIN = 2  # 每域名并发请求上限

# ── 重试 ──────────────────────────────────────────────────────
RETRY_ENABLED = True
RETRY_TIMES = 3
RETRY_HTTP_CODES = [500, 502, 503, 504, 429, 403]

# ── 请求超时 ──────────────────────────────────────────────────
DOWNLOAD_TIMEOUT = 60  # 1分钟超时

# ── 中间件（启用顺序由数字决定，越小越优先）───────────────────
DOWNLOADER_MIDDLEWARES = {
    "scrapy.downloadermiddlewares.useragent.UserAgentMiddleware": None,  # 禁用默认 UA 中间件
    "scrapy.downloadermiddlewares.retry.RetryMiddleware": None,  # 禁用默认重试，用自定义
    "backend.src.apps.industry_news_crawler.infrastructure.spiders.industry_news_project.proxy_middleware.ProxyMiddleware": 50,  # 代理中间件
    "backend.src.apps.industry_news_crawler.infrastructure.spiders.industry_news_project.middlewares.CurlCffiDownloaderMiddleware": 100,
    "backend.src.apps.industry_news_crawler.infrastructure.spiders.industry_news_project.middlewares.RandomUserAgentMiddleware": 200,
    "backend.src.apps.industry_news_crawler.infrastructure.spiders.industry_news_project.middlewares.CustomRetryMiddleware": 550,
}

# ── Pipeline（启用顺序）──────────────────────────────────────
# 注意：数字越小越先执行
# 1. 去重 -> 2. PDF链接提取 -> 3. 翻译 -> 4. 入库
# TitleFilterPipeline 已移除（2026-07-22），改用 LLM 智能过滤（llm_classifier.py + is_junk）
ITEM_PIPELINES = {
    "backend.src.apps.industry_news_crawler.infrastructure.spiders.industry_news_project.pipelines.DuplicateFilterPipeline": 100,
    "backend.src.apps.industry_news_crawler.infrastructure.spiders.industry_news_project.pipelines.PDFLinkPipeline": 150,
    "backend.src.apps.industry_news_crawler.infrastructure.spiders.industry_news_project.pipelines.TranslatePipeline": 200,
    "backend.src.apps.industry_news_crawler.infrastructure.spiders.industry_news_project.pipelines.SQLitePipeline": 300,
    "backend.src.apps.industry_news_crawler.infrastructure.spiders.industry_news_project.pipelines.MonitorProgressPipeline": 400,  # 监听进度追踪
}

# ── 请求头默认值 ──────────────────────────────────────────────
DEFAULT_REQUEST_HEADERS = {
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "zh-CN,zh;q=0.9,en-US;q=0.8,en;q=0.7",
    "Accept-Encoding": "gzip, deflate, br",
    "Connection": "keep-alive",
    "Upgrade-Insecure-Requests": "1",
    "Cache-Control": "max-age=0",
}

# ── Reactor 类型 ────────────────────────────────────────────
# 注意: Playwright Sync API 与 asyncio reactor 不兼容
# 因此使用 Twisted 的默认 reactor 而不是 asyncio reactor
# TWISTED_REACTOR = "twisted.internet.asyncioreactor.AsyncioSelectorReactor"

# ── 日志 ──────────────────────────────────────────────────────
LOG_LEVEL = "INFO"
LOG_FORMAT = "%(asctime)s [%(name)s] %(levelname)s: %(message)s"

# ── Feed（不使用文件输出，只用 Pipeline 入库）────────────────
FEEDS = {}

# ── Robots.txt ───────────────────────────────────────────────
# 出于数据采集目的，关闭 robots.txt 遵守
ROBOTSTXT_OBEY = False

# ── 去重过滤器（Scrapy 自带 URL 级去重）─────────────────────
DUPEFILTER_CLASS = "scrapy.dupefilters.RFPDupeFilter"

# ── 统计 ──────────────────────────────────────────────────────
STATS_CLASS = "scrapy.statscollectors.MemoryStatsCollector"

# ── 关闭 Telnet 控制台（生产环境）────────────────────────────
TELNETCONSOLE_ENABLED = False

# ── 忽略 SSL 错误 ─────────────────────────────────────────────
# 通过请求时 dont_verify_ssl=True 或在中间件中处理
