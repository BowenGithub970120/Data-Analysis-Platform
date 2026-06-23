"""微信小程序爬虫模块 — 插件化架构

BaseMiniProgramCrawler 为抽象基类，每个小程序（酷快、XXX）为独立实现。
爬虫统一通过 CRAWLER_REGISTRY 注册，支持前端按 id 启停。
"""

from .base_crawler import CRAWLER_REGISTRY, BaseMiniProgramCrawler

__all__ = ["BaseMiniProgramCrawler", "CRAWLER_REGISTRY"]
