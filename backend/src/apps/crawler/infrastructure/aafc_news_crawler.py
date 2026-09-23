"""
AAFC 加拿大牛肉供需报告 — 资讯采集器
=====================================
DDD架构位置：backend/src/apps/crawler/infrastructure/aafc_news_crawler.py

从 cdnbeefperforms.ca 采集 "Beef Supply at a Glance" 月度 PDF 报告链接，
作为资讯文章存入 articles 表（beef.db）。

数据来源网站是 JS 动态渲染的 — 月份列表和下载链接由 WP File Download
插件动态生成，无法通过纯 requests 获取。
因此使用 Playwright 或直接通过已知的下载链接格式采集。

运行方式：
  cd backend && python -m src.apps.crawler.infrastructure.aafc_news_crawler
"""

from __future__ import annotations

import argparse
import logging
import re
import sys
from datetime import datetime
from pathlib import Path

import requests

from backend.src.shared.core.ssrf import guard_url

logger = logging.getLogger(__name__)


# ============================================================
# 常量
# ============================================================

PAGE_URL = "https://cdnbeefperforms.ca/beef-at-a-glance/"
SOURCE = "AAFC"
CATEGORY = "industry_report"
PRODUCT_TYPE = "beef"

HEADERS = {
    "User-Agent": "Mozilla/5.0 (compatible; cattle-global/1.0)",
}

# 已知的月份列表（手动维护，每年更新一次）
# 页面结构：每年 12 个月，每月 1-5 个 PDF（每周报告）
# download 链接格式：/download/{id}/{slug}/id:{hash}/{filename}
# 实际文件名：Beef Supply at a Glance - {Month} {Day}, {Year} (English).pdf
KNOWN_MONTHS = [
    # 2026
    (2026, 7, "July 2026"),
    (2026, 6, "June 2026"),
    (2026, 5, "May 2026"),
    (2026, 4, "April 2026"),
    (2026, 3, "March 2026"),
    (2026, 2, "February 2026"),
    (2026, 1, "January 2026"),
    # 2025
    (2025, 12, "December 2025"),
    (2025, 11, "November 2025"),
    (2025, 10, "October 2025"),
    (2025, 9, "September 2025"),
    (2025, 8, "August 2025"),
    (2025, 7, "July 2025"),
    (2025, 6, "June 2025"),
    (2025, 5, "May 2025"),
    (2025, 4, "April 2025"),
    (2025, 3, "March 2025"),
    (2025, 2, "February 2025"),
    (2025, 1, "January 2025"),
    # 2024
    (2024, 12, "December 2024"),
    (2024, 11, "November 2024"),
    (2024, 10, "October 2024"),
    (2024, 9, "September 2024"),
    (2024, 8, "August 2024"),
    (2024, 7, "July 2024"),
    (2024, 6, "June 2024"),
    (2024, 5, "May 2024"),
    (2024, 4, "April 2024"),
    (2024, 3, "March 2024"),
    (2024, 2, "February 2024"),
    (2024, 1, "January 2024"),
    # 2023
    (2023, 12, "December 2023"),
    (2023, 11, "November 2023"),
    (2023, 10, "October 2023"),
    (2023, 9, "September 2023"),
    (2023, 8, "August 2023"),
    (2023, 7, "July 2023"),
    (2023, 6, "June 2023"),
    (2023, 5, "May 2023"),
    (2023, 4, "April 2023"),
    (2023, 3, "March 2023"),
    (2023, 2, "February 2023"),
    (2023, 1, "January 2023"),
]


# ============================================================
# 页面采集
# ============================================================


def fetch_page_html() -> str:
    """抓取页面 HTML（JS 渲染前的静态部分）。"""
    resp = requests.get(guard_url(PAGE_URL), headers=HEADERS, timeout=30)
    resp.raise_for_status()
    return resp.text


