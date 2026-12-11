"""
industry_keywords.py — 牛肉产业链多语言关键词库

import logging

logger = logging.getLogger(__name__)

覆盖范围：
  - 中文（中国大陆）
  - 英文（通用）
  - 葡萄牙语（巴西 / 葡萄牙）
  - 西班牙语（阿根廷 / 乌拉圭 / 玻利维亚 / 巴拉圭 / 智利 / 墨西哥 等）

用法：
    from backend.src.apps.industry_news_crawler.infrastructure.spiders.industry_news_project.industry_keywords import is_beef_related_zh, is_beef_related_en, is_beef_related_pt, is_beef_related_es
    from backend.src.apps.industry_news_crawler.infrastructure.spiders.industry_news_project.industry_keywords import is_beef_related  # 自动检测语言（任意一种匹配即 True）
"""

# 注意：原先 `import logging` / `logger = ...` 被误写进了上面的模块 docstring 内，
# 导致第 403 行 logger.exception 实际引用未定义名（ruff F821）。此处补回。
import logging

logger = logging.getLogger(__name__)

# ─────────────────────────────────────────────────────────────
# 中文关键词（牛肉产业链 - 暂时不包含饲料）
# ─────────────────────────────────────────────────────────────
KEYWORDS_ZH = [
    # 直接涉牛
    "肉牛",
    "牛肉",
    "牛羊",
    "反刍",
    "奶牛",
    "犊牛",
    "肉用牛",
    "菜牛",
    "架子牛",
    "活牛",
    "冻牛肉",
    "鲜牛肉",
    "进口牛肉",
    "牛肉进口",
    "牛肉出口",
    "牛胴体",
    "牛副产品",
    "牛皮",
    "牛杂",
    "牛骨",
    "牛脂",
    # 屠宰加工
    "屠宰",
    "冷链",
    "分割牛肉",
    "牛肉加工",
    # 畜牧养殖
    "畜牧",
    "养殖",
    "牧场",
    "育肥",
    "牛场",
    "饲养",
    # 疫病防控
    "口蹄疫",
    "牛结节性皮肤病",
    "疯牛病",
    "牛传染病",
    "检疫",
]

# ─────────────────────────────────────────────────────────────
# 英文关键词（不包含饲料）
# ─────────────────────────────────────────────────────────────
KEYWORDS_EN = [
    # 动物/产品
    "beef",
    "cattle",
    "bovine",
    "veal",
    "cow",
    "bull",
    "steer",
    "heifer",
    "calf",
    "calves",
    "carcass",
    "carcase",
    "hide",
    "tallow",
    "offal",
    # 养殖/屠宰
    "feedlot",
    "grazing",
    "pasture",
    "slaughter",
    "abattoir",
    "live cattle",
    "feeder cattle",
    "stocker",
    # 贸易
    "meat export",
    "meat import",
    "beef export",
    "beef import",
    "live export",
    # 疫病
    "foot-and-mouth",
    "fmd",
    "mad cow",
    "bse",
    "lumpy skin",
]

