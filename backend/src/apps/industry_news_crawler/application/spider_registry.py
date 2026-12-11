"""
统一爬虫注册表

所有爬虫的名称、类路径、分类都在此定义，避免重复和遗漏。

分类:
- ARTICLE: 普通文章爬虫（定时爬取）
- MONITOR: 监听爬虫（CIFER、输华肉类）
"""

# ─── 普通文章爬虫列表（定时爬取）───────────────────────────────────────

ARTICLE_SPIDER_NAMES = [
    "usda_fas",
    "globo_rural",
    "mla_au",
    "nahs_cattle",
    "mofcom_meat",
    "mofcom_trade_remedy",
    "moa_data",
    "wechat_mp",
    "yuhu_baiying",
    "la_nacion",
    "infobae",
    "bls",
    "rss_beef",
    "drovers",
    "inac",
    "fegasacruz",
    "scot_consultoria",
    "pfsc_analysis_report",
    "el_cronista",
    "subrayado",
    "monte_carlo",
    "la_prensa",
]

# ─── 监听爬虫列表（海关数据库）───────────────────────────────────────

MONITOR_SPIDER_NAMES = [
    "cifer_query",  # 海关总署CIFER查询
    "meat_import_list",  # 输华肉类产品名单
]

# ─── 爬虫类路径映射（用于动态加载）───────────────────────────────────

SPIDER_CLASS_PATHS = {
    # 普通文章爬虫
    "usda_fas": "backend.src.apps.industry_news_crawler.infrastructure.spiders.industry_news_project.spiders.usda_fas.UsdaFasScrapySpider",
    "globo_rural": "backend.src.apps.industry_news_crawler.infrastructure.spiders.industry_news_project.spiders.globo_rural.GloboRuralScrapySpider",
    "mla_au": "backend.src.apps.industry_news_crawler.infrastructure.spiders.industry_news_project.spiders.mla_au.MlaScrapySpider",
    "nahs_cattle": "backend.src.apps.industry_news_crawler.infrastructure.spiders.industry_news_project.spiders.nahs_cattle.NahsCattleScrapySpider",
    "mofcom_meat": "backend.src.apps.industry_news_crawler.infrastructure.spiders.industry_news_project.spiders.mofcom_meat.MofcomMeatScrapySpider",
    "mofcom_trade_remedy": "backend.src.apps.industry_news_crawler.infrastructure.spiders.industry_news_project.spiders.mofcom_trade_remedy.MofcomTradeRemedySpider",
    "moa_data": "backend.src.apps.industry_news_crawler.infrastructure.spiders.industry_news_project.spiders.moa_gov.MoaDataScrapySpider",
    "wechat_mp": "backend.src.apps.industry_news_crawler.infrastructure.spiders.industry_news_project.spiders.wechat_mp.WechatMpScrapySpider",
    "yuhu_baiying": "backend.src.apps.industry_news_crawler.infrastructure.spiders.industry_news_project.spiders.yuhu_baiying.YuhuBaiyingScrapySpider",
    "la_nacion": "backend.src.apps.industry_news_crawler.infrastructure.spiders.industry_news_project.spiders.la_nacion.LaNacionScrapySpider",
    "infobae": "backend.src.apps.industry_news_crawler.infrastructure.spiders.industry_news_project.spiders.infobae.InfobaeScrapySpider",
    "bls": "backend.src.apps.industry_news_crawler.infrastructure.spiders.industry_news_project.spiders.bls.BlsScrapySpider",
    "rss_beef": "backend.src.apps.industry_news_crawler.infrastructure.spiders.industry_news_project.spiders.rss_spider.RssBeefSpider",
    "drovers": "backend.src.apps.industry_news_crawler.infrastructure.spiders.industry_news_project.spiders.drovers.DroversScrapySpider",
    "inac": "backend.src.apps.industry_news_crawler.infrastructure.spiders.industry_news_project.spiders.inac.InacScrapySpider",
    "fegasacruz": "backend.src.apps.industry_news_crawler.infrastructure.spiders.industry_news_project.spiders.fegasacruz.FegasacruzScrapySpider",
    "scot_consultoria": "backend.src.apps.industry_news_crawler.infrastructure.spiders.industry_news_project.spiders.scot_consultoria.ScotConsultoriaScrapySpider",
    "pfsc_analysis_report": "backend.src.apps.industry_news_crawler.infrastructure.spiders.industry_news_project.spiders.pfsc_analysis_report.PfscAnalysisReportSpider",
    "el_cronista": "backend.src.apps.industry_news_crawler.infrastructure.spiders.industry_news_project.spiders.el_cronista.ElCronistaScrapySpider",
    "subrayado": "backend.src.apps.industry_news_crawler.infrastructure.spiders.industry_news_project.spiders.subrayado.SubrayadoScrapySpider",
    "monte_carlo": "backend.src.apps.industry_news_crawler.infrastructure.spiders.industry_news_project.spiders.monte_carlo.MonteCarloScrapySpider",
    "la_prensa": "backend.src.apps.industry_news_crawler.infrastructure.spiders.industry_news_project.spiders.la_prensa.LaPrensaScrapySpider",
    # 监听爬虫
    "cifer_query": "backend.src.apps.industry_news_crawler.infrastructure.spiders.industry_news_project.spiders.cifer_query.CiferQuerySpider",
    "meat_import_list": "backend.src.apps.industry_news_crawler.infrastructure.spiders.industry_news_project.spiders.meat_import_list.MeatImportListSpider",
}

# ─── 辅助函数 ───────────────────────────────────────────────────────


def get_article_spiders() -> list[str]:
    """获取所有普通文章爬虫名称"""
    return ARTICLE_SPIDER_NAMES.copy()


def get_monitor_spiders() -> list[str]:
    """获取所有监听爬虫名称"""
    return MONITOR_SPIDER_NAMES.copy()


def get_all_spiders() -> list[str]:
    """获取所有爬虫名称（文章+监听）"""
    return ARTICLE_SPIDER_NAMES + MONITOR_SPIDER_NAMES


def get_spider_class_path(spider_name: str) -> str | None:
    """根据爬虫名称获取类路径"""
    return SPIDER_CLASS_PATHS.get(spider_name)


def is_article_spider(spider_name: str) -> bool:
    """判断是否为普通文章爬虫"""
    return spider_name in ARTICLE_SPIDER_NAMES


def is_monitor_spider(spider_name: str) -> bool:
    """判断是否为监听爬虫"""
    return spider_name in MONITOR_SPIDER_NAMES


__all__ = [
    "ARTICLE_SPIDER_NAMES",
    "MONITOR_SPIDER_NAMES",
    "SPIDER_CLASS_PATHS",
    "get_article_spiders",
    "get_monitor_spiders",
    "get_all_spiders",
    "get_spider_class_path",
    "is_article_spider",
    "is_monitor_spider",
]
