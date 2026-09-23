"""
通用 RSS/Atom Spider — RssBeefSpider

设计理念：
  用一个通用模板驱动多个有原生 RSS 的媒体源，
  通过 RSS_SOURCES 配置表统一管理，无需为每个源单独写 Spider。

RSS_SOURCES / HTML_SOURCES 字段说明：
  name         str  — 媒体短名（用于日志）
  source       str  — 入库来源名称（对应 ArticleItem.source）
  category     str  — 分类（"新闻" / "行业资讯" / "数据报告"）
  rss_url      str  — RSS/Atom Feed 地址（RSS源专用）
  list_url     str  — 列表页 URL（HTML源专用）
  lang         str  — 语言标识："en" / "pt" / "es"，用于关键词过滤 + 翻译
  use_proxy    bool — 是否走本地代理 127.0.0.1:7890
  max_items    int  — 每次运行最多入库条数，默认 30
  fetch_detail bool — 是否进入详情页提取完整摘要（Feed摘要太短时置 True）
  next_page_sel str — 【HTML 源专用】下一页链接的 CSS 选择器，支持自动翻页；
                      触发条件：未达到 max_items 时继续翻页；
                      不设则只抓第一页

当前信息源清单（23 RSS Feed + 31 HTML 列表页 = 54 个源；2026-08-17 新增 7 RSS + 18 HTML）：
  ┌──────────────────────────────────────────────────────────────────────────────────┐
  │ [RSS]  Beef Central（澳）       https://www.beefcentral.com/feed/               │
  │ [RSS]  The Cattle Site（英）    https://www.thecattlesite.com/all.rss           │
  │ [RSS]  Beef Magazine（美）      https://www.beefmagazine.com/rss.xml            │
  │ [RSS]  High Plains Journal      https://hpj.com/category/livestock/feed/        │
  │ [RSS]  Western Livestock Jnl    https://www.wlj.net/feed/                       │
  │ [RSS]  TSCRA Cattle Raisers     https://tscra.org/category/crblog/feed/         │
  │ [RSS]  Angus Australia          https://www.angusaustralia.com.au/rss           │
  │ [RSS]  Farm Progress（美）      https://www.farmprogress.com/rss.xml            │
  │ [RSS]  USDA NASS News           http://www.nass.usda.gov/rss/news.xml           │
  │ [RSS]  Agriland.ie（爱尔兰）    https://www.agriland.ie/feed/                   │
  │ [RSS]  Irish Times（爱尔兰）    https://www.irishtimes.com/cmlink/news-1...     │
  │ [RSS]  Teagasc（爱尔兰）        https://www.teagasc.ie/rss/                     │
  │ [RSS]  Canal Rural（巴西）      https://www.canalrural.com.br/feed/             │
  │ [RSS]  Beefpoint（巴西）        https://www.beefpoint.com.br/feed/              │
  │ [RSS]  Infocampo（阿根廷）      https://www.infocampo.com.ar/feed/              │
  │ [RSS]  Todo Agro（阿根廷）      https://www.todoagro.com.ar/feed/               │
  │ [HTML] AgWeb（美）              https://www.agweb.com/news/livestock            │
  │ [HTML] AHDB（英）               https://ahdb.org.uk/news                        │
  │ [HTML] Beef+Lamb NZ             https://beeflambnz.com/news                     │
  │ [HTML] DTN Progressive Farmer   https://www.dtnpf.com/agriculture/web/ag/...   │
  │ [HTML] Global Meat News（英）   https://www.globalmeatnews.com/News/Beef        │
  │ [HTML] Farming UK（英）         https://www.farminguk.com/news/cattle           │
  │ [HTML] Scot Consultoria（巴西） https://www.scotconsultoria.com.br/noticias/    │
  │ [HTML] Rabobank（荷兰）         https://www.rabobank.com/knowledge               │
  │ [HTML] CattleTicker（美）       https://cattleticker.com/                       │
  │ [HTML] Tridge（全球）           https://dir.tridge.com/market-insights/category/beef │
  │ [HTML] Noticias Agricolas（巴西） https://www.noticiasagricolas.com.br/          │ ← 新增
  │ [HTML] Jornal de Brasilia（巴西） https://jornaldebrasilia.com.br/               │ ← 新增
  │ [HTML] Nebraska Public Media（美） https://nebraskapublicmedia.org/en/news/news-articles/ │ ← 新增
  │ ── 2026-08-17 新增 ────────────────────────────────────────────────────────────── │
  │ [RSS]  Farmnews（巴西）        https://www.farmnews.com.br/feed/                 │
  │ [RSS]  ABIEC（巴西）           https://www.abiec.com.br/feed/                    │
  │ [RSS]  Alberta Beef（加）      https://www.albertabeef.org/feed/                 │
  │ [RSS]  AG Daily（美）          https://www.agdaily.com/feed/                     │
  │ [RSS]  Western Producer（加）  https://www.producer.com/feed/                    │
  │ [RSS]  Ars Technica（美）      https://feeds.arstechnica.com/arstechnica/index   │
  │ [RSS]  24 Hours Worlds         https://24hoursworlds.com/feed/                   │
  │ [HTML] The Beef Site           https://www.thebeefsite.com/markets               │
  │ [HTML] CEPEA/Esalq（巴西）     https://www.cepea.esalq.usp.br/br/noticias        │
  │ [HTML] B3（巴西）              https://www.b3.com.br/pt_br/noticias/             │
  │ [HTML] Agrifatto（巴西）       https://www.agrifatto.com.br/noticias/            │
  │ [HTML] Portal GHF（巴西）      https://www.portalghf.com.br/                     │
  │ [HTML] Canfax（加拿大）        https://www.canfax.ca/                            │
  │ [HTML] USDA APHIS（美）        https://www.aphis.usda.gov/aphis/newsroom/news    │
  │ [HTML] USDA 主站（美）         https://www.usda.gov/media/news                   │
  │ [HTML] Screwworm（美）         https://www.screwworm.gov/                        │
  │ [HTML] Reuters 商品（美）      https://www.reuters.com/markets/commodities/      │
  │ [HTML] Ag Bull（美）           https://www.agbull.com/                           │
  │ [HTML] Market to Market（美）  https://www.markettomarket.org/episodes/          │
  │ [HTML] 9News（美）             https://www.9news.com/news                        │
  │ [HTML] CDC（美）               https://www.cdc.gov/media/releases.html           │
  │ [HTML] Blasina y Asociados     https://blasinayasociados.com/                    │
  │ [HTML] Marfrig IR（巴西）      https://ri.marfrig.com.br/                        │
  │ [HTML] Minerva IR（巴西）      https://ri.minervafoods.com/                      │
  │ [HTML] Globe and Mail（加）    https://www.theglobeandmail.com/business/         │
  └──────────────────────────────────────────────────────────────────────────────────┘

网络：
  - use_proxy=True 的源走 http://127.0.0.1:7890
  - 其余直连，均设置 dont_verify_ssl=True 避免证书错误
"""

import logging
import re
from datetime import datetime
from email.utils import parsedate_to_datetime  # RFC-2822 解析
from urllib.parse import urljoin

import scrapy
from bs4 import BeautifulSoup

from backend.src.apps.beef_crawler.scrapy_spiders.beef_project.beef_keywords import (
    is_beef_related,
    is_beef_related_en,
    is_beef_related_es,
    is_beef_related_pt,
    is_valid_article_url,
)
from backend.src.apps.beef_crawler.scrapy_spiders.beef_project.items import ArticleItem

logger = logging.getLogger(__name__)

_COMMON_UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36"
)

