"""
Scrapy Pipelines — 标题过滤 + 翻译 + PDF链接 + SQLite 入库 + 去重
"""

import contextlib
import json
import logging
import os
import re
import threading
import time

from itemadapter import ItemAdapter

from beef_crawler.database import insert_article

logger = logging.getLogger(__name__)

# 全局翻译限速锁（所有 Spider 共享，避免并发超过 API QPS）
_translate_lock = threading.Lock()


class TitleFilterPipeline:
    """
    标题过滤 Pipeline：
    - 基于标题判断文章是否与牛肉市场信息相关
    - 过滤广告/推广/不相关内容
    - 支持多语言关键词匹配
    """

    def process_item(self, item, spider):
        adapter = ItemAdapter(item)

        # 监听爬虫数据不做标题过滤
        from beef_crawler.spider_registry import is_monitor_spider

        if is_monitor_spider(spider.name):
            return item

        # 检查标题相关性（对所有来源生效，传入 spider_name 使用爬虫专属规则）
        title = adapter.get("title", "")
        if title:
            from beef_crawler.processors.content_filter import filter_article

            article_dict = {"title": title}
            keep, reason = filter_article(article_dict, spider_name=spider.name)

            if not keep:
                from scrapy.exceptions import DropItem

                raise DropItem(f"[TitleFilter] {reason}: {title[:50]}...")

        return item


class TranslatePipeline:
    """
    自动翻译 Pipeline：
    - 如果 Item 附带 _needs_translate 标记，则调用翻译 API
    - 翻译结果写回 item['title']
    - 已含中文（>15%）或无需翻译的直接跳过
    - 每次翻译在独立线程中执行，最多等待 TRANSLATE_TIMEOUT 秒后降级保留原文
    - 全局限速锁保证相邻两次 API 调用间隔 >= TRANSLATE_DELAY，遵守百度 QPS=1
    - 支持通过环境变量 BEEF_CRAWLER_DISABLE_TRANSLATE=1 临时关闭翻译以提升抓取速度
    """

    TRANSLATE_DELAY = 1.1  # 百度 QPS=1，相邻两次翻译最小间隔（秒）
    TRANSLATE_TIMEOUT = 12  # 单次翻译最长等待（秒），超时则降级保留原文

    def process_item(self, item, spider):
        adapter = ItemAdapter(item)

        # 判断是否需要翻译：优先 item 显式标记，其次 spider.needs_translate 属性
        needs = adapter.get("_needs_translate")
        if needs is None:
            needs = getattr(spider, "needs_translate", False)
        if not needs:
            return item

        title = adapter.get("title", "") or ""

        if self._translation_disabled():
            if title and not title.startswith("[EN] "):
                adapter["title"] = f"[EN] {title}"
            self._clear_internal_marker(item, adapter)
            return item

        from beef_crawler.db_modules import is_chinese

        if title and not is_chinese(title):
            translated = self._translate_with_timeout(title)
            if translated:
                adapter["title"] = translated
        # 摘要不翻译，仅用于筛选

        self._clear_internal_marker(item, adapter)
        return item

    @staticmethod
    def _translation_disabled() -> bool:
        return os.getenv("BEEF_CRAWLER_DISABLE_TRANSLATE", "").strip().lower() in {"1", "true", "yes", "on"}

    @staticmethod
    def _clear_internal_marker(item, adapter):
        if "_needs_translate" in adapter.field_names():
            with contextlib.suppress(Exception):
                del item["_needs_translate"]

    def _translate_with_timeout(self, text: str) -> str:
        """
        在独立线程中执行翻译，最多等待 TRANSLATE_TIMEOUT 秒。
        超时或失败时返回空字符串（调用方保留原文）。
        限速锁确保两次 API 调用之间间隔 >= TRANSLATE_DELAY。
        """
        result_holder = [""]
        exc_holder = [None]

        def _do_translate():
            try:
                from beef_crawler.translator import translate_to_zh

                # 持锁期间完成 API 调用 + 限速等待
                with _translate_lock:
                    result_holder[0] = translate_to_zh(text) or ""
                    time.sleep(self.TRANSLATE_DELAY)
            except Exception as e:
                exc_holder[0] = e

        t = threading.Thread(target=_do_translate, daemon=True)
        t.start()
        t.join(timeout=self.TRANSLATE_TIMEOUT)

        if t.is_alive():
            # 线程仍在运行说明超时，降级
            logger.warning(f"[TranslatePipeline] 翻译超时（>{self.TRANSLATE_TIMEOUT}s），保留原文: {text[:40]!r}")
            return ""

        if exc_holder[0] is not None:
            logger.warning(f"[TranslatePipeline] 翻译失败: {exc_holder[0]}，保留原文")
            return ""

        return result_holder[0]


