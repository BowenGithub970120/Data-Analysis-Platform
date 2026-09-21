"""UN Comtrade 数据获取适配器。

API: https://comtradeapi.un.org/public/v1/preview/C/A/HS
无需 API Key（preview 端点）。

迁移自 cattle_global/src/comtrade/fetch_trade.py。
"""

from __future__ import annotations

import asyncio
import json
import logging
from typing import Any

from backend.src.apps.crawler.cattle_global.infrastructure.adapters.http_client import (
    HttpClient,
    RateLimitError,
)
from backend.src.apps.crawler.cattle_global.infrastructure.shared.backup_guard import backup_db
from backend.src.apps.crawler.cattle_global.infrastructure.shared.incremental_utils import (
    get_last_date,
    record_fetch_meta,
)

logger = logging.getLogger(__name__)

COMT_URL = "https://comtradeapi.un.org/public/v1/preview/C/A/HS"

# ── HS 编码表（2026-09-18 口径修正）────────────────────────────────────────────
# 背景（技术事实，非主观判断）：UN Comtrade 的 4 位 HS「标题码」(heading code) 是跨物种口径，
# 不能当「牛专属」使用。实测确认：
#   - 0206（4 位）= 全物种种食用杂碎标题（牛+猪+羊+山羊+马+驴+骡）；
#     澳大利亚 2023：0206 = 889,444 吨 = 牛 6 位码 714,634 + 非牛 6 位码 174,810（精确相等），
#     EU27 的 0206 中牛仅占约 10.6%，九成是猪杂碎。
#   - 4101（4 位）含马属皮（生皮/毛皮大类），并非牛专属。
#   - 0401/0402/0405/0406（4 位）为混合物种乳制品（牛/水牛/羊/山羊奶）。
# 故弃用上述 4 位码，全部改用牛专属 6 位码（020610/020621/020622/020629、410120、
# 040110…040690 等）重采，杜绝数据口径污染。其余 5 个 4/5 位纯牛码
# （0102/0201/0202/160250/051110）经核实无跨物种问题，保留不动。
# 注：_HS_CODES_ALL 由本字典派生（",".join(HS_CODES)），key 全为 6 位后自动无 4 位污染。
HS_CODES = {
    "0102": "活牛",
    "0201": "鲜冷牛肉",
    "0202": "冻牛肉",
    # 0206 原为 4 位全物种杂碎标题码（牛+猪+羊+山羊+马），改为牛专属 6 位码：
    "020610": "鲜冷藏牛杂碎",
    "020621": "冻牛舌",
    "020622": "冻牛肝",
    "020629": "其他冻牛杂碎",
    # 4101 原为 4 位（含马属皮），改为牛专属 410120：
    "410120": "生牛皮（牛）",
    "160250": "加工牛肉",
    # 040x 乳制品原为 4 位混合物种，改为牛专属 6 位码：
    "040110": "未浓缩加糖牛乳",
    "040120": "未浓缩加糖牛乳(脂1-6%)",
    "040130": "未浓缩加糖牛乳(脂>6%)",
    "040140": "未浓缩加糖牛乳(脂>21%)",
    "040150": "未浓缩加糖牛乳(其他)",
    "040210": "脱脂牛乳粉",
    "040221": "全脂牛乳粉",
    "040229": "其他牛乳粉",
    "040510": "牛乳制黄油",
    "040520": "牛乳制乳脂",
    "040590": "其他牛乳制黄油/乳脂",
    "040610": "鲜牛乳酪",
    "040620": "牛乳制磨碎/粉化乳酪",
    "040630": "牛乳制加工乳酪",
    "040640": "蓝纹牛乳酪",
    "040690": "其他牛乳酪",
    "051110": "牛精液",
}

# ── 批量请求参数（2026-09-14 切片优化，详见 fetch_comtrade 内注释）────────────
# Comtrade preview 端点支持 cmdCode / flowCode 逗号分隔批量，但 period 不支持
# （多年度会返回 429/400），故仍按年切片。
_HS_CODES_ALL: str = ",".join(HS_CODES)
_FLOW_CODES_ALL: str = "X,M"
# by-partner 口径：每 HS × 流向 × 贸易伙伴 一行，行数远大于聚合口径，故 HS 分 3 块（9/9/8）。
# 必须覆盖 HS_CODES 全部 26 个 6 位 key；不再出现 0206/4101/0401/0402/0405/0406 这 6 个 4 位码。
_HS_CHUNKS_BY_PARTNER: list[str] = [
    "0102,0201,0202,020610,020621,020622,020629,410120,160250",
    "040110,040120,040130,040140,040150,040210,040221,040229,040510",
    "040520,040590,040610,040620,040630,040640,040690,051110",
]
_FLOW_CODES_BY_PARTNER: tuple[str, ...] = ("X,M",)


