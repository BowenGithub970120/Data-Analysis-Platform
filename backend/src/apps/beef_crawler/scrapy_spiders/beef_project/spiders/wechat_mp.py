"""
微信公众号文章 Scrapy Spider

使用微信公众平台后台 API 获取文章列表。
由于 API 需要 Cookie + Token 认证，且不适合 Scrapy 异步并发模型
（需要先搜索 fakeid 再获取文章），采用 start_requests 中同步完成 API 调用
并直接 yield ArticleItem，不走 Scrapy 下载器。

注意：微信 API 不是普通 HTTP 页面，此 Spider 绕过 Scrapy 下载流程，
直接在 start_requests 中发起同步 requests 调用，再 yield 纯数据 Item。
"""

import json
import logging
import random
import re
import time
from datetime import datetime

import requests
import scrapy
from scrapy.exceptions import CloseSpider

from backend.src.apps.beef_crawler.database import get_enabled_wechat_accounts, get_wechat_config
from backend.src.apps.beef_crawler.scrapy_spiders.beef_project.beef_keywords import is_beef_related_zh
from backend.src.apps.beef_crawler.scrapy_spiders.beef_project.items import ArticleItem
from backend.src.shared.core.ssrf import guard_url

logger = logging.getLogger(__name__)

BASE_URL = "https://mp.weixin.qq.com"
MAX_ARTICLES_PER_ACCOUNT = 100
# 微信对 appmsgpublish（带 fakeid 查他人文章）的限频很严，
# 间隔太短会触发 ret=200013 "freq control"。
# 这里保持 3~5 秒/请求，账号间额外加长。
REQUEST_INTERVAL_RANGE = (3.0, 5.0)
# 遇到 freq control 时的退避等待（秒），逐次翻倍
FREQ_CONTROL_BACKOFF = [30, 60, 120]

BASE_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36"
    ),
    "Referer": "https://mp.weixin.qq.com/",
    "Accept": "application/json, text/plain, */*",
    "Accept-Language": "zh-CN,zh;q=0.9",
    "X-Requested-With": "XMLHttpRequest",
}