class PDFLinkPipeline:
    """
    文件链接提取 Pipeline
    - 从 Item 中提取所有文档文件链接（PDF / Word / Excel 等）
    - 同时识别商务部 jpaas-web-server download 接口链接
    - 记录文件信息到数据库，不下载文件
    """

    # 匹配直接以文件扩展名结尾的链接
    _EXT_PATTERNS = [
        r'https?://[^\s<>"{}|\\^`\[\]]+\.(?:pdf|docx?|xlsx?|pptx?|csv|zip|rar)',
        r'ftp://[^\s<>"{}|\\^`\[\]]+\.(?:pdf|docx?|xlsx?|pptx?|csv|zip|rar)',
    ]
    # 匹配通过 API 下载的文件链接（fileName 参数包含扩展名）
    _API_DL_PATTERN = re.compile(
        r'https?://[^\s<>"{}|\\^`\[\]]*download[^\s<>"{}|\\^`\[\]]*'
        r'fileName=[^\s<>"{}|\\^`\[\]]+\.(?:pdf|docx?|xlsx?|pptx?|csv|zip|rar)',
        re.IGNORECASE,
    )

    def process_item(self, item, spider):
        adapter = ItemAdapter(item)

        # 收集爬虫已提取的文件链接
        existing = adapter.get("pdf_urls", []) or []
        if isinstance(existing, str):
            try:
                existing = json.loads(existing)
            except Exception as _exc:
                logger.exception("Suppressed error in pipelines")
                existing = []

        file_urls: list = list(existing)

        # 从 url 字段本身判断（mofcom_meat 直接把文件链接作为 url）
        item_url = adapter.get("url", "") or ""
        if self._is_file_url(item_url):
            file_urls.append(item_url)

        # 从 summary 字段中补充提取
        summary = adapter.get("summary", "") or ""
        file_urls.extend(self._extract_file_urls(summary))

        # 去重，保持顺序
        seen = set()
        deduped = []
        for u in file_urls:
            if u and u not in seen:
                seen.add(u)
                deduped.append(u)

        if deduped:
            adapter["pdf_urls"] = json.dumps(deduped, ensure_ascii=False)
            adapter["pdf_count"] = len(deduped)
            logger.info(f"[PDFLinkPipeline] [{spider.name}] 提取 {len(deduped)} 个文件链接")
        else:
            adapter["pdf_urls"] = None
            adapter["pdf_count"] = 0

        return item

    @classmethod
    def _is_file_url(cls, url: str) -> bool:
        """判断单个 URL 是否为文件下载链接"""
        if not url:
            return False
        if cls._API_DL_PATTERN.search(url):
            return True
        url_lower = url.lower().split("?")[0]
        return url_lower.endswith((".pdf", ".doc", ".docx", ".xls", ".xlsx", ".ppt", ".pptx", ".csv", ".zip", ".rar"))

    @classmethod
    def _extract_file_urls(cls, text: str) -> list:
        """从文本中提取所有文件下载链接（PDF/Word/Excel/PPT 等）"""
        if not text:
            return []
        urls = []
        # API 下载链接（优先，fileName 含扩展名）
        urls.extend(cls._API_DL_PATTERN.findall(text))
        # 直接扩展名链接
        for pattern in cls._EXT_PATTERNS:
            urls.extend(re.findall(pattern, text, re.IGNORECASE))
        return urls


class DuplicateFilterPipeline:
    """
    内存级去重 Pipeline（补充 Scrapy 自带的 URL 去重）
    - 针对同一个 Spider 运行期内的重复 URL 进行拦截
    - 跨 Spider 的持久化去重依赖数据库 url_hash UNIQUE 约束
    - 注意：监听爬虫（cifer_query / meat_import_list）的所有记录共用同一 URL，
      其去重由数据库 UNIQUE(source, enterprise_name, register_no) 约束保证，
      因此监听爬虫跳过本 Pipeline 的 URL 去重。
    """

    # 监听爬虫列表：这些爬虫的 item 不做 URL 去重
    MONITOR_SPIDERS = {"cifer_query", "meat_import_list"}

    def open_spider(self, spider):
        self.seen_urls = set()

    def process_item(self, item, spider):
        # 监听爬虫交由数据库层去重，跳过 URL 过滤
        if spider.name in self.MONITOR_SPIDERS:
            return item

        adapter = ItemAdapter(item)
        url = adapter.get("url", "")
        if url in self.seen_urls:
            from scrapy.exceptions import DropItem

            raise DropItem(f"[DuplicateFilter] 重复 URL: {url}")
        self.seen_urls.add(url)
        return item