def _extract_comtrade_items(data: Any) -> list[dict[str, Any]]:
    """从 Comtrade 响应中提取数据行。

    该端点在不同请求形态下会返回两种结构：裸 list，或 ``{"data": [...]}`` 包装。
    统一归一化，避免调用方各自假设结构导致 AttributeError。
    """
    if isinstance(data, list):
        return [i for i in data if isinstance(i, dict)]
    if isinstance(data, dict):
        for key in ("data", "results", "records"):
            val = data.get(key)
            if isinstance(val, list):
                return [i for i in val if isinstance(i, dict)]
    return []


TARGETS = [
    (76, "巴西"),
    (97, "EU27"),
    (36, "澳大利亚"),
    (32, "阿根廷"),
    (842, "美国"),
    (858, "乌拉圭"),
    (554, "新西兰"),
    (124, "加拿大"),
    # 2026-07-31: 新增 6 国覆盖（UK 及 GAP3 中缺失 COMTRADE 的国家）
    (826, "英国"),
    (484, "墨西哥"),
    (600, "巴拉圭"),
    (392, "日本"),
    (410, "韩国"),
    (710, "南非"),
    # 2026-08-23: 补充中国（preview API 实测有 HS 级数据，2000 起 518 行已入库）。
    # 印度(356) 实测 preview API 无 HS 级数据（items=0），已从 TARGETS 移除，
    # 其贸易数据待 FAOSTAT Trade 兜底（faostat_adapter.run_faostat_trade_sync）。
    (156, "中国"),
]

# ── Partner code → name mappings (shared by both fetch_comtrade and fetch_comtrade_by_partner) ──