class WechatMpScrapySpider(scrapy.Spider):
    """微信公众号文章爬虫（同步 requests 模式，绕过 Scrapy 下载器）"""

    name = "wechat_mp"
    source = "微信公众号"
    category = "微信公众号"

    custom_settings = {
        "DOWNLOAD_DELAY": 0,
        "CONCURRENT_REQUESTS": 1,
    }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._start_date = kwargs.get("start_date", "")
        self._end_date = kwargs.get("end_date", "")

    def _is_within_date_range(self, pub_date: str) -> bool:
        """日期范围过滤。有范围时未知日期跳过；无范围时全通过。"""
        if not self._start_date and not self._end_date:
            return True
        if not pub_date:
            return False
        if self._start_date and pub_date < self._start_date:
            return False
        if self._end_date and pub_date > self._end_date:
            return False
        return True

    def start_requests(self):
        """
        微信 API 采用同步调用方式，直接在此生成 Item。
        Scrapy 要求 start() 必须 yield Request，
        这里 yield 一个伪造的 Request 触发 parse 方法，
        实际数据在 parse 中通过同步 requests 获取并直接 yield Item。
        """
        yield scrapy.Request(
            "https://mp.weixin.qq.com/",
            callback=self.parse,
            meta={"_wechat_entry": True},
            headers=BASE_HEADERS,
            dont_filter=True,
        )

    def parse(self, response):
        """实际爬取逻辑：同步调用微信 API"""
        try:
            config = get_wechat_config()
            cookie = config.get("cookie", "").strip()
            token = config.get("token", "").strip()

            if not cookie or not token:
                logger.error(
                    "[wechat_mp] Cookie 或 Token 未配置，无法爬取微信文章。"
                    "请在前端「系统管理 → 爬虫控制台 → 微信公众号」面板中填写登录凭据。"
                )
                return

            accounts = get_enabled_wechat_accounts()
            if not accounts:
                logger.warning("[wechat_mp] 没有已启用的公众号账号，跳过爬取。请在微信公众号面板中添加公众号。")
                return

            for acct in accounts:
                acct.setdefault("search_name", acct["name"])

            headers = {**BASE_HEADERS, "Cookie": cookie}

            # 现代微信发布平台接口（/cgi-bin/appmsgpublish）要求携带 ticket（不同于 URL token）
            # ticket 嵌在图文素材管理页 HTML 的 data: { ticket: "..." } 中
            ticket = self._get_ticket(token, headers)
            if not ticket:
                logger.warning(
                    "[wechat_mp] 未能从图文素材页提取 ticket，文章列表接口可能返回 200013。"
                    "请确认 Cookie 可访问图文素材页（内容与互动 → 图文素材），或重新登录微信公众平台。"
                )

            for account in accounts:
                if len(accounts) > 1 and self._too_many_items_collected():
                    logger.info("[wechat_mp] 已达到本轮抓取上限，停止后续公众号请求")
                    break
                logger.info(f"[wechat_mp] 开始获取公众号：{account['name']}")
                try:
                    items = self._fetch_account(account, token, headers, ticket)
                    if items:
                        logger.info(f"[wechat_mp] {account['name']} 获取到 {len(items)} 篇文章")
                        yield from items
                    else:
                        logger.warning(f"[wechat_mp] {account['name']} 未获取到文章")
                except CloseSpider:
                    raise
                except Exception as e:
                    logger.error(f"[wechat_mp] {account['name']} 获取失败：{e}", exc_info=True)
                time.sleep(random.uniform(5.0, 8.0))

        except CloseSpider:
            raise
        except Exception as e:
            logger.error(f"[wechat_mp] parse 方法异常：{e}", exc_info=True)

    # ── 内部方法（与原始 WechatMpSpider 保持相同逻辑）──────────

    def _too_many_items_collected(self) -> bool:
        current = getattr(self, "crawler", None)
        if not current:
            return False
        scraped = int(current.stats.get_value("item_scraped_count", 0) or 0)
        global_limit = int(getattr(self, "_global_limit", 0) or 0)
        return bool(global_limit > 0 and scraped >= global_limit)

    def _fetch_account(self, account: dict, token: str, headers: dict, ticket: str = ""):
        fakeid = self._search_fakeid(account, token, headers)
        if not fakeid:
            logger.warning(f"[wechat_mp] 未找到公众号 {account['name']} 的 fakeid")
            return []
        return self._fetch_articles(account, fakeid, token, headers, ticket)

    def _search_fakeid(self, account: dict, token: str, headers: dict):
        url = f"{BASE_URL}/cgi-bin/searchbiz"
        params = {
            "action": "search_biz",
            "begin": "0",
            "count": "5",
            "query": account["search_name"],
            "token": token,
            "lang": "zh_CN",
            "f": "json",
            "ajax": "1",
        }
        resp = self._mp_get(url, params=params, headers=headers)
        if not resp:
            return None
        try:
            data = resp.json()
        except Exception as _exc:
            logger.exception("Suppressed error in wechat_mp")
            return None

        base_resp = data.get("base_resp", {})
        if base_resp.get("ret") == 200003:
            logger.error("[wechat_mp] Cookie/Token 已失效（ret=200003），请重新登录微信公众平台并更新凭据")
            raise CloseSpider("wechat_cookie_expired")
        if base_resp.get("ret") != 0:
            return None

        biz_list = data.get("list", [])
        gh_id = account["gh_id"]
        search_name = account["search_name"]

        for item in biz_list:
            if item.get("alias") == gh_id or item.get("gh_id") == gh_id:
                return item.get("fakeid", "")
        for item in biz_list:
            if item.get("nickname", "") == search_name:
                return item.get("fakeid", "")
        if biz_list:
            return biz_list[0].get("fakeid", "")
        return None

    def _fetch_articles(self, account: dict, fakeid: str, token: str, headers: dict, ticket: str = ""):
        """调用微信发布平台 /cgi-bin/appmsgpublish 获取历史文章列表。

        响应结构：top-level JSON；其中 publish_page 是 JSON 字符串，解析后含 publish_list[]，
        每条 publish_list 元素内嵌 publish_info（JSON 字符串），含 appmsg_info[]（每篇具体文章）。
        """
        articles = []
        begin = 0
        count = 20
        page_num = 0
        # 兜底：最多 10 页（200 篇）。遇到空列表立即停止。
        max_pages = 10
        freq_retry_idx = 0  # freq control 退避计数器

        while page_num < max_pages:
            if self._too_many_items_collected() or len(articles) >= MAX_ARTICLES_PER_ACCOUNT:
                break
            url = f"{BASE_URL}/cgi-bin/appmsgpublish"
            params = {
                "sub": "list",
                "begin": str(begin),
                "count": str(count),
                "fakeid": fakeid,
                "type": "9",
                "query": "",
                "token": token,
                "lang": "zh_CN",
                "f": "json",
                "ajax": "1",
            }
            if ticket:
                params["ticket"] = ticket
            resp = self._mp_get(url, params=params, headers=headers)
            if not resp:
                break
            try:
                data = resp.json()
            except Exception:
                logger.exception("[wechat_mp] appmsgpublish 响应非 JSON")
                break

            base_resp = data.get("base_resp", {})
            ret = base_resp.get("ret")
            if ret == 200003:
                logger.error("[wechat_mp] Cookie/Token 已失效（ret=200003），请重新登录微信公众平台并更新凭据")
                raise CloseSpider("wechat_cookie_expired")
            if ret == 200013:
                # 200013 在现代微信接口中通常是频率控制（freq control），不是 ticket 缺失。
                # 做退避重试，最多试 FREQ_CONTROL_BACKOFF 次。
                err_msg = base_resp.get("err_msg", "")
                logger.warning(f"[wechat_mp] appmsgpublish 返回 200013（err_msg={err_msg!r}），触发频率控制")
                if freq_retry_idx < len(FREQ_CONTROL_BACKOFF):
                    wait = FREQ_CONTROL_BACKOFF[freq_retry_idx]
                    logger.warning(
                        f"[wechat_mp] 等待 {wait}s 后重试当前页（退避 {freq_retry_idx + 1}/{len(FREQ_CONTROL_BACKOFF)}）"
                    )
                    time.sleep(wait)
                    freq_retry_idx += 1
                    continue
                logger.error(
                    "[wechat_mp] 多次退避后仍返回 200013，文章列表接口暂时不可用（微信频率控制）。"
                    "请等待 5-10 分钟后再触发抓取。"
                )
                raise CloseSpider("wechat_freq_control")
            if ret != 0:
                logger.error(f"[wechat_mp] appmsgpublish 返回未知错误 ret={ret} err={base_resp.get('err_msg')}")
                break

            # 现代响应：publish_page 是一个 JSON 字符串
            publish_page_str = data.get("publish_page", "")
            if not publish_page_str:
                break
            try:
                publish_page = json.loads(publish_page_str)
            except Exception:
                logger.exception("[wechat_mp] publish_page 非合法 JSON")
                break

            publish_list = publish_page.get("publish_list", [])
            if not publish_list:
                break

            for item in publish_list:
                info_str = item.get("publish_info", "")
                if not info_str:
                    continue
                try:
                    info = json.loads(info_str)
                except Exception:
                    continue
                for am in info.get("appmsg_info", []):
                    art = self._parse_msg(am, account, info)
                    if art:
                        articles.append(art)
                        if len(articles) >= MAX_ARTICLES_PER_ACCOUNT:
                            return articles

            begin += count
            page_num += 1
            time.sleep(random.uniform(*REQUEST_INTERVAL_RANGE))

        return articles

    def _parse_msg(self, am: dict, account: dict, info: dict):
        """从现代 appmsgpublish 响应的 appmsg_info 元素中解析一篇文章。

        字段差异（vs 旧 app_msg_list）：
          - 旧: msg.title / msg.link / msg.digest / msg.cover / msg.create_time
          - 新: am.title / am.content_url(已绝对路径) / am.digest / am.cover / info.sent_info.time
        """
        title = am.get("title", "").strip()
        link = am.get("content_url", "").strip()
        if not title or not link:
            return None

        # 跳过微信图片/相册消息：这类消息标题常为"📷照片库|..."，并非正文文章，
        # 入库后会污染文章列表（如"照片库"标题）。
        if "照片库" in title or title.lstrip().startswith("📷"):
            logger.debug(f"[wechat_mp] 跳过图片/相册消息: {title[:30]}")
            return None

        # 关键词过滤：检查标题和摘要是否与牛肉产业链相关
        digest = am.get("digest", "").strip()
        check_text = (title + " " + digest).lower()
        if not is_beef_related_zh(check_text, skip_filter=False):
            logger.debug(f"[wechat_mp] 跳过无关文章: {title[:30]}...")
            return None

        # 时间：info.sent_info.time 是 unix timestamp（秒）
        sent_info = info.get("sent_info", {}) if isinstance(info, dict) else {}
        try:
            create_time = int(sent_info.get("time", 0) or 0)
            pub_time = (
                datetime.fromtimestamp(create_time).strftime("%Y-%m-%d")
                if create_time
                else datetime.now().strftime("%Y-%m-%d")
            )
        except Exception:
            pub_time = datetime.now().strftime("%Y-%m-%d")

        if not digest:
            digest = f"{account['name']} 发布的文章。"

        if not self._is_within_date_range(pub_time):
            return None

        return ArticleItem(
            title=title,
            url=link,
            source=account["name"],
            category="微信公众号",
            summary=digest,
            publish_time=pub_time,
            product_type="",
            extra={
                "cover": am.get("cover", ""),
                "account_name": account["name"],
                "account_gh_id": account["gh_id"],
            },
        )

    def _get_ticket(self, token: str, headers: dict):
        """从图文素材页 HTML 提取 ticket（现代微信发布平台接口的鉴权字段）。

        微信 /cgi-bin/appmsgpublish 接口要求携带 ticket（与 URL 上的 token 是两码事），
        缺失或失效时返回 ret=200013 导致无法获取文章列表。
        ticket 嵌在 data: { ticket: "..." } 这种结构里，位于图文素材管理页 HTML。

        注意：必须用浏览器风格的 header（去掉 X-Requested-With）请求 HTML 页，
        否则会被当作 XHR 返回非页面内容，导致 ticket 提取失败。
        """
        page_url = f"{BASE_URL}/cgi-bin/appmsg?t=media/appmsg_list&action=list_card&lang=zh_CN&token={token}"
        # 浏览 HTML 页面：去掉 X-Requested-With，调高 Accept 优先级（HTML 在前）
        page_headers = {
            **{k: v for k, v in headers.items() if k != "X-Requested-With"},
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        }
        resp = self._mp_get(page_url, params={}, headers=page_headers)
        if not resp:
            logger.warning("[wechat_mp] 图文素材页请求失败，无法提取 ticket")
            return None
        html = resp.text
        # 真正的登录页通常 <title> 会是 "微信公众平台登录" 且 body 极短（< 5KB）。
        # 这里只看 <title> + 长度，不依赖任何关键词启发（关键词可能在页面其它位置出现）。
        title_m = re.search(r"<title>(.*?)</title>", html, re.IGNORECASE | re.DOTALL)
        title = title_m.group(1).strip() if title_m else ""
        if "登录" in title or len(html) < 5000:
            logger.warning(f"[wechat_mp] 图文素材页疑似登录页（title={title!r} len={len(html)}），ticket 不可用")
            return None
        patterns = [
            # 现代 ticket 嵌在 data: { ticket: "..." } 对象字面量里
            r'data\s*:\s*\{[^}]*?ticket\s*:\s*["\']([0-9a-zA-Z_]{8,})["\']',
            # 兜底：任何 ticket: "..." 的赋值
            r'["\']?ticket["\']?\s*[:=]\s*["\']([0-9a-zA-Z_]{8,})["\']',
            # 历史兼容：曾用过的 appmsg_token 字段
            r'["\']?appmsg_token["\']?\s*[:=]\s*["\']([0-9a-zA-Z_]{8,})["\']',
        ]
        for pat in patterns:
            m = re.search(pat, html, re.DOTALL)
            if m:
                return m.group(1)
        logger.warning("[wechat_mp] 未在图文素材页中找到 ticket")
        return None

    def _mp_get(self, url: str, params: dict, headers: dict):
        for attempt in range(1, 4):
            try:
                resp = requests.get(guard_url(url), params=params, headers=headers, timeout=20, proxies=None)
                resp.encoding = "utf-8"
                if resp.status_code == 200:
                    return resp
                logger.warning(f"[wechat_mp] HTTP {resp.status_code}（第{attempt}次）: {url}")
            except Exception as e:
                logger.warning(f"[wechat_mp] 请求失败（第{attempt}次）: {e}")
            time.sleep(random.uniform(2.0, 3.0))
        return None
