"""
Scrapy Proxy Middleware - 自动为需要代理的爬虫添加代理

使用方式：
1. 在 .env 文件中配置代理信息
2. 在 settings.py 中启用此中间件

中间件会自动为标记为需要代理的爬虫添加代理地址
"""

import logging

from scrapy import signals

logger = logging.getLogger(__name__)


class ProxyMiddleware:
    """
    代理中间件 - 为需要代理的爬虫自动添加代理

    工作流程：
    1. 从 backend.proxy_config 导入代理配置
    2. 检查当前爬虫是否需要代理
    3. 如果需要，为请求添加代理地址
    """

    def __init__(self, proxy_dict=None):
        """
        初始化代理中间件

        Args:
            proxy_dict: 代理字典，格式：{"http": "http://proxy:port", "https": "http://proxy:port"}
        """
        self.proxy_dict = proxy_dict or {}

    @classmethod
    def from_crawler(cls, crawler):
        """
        从 Scrapy crawler 创建中间件实例
        """
        try:
            from backend.src.apps.beef_crawler.proxy_config import get_proxy

            proxy_dict = get_proxy()
        except ImportError:
            logger.warning("[ProxyMiddleware] backend.proxy_config 未找到，代理功能将不可用")
            proxy_dict = None

        if not proxy_dict:
            logger.info("[ProxyMiddleware] 未配置代理，代理中间件已禁用")

        middleware = cls(proxy_dict)

        # 连接信号
        crawler.signals.connect(middleware.spider_opened, signal=signals.spider_opened)

        return middleware

    def spider_opened(self, spider):
        """
        爬虫打开时的回调
        """
        spider_name = spider.name

        try:
            from backend.src.apps.beef_crawler.proxy_config import should_use_proxy

            needs_proxy = should_use_proxy(spider_name)
        except ImportError:
            needs_proxy = False

        if needs_proxy and self.proxy_dict:
            logger.info(f"[ProxyMiddleware] 爬虫 {spider_name} 已启用代理")
            logger.info(f"[ProxyMiddleware] 代理地址: {self.proxy_dict.get('http') or self.proxy_dict.get('https')}")
        elif needs_proxy:
            logger.warning(f"[ProxyMiddleware] 爬虫 {spider_name} 需要代理但未配置代理，爬取可能失败")
        else:
            logger.info(f"[ProxyMiddleware] 爬虫 {spider_name} 不需要代理")

    def process_request(self, request, spider):
        """
        处理请求，添加代理

        Args:
            request: Scrapy Request 对象
            spider: Spider 对象
        """
        spider_name = spider.name

        # 检查请求是否已经设置了代理（避免覆盖手动设置的代理）
        if "proxy" in request.meta:
            return

        # 检查爬虫是否需要代理
        try:
            from backend.src.apps.beef_crawler.proxy_config import should_use_proxy

            needs_proxy = should_use_proxy(spider_name)
        except ImportError:
            needs_proxy = False

        # 如果不需要代理或没有配置代理，则跳过
        if not needs_proxy or not self.proxy_dict:
            return

        # 根据请求的 URL 协议选择代理
        url_scheme = request.url.split("://")[0].lower()
        proxy_url = self.proxy_dict.get(url_scheme) or self.proxy_dict.get("http")

        if proxy_url:
            request.meta["proxy"] = proxy_url
            logger.debug(f"[ProxyMiddleware] 为请求添加代理: {request.url} -> {proxy_url}")

    def process_exception(self, request, exception, spider):
        """
        处理代理异常 - 如果代理失败，自动移除代理并重试

        Args:
            request: Scrapy Request 对象
            exception: 异常对象
            spider: Spider 对象
        """
        # 检查是否是代理相关的错误
        exc_str = str(exception).lower()
        is_proxy_error = (
            "proxy" in exc_str
            or "tunnel" in exc_str
            or "connection" in exc_str
            or "timeout" in exc_str
            or "sslv3 alert" in exc_str
        )

        if is_proxy_error and "proxy" in request.meta:
            logger.warning(f"[ProxyMiddleware] 代理请求失败，自动移除代理重试: {request.url} | 异常: {exception}")

            # 移除代理，让请求直接连接
            del request.meta["proxy"]

            # 标记为已移除代理，避免无限重试
            request.meta["proxy_removed"] = True

            # 返回 None 表示重试该请求（不使用代理）
            return None
        else:
            # 记录其他类型的错误
            logger.warning(f"[ProxyMiddleware] 请求失败: {request.url} | 异常: {exception}")