PARTNER_CODE_TO_EN = {
    0: "World",
    4: "Afghanistan",
    8: "Albania",
    12: "Algeria",
    16: "American Samoa",
    20: "Andorra",
    24: "Angola",
    28: "Antigua and Barbuda",
    31: "Azerbaijan",
    32: "Argentina",
    36: "Australia",
    40: "Austria",
    44: "Bahamas",
    48: "Bahrain",
    50: "Bangladesh",
    51: "Armenia",
    52: "Barbados",
    56: "Belgium",
    60: "Bermuda",
    64: "Bhutan",
    68: "Bolivia",
    70: "Bosnia and Herzegovina",
    72: "Botswana",
    76: "Brazil",
    84: "Belize",
    90: "Solomon Islands",
    96: "Brunei",
    100: "Bulgaria",
    104: "Myanmar",
    108: "Burundi",
    112: "Belarus",
    116: "Cambodia",
    120: "Cameroon",
    124: "Canada",
    132: "Cape Verde",
    140: "Central African Republic",
    144: "Sri Lanka",
    148: "Chad",
    152: "Chile",
    156: "China",
    158: "Taiwan, China",
    170: "Colombia",
    174: "Comoros",
    178: "Congo",
    180: "DR Congo",
    188: "Costa Rica",
    191: "Croatia",
    192: "Cuba",
    196: "Cyprus",
    203: "Czechia",
    204: "Benin",
    208: "Denmark",
    212: "Dominica",
    214: "Dominican Republic",
    218: "Ecuador",
    222: "El Salvador",
    226: "Equatorial Guinea",
    231: "Ethiopia",
    232: "Eritrea",
    233: "Estonia",
    242: "Fiji",
    246: "Finland",
    250: "France",
    262: "Djibouti",
    266: "Gabon",
    268: "Georgia",
    270: "Gambia",
    275: "Palestine",
    276: "Germany",
    288: "Ghana",
    292: "Gibraltar",
    296: "Kiribati",
    300: "Greece",
    304: "Greenland",
    308: "Grenada",
    320: "Guatemala",
    324: "Guinea",
    328: "Guyana",
    332: "Haiti",
    340: "Honduras",
    344: "Hong Kong, China",
    348: "Hungary",
    352: "Iceland",
    356: "India",
    360: "Indonesia",
    364: "Iran",
    368: "Iraq",
    372: "Ireland",
    376: "Israel",
    380: "Italy",
    384: "Cote d'Ivoire",
    388: "Jamaica",
    392: "Japan",
    398: "Kazakhstan",
    400: "Jordan",
    404: "Kenya",
    408: "North Korea",
    410: "South Korea",
    414: "Kuwait",
    417: "Kyrgyzstan",
    418: "Laos",
    422: "Lebanon",
    426: "Lesotho",
    428: "Latvia",
    430: "Liberia",
    434: "Libya",
    440: "Lithuania",
    442: "Luxembourg",
    446: "Macao, China",
    450: "Madagascar",
    454: "Malawi",
    458: "Malaysia",
    462: "Maldives",
    466: "Mali",
    470: "Malta",
    478: "Mauritania",
    480: "Mauritius",
    484: "Mexico",
    492: "Monaco",
    496: "Mongolia",
    498: "Moldova",
    499: "Montenegro",
    504: "Morocco",
    508: "Mozambique",
    512: "Oman",
    516: "Namibia",
    524: "Nepal",
    528: "Netherlands",
    540: "New Caledonia",
    548: "Vanuatu",
    554: "New Zealand",
    558: "Nicaragua",
    562: "Niger",
    566: "Nigeria",
    578: "Norway",
    586: "Pakistan",
    591: "Panama",
    598: "Papua New Guinea",
    600: "Paraguay",
    604: "Peru",
    608: "Philippines",
    616: "Poland",
    620: "Portugal",
    624: "Guinea-Bissau",
    626: "Timor-Leste",
    630: "Puerto Rico",
    634: "Qatar",
    642: "Romania",
    643: "Russia",
    646: "Rwanda",
    662: "Saint Lucia",
    670: "Saint Vincent and the Grenadines",
    682: "Saudi Arabia",
    686: "Senegal",
    688: "Serbia",
    690: "Seychelles",
    694: "Sierra Leone",
    702: "Singapore",
    703: "Slovakia",
    704: "Vietnam",
    705: "Slovenia",
    706: "Somalia",
    710: "South Africa",
    716: "Zimbabwe",
    724: "Spain",
    728: "South Sudan",
    729: "Sudan",
    740: "Suriname",
    748: "Eswatini",
    752: "Sweden",
    756: "Switzerland",
    760: "Syria",
    762: "Tajikistan",
    764: "Thailand",
    768: "Togo",
    776: "Tonga",
    780: "Trinidad and Tobago",
    784: "UAE",
    788: "Tunisia",
    792: "Turkiye",
    795: "Turkmenistan",
    800: "Uganda",
    804: "Ukraine",
    807: "North Macedonia",
    818: "Egypt",
    826: "UK",
    834: "Tanzania",
    840: "USA",
    854: "Burkina Faso",
    858: "Uruguay",
    860: "Uzbekistan",
    862: "Venezuela",
    882: "Samoa",
    887: "Yemen",
    894: "Zambia",
    899: "Unspecified",
    # ── M49 补充：Comtrade API 实际返回但原字典缺失的代码 ──
    10: "Antarctica",
    92: "British Virgin Islands",
    136: "Cayman Islands",
    162: "Christmas Island",
    166: "Cocos (Keeling) Islands",
    184: "Cook Islands",
    234: "Faroe Islands",
    238: "Falkland Islands (Malvinas)",
    251: "France, metropolitan",
    258: "French Polynesia",
    260: "French Southern Territories",
    316: "Guam",
    336: "Holy See (Vatican)",
    490: "Other Asia, not elsewhere specified",
    500: "Montserrat",
    520: "Nauru",
    531: "Curacao",
    533: "Aruba",
    534: "Sint Maarten (Dutch part)",
    535: "Caribbean Netherlands",
    570: "Niue",
    574: "Norfolk Island",
    577: "Other Oceania, not elsewhere specified",
    580: "Northern Mariana Islands",
    581: "United States Minor Outlying Islands",
    583: "Micronesia",
    584: "Marshall Islands",
    585: "Palau",
    612: "Pitcairn Islands",
    652: "Saint Barthelemy",
    659: "Saint Kitts and Nevis",
    660: "Anguilla",
    663: "Saint Martin (French part)",
    674: "San Marino",
    699: "Areas, not elsewhere specified",
    757: "Other Europe, not elsewhere specified",
    772: "Tokelau",
    796: "Turks and Caicos Islands",
    837: "Other America, not elsewhere specified",
    839: "Other territories",
    842: "USA",  # Comtrade 使用 842（M49），而非 840（ISO 3166-1）
    876: "Wallis and Futuna",
    798: "Tuvalu",
    # ── Comtrade 专用代码（非标准 M49，但 API 实际返回）──
    579: "Puerto Rico",  # M49=630, Comtrade 用 579
    666: "Guadeloupe",  # M49=312, Comtrade 用 666
    678: "Sao Tome and Principe",  # M49 标准代码，原字典遗漏
}