# ──────────────────────────────────────────────────────────────
# RSS 源配置表
# ──────────────────────────────────────────────────────────────
RSS_SOURCES: list[dict] = [
    # ── Beef Central（澳大利亚）── 已验证 HTTP 200，10 条条目
    {
        "name": "beef_central",
        "source": "Beef Central（澳大利亚）",
        "category": "新闻",
        "rss_url": "https://www.beefcentral.com/feed/",
        "lang": "en",
        "use_proxy": True,
        "max_items": 30,
        "fetch_detail": False,
    },
    # ── The Cattle Site — all.rss 正确地址，500 条条目
    {
        "name": "thecattlesite",
        "source": "The Cattle Site（英国）",
        "category": "行业资讯",
        "rss_url": "https://www.thecattlesite.com/all.rss",
        "lang": "en",
        "use_proxy": True,
        "max_items": 30,
        "fetch_detail": False,
    },
    # ── Beef Magazine（美国，替代 Beef2Live）
    {
        "name": "beef_magazine",
        "source": "Beef Magazine（美国）",
        "category": "新闻",
        "rss_url": "https://www.beefmagazine.com/rss.xml",
        "lang": "en",
        "use_proxy": True,
        "max_items": 25,
        "fetch_detail": False,
    },
    # ── High Plains Journal Livestock — 美国中西部养牛重要来源，8 条
    {
        "name": "hpj_livestock",
        "source": "High Plains Journal（美国）",
        "category": "市场动态",
        "rss_url": "https://hpj.com/category/livestock/feed/",
        "lang": "en",
        "use_proxy": True,
        "max_items": 20,
        "fetch_detail": False,
    },
    # ── Western Livestock Journal — 429 速率限制，Spider 层加延迟（DOWNLOAD_DELAY=3）
    {
        "name": "wlj",
        "source": "Western Livestock Journal（美国）",
        "category": "市场动态",
        "rss_url": "https://www.wlj.net/feed/",
        "lang": "en",
        "use_proxy": True,
        "max_items": 20,
        "fetch_detail": False,
        # 注：WLJ 有速率限制，settings.py 中需设 DOWNLOAD_DELAY >= 3
    },
    # ── TSCRA（德克萨斯州牧场主）— 10 条
    {
        "name": "tscra",
        "source": "TSCRA Cattle Raisers（美国德州）",
        "category": "行业资讯",
        "rss_url": "https://tscra.org/category/crblog/feed/",
        "lang": "en",
        "use_proxy": True,
        "max_items": 15,
        "fetch_detail": False,
    },
    # ── Angus Australia（替代 Angus Beef Bulletin）
    {
        "name": "angus_australia",
        "source": "Angus Australia",
        "category": "行业资讯",
        "rss_url": "https://www.angusaustralia.com.au/rss",
        "lang": "en",
        "use_proxy": True,
        "max_items": 20,
        "fetch_detail": False,
    },
    # ── Farm Progress（替代 Reuters 和 agriculture.com/rss 404）
    # — farmprogress.com/rss.xml 正常，50 条
    {
        "name": "farm_progress",
        "source": "Farm Progress（美国）",
        "category": "新闻",
        "rss_url": "https://www.farmprogress.com/rss.xml",
        "lang": "en",
        "use_proxy": True,
        "max_items": 20,
        "fetch_detail": False,
    },
    # ── USDA NASS News — 美国农业部统计服务，313 条，涵盖牛肉/畜牧统计报告
    {
        "name": "usda_nass",
        "source": "USDA NASS（美国农业部）",
        "category": "数据报告",
        "rss_url": "http://www.nass.usda.gov/rss/news.xml",
        "lang": "en",
        "use_proxy": True,
        "max_items": 20,
        "fetch_detail": False,
    },
    # ── Agriland.ie — 爱尔兰农业新闻权威媒体，80 条/次，涵盖牛肉/畜牧
    {
        "name": "agriland",
        "source": "Agriland.ie（爱尔兰）",
        "category": "新闻",
        "rss_url": "https://www.agriland.ie/feed/",
        "lang": "en",
        "use_proxy": True,
        "max_items": 25,
        "fetch_detail": False,
    },
    # ── Irish Times — 爱尔兰主流大报，20 条/次，关键词过滤肉牛相关
    {
        "name": "irish_times",
        "source": "Irish Times（爱尔兰）",
        "category": "新闻",
        "rss_url": "https://www.irishtimes.com/cmlink/news-1.1319192",
        "lang": "en",
        "use_proxy": True,
        "max_items": 15,
        "fetch_detail": False,
    },
    # ── Teagasc — 爱尔兰农业与食品发展局，官方研究机构，RSS 有效
    {
        "name": "teagasc",
        "source": "Teagasc（爱尔兰农业局）",
        "category": "数据报告",
        "rss_url": "https://www.teagasc.ie/rss/",
        "lang": "en",
        "use_proxy": True,
        "max_items": 15,
        "fetch_detail": False,
    },
    # ── Canal Rural — 巴西农业电视/媒体，牧业覆盖广，RSS 有效（葡语）
    {
        "name": "canal_rural",
        "source": "Canal Rural（巴西）",
        "category": "新闻",
        "rss_url": "https://www.canalrural.com.br/feed/",
        "lang": "pt",
        "use_proxy": True,
        "max_items": 20,
        "fetch_detail": False,
    },
    # ── Beefpoint — 巴西肉牛行业专业媒体，10 条/次（葡语）
    {
        "name": "beefpoint_br",
        "source": "Beefpoint（巴西）",
        "category": "行业资讯",
        "rss_url": "https://www.beefpoint.com.br/feed/",
        "lang": "pt",
        "use_proxy": True,
        "max_items": 20,
        "fetch_detail": False,
    },
    # ── Infocampo — 阿根廷农业/畜牧资讯，16 条/次（西语）
    {
        "name": "infocampo_ar",
        "source": "Infocampo（阿根廷）",
        "category": "市场动态",
        "rss_url": "https://www.infocampo.com.ar/feed/",
        "lang": "es",
        "use_proxy": True,
        "max_items": 20,
        "fetch_detail": False,
    },
    # ── Todo Agro — 阿根廷农业综合资讯，10 条/次，有牛肉/出口内容（西语）
    {
        "name": "todoagro_ar",
        "source": "Todo Agro（阿根廷）",
        "category": "市场动态",
        "rss_url": "https://www.todoagro.com.ar/feed/",
        "lang": "es",
        "use_proxy": True,
        "max_items": 15,
        "fetch_detail": False,
    },
    # ── Farmnews — 巴西农业资讯门户，牛肉/畜牧覆盖广，RSS 有效（葡语）
    {
        "name": "farmnews_br",
        "source": "Farmnews（巴西）",
        "category": "市场动态",
        "rss_url": "https://www.farmnews.com.br/feed/",
        "lang": "pt",
        "use_proxy": True,
        "max_items": 20,
        "fetch_detail": False,
    },
    # ── ABIEC — 巴西牛肉出口协会官方资讯，RSS 有效（葡语）
    {
        "name": "abiec_br",
        "source": "ABIEC（巴西牛肉出口协会）",
        "category": "行业资讯",
        "rss_url": "https://www.abiec.com.br/feed/",
        "lang": "pt",
        "use_proxy": True,
        "max_items": 20,
        "fetch_detail": False,
    },
    # ── Alberta Beef Producers — 加拿大阿尔伯塔肉牛产业协会，RSS 有效（英语）
    {
        "name": "alberta_beef",
        "source": "Alberta Beef Producers（加拿大）",
        "category": "行业资讯",
        "rss_url": "https://www.albertabeef.org/feed/",
        "lang": "en",
        "use_proxy": True,
        "max_items": 20,
        "fetch_detail": False,
    },
    # ── AG Daily — 美国农业新闻综合门户，WordPress /feed/（英语）
    {
        "name": "agdaily",
        "source": "AG Daily（美国）",
        "category": "新闻",
        "rss_url": "https://www.agdaily.com/feed/",
        "lang": "en",
        "use_proxy": True,
        "max_items": 20,
        "fetch_detail": False,
    },
    # ── The Western Producer — 加拿大西部农业报纸，WordPress /feed/（英语）
    {
        "name": "producer",
        "source": "The Western Producer（加拿大）",
        "category": "新闻",
        "rss_url": "https://www.producer.com/feed/",
        "lang": "en",
        "use_proxy": True,
        "max_items": 20,
        "fetch_detail": False,
    },
    # ── Ars Technica — 科技媒体，覆盖替代蛋白/合成生物学等牛肉产业关联议题（英语）
    {
        "name": "arstechnica",
        "source": "Ars Technica（美国·科技）",
        "category": "新闻",
        "rss_url": "https://feeds.arstechnica.com/arstechnica/index",
        "lang": "en",
        "use_proxy": True,
        "max_items": 15,
        "fetch_detail": False,
    },
    # ── 24 Hours Worlds — 国际资讯聚合站，RSS 有效（英语）
    {
        "name": "24hoursworlds",
        "source": "24 Hours Worlds（国际聚合）",
        "category": "新闻",
        "rss_url": "https://24hoursworlds.com/feed/",
        "lang": "en",
        "use_proxy": True,
        "max_items": 15,
        "fetch_detail": False,
    },
    # ── 以下为无 RSS Feed 的源，通过 HTML_SOURCES 独立处理（见下方配置表）
    # AHDB / Beef+Lamb NZ 已移至 HTML_SOURCES
]

