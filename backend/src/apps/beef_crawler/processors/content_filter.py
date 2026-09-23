"""
内容过滤器 - 基于标题的文章相关性过滤

功能：
1. 从数据库动态读取关键词组规则（60秒内存缓存，改完立即生效）
2. 多语言关键词匹配（中/英/西/葡等）
3. 广告/推广标题过滤
4. 相关性评分

不爬取正文，只分析标题字符串，安全高效
"""

import logging
import re

logger = logging.getLogger(__name__)

# 联系方式模式（始终生效）
CONTACT_PATTERNS = [
    r"电话[:：]?\d{7,}",
    r"手机[:：]?\d{11}",
    r"微信[:：]?\w+",
    r"微信号[:：]?\w+",
    r"QQ[:：]?\d{5,}",
    r"加微信",
    r"扫码",
    r"联系[:：]",
    r"咨询热线",
    r"立即联系",
    r"点击联系",
]


def _load_rules() -> dict:
    """
    从数据库加载过滤规则（带60秒缓存）。
    如果数据库尚未初始化，降级返回空规则（不过滤）。
    """
    try:
        from backend.src.apps.beef_crawler.db_modules.filter_db import load_filter_rules

        return load_filter_rules()
    except Exception as e:
        logger.debug(f"[content_filter] 规则加载失败，降级不过滤: {e}")
        return {"groups": {}, "spiders": {}}


def has_contact_info(title: str) -> bool:
    """检查标题是否包含联系方式"""
    return any(re.search(pattern, title, re.IGNORECASE) for pattern in CONTACT_PATTERNS)


def calc_relevance_for_spider(title: str, spider_name: str) -> tuple[int, dict]:
    """
    根据该爬虫绑定的关键词组计算标题相关性评分。

    Returns:
        (score, details)
        score > 0 表示相关；details 包含各组命中情况
    """
    rules = _load_rules()
    spider_cfg = rules["spiders"].get(spider_name)

    # 爬虫无配置 → 使用所有启用的组进行评分
    if spider_cfg is None:
        group_ids = list(rules["groups"].keys())
    else:
        group_ids = spider_cfg["group_ids"]
        spider_cfg["min_score"]

    title_lower = title.lower()
    score = 0
    details = {}

    for gid in group_ids:
        group = rules["groups"].get(gid)
        if not group:
            continue
        hit = sum(1 for kw in group["keywords"] if kw.lower() in title_lower)
        if hit:
            pts = hit * group["weight"]
            score += pts
            details[gid] = {"hit": hit, "pts": pts}

    return score, details


def calc_relevance(title: str) -> tuple[int, dict]:
    """
    不指定爬虫时使用所有启用的关键词组评分（兼容旧调用）。
    """
    return calc_relevance_for_spider(title, spider_name="__global__")


def is_relevant_for_spider(title: str, spider_name: str) -> tuple[bool, int, dict]:
    """
    判断标题对指定爬虫是否相关。

    Returns:
        (is_relevant, score, details)
    """
    rules = _load_rules()
    spider_cfg = rules["spiders"].get(spider_name)
    min_score = spider_cfg["min_score"] if spider_cfg else 1

    score, details = calc_relevance_for_spider(title, spider_name)
    return score >= min_score, score, details


def is_relevant(title: str, min_score: int = 1) -> tuple[bool, int, dict]:
    """兼容旧调用：使用全局规则判断相关性"""
    score, details = calc_relevance(title)
    return score >= min_score, score, details


def filter_article(article: dict, spider_name: str = "") -> tuple[bool, str]:
    """
    过滤文章入口函数（三层过滤）：
      1. 基础校验（空标题、太短、联系方式）
      2. 关键词评分（数据库规则，60s缓存）
      3. AI 精判（仅评分不足时调用云端 API，节省额度）

    Returns:
        (should_keep, reason)
    """
    title = article.get("title", "")
    if not title:
        return False, "空标题"

    # 标题太短
    if len(title) < 8:
        return False, "标题太短(<8字)"

    # 含联系方式直接过滤
    if has_contact_info(title):
        return False, "标题包含联系方式"

    # 检查该爬虫是否启用过滤
    if spider_name:
        rules = _load_rules()
        spider_cfg = rules["spiders"].get(spider_name)
        if spider_cfg is not None and not spider_cfg["enabled"]:
            return True, "过滤已禁用（直接通过）"

    # ── 第二层：关键词评分 ──
    if spider_name:
        relevant, score, _ = is_relevant_for_spider(title, spider_name)
    else:
        relevant, score, _ = is_relevant(title)

    if relevant:
        return True, f"关键词通过(score={score})"

    # ── 第三层：AI 精判（关键词不足时兜底）──
    try:
        from backend.src.apps.beef_crawler.ai_classifier import classify_title, is_enabled

        if is_enabled():
            ai = classify_title(title)
            if ai["relevant"] is True:
                engine = ai.get("engine", "ai")
                conf = ai.get("confidence", 0)
                cached = "(cached)" if ai.get("cached") else ""
                return True, f"AI通过[{engine}]{cached}(conf={conf:.2f})"
            elif ai["relevant"] is False:
                engine = ai.get("engine", "ai")
                return False, f"AI拒绝[{engine}](score={score})"
            # relevant=None 表示 AI 调用失败，回落到关键词结果
    except Exception as e:
        logger.debug(f"[content_filter] AI 调用异常，忽略: {e}")

    return False, f"相关性低(score={score})"


def filter_articles(articles: list, spider_name: str = "") -> tuple[list, list]:
    """批量过滤文章"""
    kept, filtered = [], []
    for article in articles:
        keep, reason = filter_article(article, spider_name)
        if keep:
            kept.append(article)
        else:
            article["filter_reason"] = reason
            filtered.append(article)
    logger.info(f"标题过滤完成: 保留 {len(kept)}, 过滤 {len(filtered)}")
    return kept, filtered