def extract_download_links(html: str) -> list[dict]:
    """从页面 HTML 中提取 PDF 下载链接。

    页面使用 WP File Download 插件，链接格式：
    <a href="/download/{id}/{slug}/id:{hash}/{filename}">Download</a>

    返回列表，每项：
    {
        "url": "https://cdnbeefperforms.ca/download/.../",
        "title": "AAFC Beef Supply at a Glance - July 2026",
        "month": "2026-07",
        "filename": "July 4 - English.pdf",
    }
    """
    results = []

    # 匹配 download 链接: href="/download/数字/..."
    download_pattern = re.compile(
        r'href="(/download/\d+/[^"]+)"[^>]*>.*?Download.*?</a>',
        re.IGNORECASE,
    )

    # 匹配月份标题（在链接附近）
    month_pattern = re.compile(
        r"(January|February|March|April|May|June|July|August|September|October|November|December)\s+(\d{4})",
        re.IGNORECASE,
    )

    # 查找所有 download 链接
    links = download_pattern.findall(html)

    if not links:
        logger.warning("未找到 download 链接，页面可能需要 JS 渲染")
        return results

    # 查找页面中的月份标题
    month_map: dict[int, str] = {}  # position -> "YYYY-MM"
    for m in month_pattern.finditer(html):
        month_name = m.group(1)
        year = int(m.group(2))
        try:
            month_num = datetime.strptime(month_name, "%B").month
        except ValueError:
            continue
        month_map[m.start()] = f"{year}-{month_num:02d}"

    # 为每个链接分配月份（取链接位置之前最近的月份标题）
    for link_url in links:
        full_url = f"https://cdnbeefperforms.ca{link_url}"
        # 从 URL 提取月份信息
        # 格式: /download/{id}/slug/id:{hash}/filename
        # slug 包含月份信息如 "july-2026-2026"
        slug_match = re.search(r"/download/\d+/([^/]+)/", full_url)
        slug = slug_match.group(1) if slug_match else ""

        # 从 slug 或文件名提取日期
        filename_match = re.search(r"/([^/]+\.pdf)", full_url, re.IGNORECASE)
        filename = filename_match.group(1) if filename_match else "report.pdf"

        # 解析 slug 中的年份和月份
        # slug 如 "july-2026-2026" 或 "december-2025-2025"
        slug_month_year = re.match(
            r"(january|february|march|april|may|june|july|august|september|october|november|december)-(\d{4})",
            slug.lower(),
        )
        if slug_month_year:
            try:
                month_num = datetime.strptime(slug_month_year.group(1), "%B").month
                year = int(slug_month_year.group(2))
                month_str = f"{year}-{month_num:02d}"
            except ValueError:
                month_str = ""
        else:
            month_str = ""

        # 标题
        if month_str:
            try:
                y, m = month_str.split("-")
                month_name = datetime(int(y), int(m), 1).strftime("%B %Y")
            except (ValueError, IndexError):
                month_name = slug
            title = f"AAFC Beef Supply at a Glance - {month_name}"
        else:
            title = f"AAFC Beef Supply at a Glance - {slug}"

        results.append(
            {
                "url": full_url,
                "title": title,
                "month": month_str,
                "filename": filename,
            }
        )

    return results


def build_fallback_links() -> list[dict]:
    """当 JS 渲染页面无法静态抓取时，使用已知的 URL 模式构建链接。

    通过 Playwright 实测发现：
    - 页面所有文件都是 PDF 格式
    - 下载链接通过 /download/{id}/{slug}/id:{hash}/{filename} 中转
    - 无规律可循，无法纯 URL 拼接

    因此回退策略：返回页面链接本身作为资讯条目，
    用户可在前端点击跳转到页面自行下载。
    """
    results = []
    for year, month, label in KNOWN_MONTHS:
        month_str = f"{year}-{month:02d}"
        # 构建页面锚点 URL（带月份参数）
        # 页面使用 #anchor 跳转到对应月份区域
        slug = label.lower().replace(" ", "-")
        page_url = f"https://cdnbeefperforms.ca/beef-at-a-glance/##{slug}-{year}"

        results.append(
            {
                "url": page_url,
                "title": f"AAFC Beef Supply at a Glance - {label}",
                "month": month_str,
                "filename": "",
            }
        )

    return results


# ============================================================
# 入库（使用 Article 仓储）
# ============================================================


