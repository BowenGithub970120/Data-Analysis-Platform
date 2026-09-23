"""
共享 Spider Mixin — 消除各 Spider 中的重复方法。

提供:
  - _get_max_articles()     — 14 处重复 → 统一为 mixin
  - _load_crawl_state()     — 3 处重复 → 统一为 mixin
  - _handle_request_error() — 2 处重复 → 统一为 mixin
  - _save_crawl_state()     — 4 处重复 → 统一为 mixin (2026-05-26)
  - _get_default_headers()  — 3 处 _COMMON_HEADERS 重复 → 统一为 mixin (2026-05-26)

用法:
  class MySpider(BeefBaseMixin, scrapy.Spider):
      name = "my_spider"
      MAX_ARTICLES = 100
      needs_translate = True   # 非中文源默认需翻译
      accept_lang = "en-US,en;q=0.9"  # 用于 _get_default_headers()
      ...
"""

import logging

logger = logging.getLogger(__name__)

# ── 默认请求头模板 ──────────────────────────────────────────────
_DEFAULT_HEADERS_TEMPLATE = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36"
    ),
    "Accept": "text/html,application/xhtml+xml,*/*;q=0.9",
}


class BeefBaseMixin:
    """牛肉产业链文章爬虫共享方法 Mixin。

    要求子类定义:
      - name: str          — Spider 名称
      - MAX_ARTICLES: int  — 默认最大文章数

    可选覆盖:
      - needs_translate: bool = True  — 非中文源默认需翻译
      - accept_lang: str = "en-US,en;q=0.9"  — Accept-Language 头
    """

    # ── 类级属性（子类可覆盖）────────────────────────────────────
    needs_translate: bool = True  # 非中文源默认需翻译
    accept_lang: str = "en-US,en;q=0.9"

    # ── _get_max_articles ─────────────────────────────────────────

    def _get_max_articles(self) -> int:
        """获取最大文章数限制（优先使用调度器注入的限制）

        注意：不能用 getattr(self, "_per_spider_limit", self.MAX_ARTICLES)
        因为 Python 会急切求值默认参数 self.MAX_ARTICLES，
        如果子类 MAX_ARTICLES 是模块级常量而非类属性就会报 AttributeError。
        """
        if hasattr(self, "_per_spider_limit"):
            return self._per_spider_limit
        # 安全保底：子类未定义 MAX_ARTICLES 时也避免崩溃
        return getattr(self, "MAX_ARTICLES", 100)

    # ── _get_default_headers ─────────────────────────────────────

    def _get_default_headers(self, referer: str = "", extra: dict | None = None) -> dict:
        """统一构造请求头。

        子类覆盖 accept_lang 属性即可定制 Accept-Language，
        无需重新定义整个 dict。
        """
        h = dict(_DEFAULT_HEADERS_TEMPLATE)
        h["Accept-Language"] = self.accept_lang
        if referer:
            h["Referer"] = referer
        if extra:
            h.update(extra)
        return h

    # ── _load_crawl_state ────────────────────────────────────────

    def _load_crawl_state(self):
        """加载上次爬取状态，用于增量抓取收口"""
        try:
            from backend.src.apps.beef_crawler.database import get_spider_crawl_state

            state = get_spider_crawl_state(self.name)
            if state and state.get("last_article_date"):
                self._last_crawl_date = state["last_article_date"]
                self._incremental_mode = True
                logger.info(f"[{self.name}] 增量模式启用：上次最新文章日期 {self._last_crawl_date}")
            else:
                self._incremental_mode = False
                logger.info(f"[{self.name}] 未找到历史状态，首次按全量模式抓取")
        except Exception as e:
            self._incremental_mode = False
            logger.warning(f"[{self.name}] 加载增量状态失败，回退全量模式：{e}")

    # ── _handle_request_error ────────────────────────────────────

    MAX_PROXY_ERRORS = 3  # 可由子类覆盖

    def _handle_request_error(self, failure):
        """代理错误处理：累计错误数，超阈值后停止翻页"""
        proxy_url = getattr(self, "_proxy_url", None)
        if not proxy_url:
            return
        self._proxy_error_count = getattr(self, "_proxy_error_count", 0) + 1
        request = getattr(failure, "request", None)
        request_url = request.url if request else ""
        logger.warning(
            f"[{self.name}] 请求失败({self._proxy_error_count}/{self.MAX_PROXY_ERRORS}): "
            f"{request_url} -> {failure.value}"
        )
        if self._proxy_error_count >= self.MAX_PROXY_ERRORS:
            self._stop_pagination = True
            self.crawler.engine.close_spider(self, "proxy_connection_refused")

    # ── _save_crawl_state ────────────────────────────────────────

    def _save_crawl_state(self):
        """保存增量爬取状态（统一方法，替代各 spider 的 spider_closed 复制）。

        要求子类在 __init__ 中初始化:
          self._last_article_date = ""
          self._new_article_count = 0
        """
        last_date = getattr(self, "_last_article_date", "")
        if not last_date:
            return
        try:
            from backend.src.apps.beef_crawler.database import update_spider_crawl_state

            new_count = getattr(self, "_new_article_count", 0)
            update_spider_crawl_state(self.name, last_date, new_count)
            logger.info(f"[{self.name}] 爬取状态已保存: 最新日期={last_date}, 新文章={new_count}")
        except Exception as e:
            logger.warning(f"[{self.name}] 保存爬取状态失败: {e}")

    # ── _is_within_date_range ─────────────────────────────────────

    def _is_within_date_range(self, pub_date: str) -> bool:
        """判断文章日期是否在设定的日期范围内。

        规则:
        - start_date 和 end_date 都为空 → 全部通过（默认行为，向下兼容）
        - pub_date 为空（解析失败）且无日期限制 → 通过
        - pub_date 为空（解析失败）且有日期限制 → 拒绝（保守策略）
        - pub_date 在 [start_date, end_date] 范围内 → 通过
        - 否则 → 拒绝

        子类无需覆盖此方法，只需在 yield 前调用即可。
        """
        _start = getattr(self, "_start_date", "") or ""
        _end = getattr(self, "_end_date", "") or ""
        if not _start and not _end:
            return True  # 无日期限制，全部通过
        if not pub_date:
            return False  # 有日期限制但日期未知，保守拒绝
        if _start and pub_date < _start:
            return False
        if _end and pub_date > _end:
            return False
        return True