class SQLitePipeline:
    """
    SQLite 入库 Pipeline
    - 调用 backend.database.insert_article() 写入数据库
    - URL 重复（url_hash UNIQUE）时静默忽略
    - 统计新增数量，供 Spider 关闭时汇报
    - 监听爬虫数据（cifer_query, meat_import_list）存储到 monitor_enterprises 表
    """

    # 监听爬虫列表
    MONITOR_SPIDERS = ["cifer_query", "meat_import_list"]

    # 监听爬虫对应的数据源名称
    MONITOR_SOURCES = {
        "cifer_query": "海关总署CIFER查询",
        "meat_import_list": "输华肉类产品名单",
    }

    def open_spider(self, spider):
        self.inserted = 0
        self.skipped = 0
        self._old_snapshot = []  # 旧数据快照，用于变化对比
        try:
            spider.crawler.stats.set_value("db/new_articles", 0)
            spider.crawler.stats.set_value("db/skipped_articles", 0)
        except Exception as _exc:
            logger.exception("Suppressed error in pipelines")
            pass

        # 如果是监听爬虫，先读取旧数据快照，再清空旧数据
        if spider.name in self.MONITOR_SPIDERS:
            from beef_crawler.db_modules.monitor_db import (
                clear_monitor_enterprises_by_source,
                get_all_monitor_enterprises,
            )

            source_name = self.MONITOR_SOURCES.get(spider.name, spider.name)
            # ── 关键：清空前先保存旧数据快照 ──
            all_ents = get_all_monitor_enterprises()
            self._old_snapshot = [e for e in all_ents if e.get("source") == source_name]
            logger.info(f"[SQLitePipeline][{spider.name}] 旧数据快照: {len(self._old_snapshot)} 条")
            # 清空旧数据
            deleted = clear_monitor_enterprises_by_source(source_name)
            logger.info(f"[SQLitePipeline][{spider.name}] 清空旧数据: 删除 {deleted} 条记录")

    def close_spider(self, spider):
        logger.info(f"[SQLitePipeline][{spider.name}] 运行完毕 — 新增: {self.inserted}, 已存在跳过: {self.skipped}")
        # 监听爬虫：用旧快照做变化检测
        if spider.name in self.MONITOR_SPIDERS and self._old_snapshot is not None:
            try:
                if spider.name == "meat_import_list":
                    # 输华肉类名单暂不做变化检测（无注册编号，难以精确对比）
                    pass
                # cifer_query 变化检测在子进程内完成
            except Exception as e:
                logger.error(f"[SQLitePipeline][{spider.name}] 变化检测失败: {e}")

    def process_item(self, item, spider):
        ItemAdapter(item)

        # 检查是否是监听爬虫
        if spider.name in self.MONITOR_SPIDERS:
            return self._process_monitor_item(item, spider)

        # 普通文章处理
        return self._process_normal_item(item, spider)

    def _process_monitor_item(self, item, spider):
        """处理监听爬虫数据（支持新旧两种格式）"""
        adapter = ItemAdapter(item)

        # 新格式：item 中直接包含企业字段（cifer_query/meat_import_list v2）
        if adapter.get("enterprise_name"):
            enterprise = {
                "source": adapter.get("source", ""),
                "enterprise_name": adapter.get("enterprise_name", ""),
                "register_no": adapter.get("register_no", ""),
                "country": adapter.get("country", ""),
                "region": adapter.get("region", ""),
                "product_category": adapter.get("product_category", ""),
                "product_types": adapter.get("product_types", ""),
                "status": adapter.get("status", ""),
                "url": adapter.get("url", ""),
                "publish_time": adapter.get("publish_time", ""),
            }
        else:
            # 旧格式：企业字段在 extra 字典中
            extra = adapter.get("extra", {}) or {}
            title = adapter.get("title", "")
            enterprise = {
                "source": adapter.get("source", ""),
                "enterprise_name": extra.get("enterprise_name", title.split(":")[-1].strip() if ":" in title else ""),
                "register_no": extra.get("register_no", ""),
                "country": extra.get("country", ""),
                "region": extra.get("region", ""),
                "product_category": extra.get("product_category", ""),
                "product_types": extra.get("product_types", ""),
                "status": extra.get("status", ""),
                "url": adapter.get("url", ""),
                "publish_time": adapter.get("publish_time", ""),
            }

        if not enterprise.get("enterprise_name"):
            logger.debug(f"[SQLitePipeline][{spider.name}] 跳过空企业名记录")
            return item

        # 存储到监听企业表
        try:
            from beef_crawler.database import insert_monitor_enterprise

            is_new = insert_monitor_enterprise(enterprise)
            if is_new:
                self.inserted += 1
                logger.debug(f"[SQLitePipeline][{spider.name}] 新增企业: {enterprise.get('enterprise_name')}")
            else:
                self.skipped += 1
        except Exception as e:
            logger.error(f"[SQLitePipeline] 监听数据入库失败: {e}")

        return item

    def _process_normal_item(self, item, spider):
        """处理普通文章数据"""
        adapter = ItemAdapter(item)

        # 构造 article dict（与 insert_article 参数对应）
        article = {
            "title": adapter.get("title", "").strip(),
            "url": adapter.get("url", ""),
            "source": adapter.get("source", ""),
            "category": adapter.get("category", "新闻"),
            "summary": adapter.get("summary", ""),
            "publish_time": adapter.get("publish_time", ""),
            "product_type": adapter.get("product_type", ""),
            # PDF 和文件信息
            "pdf_urls": adapter.get("pdf_urls"),
            "pdf_count": adapter.get("pdf_count", 0),
            "file_urls": adapter.get("file_urls"),
            "file_info": adapter.get("file_info"),
        }

        # extra 字段（微信公众号）：JSON 序列化存入 summary 或单独处理
        # 注意：当前 articles 表没有单独 extra 列，
        # 如需存 cover 可在此扩展，暂时忽略
        try:
            is_new = insert_article(article)
            if is_new:
                self.inserted += 1
                with contextlib.suppress(Exception):
                    spider.crawler.stats.inc_value("db/new_articles", 1)
            else:
                self.skipped += 1
                with contextlib.suppress(Exception):
                    spider.crawler.stats.inc_value("db/skipped_articles", 1)
        except Exception as e:
            logger.error(f"[SQLitePipeline] 入库失败: {e} | url={article.get('url')}")

        return item


