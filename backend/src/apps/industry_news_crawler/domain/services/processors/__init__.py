"""
内容处理器模块包

包含：
- content_filter: 内容过滤（关键词、广告过滤等）
"""

from backend.src.apps.industry_news_crawler.domain.services.processors.content_filter import (
    filter_article,
    filter_articles,
    is_relevant,
)

__all__ = [
    "filter_article",
    "is_relevant",
    "filter_articles",
]