PARTNER_CN = {
    "USA": "美国",
    "China": "中国",
    "Japan": "日本",
    "Hong Kong, China": "中国香港",
    "Taiwan, China": "中国台湾",
    "Mexico": "墨西哥",
    "South Korea": "韩国",
    "Viet Nam": "越南",
    "Vietnam": "越南",
    "Indonesia": "印度尼西亚",
    "Philippines": "菲律宾",
    "Saudi Arabia": "沙特阿拉伯",
    "UAE": "阿联酋",
    "UK": "英国",
    "France": "法国",
    "Germany": "德国",
    "Italy": "意大利",
    "Netherlands": "荷兰",
    "Belgium": "比利时",
    "Spain": "西班牙",
    "Switzerland": "瑞士",
    "Russia": "俄罗斯",
    "Australia": "澳大利亚",
    "New Zealand": "新西兰",
    "Brazil": "巴西",
    "Argentina": "阿根廷",
    "Chile": "智利",
    "Peru": "秘鲁",
    "Colombia": "哥伦比亚",
    "India": "印度",
    "Thailand": "泰国",
    "Singapore": "新加坡",
    "Malaysia": "马来西亚",
    "Macao, China": "中国澳门",
    "Israel": "以色列",
    "Turkiye": "土耳其",
    "Romania": "罗马尼亚",
    "Poland": "波兰",
    "Portugal": "葡萄牙",
    "Czechia": "捷克",
    "Hungary": "匈牙利",
    "Greece": "希腊",
    "Sweden": "瑞典",
    "Denmark": "丹麦",
    "Norway": "挪威",
    "Finland": "芬兰",
    "Ireland": "爱尔兰",
    "Iceland": "冰岛",
    "Estonia": "爱沙尼亚",
    "Latvia": "拉脱维亚",
    "Lithuania": "立陶宛",
    "Slovakia": "斯洛伐克",
    "Slovenia": "斯洛文尼亚",
    "Bulgaria": "保加利亚",
    "Croatia": "克罗地亚",
    "Serbia": "塞尔维亚",
    "Ukraine": "乌克兰",
    "Belarus": "白俄罗斯",
    # ── 补全：所有 PARTNER_CODE_TO_EN 对应的中文名 ──
    "Canada": "加拿大",
    "Uruguay": "乌拉圭",
    "Paraguay": "巴拉圭",
    "Venezuela": "委内瑞拉",
    "Bolivia": "玻利维亚",
    "Ecuador": "厄瓜多尔",
    "Guyana": "圭亚那",
    "Suriname": "苏里南",
    "Costa Rica": "哥斯达黎加",
    "El Salvador": "萨尔瓦多",
    "Guatemala": "危地马拉",
    "Nicaragua": "尼加拉瓜",
    "Panama": "巴拿马",
    "Honduras": "洪都拉斯",
    "Belize": "伯利兹",
    "Dominican Republic": "多米尼加共和国",
    "Dominica": "多米尼克",
    "Grenada": "格林纳达",
    "Saint Lucia": "圣卢西亚",
    "Saint Vincent and the Grenadines": "圣文森特和格林纳丁斯",
    "Saint Kitts and Nevis": "圣基茨和尼维斯",
    "Antigua and Barbuda": "安提瓜和巴布达",
    "Bahamas": "巴哈马",
    "Barbados": "巴巴多斯",
    "Trinidad and Tobago": "特立尼达和多巴哥",
    "Jamaica": "牙买加",
    "Cuba": "古巴",
    "Haiti": "海地",
    "Lebanon": "黎巴嫩",
    "Jordan": "约旦",
    "Kuwait": "科威特",
    "Qatar": "卡塔尔",
    "Bahrain": "巴林",
    "Oman": "阿曼",
    "Iraq": "伊拉克",
    "Iran": "伊朗",
    "Syria": "叙利亚",
    "Yemen": "也门",
    "Afghanistan": "阿富汗",
    "Pakistan": "巴基斯坦",
    "Bangladesh": "孟加拉国",
    "Sri Lanka": "斯里兰卡",
    "Nepal": "尼泊尔",
    "Bhutan": "不丹",
    "Mongolia": "蒙古",
    "Kazakhstan": "哈萨克斯坦",
    "Uzbekistan": "乌兹别克斯坦",
    "Kyrgyzstan": "吉尔吉斯斯坦",
    "Tajikistan": "塔吉克斯坦",
    "Turkmenistan": "土库曼斯坦",
    "Laos": "老挝",
    "Cambodia": "柬埔寨",
    "Brunei": "文莱",
    "Timor-Leste": "东帝汶",
    "Maldives": "马尔代夫",
    "Seychelles": "塞舌尔",
    "Mauritius": "毛里求斯",
    "Madagascar": "马达加斯加",
    "Mauritania": "毛里塔尼亚",
    "Mali": "马里",
    "Niger": "尼日尔",
    "Chad": "乍得",
    "Senegal": "塞内加尔",
    "Gambia": "冈比亚",
    "Guinea": "几内亚",
    "Guinea-Bissau": "几内亚比绍",
    "Sierra Leone": "塞拉利昂",
    "Liberia": "利比里亚",
    "Cote d'Ivoire": "科特迪瓦",
    "Ghana": "加纳",
    "Togo": "多哥",
    "Benin": "贝宁",
    "Burkina Faso": "布基纳法索",
    "Cape Verde": "佛得角",
    "Cameroon": "喀麦隆",
    "Central African Republic": "中非共和国",
    "Equatorial Guinea": "赤道几内亚",
    "Gabon": "加蓬",
    "Congo": "刚果",
    "DR Congo": "刚果民主共和国",
    "Angola": "安哥拉",
    "Mozambique": "莫桑比克",
    "Malawi": "马拉维",
    "Zambia": "赞比亚",
    "Zimbabwe": "津巴布韦",
    "Botswana": "博茨瓦纳",
    "Namibia": "纳米比亚",
    "Lesotho": "莱索托",
    "Eswatini": "斯威士兰",
    "Uganda": "乌干达",
    "Rwanda": "卢旺达",
    "Burundi": "布隆迪",
    "Tanzania": "坦桑尼亚",
    "Kenya": "肯尼亚",
    "Ethiopia": "埃塞俄比亚",
    "Eritrea": "厄立特里亚",
    "Djibouti": "吉布提",
    "Somalia": "索马里",
    "South Sudan": "南苏丹",
    "Sudan": "苏丹",
    "Egypt": "埃及",
    "Libya": "利比亚",
    "Tunisia": "突尼斯",
    "Algeria": "阿尔及利亚",
    "Morocco": "摩洛哥",
    "South Africa": "南非",
    "Nigeria": "尼日利亚",
    "Comoros": "科摩罗",
    "North Korea": "朝鲜",
    "Myanmar": "缅甸",
    "Solomon Islands": "所罗门群岛",
    "Fiji": "斐济",
    "Vanuatu": "瓦努阿图",
    "Papua New Guinea": "巴布亚新几内亚",
    "New Caledonia": "新喀里多尼亚",
    "Samoa": "萨摩亚",
    "Tonga": "汤加",
    "Kiribati": "基里巴斯",
    "American Samoa": "美属萨摩亚",
    "Greenland": "格陵兰",
    "Bermuda": "百慕大",
    "Gibraltar": "直布罗陀",
    "Andorra": "安道尔",
    "Monaco": "摩纳哥",
    "San Marino": "圣马力诺",
    "Liechtenstein": "列支敦士登",
    "Luxembourg": "卢森堡",
    "Malta": "马耳他",
    "Cyprus": "塞浦路斯",
    "Austria": "奥地利",
    "Montenegro": "黑山",
    "Albania": "阿尔巴尼亚",
    "Bosnia and Herzegovina": "波黑",
    "North Macedonia": "北马其顿",
    "Moldova": "摩尔多瓦",
    "Georgia": "格鲁吉亚",
    "Armenia": "亚美尼亚",
    "Azerbaijan": "阿塞拜疆",
    "Palestine": "巴勒斯坦",
    "Unspecified": "未指定",
    "Antarctica": "南极洲",
    "British Virgin Islands": "英属维尔京群岛",
    "Cayman Islands": "开曼群岛",
    "Christmas Island": "圣诞岛",
    "Cocos (Keeling) Islands": "科科斯（基林）群岛",
    "Cook Islands": "库克群岛",
    "Faroe Islands": "法罗群岛",
    "Falkland Islands (Malvinas)": "福克兰群岛（马尔维纳斯）",
    "France, metropolitan": "法国本土",
    "French Polynesia": "法属波利尼西亚",
    "French Southern Territories": "法属南方领地",
    "Guam": "关岛",
    "Holy See (Vatican)": "梵蒂冈",
    "Other Asia, not elsewhere specified": "亚洲其他地区",
    "Montserrat": "蒙特塞拉特",
    "Nauru": "瑙鲁",
    "Curacao": "库拉索",
    "Aruba": "阿鲁巴",
    "Sint Maarten (Dutch part)": "圣马丁（荷属）",
    "Caribbean Netherlands": "荷属加勒比区",
    "Niue": "纽埃",
    "Norfolk Island": "诺福克岛",
    "Other Oceania, not elsewhere specified": "大洋洲其他地区",
    "Northern Mariana Islands": "北马里亚纳群岛",
    "United States Minor Outlying Islands": "美国本土外小岛屿",
    "Micronesia": "密克罗尼西亚",
    "Marshall Islands": "马绍尔群岛",
    "Palau": "帕劳",
    "Pitcairn Islands": "皮特凯恩群岛",
    "Saint Barthelemy": "圣巴泰勒米",
    "Anguilla": "安圭拉",
    "Saint Martin (French part)": "圣马丁（法属）",
    "Areas, not elsewhere specified": "其他地区",
    "Other Europe, not elsewhere specified": "欧洲其他地区",
    "Tokelau": "托克劳",
    "Turks and Caicos Islands": "特克斯和凯科斯群岛",
    "Other America, not elsewhere specified": "美洲其他地区",
    "Other territories": "其他地区",
    "Wallis and Futuna": "瓦利斯和富图纳",
    "Tuvalu": "图瓦卢",
    "Puerto Rico": "波多黎各",
    "Guadeloupe": "瓜德罗普",
    "Sao Tome and Principe": "圣多美和普林西比",
}


