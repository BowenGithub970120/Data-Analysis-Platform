"""
Scrapy Middlewares — UA 轮换 + 重试 + curl_cffi 下载器

兼容 Scrapy 2.13+：process_request/process_response 签名支持可选 spider 参数
"""

import logging
import os
import random

from scrapy.downloadermiddlewares.retry import RetryMiddleware
from scrapy.utils.response import response_status_message

logger = logging.getLogger(__name__)

# curl_cffi 通道的 TLS 校验开关。
# Akamai WAF 反爬目标偶发自签证书；与上面 abagui 抓包保持一致，默认禁用。
#   CRAWLER_VERIFY_SSL=true  → 启用证书校验
#   CRAWLER_VERIFY_SSL=false → 禁用证书校验（默认）
_CRAWLER_VERIFY_SSL = os.environ.get("CRAWLER_VERIFY_SSL", "").lower() in ("1", "true", "yes")


class RandomUserAgentMiddleware:
    """
    随机 User-Agent 中间件 + Sec-Ch-Ua 浏览器指纹头
    - 每次请求随机选取一个 UA
    - Chromium 系 UA 附带完整 Sec-Ch-Ua 系列头
    """

    def __init__(self):
        from backend.src.apps.industry_news_crawler.infrastructure.config import _UA_HINTS, USER_AGENTS

        self.user_agents = USER_AGENTS
        self.ua_hints = _UA_HINTS

    @classmethod
    def from_crawler(cls, crawler):
        return cls()

    def process_request(self, request, spider=None):
        # 允许 Spider 自行指定 UA（如 usda_fas、globo_rural）则不覆盖
        if request.meta.get("custom_ua"):
            return

        idx = random.randrange(len(self.user_agents))
        ua = self.user_agents[idx]
        request.headers["User-Agent"] = ua

        # 补充 Sec-Ch-Ua 系列头（仅 Chromium 系）
        hint = self.ua_hints.get(idx)
        if hint:
            sec_ch_ua, platform, is_mobile = hint
            request.headers["Sec-Ch-Ua"] = sec_ch_ua
            request.headers["Sec-Ch-Ua-Mobile"] = "?1" if is_mobile else "?0"
            request.headers["Sec-Ch-Ua-Platform"] = platform
            request.headers["Sec-Fetch-Dest"] = "document"
            request.headers["Sec-Fetch-Mode"] = "navigate"
            request.headers["Sec-Fetch-Site"] = "same-origin" if request.headers.get("Referer") else "none"
            request.headers["Sec-Fetch-User"] = "?1"
        else:
            # Firefox / Safari 不发 Sec-Ch-Ua
            for h in [
                "Sec-Ch-Ua",
                "Sec-Ch-Ua-Mobile",
                "Sec-Ch-Ua-Platform",
                "Sec-Fetch-Dest",
                "Sec-Fetch-Mode",
                "Sec-Fetch-Site",
                "Sec-Fetch-User",
            ]:
                request.headers.pop(h, None)


class CustomRetryMiddleware(RetryMiddleware):
    """
    增强重试中间件：
    - 429 / 503 触发更长等待（8~15s），并切换 UA
    - 403 也重试（部分站点偶发）
    """

    RETRY_HTTP_CODES = [429, 500, 502, 503, 504, 403]

    def process_response(self, request, response, spider=None):
        if response.status in self.RETRY_HTTP_CODES:
            reason = response_status_message(response.status)
            if response.status in (429, 503):
                import random
                import time

                wait = random.uniform(8.0, 15.0)
                logger.warning(f"[CustomRetry] HTTP {response.status}，等待 {wait:.1f}s 后重试: {request.url}")
                time.sleep(wait)
            return self._retry(request, reason, spider) or response
        return response


class CurlCffiDownloaderMiddleware:
    """
    curl_cffi 下载器中间件 — 用于需要绕过 Akamai WAF 的站点
    当 request.meta['use_curl_cffi'] = True 时启用。
    目前适用：USDA FAS、Globo Rural（均需代理）
    """

    def process_request(self, request, spider=None):
        if not request.meta.get("use_curl_cffi"):
            return None  # 不处理，交给默认下载器

        try:
            from curl_cffi import requests as cffi_requests
        except ImportError:
            logger.warning(
                "[CurlCffi] curl_cffi 未安装，降级为普通请求。可通过 pip install curl_cffi 安装以绕过 Akamai WAF。"
            )
            return None

        proxies = request.meta.get("proxies", {})
        impersonate = request.meta.get("impersonate", "chrome120")
        timeout = request.meta.get("download_timeout", 30)

        headers = dict(request.headers)
        # curl_cffi headers 需要是 str->str
        str_headers = {
            k.decode() if isinstance(k, bytes) else k: v[0].decode()
            if isinstance(v, list) and isinstance(v[0], bytes)
            else (v[0] if isinstance(v, list) else v)
            for k, v in headers.items()
        }

        try:
            resp = cffi_requests.get(
                request.url,
                headers=str_headers,
                impersonate=impersonate,
                proxies=proxies,
                timeout=timeout,
                verify=_CRAWLER_VERIFY_SSL,
                allow_redirects=True,
            )
            # 将 curl_cffi 响应转换为 Scrapy Response
            from scrapy.http import HtmlResponse

            resp_headers = dict(resp.headers)
            # curl_cffi 已自动解码 gzip/br/brotli 压缩体，但响应头仍保留
            # Content-Encoding，导致 Scrapy HttpCompressionMiddleware 二次解码
            # 报 "brotli: decoder failed"。此处剥离该头，避免重复解码。
            for enc_header in ("Content-Encoding", "content-encoding"):
                resp_headers.pop(enc_header, None)

            return HtmlResponse(
                url=resp.url,
                status=resp.status_code,
                headers=resp_headers,
                body=resp.content,
                encoding="utf-8",
                request=request,
            )
        except Exception as e:
            logger.warning(f"[CurlCffi] 请求失败: {e} | {request.url}")
            from scrapy.exceptions import IgnoreRequest

            raise IgnoreRequest(f"curl_cffi 请求失败: {e}") from e