# ──────────────────────────────────────────────────────────────
# HTML 列表页源配置表（无 RSS，直接爬列表页）
# ──────────────────────────────────────────────────────────────
HTML_SOURCES: list[dict] = [
    # ── AgWeb — RSS 403，改用 HTML 列表页，Spider 层需 curl_cffi impersonate
    {
        "name": "agweb",
        "source": "AgWeb（美国）",
        "category": "新闻",
        "list_url": "https://www.agweb.com/news/livestock",
        "lang": "en",
        "use_proxy": True,
        "max_items": 25,
        "use_curl": True,
        "item_sel": "article, div[class*='article'], div[class*='news-item']",
        "title_sel": "h2 a, h3 a, a[href*='/news/']",
        "date_sel": "time[datetime], span[class*='date'], div[class*='date']",
        "summary_sel": "p[class*='summary'], p[class*='excerpt'], p[class*='intro']",
        "next_page_sel": "a[rel='next'], a.next, li.next a, a[aria-label='Next']",
    },
    # ── AHDB — 无 RSS，HTML 列表页
    {
        "name": "ahdb",
        "source": "AHDB（英国）",
        "category": "数据报告",
        "list_url": "https://ahdb.org.uk/news",
        "lang": "en",
        "use_proxy": True,
        "max_items": 20,
        "item_sel": "article, div.news-item, li.news",
        "title_sel": "h2 a, h3 a, a.title",
        "date_sel": "time[datetime], span.date, p.date",
        "summary_sel": "p.summary, p.intro, div.summary",
        "next_page_sel": "a[rel='next'], a.next, li.next a",
    },
    # ── Beef+Lamb New Zealand — 无 RSS，HTML 列表页
    {
        "name": "beef_lamb_nz",
        "source": "Beef+Lamb New Zealand",
        "category": "行业资讯",
        "list_url": "https://beeflambnz.com/news",
        "lang": "en",
        "use_proxy": True,
        "max_items": 20,
        "item_sel": "article, div.news-card, div.view-row",
        "title_sel": "h2 a, h3 a, a.news-title",
        "date_sel": "time[datetime], span.date, div.date",
        "summary_sel": "p.summary, div.field-body p",
        "next_page_sel": "a[rel='next'], li.pager__item--next a, a.next",
    },
    # ── DTN Progressive Farmer Livestock — 美国最大农业信息平台之一，无公开 RSS
    {
        "name": "dtn_livestock",
        "source": "DTN Progressive Farmer（美国）",
        "category": "市场动态",
        "list_url": "https://www.dtnpf.com/agriculture/web/ag/livestock",
        "lang": "en",
        "use_proxy": True,
        "max_items": 20,
        "use_curl": True,
        "item_sel": "article",
        "title_sel": "h2 a, h3 a",
        "date_sel": "time[datetime]",
        "summary_sel": "p",
        "next_page_sel": "a[rel='next'], a.next-page, li.next a",
    },
    # ── Global Meat News Beef — 全球肉类行业权威媒体（英国），无原生 RSS
    {
        "name": "global_meat_news",
        "source": "Global Meat News（英国）",
        "category": "行业资讯",
        "list_url": "https://www.globalmeatnews.com/News/Beef",
        "lang": "en",
        "use_proxy": True,
        "max_items": 20,
        "use_curl": True,
        "item_sel": "article",
        "title_sel": "h2.story-item-text-headline a, h2 a, h3 a",
        "date_sel": "div.story-item-text-date-author, time[datetime], span[class*='date']",
        "summary_sel": "p",
        "next_page_sel": "a[rel='next'], a.pager__next, li.next a",
    },
    # ── Farming UK Cattle — 英国农业新闻，cattle 分类，无原生 RSS
    {
        "name": "farming_uk",
        "source": "Farming UK（英国）",
        "category": "新闻",
        "list_url": "https://www.farminguk.com/news/cattle",
        "lang": "en",
        "use_proxy": True,
        "max_items": 20,
        "use_curl": True,
        "item_sel": "li[class*='item'], article",
        "title_sel": "a[href*='/news/']",
        "date_sel": "time[datetime], span[class*='date'], div[class*='date']",
        "summary_sel": "p[class*='summary'], p[class*='intro'], p",
        "next_page_sel": "a[rel='next'], a.next, li.next a",
    },
    # ── Scot Consultoria — 由独立 Spider (scot_consultoria.py) 负责，不在此重复
    # ── Rabobank — 荷兰合作银行，全球牛肉季度报告权威来源
    # 覆盖：全球牛肉市场分析、季度报告、区域市场展望
    {
        "name": "rabobank",
        "source": "Rabobank（荷兰）",
        "category": "数据报告",
        "list_url": "https://www.rabobank.com/knowledge",
        "lang": "en",
        "use_proxy": True,
        "max_items": 15,
        "use_curl": True,
        "item_sel": "article, div.kb-article-card, div.news-item",
        "title_sel": "h2 a, h3 a, a[href*='/knowledge/']",
        "date_sel": "time[datetime], span.date, div.date",
        "summary_sel": "p.summary, p.intro, div.intro",
        "next_page_sel": "a[rel='next'], a.next, li.next a",
    },
    # ── CattleTicker — 美国牛价和市场新闻权威来源
    # 覆盖：活牛价格、期货市场、行业新闻
    {
        "name": "cattleticker",
        "source": "CattleTicker（美国）",
        "category": "市场动态",
        "list_url": "https://cattleticker.com/",
        "lang": "en",
        "use_proxy": True,
        "max_items": 20,
        "use_curl": True,
        "item_sel": "article, div.post-item, div.entry-content",
        "title_sel": "h2 a, h3 a, a[href*='/20']",
        "date_sel": "time[datetime], span.date, div.date",
        "summary_sel": "p, div.excerpt",
        "next_page_sel": "a[rel='next'], a.next, nav a",
    },
    # ── Tridge — 全球农产品贸易数据平台，牛肉新闻和市场分析
    # 覆盖：全球牛肉贸易、市场周报、价格趋势
    {
        "name": "tridge",
        "source": "Tridge（全球）",
        "category": "行业资讯",
        "list_url": "https://dir.tridge.com/market-insights/category/beef",
        "lang": "en",
        "use_proxy": True,
        "max_items": 25,
        "use_curl": True,
        "item_sel": "article, div.insight-item, div.news-item",
        "title_sel": "h2 a, h3 a, a[href*='/market-insights/']",
        "date_sel": "time[datetime], span.date, div.date",
        "summary_sel": "p.summary, p.intro, div.description",
        "next_page_sel": "a[rel='next'], a.next, button.load-more",
    },
    # ── Noticias Agricolas — 巴西农业新闻网站，牛肉频道
    # 覆盖：巴西牛肉出口、市场行情、养殖业新闻
    {
        "name": "noticiasagricolas",
        "source": "Noticias Agricolas（巴西）",
        "category": "市场动态",
        "list_url": "https://www.noticiasagricolas.com.br/noticias/carnes/",
        "lang": "pt",
        "use_proxy": True,
        "max_items": 30,
        "use_curl": True,
        "item_sel": "div.news-item, article, li.item",
        "title_sel": "h2 a, h3 a, a.titulo, a[href*='/carne']",
        "date_sel": "span.data, time, div.data",
        "summary_sel": "p, div.resumo, div.excerpt",
        "next_page_sel": "a.prox, a[href*='?p='], li.next a",
    },
    # ── Journal de Brasilia — 巴西利亚日报，经济版块
    # 覆盖：巴西经济、牛肉贸易、农业政策
    {
        "name": "jornaldebrasilia",
        "source": "Jornal de Brasilia（巴西）",
        "category": "行业资讯",
        "list_url": "https://jornaldebrasilia.com.br/noticias/economia/",
        "lang": "pt",
        "use_proxy": True,
        "max_items": 25,
        "use_curl": True,
        "item_sel": "article, div.post-item, div.news-item",
        "title_sel": "h2 a, h3 a, a.titulo",
        "date_sel": "time, span.data, div.data",
        "summary_sel": "p, div.resumo, div.excerpt",
        "next_page_sel": "a.proxima, a[href*='page'], li.next a",
    },
    # ── Datamar News — 拉美海运与贸易情报平台（含牛肉出口与市场分析）
    {
        "name": "datamarnews",
        "source": "Datamar News（拉美）",
        "category": "市场动态",
        "list_url": "https://datamarnews.com/noticias/",
        "lang": "es",
        "use_proxy": True,
        "max_items": 25,
        "use_curl": True,
        "item_sel": "article, div.post, div.td-module-container",
        "title_sel": "h2 a, h3 a, a[href*='/noticias/']",
        "date_sel": "time[datetime], span.td-post-date, span.date",
        "summary_sel": "p, div.td-excerpt, div.excerpt",
        "next_page_sel": "a.next, a[rel='next'], li.next a",
    },
    # ── Nebraska Public Media — 内布拉斯加公共媒体（美国），综合新闻中含牛肉/畜牧内容
    {
        "name": "nebraska_public_media",
        "source": "Nebraska Public Media（美国）",
        "category": "新闻",
        "list_url": "https://nebraskapublicmedia.org/en/news/news-articles/",
        "lang": "en",
        "use_proxy": True,
        "max_items": 25,
        "item_sel": "ul.search-results li",
        "title_sel": "a[href*='/news-articles/']",
        "date_sel": "em",
        "summary_sel": "",
        "next_page_sel": "nav.pager__container a[href*='?p=']",
    },
    # ── The Beef Site Markets — 国际肉牛/牛肉市场资讯站（英语）
    {
        "name": "thebeefsite",
        "source": "The Beef Site（英国）",
        "category": "市场动态",
        "list_url": "https://www.thebeefsite.com/markets",
        "lang": "en",
        "use_proxy": True,
        "max_items": 20,
        "use_curl": True,
        "item_sel": "article, div.news-item, li.news, div.article",
        "title_sel": "h2 a, h3 a, a[href*='/markets/']",
        "date_sel": "time[datetime], span.date, div.date",
        "summary_sel": "p, div.excerpt, div.summary",
        "next_page_sel": "a[rel='next'], a.next, li.next a",
    },
    # ── CEPEA/Esalq — 巴西农业经济研究中心，牛肉价格/市场研究权威（葡语）
    {
        "name": "cepea_br",
        "source": "CEPEA/Esalq（巴西）",
        "category": "数据报告",
        "list_url": "https://www.cepea.esalq.usp.br/br/noticias",
        "lang": "pt",
        "use_proxy": True,
        "max_items": 20,
        "use_curl": True,
        "item_sel": "article, div.noticia, div.news-item, li",
        "title_sel": "h2 a, h3 a, a[href*='/noticia']",
        "date_sel": "time[datetime], span.data, span.date",
        "summary_sel": "p, div.resumo, div.excerpt",
        "next_page_sel": "a[rel='next'], a.next, li.next a",
    },
    # ── B3 — 巴西证券交易所，牛肉期货/上市肉类企业动态（葡语）
    {
        "name": "b3_br",
        "source": "B3（巴西证券交易所）",
        "category": "市场动态",
        "list_url": "https://www.b3.com.br/pt_br/noticias/",
        "lang": "pt",
        "use_proxy": True,
        "max_items": 20,
        "use_curl": True,
        "item_sel": "article, div.noticia, div.news-item, div.item",
        "title_sel": "h2 a, h3 a, a[href*='/noticias/']",
        "date_sel": "time[datetime], span.data, span.date",
        "summary_sel": "p, div.resumo, div.excerpt",
        "next_page_sel": "a[rel='next'], a.next, li.next a",
    },
    # ── Agrifatto — 巴西肉牛产业咨询机构，市场报告与行情（葡语）
    {
        "name": "agrifatto_br",
        "source": "Agrifatto（巴西）",
        "category": "市场动态",
        "list_url": "https://www.agrifatto.com.br/noticias/",
        "lang": "pt",
        "use_proxy": True,
        "max_items": 20,
        "use_curl": True,
        "item_sel": "article, div.noticia, div.news-item, div.post",
        "title_sel": "h2 a, h3 a, a[href*='/noticias/']",
        "date_sel": "time[datetime], span.data, span.date",
        "summary_sel": "p, div.resumo, div.excerpt",
        "next_page_sel": "a[rel='next'], a.next, li.next a",
    },
    # ── Portal GHF — 巴西农业资讯门户（葡语）
    {
        "name": "portalghf_br",
        "source": "Portal GHF（巴西）",
        "category": "行业资讯",
        "list_url": "https://www.portalghf.com.br/",
        "lang": "pt",
        "use_proxy": True,
        "max_items": 20,
        "use_curl": True,
        "item_sel": "article, div.noticia, div.news-item, div.post",
        "title_sel": "h2 a, h3 a, a[href*='/noticia']",
        "date_sel": "time[datetime], span.data, span.date",
        "summary_sel": "p, div.resumo, div.excerpt",
        "next_page_sel": "a[rel='next'], a.next, li.next a",
    },
    # ── Canfax — 加拿大西部牛价与市场权威数据源（英语）
    {
        "name": "canfax",
        "source": "Canfax（加拿大）",
        "category": "市场动态",
        "list_url": "https://www.canfax.ca/",
        "lang": "en",
        "use_proxy": True,
        "max_items": 15,
        "use_curl": True,
        "item_sel": "article, div.news-item, li.news, div.article",
        "title_sel": "h2 a, h3 a, a[href*='/news']",
        "date_sel": "time[datetime], span.date, div.date",
        "summary_sel": "p, div.excerpt, div.summary",
        "next_page_sel": "a[rel='next'], a.next, li.next a",
    },
    # ── USDA APHIS — 美国动植物检疫局，螺旋蝇/疫病新闻（英语）
    {
        "name": "aphis",
        "source": "USDA APHIS（美国动植物检疫局）",
        "category": "数据报告",
        "list_url": "https://www.aphis.usda.gov/aphis/newsroom/news",
        "lang": "en",
        "use_proxy": True,
        "max_items": 20,
        "use_curl": True,
        "item_sel": "article, div.news-item, li.news, div.view-row",
        "title_sel": "h2 a, h3 a, a[href*='/newsroom/']",
        "date_sel": "time[datetime], span.date, div.date",
        "summary_sel": "p, div.excerpt, div.summary",
        "next_page_sel": "a[rel='next'], li.pager__item--next a, a.next",
    },
    # ── USDA 主站新闻 — 美国农业部新闻发布（英语）
    {
        "name": "usda_main",
        "source": "USDA（美国农业部主站）",
        "category": "数据报告",
        "list_url": "https://www.usda.gov/media/news",
        "lang": "en",
        "use_proxy": True,
        "max_items": 20,
        "use_curl": True,
        "item_sel": "article, div.news-item, li.news, div.view-row",
        "title_sel": "h2 a, h3 a, a[href*='/media/']",
        "date_sel": "time[datetime], span.date, div.date",
        "summary_sel": "p, div.excerpt, div.summary",
        "next_page_sel": "a[rel='next'], li.pager__item--next a, a.next",
    },
    # ── Screwworm Program — 美国螺旋蝇根除计划（肉牛疫病，英语）
    {
        "name": "screwworm",
        "source": "Screwworm Program（美国螺旋蝇计划）",
        "category": "数据报告",
        "list_url": "https://www.screwworm.gov/",
        "lang": "en",
        "use_proxy": True,
        "max_items": 15,
        "use_curl": True,
        "item_sel": "article, div.news-item, li.news, div.article",
        "title_sel": "h2 a, h3 a, a[href*='/news']",
        "date_sel": "time[datetime], span.date, div.date",
        "summary_sel": "p, div.excerpt, div.summary",
        "next_page_sel": "a[rel='next'], a.next, li.next a",
    },
    # ── Reuters Commodities — 路透大宗商品频道（综合，靠关键词过滤，英语）
    {
        "name": "reuters_commodities",
        "source": "Reuters（路透·大宗商品）",
        "category": "新闻",
        "list_url": "https://www.reuters.com/markets/commodities/",
        "lang": "en",
        "use_proxy": True,
        "max_items": 15,
        "use_curl": True,
        "item_sel": "article, div.story, div[class*='story'], div[data-testid='story']",
        "title_sel": "h2 a, h3 a, a[href*='/markets/']",
        "date_sel": "time[datetime], span[class*='date']",
        "summary_sel": "p",
        "next_page_sel": "",
    },
    # ── Ag Bull — 美国农产品/活牛市场资讯（英语）
    {
        "name": "agbull",
        "source": "Ag Bull（美国）",
        "category": "市场动态",
        "list_url": "https://www.agbull.com/",
        "lang": "en",
        "use_proxy": True,
        "max_items": 20,
        "use_curl": True,
        "item_sel": "article, div.post, div.news-item, li",
        "title_sel": "h2 a, h3 a, a[href*='/20']",
        "date_sel": "time[datetime], span.date, div.date",
        "summary_sel": "p, div.excerpt",
        "next_page_sel": "a[rel='next'], a.next, li.next a",
    },
    # ── Market to Market — 美国 PBS 农业电视节目，牛肉/畜牧市场专题（英语）
    {
        "name": "markettomarket",
        "source": "Market to Market（美国·PBS）",
        "category": "行业资讯",
        "list_url": "https://www.markettomarket.org/episodes/",
        "lang": "en",
        "use_proxy": True,
        "max_items": 20,
        "use_curl": True,
        "item_sel": "article, div.episode, div.news-item, li",
        "title_sel": "h2 a, h3 a, a[href*='/episodes/']",
        "date_sel": "time[datetime], span.date, div.date",
        "summary_sel": "p, div.excerpt",
        "next_page_sel": "a[rel='next'], a.next, li.next a",
    },
    # ── 9News — 美国科罗拉多地方新闻（肉牛主产区，综合，靠关键词过滤，英语）
    {
        "name": "9news",
        "source": "9News（美国科罗拉多）",
        "category": "新闻",
        "list_url": "https://www.9news.com/news",
        "lang": "en",
        "use_proxy": True,
        "max_items": 15,
        "use_curl": True,
        "item_sel": "article, div.article, div[class*='story'], div.news-item",
        "title_sel": "h2 a, h3 a, a[href*='/article/']",
        "date_sel": "time[datetime], span[class*='date']",
        "summary_sel": "p",
        "next_page_sel": "",
    },
    # ── CDC — 美国疾控中心新闻发布（人畜共患病/食品安全，综合，英语）
    {
        "name": "cdc",
        "source": "CDC（美国疾控中心）",
        "category": "数据报告",
        "list_url": "https://www.cdc.gov/media/releases.html",
        "lang": "en",
        "use_proxy": True,
        "max_items": 15,
        "use_curl": True,
        "item_sel": "li.entry, div.news-item, article, li",
        "title_sel": "h2 a, h3 a, a[href*='/media/releases/']",
        "date_sel": "time[datetime], span.date, div.date",
        "summary_sel": "p",
        "next_page_sel": "",
    },
    # ── Blasina y Asociados — 乌拉圭/阿根廷牛肉产业咨询（西语）
    {
        "name": "blasina",
        "source": "Blasina y Asociados（乌拉圭/阿根廷）",
        "category": "行业资讯",
        "list_url": "https://blasinayasociados.com/",
        "lang": "es",
        "use_proxy": True,
        "max_items": 20,
        "use_curl": True,
        "item_sel": "article, div.noticia, div.news-item, div.post",
        "title_sel": "h2 a, h3 a, a[href*='/noticia']",
        "date_sel": "time[datetime], span.fecha, span.date",
        "summary_sel": "p, div.resumen, div.excerpt",
        "next_page_sel": "a[rel='next'], a.next, li.next a",
    },
    # ── Marfrig IR — 巴西肉类巨头 Marfrig 投资者关系公告（葡语）
    {
        "name": "marfrig_ri",
        "source": "Marfrig IR（巴西）",
        "category": "行业资讯",
        "list_url": "https://ri.marfrig.com.br/",
        "lang": "pt",
        "use_proxy": True,
        "max_items": 20,
        "use_curl": True,
        "item_sel": "article, div.noticia, div.news-item, li",
        "title_sel": "h2 a, h3 a, a[href*='/noticia'], a[href*='/news']",
        "date_sel": "time[datetime], span.data, span.date",
        "summary_sel": "p, div.resumo, div.excerpt",
        "next_page_sel": "a[rel='next'], a.next, li.next a",
    },
    # ── Minerva Foods IR — 巴西肉类巨头 Minerva 投资者关系公告（葡语）
    {
        "name": "minerva_ri",
        "source": "Minerva Foods IR（巴西）",
        "category": "行业资讯",
        "list_url": "https://ri.minervafoods.com/",
        "lang": "pt",
        "use_proxy": True,
        "max_items": 20,
        "use_curl": True,
        "item_sel": "article, div.noticia, div.news-item, li",
        "title_sel": "h2 a, h3 a, a[href*='/noticia'], a[href*='/news']",
        "date_sel": "time[datetime], span.data, span.date",
        "summary_sel": "p, div.resumo, div.excerpt",
        "next_page_sel": "a[rel='next'], a.next, li.next a",
    },
    # ── The Globe and Mail Business — 加拿大商业新闻（综合，靠关键词过滤，英语）
    {
        "name": "globeandmail",
        "source": "The Globe and Mail（加拿大）",
        "category": "新闻",
        "list_url": "https://www.theglobeandmail.com/business/",
        "lang": "en",
        "use_proxy": True,
        "max_items": 15,
        "use_curl": True,
        "item_sel": "article, div.c-article-card, div.news-item, li",
        "title_sel": "h2 a, h3 a, a[href*='/business/']",
        "date_sel": "time[datetime], span.date, div.date",
        "summary_sel": "p",
        "next_page_sel": "",
    },
    # ── WATTAgNet — WATT Global Media 旗下畜牧/禽类/饲料行业媒体（美国），全站 Cloudflare 拦截，走代理 + curl_cffi；
    #    含大量 poultry/feed 内容，加严畜牧词过滤（与综合新闻源同逻辑）
    {
        "name": "wattagnet",
        "source": "WATTAgNet（美国）",
        "category": "行业资讯",
        "list_url": "https://www.wattagnet.com/meat",
        "lang": "en",
        "use_proxy": True,
        "max_items": 20,
        "use_curl": True,
        "item_sel": "article, div.views-row, div.article-card, div.news-item",
        "title_sel": "h2 a, h3 a, a[href*='/articles/'], a[href*='/meat/']",
        "date_sel": "time[datetime], span.date, div.date",
        "summary_sel": "p, div.field--name-body, div.summary",
        "next_page_sel": "a[rel='next'], li.pager__item--next a, a.next",
    },
]

