"""
Scrapy Item 定义 — 对应 articles 表字段
"""

import scrapy


class ArticleItem(scrapy.Item):
    """肉牛资讯文章条目，与 articles 表字段完全对应"""

    title = scrapy.Field()  # 标题（中文，英/葡/西文章需翻译）
    url = scrapy.Field()  # 文章链接（唯一，用于去重）
    source = scrapy.Field()  # 来源名称，如 "USDA外国农业服务局"
    category = scrapy.Field()  # 分类，如 "研究报告" / "新闻" / "数据报告"
    summary = scrapy.Field()  # 摘要（≤400字）
    publish_time = scrapy.Field()  # 发布时间，格式 YYYY-MM-DD
    product_type = scrapy.Field()  # 产品类型，仅玉湖百应使用（"牛产品" / "猪产品"）
    extra = scrapy.Field()  # 扩展字段（dict），微信公众号用于存 cover / account_name

    # PDF 和文件相关字段
    pdf_urls = scrapy.Field()  # PDF URL 列表 (JSON 格式)
    pdf_count = scrapy.Field()  # PDF 文件数量
    file_urls = scrapy.Field()  # 所有文件 URL 列表 (JSON 格式)
    file_info = scrapy.Field()  # 文件详细信息 (JSON 格式)

    # 内部标记
    _needs_translate = scrapy.Field()  # 内部标记：True 时 TranslatePipeline 执行翻译

    # 监听数据源扩展字段（CIFER/输华肉类名单），存储在 extra 字段中
    # extra 字段结构示例：
    # CIFER: {"enterprise_name": "", "register_no": "", "country": "", "product_category": "", "status": ""}
    # 输华肉类: {"region": "", "enterprise_name": "", "product_types": "", "status": ""}