def save_articles(links: list[dict], incremental: bool = True) -> dict:
    """将采集到的 PDF 链接存入 articles 表。"""
    # 确保 backend 和项目根目录在 sys.path 中
    _this_file = Path(__file__).resolve()
    _backend_dir = _this_file.parents[4]  # infrastructure -> crawler -> apps -> src -> backend
    _project_root = _backend_dir.parent  # 项目根目录
    if str(_backend_dir) not in sys.path:
        sys.path.insert(0, str(_backend_dir))
    if str(_project_root) not in sys.path:
        sys.path.insert(0, str(_project_root))

    from src.apps.crawler.domain.entities import Article
    from src.apps.crawler.infrastructure.repositories import SQLiteArticleRepository

    repo = SQLiteArticleRepository()

    # 确保 articles 表存在（beef.db 可能尚未初始化）
    conn = repo._get_connection()
    try:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS articles (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                title TEXT,
                url TEXT,
                source TEXT,
                category TEXT,
                summary TEXT,
                publish_time TEXT,
                crawl_time TEXT,
                product_type TEXT,
                created_at TEXT,
                is_junk INTEGER DEFAULT 0,
                content TEXT DEFAULT '',
                crawled_at TEXT DEFAULT (datetime('now')),
                metadata TEXT DEFAULT '{}'
            )
        """)
        conn.commit()
    finally:
        conn.close()

    # 获取已存在的 URL（增量模式）
    existing_urls: set[str] = set()
    if incremental:
        conn = repo._get_connection()
        try:
            rows = conn.execute("SELECT url FROM articles WHERE source = ?", (SOURCE,)).fetchall()
            existing_urls = {row["url"] for row in rows}
        finally:
            conn.close()

    inserted = 0
    skipped = 0

    for link in links:
        url = link["url"]
        if incremental and url in existing_urls:
            skipped += 1
            continue

        # 解析 publish_time
        month_str = link.get("month", "")
        publish_time = None
        if month_str:
            try:
                publish_time = datetime.strptime(month_str, "%Y-%m")
            except ValueError:
                pass

        article = Article(
            title=link["title"],
            content="",  # 不解析 PDF 内容，仅采集链接
            source=SOURCE,
            url=url,
            publish_time=publish_time,
            category=CATEGORY,
            product_type=PRODUCT_TYPE,
            metadata={
                "month": link.get("month", ""),
                "filename": link.get("filename", ""),
                "type": "pdf_report",
            },
        )

        try:
            repo.save(article)
            inserted += 1
        except Exception as e:
            logger.warning("  保存失败: %s - %s", link["title"], e)

    return {"inserted": inserted, "skipped": skipped}


# ============================================================
# CLI 入口
# ============================================================


def _setup_logging():
    """配置日志"""
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )


if __name__ == "__main__":
    _setup_logging()

    parser = argparse.ArgumentParser(description="AAFC 加拿大牛肉供需报告采集器")
    parser.add_argument(
        "--full",
        action="store_true",
        help="全量模式：重新采集所有月份（默认增量）",
    )
    parser.add_argument(
        "--fallback",
        action="store_true",
        help="使用回退模式：不抓取页面，直接用已知月份列表构建链接",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="仅打印将要采集的链接，不实际入库",
    )
    args = parser.parse_args()

    logger.info("=" * 60)
    logger.info("AAFC 加拿大牛肉供需报告 — 资讯采集器")
    logger.info(f"来源: {PAGE_URL}")
    logger.info(f"模式: {'回退(已知月份列表)' if args.fallback else '页面抓取'}")
    logger.info(f"增量: {'否(全量)' if args.full else '是'}")
    logger.info("=" * 60)

    # 采集链接
    if args.fallback:
        links = build_fallback_links()
    else:
        try:
            html = fetch_page_html()
            links = extract_download_links(html)
            if not links:
                logger.warning("静态抓取未获取到链接，自动切换到回退模式")
                links = build_fallback_links()
        except Exception as e:
            logger.warning("页面抓取失败: %s，切换到回退模式", e)
            links = build_fallback_links()

    logger.info(f"获取到 {len(links)} 条链接")

    if args.dry_run:
        logger.info("--- DRY RUN ---")
        for link in links:
            logger.info(f"  [{link['month']}] {link['title']}")
            logger.info(f"    {link['url']}")
        logger.info("--- END DRY RUN ---")
        sys.exit(0)

    # 入库
    result = save_articles(links, incremental=not args.full)
    logger.info(f"完成: 新增 {result['inserted']} 篇，跳过 {result['skipped']} 篇")