async def fetch_comtrade(
    source_db_path: str,
    full_refresh: bool = False,
    countries: list[int] | None = None,
) -> dict:
    """从 UN Comtrade API 拉取巴西+EU27 贸易数据并写入源 DB。

    Args:
        source_db_path: 源 DB 路径（cattle_comtrade.db）
        full_refresh: 清空 comtrade_trade 后全量重抓
        countries: 仅抓取指定 reporter M49 列表（None=全部 TARGETS，用于增量补国）

    Returns:
        {"inserted": int, "skipped": int, "errors": int}
    """
    import sqlite3

    client = HttpClient(delay=1.5, max_retries=5, timeout=60)
    conn = sqlite3.connect(source_db_path)
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA synchronous=OFF")
    conn.execute("PRAGMA foreign_keys=ON")

    conn.execute("""
        CREATE TABLE IF NOT EXISTS comtrade_trade (
            reporter_code INTEGER,
            reporter_name TEXT,
            year INTEGER,
            hs_code TEXT,
            hs_name TEXT,
            flow TEXT,
            qty_kg REAL,
            value_usd REAL,
            row_hash TEXT,
            PRIMARY KEY (reporter_code, year, hs_code, flow)
        )
    """)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS fetch_state (
            source TEXT, dataset TEXT, slice_key TEXT,
            completed INTEGER DEFAULT 0, row_count INTEGER DEFAULT 0,
            updated_at TEXT, last_data_date TEXT DEFAULT '',
            PRIMARY KEY (source, dataset, slice_key)
        )
    """)
    # 幂等迁移：旧库 fetch_state 可能为 6 列（缺 last_data_date），补列对齐 7 列形态。
    try:
        cols = [r[1] for r in conn.execute("PRAGMA table_info(fetch_state)").fetchall()]
        if "last_data_date" not in cols:
            conn.execute("ALTER TABLE fetch_state ADD COLUMN last_data_date TEXT DEFAULT ''")
            conn.commit()
            logger.info("Comtrade: migrated fetch_state to add last_data_date column")
    except Exception:
        pass
    conn.commit()

    SOURCE = "comtrade"
    total_inserted = 0
    total_skipped = 0
    total_errors = 0

    # full_refresh: 清空 fetch_state 强制重新拉取全量；数据表不清空——
    # 写入路径按 row_hash/PK 做 INSERT OR IGNORE（幂等 upsert），
    # 避免清表后灌数失败导致 comtrade_trade 数据丢失。
    if full_refresh:
        backup_db(source_db_path, "comtrade_full_refresh")
        conn.execute("DELETE FROM fetch_state WHERE source=?", (SOURCE,))
        conn.commit()
        logger.info("Comtrade: full_refresh enabled, reset fetch_state (upsert overwrite)")

    from datetime import datetime as _dt

    _max_year = _dt.now().year
    # 审计 #23：UN Comtrade 匿名 preview 端点按小时配额限流。一旦 429 且重试耗尽，
    # 继续遍历剩余切片只会持续打爆配额，故置位后中止本轮（已完成切片由
    # fetch_state 记录，下轮增量续跑）。
    #
    # 2026-09-14 切片粒度调整：原「1 请求 = 1 HS × 1 流向」= 16 国 × 27 年 ×
    # 11 HS × 2 流向 = 9504 次请求；叠加 HttpClient.delay(1.5s) 与循环内显式
    # sleep(1.5s) 需 ~8 小时，必然撞破整源超时（本轮 600s FAIL）。
    # 实测 preview 端点支持 cmdCode / flowCode 逗号批量（period **不支持**批量，
    # 多年度会 429/400，故仍按年切片），且返回行自带 cmdCode/flowCode 可安全拆分。
    # 批量后切片数 = 16 × 27 = 432（降 22 倍），并去掉与 delay 重复的显式 sleep。
    rate_limited = False
    targets = TARGETS if countries is None else [t for t in TARGETS if t[0] in countries]
    for code, name in targets:
        if rate_limited:
            break
        for year in range(2000, _max_year + 1):
            if rate_limited:
                break
            sid = f"{code}_{year}"

            if _slice_done(conn, SOURCE, sid, "v2"):
                total_skipped += 1
                continue

            try:
                # UN Comtrade API returns 200 OK with no Content-Type header
                # → aiohttp's r.json() raises ContentTypeError → retry loop
                # Workaround: read as text then json.loads
                text = await client.get_text(
                    COMT_URL,
                    params={
                        "reporterCode": code,
                        "period": str(year),
                        "cmdCode": _HS_CODES_ALL,
                        "flowCode": _FLOW_CODES_ALL,
                        "partnerCode": 0,
                    },
                )
                data = json.loads(text)
                items = _extract_comtrade_items(data)
                for item in items:
                    hs_code = str(item.get("cmdCode") or "").strip()
                    flow = str(item.get("flowCode") or "").strip().upper()
                    if hs_code not in HS_CODES or flow not in ("X", "M"):
                        continue
                    _upsert_row(
                        conn,
                        "comtrade_trade",
                        {
                            "reporter_code": code,
                            "reporter_name": name,
                            "year": year,
                            "hs_code": hs_code,
                            "hs_name": HS_CODES[hs_code],
                            "flow": flow,
                            "qty_kg": item.get("netWgt") or 0,
                            "value_usd": item.get("primaryValue") or 0,
                        },
                    )
                    total_inserted += 1

                _mark_slice(conn, SOURCE, sid, "v2", len(items))
                logger.debug("comtrade %s %d (batched HS×flow): %d rows", name, year, len(items))

                # HttpClient(delay=1.5) 已在请求间限速，无需再显式 sleep

            except RateLimitError as e:
                rate_limited = True
                logger.error(
                    "comtrade %s %d: 429 限流且重试耗尽，中止本轮扫描（已完成切片已入库，下轮增量续跑）: %s",
                    name,
                    year,
                    e,
                )
                total_errors += 1
            except Exception as e:
                logger.warning("comtrade %s %d failed: %s", name, year, e)
                total_errors += 1
                await asyncio.sleep(3)

    try:
        _last = get_last_date(conn, "comtrade_trade", "year")
        record_fetch_meta(conn, "comtrade", last_date=str(_last) if _last else None, row_count=total_inserted)
    except Exception as _e:
        logger.warning(
            "Swallowed exception (non-fatal, observability added): %s",
            _e,
            exc_info=True,
        )

    conn.close()
    return {"inserted": total_inserted, "skipped": total_skipped, "errors": total_errors}


async def fetch_comtrade_by_partner(
    source_db_path: str,
    year: int | None = None,
    years: list[int] | None = None,
    countries: list[int] | None = None,
) -> dict:
    """Fetch UN Comtrade by-partner data for target countries.

    Unlike fetch_comtrade() which uses partnerCode=0 (aggregated), this function
    omits partnerCode so every row carries a specific partnerCode/Desc.
    Writes to comtrade_trade_by_partner table.

    Args:
        source_db_path: path to cattle_comtrade.db
        year: 单一年份（与 years 互斥；指定时只抓该年）
        years: 显式年份列表（增量窗口）；均未指定时默认抓 [当年, 当年-1, 当年-2]，
            以覆盖年度数据延迟发布与近 2 年修订；已完成切片(_slice_done)会被跳过，
            不重复打 API。
        countries: 仅抓取指定 reporter M49 列表（None=全部 TARGETS，用于增量补国）

    Returns:
        {"inserted": int, "skipped": int, "errors": int}
    """
    import sqlite3

    year_list = _resolve_comtrade_years(year, years)

    client = HttpClient(delay=1.5, max_retries=5, timeout=60)
    conn = sqlite3.connect(source_db_path)
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA synchronous=OFF")
    conn.execute("PRAGMA foreign_keys=ON")

    conn.execute("""
        CREATE TABLE IF NOT EXISTS fetch_state (
            source TEXT, dataset TEXT, slice_key TEXT,
            completed INTEGER DEFAULT 0, row_count INTEGER DEFAULT 0,
            updated_at TEXT, last_data_date TEXT DEFAULT '',
            PRIMARY KEY (source, dataset, slice_key)
        )
    """)
    # 幂等迁移：旧库 fetch_state 可能为 6 列（缺 last_data_date），补列对齐 7 列形态。
    try:
        cols = [r[1] for r in conn.execute("PRAGMA table_info(fetch_state)").fetchall()]
        if "last_data_date" not in cols:
            conn.execute("ALTER TABLE fetch_state ADD COLUMN last_data_date TEXT DEFAULT ''")
            conn.commit()
            logger.info("Comtrade: migrated fetch_state to add last_data_date column")
    except Exception:
        pass
    conn.execute("""
        CREATE TABLE IF NOT EXISTS comtrade_trade_by_partner (
            reporter_code INTEGER,
            reporter_name TEXT,
            year INTEGER,
            hs_code TEXT,
            hs_name TEXT,
            flow TEXT,
            partner_code INTEGER,
            partner_iso TEXT,
            partner_desc TEXT,
            partner_name_en TEXT,
            partner_name_cn TEXT,
            qty_kg REAL,
            value_usd REAL,
            row_hash TEXT,
            PRIMARY KEY (reporter_code, year, hs_code, flow, partner_code)
        )
    """)
    conn.commit()

    SOURCE = "comtrade"
    total_inserted = 0
    total_skipped = 0
    total_errors = 0

    targets = TARGETS if countries is None else [t for t in TARGETS if t[0] in countries]
    # 2026-09-14: 与 fetch_comtrade 同理改为批量。by-partner 口径返回行数远大于
    # 聚合口径（每 HS × 流向 × 贸易伙伴 一行），11 个 HS 一次性全量过大易触发
    # 上游限流，故 HS 分 3 块（4/3/4）+ flow 合并 X,M：
    #   切片 = 16 国 × N 年 × 3 块（原 16 × N × 11 × 2，降约 7 倍）
    for code, name in targets:
        for chunk_idx, hs_chunk in enumerate(_HS_CHUNKS_BY_PARTNER):
            for flow in _FLOW_CODES_BY_PARTNER:
                for yr in year_list:
                    sid = f"{code}_{yr}_p{chunk_idx}_{flow}"

                    if _slice_done(conn, SOURCE, sid, "v2"):
                        total_skipped += 1
                        continue

                    try:
                        text = await client.get_text(
                            COMT_URL,
                            params={
                                "reporterCode": code,
                                "period": str(yr),
                                "cmdCode": hs_chunk,
                                "flowCode": flow,
                                # NO partnerCode=0 — each row carries partner info
                            },
                        )
                        data = json.loads(text)
                        items = _extract_comtrade_items(data)
                        inserted = 0
                        for item in items:
                            pcode = item.get("partnerCode", 0)
                            if pcode == 0:  # skip World aggregate
                                continue
                            hs_code = str(item.get("cmdCode") or "").strip()
                            item_flow = str(item.get("flowCode") or "").strip().upper()
                            if hs_code not in HS_CODES:
                                continue
                            if item_flow not in ("X", "M"):
                                continue
                            pen = PARTNER_CODE_TO_EN.get(pcode, f"Partner-{pcode}")
                            pcn = PARTNER_CN.get(pen, pen)
                            conn.execute(
                                """INSERT OR REPLACE INTO comtrade_trade_by_partner
                                   VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                                (
                                    code,
                                    name,
                                    yr,
                                    hs_code,
                                    HS_CODES[hs_code],
                                    item_flow,
                                    pcode,
                                    item.get("partnerISO"),
                                    item.get("partnerDesc"),
                                    pen,
                                    pcn,
                                    item.get("netWgt") or 0,
                                    item.get("primaryValue") or 0,
                                    f"{code}_{yr}_{hs_code}_{item_flow}_{pcode}",
                                ),
                            )
                            inserted += 1
                        total_inserted += inserted

                        _mark_slice(conn, SOURCE, sid, "v2", len(items))
                        logger.debug(
                            "comtrade_by_partner %s %d chunk%d(%s): %d",
                            name,
                            yr,
                            chunk_idx,
                            flow,
                            len(items),
                        )

                        # HttpClient(delay=1.5) 已在请求间限速，无需再显式 sleep

                    except Exception as e:
                        logger.warning(
                            "comtrade_by_partner %s %d chunk%d(%s) failed: %s",
                            name,
                            yr,
                            chunk_idx,
                            flow,
                            e,
                        )
                        total_errors += 1
                        await asyncio.sleep(3)

    try:
        _last = get_last_date(conn, "comtrade_trade_by_partner", "year")
        record_fetch_meta(
            conn, "comtrade_by_partner", last_date=str(_last) if _last else None, row_count=total_inserted
        )
    except Exception as _e:
        logger.warning(
            "Swallowed exception (non-fatal, observability added): %s",
            _e,
            exc_info=True,
        )

    conn.close()
    return {"inserted": total_inserted, "skipped": total_skipped, "errors": total_errors}


