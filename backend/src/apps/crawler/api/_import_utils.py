"""爬虫控制器共享工具 —— Excel 导入、类型转换、表头映射

wechat_prices 和 wechat_oa_prices 共用。
"""

import json
from typing import Any

import logging
logger = logging.getLogger(__name__)

# wechat_miniapp_prices 全部列（与 base_crawler._insert_price 一致）
WECHAT_PRICE_COLUMNS: list[str] = [
    "source_miniapp",
    "product_name",
    "product_category",
    "origin",
    "part",
    "price",
    "price_min",
    "price_max",
    "price_unit",
    "price_type",
    "quantity",
    "quantity_unit",
    "published_date",
    "article_url",
    "article_title",
    "raw_data",
    "feeding_mode",
    "spec",
    "warehouse",
    "brand",
    "remark",
]

# wechat_oa_prices 全部列（比 wechat_miniapp_prices 多 currency）
WECHAT_OA_PRICE_COLUMNS: list[str] = [
    "source_miniapp",
    "product_name",
    "product_category",
    "origin",
    "part",
    "price",
    "price_min",
    "price_max",
    "price_unit",
    "price_type",
    "quantity",
    "quantity_unit",
    "published_date",
    "article_url",
    "article_title",
    "raw_data",
    "feeding_mode",
    "spec",
    "warehouse",
    "brand",
    "remark",
    "currency",
]

# Excel 表头 → DB 列名 映射
# 同时支持：英文 DB 列名、中文显示名、常见别名
HEADER_ALIASES: dict[str, str] = {
    # 英文列名直通
    "source_miniapp": "source_miniapp",
    "source": "source_miniapp",
    "数据来源": "source_miniapp",
    "来源": "source_miniapp",
    "product_name": "product_name",
    "name": "product_name",
    "产品名称": "product_name",
    "产品名": "product_name",
    "名称": "product_name",
    "部位": "product_name",  # 用户确认：Excel 部位列 = product_name
    "product_category": "product_category",
    "category": "product_category",
    "产品分类": "product_category",
    "产品类别": "product_category",  # 用户确认：Excel 产品类别 = product_category
    "origin": "origin",
    "country": "origin",
    "产地": "origin",
    "国家": "origin",
    "part": "part",
    "factory": "part",
    "factory_number": "part",
    "factoryNumber": "part",
    "厂号": "part",
    "厂家": "part",
    "price": "price",
    "价格": "price",
    "价格（元/吨）": "price",  # 用户确认：Excel 价格（元/吨）列 = price
    "价格(元/吨)": "price",
    "价格（元/kg）": "price",
    "价格(元/kg)": "price",
    "average": "price",
    "avg": "price",
    "均价": "price",
    "price_min": "price_min",
    "min": "price_min",
    "lowest": "price_min",
    "最低价": "price_min",
    "price_max": "price_max",
    "max": "price_max",
    "highest": "price_max",
    "最高价": "price_max",
    "price_unit": "price_unit",
    "unit": "price_unit",
    "价格单位": "price_unit",
    "单位": "price_unit",
    "price_type": "price_type",
    "type": "price_type",
    "价格类型": "price_type",
    "状态": "price_type",
    "供货类型": "price_type",
    "quantity": "quantity",
    "qty": "quantity",
    "num": "quantity",
    "数量": "quantity",
    "quantity_unit": "quantity_unit",
    "数量单位": "quantity_unit",
    "published_date": "published_date",
    "date": "published_date",
    "release_time": "published_date",
    "releaseTime": "published_date",
    "published": "published_date",
    "发布时间": "published_date",  # 用户确认：Excel 发布时间 = published_date
    "日期": "published_date",
    "article_url": "article_url",
    "url": "article_url",
    "source_url": "article_url",
    "链接": "article_url",
    "原文链接": "article_url",
    "article_title": "article_title",
    "title": "article_title",
    "标题": "article_title",
    "原文标题": "article_title",
    "feeding_mode": "feeding_mode",
    "饲养方式": "feeding_mode",
    "spec": "spec",
    "规格": "spec",
    "warehouse": "warehouse",
    "仓库": "warehouse",
    "brand": "brand",
    "品牌": "brand",
    "remark": "remark",
    "comment": "remark",
    "备注": "remark",
    "raw_data": "raw_data",
    "原始数据": "raw_data",
    "currency": "currency",
    "币种": "currency",
    "货币": "currency",
    "currency_type": "currency",
}

# price_unit 自动推断：从价格列标题中提取单位
UNIT_PATTERNS: list[tuple[str, str]] = [
    ("元/吨", "元/吨"),
    ("元/kg", "元/kg"),
    ("元/千克", "元/千克"),
    ("元/磅", "元/磅"),
    ("$/kg", "$/kg"),
    ("$/MT", "$/MT"),
]


def detect_price_unit(raw_headers: list[str]) -> str | None:
    """从表头行推断价格单位"""
    for raw_h in raw_headers:
        if not raw_h:
            continue
        for pattern, unit_str in UNIT_PATTERNS:
            if pattern in str(raw_h):
                return unit_str
    return None


def coerce_value(col: str, val: Any) -> Any:
    """根据列名做类型转换；空字符串/NaN 转 None"""
    if val is None:
        return None
    # pandas NaN
    try:
        if isinstance(val, float) and val != val:  # NaN
            return None
    except Exception as e:
        logger.exception("Unexpected error in _import_utils")

        pass
    if isinstance(val, str):
        s = val.strip()
        if s == "" or s.lower() in ("nan", "null", "none", "nat"):
            return None
        val = s

    if col in ("price", "price_min", "price_max"):
        try:
            return float(val)
        except (TypeError, ValueError):
            return None

    if col == "raw_data":
        if isinstance(val, (dict, list)):
            return json.dumps(val, ensure_ascii=False)
        if isinstance(val, str):
            try:
                # 已是 JSON 字符串
                json.loads(val)
                return val
            except (ValueError, TypeError):
                return json.dumps({"raw": val}, ensure_ascii=False)
        return json.dumps(val, ensure_ascii=False)

    # 其它列：转字符串
    return str(val)