class MonitorProgressPipeline:
    """
    监听爬虫进度追踪 Pipeline：
    - 追踪 Scrapy 监听爬虫的进度
    - 实时更新 monitor_progress 表
    """

    # 各爬虫的预估总页数/任务单元数（消除魔法数字）
    _TOTAL_PAGES_BY_SPIDER = {
        "meat_import_list": 6,  # 6 大洲，每洲算 1 个单位
    }
    # 进度更新粒度：每 N 条 item 估算 1 页（消除魔法数字）
    _ITEMS_PER_PAGE = 10

    def open_spider(self, spider):
        """爬虫开始时初始化进度"""
        self._item_count = 0
        self._total_pages = self._TOTAL_PAGES_BY_SPIDER.get(spider.name, 1)
        spider_key = self._spider_key(spider.name)
        if spider_key:
            try:
                from beef_crawler.db_modules.monitor_db import update_monitor_progress

                update_monitor_progress(
                    spider_key,
                    running=True,
                    progress=0,
                    current_page=0,
                    total_pages=self._total_pages,
                )
                logger.info(f"[MonitorProgress] {spider.name} 开始运行，预计 {self._total_pages} 个单位")
            except Exception as e:
                logger.error(f"[MonitorProgress] 初始化失败: {e}")

    def process_item(self, item, spider):
        """每处理一个 item，用 item 数量估算进度"""
        self._item_count += 1
        spider_key = self._spider_key(spider.name)
        if spider_key:
            try:
                from beef_crawler.db_modules.monitor_db import update_monitor_progress

                estimated_page = (self._item_count // self._ITEMS_PER_PAGE) + 1
                capped_page = min(estimated_page, self._total_pages) if self._total_pages > 0 else estimated_page
                progress = min(capped_page / self._total_pages * 100, 100) if self._total_pages > 0 else 0
                update_monitor_progress(
                    spider_key,
                    progress=progress,
                    current_page=capped_page,
                    total_pages=self._total_pages,
                )
            except Exception as e:
                logger.error(f"[MonitorProgress] 更新进度失败: {e}")
        return item

    def close_spider(self, spider):
        """爬虫结束时记录日志；进度重置由 scheduler finally 块负责"""
        logger.info(f"[MonitorProgress] {spider.name} 完成，共处理 {self._item_count} 个 item")

    @staticmethod
    def _spider_key(spider_name: str):
        """将爬虫名称映射到进度 key，无对应返回 None"""
        return {"meat_import_list": "meat"}.get(spider_name)