# ─────────────────────────────────────────────────────────────
# 葡萄牙语关键词（巴西为主，兼顾葡萄牙）
# ─────────────────────────────────────────────────────────────
KEYWORDS_PT = [
    # 动物/产品 - 牛
    "boi",
    "bovino",
    "gado",
    "novilho",
    "novilha",
    "vaca",
    "touro",
    "bezerro",
    "bezerra",
    "vitelo",
    "terneiro",
    "carne bovina",
    "carne de boi",
    "carne fresca",
    "carne congelada",
    "arroba",  # 巴西活牛计价单位（@）
    "carcaça",  # 胴体
    "couro bovino",  # 牛皮
    "sebo",  # 牛脂
    "miúdos bovinos",  # 牛副产品
    # 品种（巴西常见）
    "nelore",
    "angus",
    "brahman",
    "zebu",
    "senepol",
    "girolando",
    "brangus",
    "hereford",
    # 屠宰/加工
    "abate",
    "frigorífico",
    "frigorifico",
    "matadouro",
    "resfriado",  # 冷鲜
    "congelado",  # 冷冻
    "desossa",  # 剔骨
    # 养殖/牧场
    "pecuária",
    "pecuaria",
    "fazenda",
    "pastagem",
    "pasto",
    "confinamento",  # 圈养育肥（巴西叫法）
    "recria",
    "cria",
    "engorda",
    "bovinocultura",
    "bovinocultura de corte",
    # 贸易
    "exportação de carne",
    "exportacao de carne",
    "importação de carne",
    "importacao de carne",
    "carne exportada",
    "frigorífico exportador",
    # 市场行情
    "preço do boi",
    "boi gordo",
    "boi magro",
    "preço da carne",
    "preço médio",
    "cotação",
    "cotações",
    "mercado bovino",
    "mercado da carne",
    "bolsa de valores",
    "mercado futuro",
    "contrato futuro",
    # 汇率/经济
    "câmbio",
    "dólar",
    "dollar",
    "moeda",
    "real",
    "taxa de câmbio",
    "cotação do dólar",
    "desvalorização",
    "valorização",
    "inflação",
    "inflacao",
    "ipca",
    "igp-m",
    "juros",
    "selic",
    # 贸易/进出口
    "balança comercial",
    "superavit",
    "déficit",
    "deficit",
    "exportação",
    "exportacao",
    "importação",
    "importacao",
    "tonelada",
    "quilo",
    "kg",
    # 疫病
    "febre aftosa",
    "aftosa",  # 口蹄疫
    "doença da vaca louca",  # 疯牛病
    "dermatose nodular",  # 牛结节性皮肤病
    # 机构/协会
    "abiec",  # 巴西牛肉出口协会
    "cepea",  # 巴西农业经济研究中心
]

# ─────────────────────────────────────────────────────────────
# 西班牙语关键词（阿根廷/乌拉圭/玻利维亚/巴拉圭/智利 等）
# ─────────────────────────────────────────────────────────────
KEYWORDS_ES = [
    # 动物/产品
    "bovino",
    "vacuno",
    "res",
    "vaca",
    "toro",
    "novillo",
    "novillito",
    "ternero",
    "ternera",
    "vaquillona",
    "carne vacuna",
    "carne bovina",
    "carne de res",
    "carne fresca",
    "carne congelada",
    "carne enfriada",
    "media res",  # 半胴体
    "cuero bovino",  # 牛皮（西语）
    "sebo vacuno",  # 牛脂
    "menudencias",  # 副产品
    # 品种（南美常见）
    "angus",
    "hereford",
    "brahman",
    "polled hereford",
    "simmental",
    "limousin",
    "brangus",
    "nelore",
    # 屠宰/加工
    "faena",
    "faenamiento",
    "frigorífico",
    "frigorifico",
    "matadero",
    "planta frigorifica",
    "deshuesado",  # 剔骨
    "enfriado",  # 冷鲜
    # 养殖/牧场
    "ganadería",
    "ganaderia",
    "estancia",
    "campo",
    "potrero",
    "pastizal",
    "pradera",
    "feedlot",
    "engorde a corral",
    "engorde",
    "cría bovina",
    "recría",
    "invernada",
    "hacienda",  # 活牛/家畜（阿根廷）
    "rodeo",  # 牛群
    # 贸易
    "exportación de carne",
    "exportacion de carne",
    "importación de carne",
    "importacion de carne",
    "cuota hilton",  # 高端牛肉出口配额（阿根廷/乌拉圭）
    "cuota 481",  # 欧盟无激素牛肉配额
    # 市场行情
    "precio del novillo",
    "precio de hacienda",
    "mercado de hacienda",
    "mercado ganadero",
    "índice novillo",  # 阿根廷活牛价格指数
    "liniers",  # 布宜诺斯艾利斯牲畜交易市场
    # 疫病
    "fiebre aftosa",  # 口蹄疫
    "aftosa",
    "vaca loca",  # 疯牛病
    "encefalopatía espongiforme",  # BSE
    "dermatitis nodular",  # 牛结节性皮肤病
    # 主要机构/认证
    "senasa",  # 阿根廷国家农业卫生局
    "inac",  # 乌拉圭国家肉类研究所
    "ipcva",  # 阿根廷牛肉产业研究所
]


# ─────────────────────────────────────────────────────────────
# 快捷判断函数
# ─────────────────────────────────────────────────────────────


def is_beef_related_zh(text: str, skip_filter: bool = True) -> bool:
    """判断中文文本是否与牛肉产业链相关。skip_filter=True 时全放行（用于已限定栏目的爬虫）。"""
    if skip_filter:
        return True
    return any(kw in text for kw in KEYWORDS_ZH)


