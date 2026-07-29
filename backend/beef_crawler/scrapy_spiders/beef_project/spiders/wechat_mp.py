"""
微信公众号文章 Scrapy Spider

使用微信公众平台后台 API 获取文章列表。
由于 API 需要 Cookie + Token 认证，且不适合 Scrapy 异步并发模型
（需要先搜索 fakeid 再获取文章），采用 start_requests 中同步完成 API 调用
并直接 yield ArticleItem，不走 Scrapy 下载器。

注意：微信 API 不是普通 HTTP 页面，此 Spider 绕过 Scrapy 下载流程，
直接在 start_requests 中发起同步 requests 调用，再 yield 纯数据 Item。
"""

import logging
import random
import time
from datetime import datetime

import requests
import scrapy
from beef_crawler.database import get_enabled_wechat_accounts, get_wechat_config
from beef_crawler.scrapy_spiders.beef_project.beef_keywords import is_beef_related_zh
from beef_crawler.scrapy_spiders.beef_project.items import ArticleItem

logger = logging.getLogger(__name__)

BASE_URL = "https://mp.weixin.qq.com"
MAX_ARTICLES_PER_ACCOUNT = 100
REQUEST_INTERVAL_RANGE = (0.6, 1.2)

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

            for account in accounts:
                if len(accounts) > 1 and self._too_many_items_collected():
                    logger.info("[wechat_mp] 已达到本轮抓取上限，停止后续公众号请求")
                    break
                logger.info(f"[wechat_mp] 开始获取公众号：{account['name']}")
                try:
                    items = self._fetch_account(account, token, headers)
                    if items:
                        logger.info(f"[wechat_mp] {account['name']} 获取到 {len(items)} 篇文章")
                        yield from items
                    else:
                        logger.warning(f"[wechat_mp] {account['name']} 未获取到文章")
                except Exception as e:
                    logger.error(f"[wechat_mp] {account['name']} 获取失败：{e}", exc_info=True)
                time.sleep(random.uniform(*REQUEST_INTERVAL_RANGE))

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

    def _fetch_account(self, account: dict, token: str, headers: dict):
        fakeid = self._search_fakeid(account, token, headers)
        if not fakeid:
            logger.warning(f"[wechat_mp] 未找到公众号 {account['name']} 的 fakeid")
            return []
        return self._fetch_articles(account, fakeid, token, headers)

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
            logger.warning("[wechat_mp] Cookie/Token 已失效（ret=200003），请重新登录")
            return None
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

    def _fetch_articles(self, account: dict, fakeid: str, token: str, headers: dict):
        articles = []
        begin = 0
        count = 20
        page_num = 0
        max_pages = (MAX_ARTICLES_PER_ACCOUNT + count - 1) // count

        while page_num < max_pages:
            if self._too_many_items_collected() or len(articles) >= MAX_ARTICLES_PER_ACCOUNT:
                break
            url = f"{BASE_URL}/cgi-bin/appmsg"
            params = {
                "action": "list_ex",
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
            resp = self._mp_get(url, params=params, headers=headers)
            if not resp:
                break
            try:
                data = resp.json()
            except Exception as _exc:
                logger.exception("Suppressed error in wechat_mp")
                break

            base_resp = data.get("base_resp", {})
            if base_resp.get("ret") == 200003:
                logger.warning("[wechat_mp] Cookie/Token 已失效（ret=200003）")
                break
            if base_resp.get("ret") != 0:
                break

            app_msg_list = data.get("app_msg_list", [])
            if not app_msg_list:
                break

            for msg in app_msg_list:
                art = self._parse_msg(msg, account)
                if art:
                    articles.append(art)
                    if len(articles) >= MAX_ARTICLES_PER_ACCOUNT:
                        return articles

            begin += count
            page_num += 1
            time.sleep(random.uniform(*REQUEST_INTERVAL_RANGE))

        return articles

    def _parse_msg(self, msg: dict, account: dict):
        title = msg.get("title", "").strip()
        link = msg.get("link", "").strip()
        if not title or not link:
            return None

        # 关键词过滤：检查标题和摘要是否与牛肉产业链相关
        digest = msg.get("digest", "").strip()
        check_text = (title + " " + digest).lower()
        if not is_beef_related_zh(check_text, skip_filter=False):
            logger.debug(f"[wechat_mp] 跳过无关文章: {title[:30]}...")
            return None

        create_time = msg.get("create_time", 0)
        try:
            pub_time = datetime.fromtimestamp(int(create_time)).strftime("%Y-%m-%d")
        except Exception as _exc:
            logger.exception("Suppressed error in wechat_mp")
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
                "cover": msg.get("cover", ""),
                "account_name": account["name"],
                "account_gh_id": account["gh_id"],
            },
        )

    def _mp_get(self, url: str, params: dict, headers: dict):
        for attempt in range(1, 4):
            try:
                resp = requests.get(url, params=params, headers=headers, timeout=20, proxies=None)
                resp.encoding = "utf-8"
                if resp.status_code == 200:
                    return resp
                logger.warning(f"[wechat_mp] HTTP {resp.status_code}（第{attempt}次）: {url}")
            except Exception as e:
                logger.warning(f"[wechat_mp] 请求失败（第{attempt}次）: {e}")
            time.sleep(random.uniform(2.0, 3.0))
        return None