def _slice_done(conn, source: str, dataset: str, slice_key: str) -> bool:
    cur = conn.execute(
        "SELECT completed FROM fetch_state WHERE source=? AND dataset=? AND slice_key=?",
        (source, dataset, slice_key),
    ).fetchone()
    return bool(cur and cur[0])


def _resolve_comtrade_years(year: int | None, years: list[int] | None) -> list[int]:
    """解析增量年份窗口。

    - years 显式指定 → 去重升序
    - year 单年指定 → [year]
    - 均未指定 → [当年, 当年-1, 当年-2]（覆盖年度数据延迟发布 + 近 2 年修订）
    """
    if years is not None:
        return sorted({int(y) for y in years})
    if year is not None:
        return [int(year)]
    from datetime import datetime as _dt

    y = _dt.now().year
    return [y, y - 1, y - 2]


def _mark_slice(conn, source: str, dataset: str, slice_key: str, row_count: int) -> None:
    """标记某切片为已完成。

    关键修复（数据准确性）：row_count==0（如当年数据尚未发布）时**不**标记
    completed=1，使其保持 pending，下次调度重试即可自动补数；仅在确有数据时
    落库为完成态。避免「当年未出数却被标记完成 → 永远补不上」的永久缺口。
    """
    if row_count > 0:
        conn.execute(
            "INSERT INTO fetch_state(source,dataset,slice_key,completed,row_count,updated_at) "
            "VALUES(?,?,?,1,?,datetime('now')) "
            "ON CONFLICT(source,dataset,slice_key) DO UPDATE SET "
            "completed=1, row_count=?, updated_at=datetime('now')",
            (source, dataset, slice_key, row_count, row_count),
        )
    else:
        # 0 行：数据尚未发布（如当前年未出数），不标记完成，留待下次重试。
        conn.execute(
            "INSERT INTO fetch_state(source,dataset,slice_key,completed,row_count,updated_at) "
            "VALUES(?,?,?,0,0,datetime('now')) "
            "ON CONFLICT(source,dataset,slice_key) DO UPDATE SET "
            "completed=0, row_count=0, updated_at=datetime('now')",
            (source, dataset, slice_key),
        )
    conn.commit()


def _upsert_row(conn, table: str, row: dict) -> None:
    import hashlib

    row_hash = hashlib.md5(
        "|".join("" if row.get(c) is None else str(row[c]) for c in sorted(row.keys())).encode("utf-8")
    ).hexdigest()
    keys = list(row.keys())
    placeholders = ",".join("?" * len(keys))
    cols = ",".join(f'"{k}"' for k in keys)
    conn.execute(
        f'INSERT OR IGNORE INTO "{table}" ({cols}, row_hash) VALUES ({placeholders}, ?)',
        [row[k] for k in keys] + [row_hash],
    )