def is_beef_related_en(text: str, skip_filter: bool = True) -> bool:
    """判断英文文本是否与牛肉产业链相关（不区分大小写）。skip_filter=True 时全放行。"""
    if skip_filter:
        return True
    t = text.lower()
    return any(kw in t for kw in KEYWORDS_EN)


def is_beef_related_pt(text: str, skip_filter: bool = True) -> bool:
    """判断葡语文本是否与牛肉产业链相关（不区分大小写）。skip_filter=True 时全放行。"""
    if skip_filter:
        return True
    t = text.lower()
    return any(kw in t for kw in KEYWORDS_PT)


def is_beef_related_es(text: str, skip_filter: bool = True) -> bool:
    """判断西班牙语文本是否与牛肉产业链相关（不区分大小写）。skip_filter=True 时全放行。"""
    if skip_filter:
        return True
    t = text.lower()
    return any(kw in t for kw in KEYWORDS_ES)


def is_beef_related(text: str, skip_filter: bool = True) -> bool:
    """
    多语言联合判断：任意一种语言匹配即返回 True。
    适用于混合语言场景，或不确定文本语言时使用。
    skip_filter=True 时全放行。
    """
    if skip_filter:
        return True
    return (
        is_beef_related_zh(text, skip_filter=False)
        or is_beef_related_en(text, skip_filter=False)
        or is_beef_related_pt(text, skip_filter=False)
        or is_beef_related_es(text, skip_filter=False)
    )


# ─────────────────────────────────────────────────────────────
# 水产业关键词（Phase 3 新增）
# ─────────────────────────────────────────────────────────────

KEYWORDS_FISH_EN = [
    # 水产大类
    "seafood",
    "fish",
    "fishery",
    "fisheries",
    "aquaculture",
    "aquatic",
    "fishing",
    "fish farming",
    "fish production",
    "fish processing",
    # 鱼粉/鱼油（IFFO 核心）
    "fishmeal",
    "fish meal",
    "fish oil",
    "omega-3",
    "omega 3",
    # 主要水产品种
    "salmon",
    "tuna",
    "shrimp",
    "prawn",
    "tilapia",
    "catfish",
    "cod",
    "mackerel",
    "sardine",
    "anchovy",
    "pollock",
    "herring",
    "haddock",
    "squid",
    "octopus",
    "crab",
    "lobster",
    "oyster",
    "mussel",
    "clam",
    "scallop",
    "sea bass",
    "trout",
    "carp",
    # 水产饲料
    "aquafeed",
    "aquatic feed",
    "fish feed",
    "shrimp feed",
    # 水产贸易
    "seafood export",
    "seafood import",
    "fish export",
    "fish import",
    "seafood trade",
    "marine resources",
    "blue economy",
    # 主要机构
    "FAO GLOBEFISH",
    "GLS",
    "IFFO",
    "FIS",
    "SeafoodSource",
    "Undercurrent",
]

KEYWORDS_FISH_ZH = [
    # 水产大类
    "水产",
    "渔业",
    "水产品",
    "水产业",
    "水产养殖",
    "水产加工",
    "水产贸易",
    "渔业生产",
    "海洋渔业",
    "淡水渔业",
    # 鱼粉/鱼油
    "鱼粉",
    "鱼油",
    "omega-3",
    "奥米伽3",
    # 主要水产品种
    "三文鱼",
    "鲑鱼",
    "金枪鱼",
    "虾",
    "对虾",
    "小龙虾",
    "罗非鱼",
    "鲶鱼",
    "鳕鱼",
    "鲭鱼",
    "沙丁鱼",
    "鳀鱼",
    "狭鳕",
    "鲱鱼",
    "鱿鱼",
    "章鱼",
    "螃蟹",
    "龙虾",
    "牡蛎",
    "贻贝",
    "蛤蜊",
    "扇贝",
    "海鲈",
    "鳟鱼",
    "鲤鱼",
    # 水产饲料
    "水产饲料",
    "鱼饲料",
    "虾饲料",
    # 机构
    "FAO GLOBEFISH",
    "IFFO",
]