# ──────────────────────────────────────────────────────────────
# 通用 RSS Spider
# ──────────────────────────────────────────────────────────────


class RssBeefSpider(scrapy.Spider):
    """
    通用 RSS/Atom Spider — 遍历 RSS_SOURCES 配置表批量抓取。

    启动方式：
        scrapy crawl rss_beef
    或通过 runner.py 统一调度。
    """

    name = "rss_beef"
    # source / category 由每条 Feed 配置决定，此处无需统一设置
    source = "RSS聚合"
    category = "新闻"

    custom_settings = {
        "DOWNLOAD_DELAY": 2.0,  # WLJ 等有速率限制，需 >= 2s
        "RANDOMIZE_DOWNLOAD_DELAY": True,  # 实际 1x ~ 2x 随机
        "CONCURRENT_REQUESTS": 2,  # 并发降低避免触发 429
        "DOWNLOAD_TIMEOUT": 60,  # 增加超时时间到60秒，避免慢速源卡住
        "RETRY_TIMES": 2,  # 减少重试次数，快速失败
        "RETRY_DELAY": 1.0,  # 重试间隔1秒
    }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # {source_name: count}  每个 Feed 独立计数
        self._counts: dict[str, int] = {}
        # per_spider_limits：{spider_name: limit} 由调度器通过 spider_opened 信号设置
        # 每个 Spider（rss_beef/wechat_mp 等）可独立配置自己的限制
        self._per_spider_limits: dict[str, int] = {}
        # 跟踪所有待处理的源
        self._pending_sources: set[str] = set()
        self._total_sources: int = 0
        self._completed_sources: int = 0
        # 跟踪每个源是否有待处理的翻页请求
        self._pending_pages: dict[str, bool] = {}
        # 日期范围过滤（由调度器子进程注入）
        self._start_date: str = ""
        self._end_date: str = ""

    def _is_within_date_range(self, pub_date: str) -> bool:
        """判断文章日期是否在设定的日期范围内（与 BeefBaseMixin 同逻辑）。"""
        _start = self._start_date or ""
        _end = self._end_date or ""
        if not _start and not _end:
            return True
        if not pub_date:
            return False
        if _start and pub_date < _start:
            return False
        if _end and pub_date > _end:
            return False
        return True

    def _get_source_max_items(self, cfg: dict) -> int:
        """
        获取单个源的最大条数。
        优先级：per_spider_limits[源名] > 各源 max_items（默认 30）
        即 per_spider_limits 直接控制每个源的数量，互不干扰。
        """
        src_name = cfg["name"]
        # 如果调度器配置了此源的独立限制，使用它
        if self._per_spider_limits.get(src_name, 0) > 0:
            return self._per_spider_limits[src_name]
        # 否则使用各源自身配置的 max_items（不受全局影响）
        return cfg.get("max_items", 30)

    # ── 入口 ────────────────────────────────────────────────
    def start_requests(self):
        # 初始化跟踪状态
        all_sources = [cfg["name"] for cfg in RSS_SOURCES] + [cfg["name"] for cfg in HTML_SOURCES]
        self._pending_sources = set(all_sources)
        self._total_sources = len(all_sources)
        self._completed_sources = 0

        logger.info(f"[rss_beef] 开始处理 {self._total_sources} 个源...")

        # RSS 源
        for cfg in RSS_SOURCES:
            yield scrapy.Request(
                cfg["rss_url"],
                callback=self.parse_feed,
                meta={
                    "cfg": cfg,
                    "dont_verify_ssl": True,
                    "download_timeout": 60,  # 单个源60秒超时
                },
                headers={
                    "User-Agent": _COMMON_UA,
                    "Accept": "application/rss+xml,application/xml,text/xml,*/*",
                },
                errback=self._on_error,
                dont_filter=True,  # 不过滤重复请求
            )
        # HTML 列表页源（无 RSS 的站点）
        for cfg in HTML_SOURCES:
            use_curl: bool = cfg.get("use_curl", False)
            extra_meta: dict = {}
            if use_curl:
                # scrapy-curl-cffi 支持：impersonate 参数绕过 Cloudflare/WAF
                extra_meta["impersonate"] = "chrome"
            yield scrapy.Request(
                cfg["list_url"],
                callback=self.parse_html_list,
                meta={
                    "cfg": cfg,
                    "dont_verify_ssl": True,
                    "download_timeout": 60,  # 单个源60秒超时
                    **extra_meta,
                },
                headers={
                    "User-Agent": _COMMON_UA,
                    "Accept": "text/html,application/xhtml+xml,*/*;q=0.9",
                    "Accept-Language": "en-US,en;q=0.9",
                    "Accept-Encoding": "gzip, deflate, br",
                    "Cache-Control": "no-cache",
                    "Sec-Fetch-Dest": "document",
                    "Sec-Fetch-Mode": "navigate",
                    "Sec-Fetch-Site": "none",
                    "Upgrade-Insecure-Requests": "1",
                },
                errback=self._on_error,
                dont_filter=True,  # 不过滤重复请求
            )

    def _on_error(self, failure):
        """错误处理：记录失败并标记源为完成"""
        cfg = failure.request.meta.get("cfg", {})
        src_name = cfg.get("name", "?")

        # 获取错误详情
        if hasattr(failure, "value"):
            error_msg = str(failure.value)
        else:
            error_msg = str(failure)

        # 检查是否超时
        if "timeout" in error_msg.lower() or "timed out" in error_msg.lower():
            logger.warning(f"[rss_beef] {src_name}: 请求超时，跳过此源")
        else:
            logger.warning(f"[rss_beef] {src_name}: 请求失败 — {error_msg[:100]}")

        # 确保该源的计数存在，避免后续检查报错
        self._counts.setdefault(src_name, 0)

        # 标记源为已完成（即使失败）
        if src_name in self._pending_sources:
            self._pending_sources.discard(src_name)
            self._completed_sources += 1
            logger.info(f"[rss_beef] 源处理完成（失败）: {src_name} ({self._completed_sources}/{self._total_sources})")

    # ── 解析 Feed ────────────────────────────────────────────
    def parse_feed(self, response):
        """解析 RSS/Atom Feed（带异常处理）"""
        try:
            cfg: dict = response.meta["cfg"]
            src_name: str = cfg["name"]
            max_items: int = self._get_source_max_items(cfg)
            fetch_detail: bool = cfg.get("fetch_detail", False)
            lang: str = cfg.get("lang", "en")

            self._counts.setdefault(src_name, 0)

            # 解析 RSS/Atom XML（兼容两种格式）
            try:
                soup = BeautifulSoup(response.text, "xml")
            except Exception as _exc:
                logger.exception("Suppressed error in rss_spider")
                soup = BeautifulSoup(response.text, "lxml-xml")

            # RSS <item> 或 Atom <entry>
            entries = soup.find_all("item") or soup.find_all("entry")
            if not entries:
                logger.warning(f"[rss_beef] {src_name}: Feed 解析到 0 条 <item>/<entry>，响应长度={len(response.text)}")
                return

            found = 0
            for entry in entries:
                if self._counts[src_name] >= max_items:
                    break

                try:
                    title, url, pub_time, summary = self._extract_entry(entry)
                    if not title or not url:
                        continue

                    # 关键词过滤
                    check_text = (title + " " + summary).lower()
                    if not self._is_source_relevant(cfg, check_text, lang):
                        continue

                    # URL 有效性过滤：排除列表页、分页、分类页等
                    if not is_valid_article_url(url):
                        logger.debug(f"[{src_name}] 排除非详情页链接: {url}")
                        continue

                    # 日期范围过滤
                    if not self._is_within_date_range(pub_time):
                        logger.debug(f"[{src_name}] 日期 {pub_time!r} 不在范围内，跳过")
                        continue

                    self._counts[src_name] += 1
                    found += 1

                    if fetch_detail:
                        yield scrapy.Request(
                            url,
                            callback=self.parse_detail,
                            meta={
                                "cfg": cfg,
                                "title": title,
                                "pub_time": pub_time,
                                "summary": summary,
                                "dont_verify_ssl": True,
                                "download_timeout": 30,  # 详情页30秒超时
                            },
                            headers={"User-Agent": _COMMON_UA},
                            errback=self._on_error,
                            dont_filter=True,
                        )
                    else:
                        yield self._make_item(cfg, title, url, pub_time, summary)

                except Exception as e:
                    logger.warning(f"[rss_beef] {src_name}: 处理条目异常: {e}")
                    continue

            if found == 0 and len(entries) > 0:
                logger.warning(
                    f"[rss_beef] {src_name}: Feed 共 {len(entries)} 条但零命中 "
                    f"(lang={lang!r})，请检查关键词或 Feed 内容"
                )
            else:
                logger.info(
                    f"[rss_beef] {src_name}: Feed 共 {len(entries)} 条，"
                    f"通过过滤 {found} 条，累计 {self._counts[src_name]}"
                )

            # 标记源为已完成
            if src_name in self._pending_sources:
                self._pending_sources.discard(src_name)
                self._completed_sources += 1
                logger.info(f"[rss_beef] 源处理完成: {src_name} ({self._completed_sources}/{self._total_sources})")

        except Exception as e:
            cfg: dict = response.meta.get("cfg", {})
            src_name = cfg.get("name", "unknown")
            logger.error(f"[rss_beef] {src_name}: parse_feed 异常: {e}", exc_info=True)
            # 标记源为已完成（即使异常）
            if src_name in self._pending_sources:
                self._pending_sources.discard(src_name)
                self._completed_sources += 1
                logger.info(
                    f"[rss_beef] 源处理完成（异常）: {src_name} ({self._completed_sources}/{self._total_sources})"
                )

    # ── HTML 列表页解析（无 RSS 的站点）──────────────────────
    def parse_html_list(self, response):
        """解析 HTML 列表页（带异常处理）"""
        try:
            cfg: dict = response.meta["cfg"]
            src_name: str = cfg["name"]
            max_items: int = self._get_source_max_items(cfg)
            lang: str = cfg.get("lang", "en")
            self._counts.setdefault(src_name, 0)

            soup = BeautifulSoup(response.text, "html.parser")

            # 找到所有文章卡片
            cards = soup.select(cfg.get("item_sel", "article"))
            if not cards:
                # 回退：找所有有链接的 h2/h3
                cards = [
                    a.find_parent(["article", "li", "div"])
                    for a in soup.select("h2 a, h3 a")
                    if a.find_parent(["article", "li", "div"])
                ]
                cards = [c for c in cards if c]

            found = 0
            for card in cards:
                if self._counts[src_name] >= max_items:
                    break

                try:
                    # 标题 + URL
                    a_tag = card.select_one(cfg.get("title_sel", "h2 a, h3 a"))
                    if not a_tag:
                        a_tag = card.select_one("a[href]")
                    if not a_tag:
                        continue
                    title = a_tag.get_text(strip=True)
                    href = a_tag.get("href", "")
                    if not title or not href:
                        continue
                    url = href if href.startswith("http") else urljoin(cfg["list_url"], href)

                    # 关键词过滤（源级：综合新闻源加严，与 parse_feed 路径一致）
                    if not self._is_source_relevant(cfg, title.lower(), lang):
                        continue

                    # URL 有效性过滤：排除列表页、分页、分类页等
                    if not is_valid_article_url(url):
                        logger.debug(f"[{src_name}] 排除非详情页链接: {url}")
                        continue

                    # 日期提取
                    pub_time = ""
                    date_el = card.select_one(cfg.get("date_sel", "time[datetime]"))
                    if date_el:
                        raw = date_el.get("datetime", "") or date_el.get_text(strip=True)
                        pub_time = RssBeefSpider._parse_date(raw)
                    # 不 fallback 为今天 — 由 _is_within_date_range() 统一处理空日期：
                    # 有日期范围时跳过，无日期范围时通过

                except Exception as e:
                    logger.warning(f"[rss_beef] {src_name}: 处理卡片异常: {e}")
                    continue

                # 摘要（summary_sel 为空字符串时跳过选择器，避免 SelectorSyntaxError）
                summary_sel = cfg.get("summary_sel", "p")
                summ_el = card.select_one(summary_sel) if summary_sel else None
                summary = summ_el.get_text(strip=True)[:300] if summ_el else ""

                # 日期范围过滤
                if not self._is_within_date_range(pub_time):
                    logger.debug(f"[{src_name}] 日期 {pub_time!r} 不在范围内，跳过")
                    continue

                self._counts[src_name] += 1
                found += 1
                yield self._make_item(cfg, title, url, pub_time, summary)

            if found == 0:
                # 零命中：选择器可能与实际 DOM 不符，升级为 WARNING 便于排查
                logger.warning(
                    f"[rss_beef] {src_name}: HTML 列表页零命中 "
                    f"(item_sel={cfg.get('item_sel', '')!r}, "
                    f"title_sel={cfg.get('title_sel', '')!r}, "
                    f"HTTP {response.status}, 响应长度={len(response.text)}B)"
                )
            else:
                logger.info(f"[rss_beef] {src_name}: HTML 列表页找到 {found} 条，累计 {self._counts[src_name]}")

            # ── 翻页逻辑 ─────────────────────────────────────────────
            # 条件：1）配置了 next_page_sel  2）未达到 max_items
            next_page_sel = cfg.get("next_page_sel", "")
            has_next_page = False
            if (
                next_page_sel and self._counts[src_name] < max_items and found > 0  # 本页有实际收录，说明还有内容
            ):
                next_a = soup.select_one(next_page_sel)
                if next_a:
                    next_url = next_a.get("href", "")
                    if next_url:
                        if not next_url.startswith("http"):
                            next_url = urljoin(response.url, next_url)
                        logger.info(f"[rss_beef] {src_name}: 翻页 → {next_url}")
                        use_curl = cfg.get("use_curl", False)
                        extra_meta = {"impersonate": "chrome"} if use_curl else {}
                        # 标记该源有待处理的翻页
                        self._pending_pages[src_name] = True
                        has_next_page = True
                        yield scrapy.Request(
                            next_url,
                            callback=self.parse_html_list,
                            meta={
                                "cfg": cfg,
                                "dont_verify_ssl": True,
                                "download_timeout": 60,  # 翻页请求也设置60秒超时
                                **extra_meta,
                            },
                            headers={
                                "User-Agent": _COMMON_UA,
                                "Accept": "text/html,application/xhtml+xml,*/*;q=0.9",
                                "Accept-Language": "en-US,en;q=0.9",
                                "Referer": response.url,
                            },
                            errback=self._on_error,
                            dont_filter=True,
                        )

            # 如果没有翻页请求，标记源为已完成
            if not has_next_page and src_name in self._pending_sources:
                self._pending_sources.discard(src_name)
                self._completed_sources += 1
                logger.info(f"[rss_beef] 源处理完成: {src_name} ({self._completed_sources}/{self._total_sources})")

        except Exception as e:
            cfg: dict = response.meta.get("cfg", {})
            src_name = cfg.get("name", "unknown")
            logger.error(f"[rss_beef] {src_name}: parse_html_list 异常: {e}", exc_info=True)
            # 标记源为已完成（即使异常）
            if src_name in self._pending_sources:
                self._pending_sources.discard(src_name)
                self._completed_sources += 1
                logger.info(
                    f"[rss_beef] 源处理完成（异常）: {src_name} ({self._completed_sources}/{self._total_sources})"
                )

    # ── 详情页（fetch_detail=True 时）────────────────────────
    def parse_detail(self, response):
        cfg = response.meta["cfg"]
        title = response.meta["title"]
        pub_time = response.meta["pub_time"]
        summary_fallback = response.meta.get("summary", "")

        soup = BeautifulSoup(response.text, "html.parser")

        # 优先 meta description
        meta_desc = soup.find("meta", attrs={"name": "description"})
        summary = meta_desc.get("content", "").strip() if meta_desc else ""

        # 回退：正文前几段
        if not summary:
            for sel in [
                ".article__body",
                ".article-content",
                ".entry-content",
                "article",
                ".post-content",
                "main",
            ]:
                el = soup.select_one(sel)
                if el:
                    text = el.get_text(separator=" ", strip=True)
                    if len(text) > 50:
                        summary = text[:400]
                        break

        if not summary:
            for p in soup.select("p"):
                text = p.get_text(strip=True)
                if len(text) > 50:
                    summary = text[:400]
                    break

        # 日期范围过滤（pub_time 在 fetch_detail 入口已解析，见 parse_feed）
        if not self._is_within_date_range(pub_time):
            return

        item = self._make_item(cfg, title, response.url, pub_time, summary or summary_fallback)
        yield item

    # ── 工具方法 ─────────────────────────────────────────────

    @staticmethod
    def _extract_entry(entry) -> tuple[str, str, str, str]:
        """从 RSS <item> 或 Atom <entry> 中提取 (title, url, pub_time, summary)"""
        # 标题
        title_tag = entry.find("title")
        title = title_tag.get_text(strip=True) if title_tag else ""
        # 去掉 CDATA 包装残留
        title = re.sub(r"<!\[CDATA\[(.+?)]]>", r"\1", title, flags=re.DOTALL).strip()

        # URL：RSS <link> 或 Atom <link href="...">
        url = ""
        link_tag = entry.find("link")
        if link_tag:
            # Atom <link href="..."/>
            href = link_tag.get("href", "")
            if href:
                url = href
            else:
                url = link_tag.get_text(strip=True)
        if not url:
            guid_tag = entry.find("guid")
            if guid_tag:
                candidate = guid_tag.get_text(strip=True)
                if candidate.startswith("http"):
                    url = candidate

        # 发布时间：pubDate（RFC-2822）或 published/updated（ISO-8601）
        pub_time = ""
        for tag_name in ("pubDate", "published", "updated", "dc:date"):
            t = entry.find(tag_name)
            if t:
                raw = t.get_text(strip=True)
                pub_time = RssBeefSpider._parse_date(raw)
                if pub_time:
                    break

        # 摘要：description / summary / content:encoded / content
        summary = ""
        for tag_name in ("description", "summary", "content:encoded", "content"):
            t = entry.find(tag_name)
            if t:
                raw_html = t.get_text(separator=" ", strip=True)
                # 如果 description 里面仍有 HTML 标签，再解析一次
                if "<" in raw_html:
                    inner = BeautifulSoup(raw_html, "html.parser")
                    raw_html = inner.get_text(separator=" ", strip=True)
                # 去掉 CDATA
                raw_html = re.sub(r"<!\[CDATA\[(.+?)]]>", r"\1", raw_html, flags=re.DOTALL)
                raw_html = raw_html.strip()
                if len(raw_html) > 10:
                    summary = raw_html[:400]
                    break

        return title, url, pub_time, summary

    @staticmethod
    def _parse_date(raw: str) -> str:
        """将 RFC-2822 或 ISO-8601 日期解析为 YYYY-MM-DD"""
        if not raw:
            return ""
        raw = raw.strip()

        # ISO-8601 前缀
        m = re.match(r"(\d{4}-\d{2}-\d{2})", raw)
        if m:
            return m.group(1)

        # RFC-2822 (email 格式)
        try:
            dt = parsedate_to_datetime(raw)
            return dt.strftime("%Y-%m-%d")
        except Exception as _exc:
            logger.exception("Suppressed error in rss_spider")
            pass

        # Common English formats
        for fmt in (
            "%d %B %Y",
            "%B %d, %Y",
            "%d %b %Y",
            "%b %d, %Y",
            "%Y-%m-%dT%H:%M:%S",
            "%Y-%m-%dT%H:%M:%SZ",
            "%Y-%m-%dT%H:%M:%S+00:00",
            "%a, %d %b %Y %H:%M:%S %z",
            "%a, %d %b %Y %H:%M:%S GMT",
        ):
            try:
                return datetime.strptime(raw[:25], fmt).strftime("%Y-%m-%d")
            except ValueError:
                continue

        # Dotted month abbreviation like "Aug. 5, 2026, 5:47 p.m."
        # Extract the leading "Aug. 5, 2026" part, then try several month formats
        m_dot = re.match(r"([A-Za-z]+\.?\s+\d{1,2},\s+\d{4})", raw)
        if m_dot:
            date_part = m_dot.group(1)
            for fmt in ("%b. %d, %Y", "%B %d, %Y", "%b %d, %Y"):
                try:
                    return datetime.strptime(date_part, fmt).strftime("%Y-%m-%d")
                except ValueError:
                    continue

        # 最后尝试从原始字符串中提取任意 YYYY-MM-DD 或 YYYY/MM/DD
        m2 = re.search(r"(\d{4})[/-](\d{1,2})[/-](\d{1,2})", raw)
        if m2:
            return f"{m2.group(1)}-{int(m2.group(2)):02d}-{int(m2.group(3)):02d}"

        logger.debug(f"[rss_beef] 日期解析失败，原始值: {raw!r}")
        return ""  # 返回空串，由 _make_item 中 fallback 到 datetime.now()

    @staticmethod
    def _is_source_relevant(cfg: dict, text: str, lang: str) -> bool:
        """源级相关性过滤：先做通用语言过滤，再做特定源加严规则。"""
        if not RssBeefSpider._is_relevant(text, lang):
            return False

        # 综合新闻流（非畜牧垂直媒体）额外要求出现核心畜牧词，降低误抓
        # 含：Irish Times / Nebraska Public Media + 本轮新增的综合新闻源
        if cfg.get("name") in (
            "irish_times",
            "nebraska_public_media",
            "reuters_commodities",
            "9news",
            "cdc",
            "arstechnica",
            "globeandmail",
            "wattagnet",
            "24hoursworlds",
        ):
            core_terms = ("beef", "cattle", "bovine", "livestock", "feedlot", "feeder", "steer", "heifer")
            if not any(term in text.lower() for term in core_terms):
                return False

        return True

    @staticmethod
    def _is_relevant(text: str, lang: str) -> bool:
        """按语言调用对应关键词过滤；lang='any' 时使用多语言联合判断"""
        if lang == "en":
            return is_beef_related_en(text)
        elif lang == "pt":
            return is_beef_related_pt(text)
        elif lang == "es":
            return is_beef_related_es(text)
        else:
            return is_beef_related(text)

    @staticmethod
    def _make_item(cfg: dict, title: str, url: str, pub_time: str, summary: str) -> ArticleItem:
        item = ArticleItem(
            title=title,
            url=url,
            source=cfg["source"],
            category=cfg["category"],
            summary=summary,
            publish_time=pub_time or datetime.now().strftime("%Y-%m-%d"),
            product_type="",
        )
        # 英语以外的 Feed 也需要翻译
        if cfg.get("lang", "en") != "zh":
            item["_needs_translate"] = True
        return item