KEYWORDS_FISH_ES = [
    # 西班牙语文献（primicias.ec、kontali.com 等使用）
    "marisco",
    "pescado",
    "pesca",
    "pesquero",
    "pesca artesanal",
    "acuicultura",
    "acucultura",
    "acuacultura",
    "acuícola",
    "comercio pesquero",
    "exportación pesquera",
    "importación pesquera",
    "salmon",
    "salmón",
    "atún",
    "camarón",
    "langostino",
    "tilapia",
    "bacalao",
    "sardina",
    "anchoa",
    "calamar",
    "pulpo",
    "cangrejo",
    "langosta",
    "ostra",
    "mejillón",
    "almeja",
    "vieira",
]


# ─────────────────────────────────────────────────────────────
# 俄语关键词（Phase 4 新增，俄罗斯水产业专用）
# ─────────────────────────────────────────────────────────────

KEYWORDS_RU_FISH = [
    # 水产业核心
    "рыба",
    "рыбный",
    "рыбное хозяйство",
    "рыболовство",
    "рыбак",
    "рыбопромышленник",
    "рыбодобыча",
    "переработка рыбы",
    "рыбный рынок",
    "рыбные продукты",
    "рыбные ресурсы",
    "рыбное сырье",
    # 主要机构
    "Росрыболовство",
    "росрыболовство",
    "CFMC",
    "Центр мониторинга",
    # 水产品种
    "лосось",
    "семга",
    "тунец",
    "креветка",
    "тилапия",
    "треска",
    "пикша",
    "сельдь",
    "скумбрия",
    "сардина",
    "кальмар",
    "осьминог",
    "краб",
    "омар",
    "мидия",
    "устрица",
    # 贸易
    "экспорт рыбы",
    "импорт рыбы",
    "рыбный экспорт",
    "рыбный импорт",
]


def is_seafood_related_en(text: str, skip_filter: bool = True) -> bool:
    """判断英语文本是否与水产业相关。skip_filter=True 时全放行。"""
    if skip_filter:
        return True
    t = text.lower()
    return any(kw.lower() in t for kw in KEYWORDS_FISH_EN)


def is_seafood_related_zh(text: str, skip_filter: bool = True) -> bool:
    """判断中文文本是否与水产业相关。skip_filter=True 时全放行。"""
    if skip_filter:
        return True
    return any(kw in text for kw in KEYWORDS_FISH_ZH)


def is_seafood_related_es(text: str, skip_filter: bool = True) -> bool:
    """判断西班牙语文本是否与水产业相关。skip_filter=True 时全放行。"""
    if skip_filter:
        return True
    t = text.lower()
    return any(kw.lower() in t for kw in KEYWORDS_FISH_ES)


def is_fish_related_ru(text: str, skip_filter: bool = True) -> bool:
    """判断俄语文本是否与水产业相关。skip_filter=True 时全放行。"""
    if skip_filter:
        return True
    t = text.lower()
    return any(kw.lower() in t for kw in KEYWORDS_RU_FISH)


def is_aquatic_related(text: str, skip_filter: bool = True) -> bool:
    """
    水产业多语言联合判断：英/中/西/俄任一匹配即 True。
    skip_filter=True 时全放行。
    """
    if skip_filter:
        return True
    return (
        is_seafood_related_en(text, skip_filter=False)
        or is_seafood_related_zh(text, skip_filter=False)
        or is_seafood_related_es(text, skip_filter=False)
        or is_fish_related_ru(text, skip_filter=False)
    )


_INVALID_URL_PATTERNS = (
    "/tag/",
    "/tags/",
    "/category/",
    "/categories/",
    "/author/",
    "/page/",
    "/search/",
    "/?s=",
    "/feed",
    "/rss",
    ".xml",
    ".pdf",
    "#",
    "javascript:",
)


def is_valid_article_url(url: str) -> bool:
    """
    判断 URL 是否为有效的文章详情页链接（排除分类/标签/作者/翻页等聚合页）。
    """
    if not url or not url.startswith("http"):
        return False
    u = url.lower()
    return not any(pat in u for pat in _INVALID_URL_PATTERNS)


def extract_text_trafilatura(html: str) -> str:
    """
    用 trafilatura 从 HTML 中提取纯文本正文。
    提取失败时返回空字符串。
    """
    try:
        import trafilatura

        result = trafilatura.extract(
            html,
            include_tables=False,
            include_comments=False,
            include_images=False,
            deduplicate=True,
        )
        return result or ""
    except Exception as _exc:
        logger.exception("Suppressed error in industry_keywords")
        return ""
