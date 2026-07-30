"""UN Comtrade 数据获取适配器。

API: https://comtradeapi.un.org/public/v1/preview/C/A/HS
无需 API Key（preview 端点）。

迁移自 cattle_global/src/comtrade/fetch_trade.py。
"""

from __future__ import annotations

import asyncio
import json
import logging

from backend.src.apps.crawler.cattle_global.infrastructure.adapters.http_client import HttpClient

logger = logging.getLogger(__name__)

COMT_URL = "https://comtradeapi.un.org/public/v1/preview/C/A/HS"

HS_CODES = {
    "0102": "活牛",
    "0201": "鲜冷牛肉",
    "0202": "冻牛肉",
    "0206": "牛杂碎",
    "4101": "生牛皮",
    "160250": "加工牛肉",
    "0401": "鲜奶&奶油",
    "0402": "浓缩乳",
    "0405": "黄油",
    "0406": "奶酪",
    "051110": "牛精液",
}

TARGETS = [
    (76, "巴西"),
    (97, "EU27"),
    (36, "澳大利亚"),
    (32, "阿根廷"),
    (842, "美国"),
    (858, "乌拉圭"),
    (554, "新西兰"),
    (124, "加拿大"),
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
    "Cuba": "古巴",
    "Panama": "巴拿马",
    "Honduras": "洪都拉斯",
    "Egypt": "埃及",
    "South Africa": "南非",
    "Nigeria": "尼日利亚",
    "Algeria": "阿尔及利亚",
    "Morocco": "摩洛哥",
    "Tunisia": "突尼斯",
    "Libya": "利比亚",
    "Kenya": "肯尼亚",
    "India": "印度",
    "Pakistan": "巴基斯坦",
    "Bangladesh": "孟加拉国",
    "Thailand": "泰国",
    "Singapore": "新加坡",
    "Malaysia": "马来西亚",
    "Myanmar": "缅甸",
    "Cambodia": "柬埔寨",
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
}


async def fetch_comtrade(source_db_path: str, full_refresh: bool = False) -> dict:
    """从 UN Comtrade API 拉取巴西+EU27 贸易数据并写入源 DB。

    Args:
        source_db_path: 源 DB 路径（cattle_comtrade.db）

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
            updated_at TEXT,
            PRIMARY KEY (source, dataset, slice_key)
        )
    """)
    conn.commit()

    SOURCE = "comtrade"
    total_inserted = 0
    total_skipped = 0
    total_errors = 0

    # full_refresh: 清空 fetch_state 和 comtrade_trade，强制重新拉取全量数据
    if full_refresh:
        conn.execute("DELETE FROM comtrade_trade")
        conn.execute("DELETE FROM fetch_state WHERE source=?", (SOURCE,))
        conn.commit()
        logger.info("Comtrade: full_refresh enabled, cleared tables")

    for code, name in TARGETS:
        for year in range(2000, 2026):
            for hs_code, hs_name in HS_CODES.items():
                for flow in ("X", "M"):
                    sid = f"{code}_{hs_code}_{flow}_{year}"

                    if _slice_done(conn, SOURCE, sid, "v1"):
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
                                "cmdCode": hs_code,
                                "flowCode": flow,
                                "partnerCode": 0,
                            },
                        )
                        data = json.loads(text)
                        items = data.get("data", [])
                        for item in items:
                            _upsert_row(
                                conn,
                                "comtrade_trade",
                                {
                                    "reporter_code": code,
                                    "reporter_name": name,
                                    "year": year,
                                    "hs_code": hs_code,
                                    "hs_name": hs_name,
                                    "flow": flow,
                                    "qty_kg": item.get("netWgt") or 0,
                                    "value_usd": item.get("primaryValue") or 0,
                                },
                            )
                            total_inserted += 1

                        _mark_slice(conn, SOURCE, sid, "v1", len(items))
                        logger.debug("comtrade %s %d %s(%s): %d", name, year, hs_code, flow, len(items))

                        await asyncio.sleep(1.5)

                    except Exception as e:
                        logger.warning("comtrade %s %d %s(%s) failed: %s", name, year, hs_code, flow, e)
                        total_errors += 1
                        await asyncio.sleep(3)

    conn.close()
    return {"inserted": total_inserted, "skipped": total_skipped, "errors": total_errors}


async def fetch_comtrade_by_partner(source_db_path: str, year: int = 2024) -> dict:
    """Fetch UN Comtrade by-partner data for all 8 target countries.

    Unlike fetch_comtrade() which uses partnerCode=0 (aggregated), this function
    omits partnerCode so every row carries a specific partnerCode/Desc.
    Writes to comtrade_trade_by_partner table.

    Args:
        source_db_path: path to cattle_comtrade.db
        year: target year (default 2024)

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
        CREATE TABLE IF NOT EXISTS fetch_state (
            source TEXT, dataset TEXT, slice_key TEXT,
            completed INTEGER DEFAULT 0, row_count INTEGER DEFAULT 0,
            updated_at TEXT,
            PRIMARY KEY (source, dataset, slice_key)
        )
    """)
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

    for code, name in TARGETS:
        for hs_code, hs_name in HS_CODES.items():
            for flow in ("X", "M"):
                sid = f"{code}_{hs_code}_{flow}_{year}_partner"

                if _slice_done(conn, SOURCE, sid, "v1"):
                    total_skipped += 1
                    continue

                try:
                    text = await client.get_text(
                        COMT_URL,
                        params={
                            "reporterCode": code,
                            "period": str(year),
                            "cmdCode": hs_code,
                            "flowCode": flow,
                            # NO partnerCode=0 — each row carries partner info
                        },
                    )
                    data = json.loads(text)
                    items = data.get("data", [])
                    inserted = 0
                    for item in items:
                        pcode = item.get("partnerCode", 0)
                        if pcode == 0:  # skip World aggregate
                            continue
                        pen = PARTNER_CODE_TO_EN.get(pcode, f"Partner-{pcode}")
                        pcn = PARTNER_CN.get(pen, pen)
                        conn.execute(
                            """INSERT OR REPLACE INTO comtrade_trade_by_partner
                               VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                            (
                                code,
                                name,
                                year,
                                hs_code,
                                hs_name,
                                flow,
                                pcode,
                                item.get("partnerISO"),
                                item.get("partnerDesc"),
                                pen,
                                pcn,
                                item.get("netWgt") or 0,
                                item.get("primaryValue") or 0,
                                f"{code}_{year}_{hs_code}_{flow}_{pcode}",
                            ),
                        )
                        inserted += 1
                    total_inserted += inserted

                    _mark_slice(conn, SOURCE, sid, "v1", len(items))
                    logger.debug("comtrade_by_partner %s %d %s(%s): %d", name, year, hs_code, flow, len(items))

                    await asyncio.sleep(1.5)

                except Exception as e:
                    logger.warning("comtrade_by_partner %s %d %s(%s) failed: %s", name, year, hs_code, flow, e)
                    total_errors += 1
                    await asyncio.sleep(3)

    conn.close()
    return {"inserted": total_inserted, "skipped": total_skipped, "errors": total_errors}


def _slice_done(conn, source: str, dataset: str, slice_key: str) -> bool:
    cur = conn.execute(
        "SELECT completed FROM fetch_state WHERE source=? AND dataset=? AND slice_key=?",
        (source, dataset, slice_key),
    ).fetchone()
    return bool(cur and cur[0])


def _mark_slice(conn, source: str, dataset: str, slice_key: str, row_count: int) -> None:
    conn.execute(
        "INSERT INTO fetch_state(source,dataset,slice_key,completed,row_count,updated_at) "
        "VALUES(?,?,?,1,?,datetime('now')) "
        "ON CONFLICT(source,dataset,slice_key) DO UPDATE SET "
        "completed=1, row_count=?, updated_at=datetime('now')",
        (source, dataset, slice_key, row_count, row_count),
    )
    conn.commit()


def _upsert_row(conn, table: str, row: dict) -> None:
    import hashlib

    row_hash = hashlib.md5(
        "|".join("" if row.get(c) is None else str(row[c]) for c in sorted(row.keys())).encode("utf-8")
    ).hexdigest()
    keys = list(row.keys())
    placeholders = ",".join("?" * len(keys))
    ",".join(f'"{k}=excluded."{k}"' for k in keys if k != "row_hash")
    cols = ",".join(f'"{k}"' for k in keys)
    conn.execute(
        f'INSERT OR IGNORE INTO "{table}" ({cols}, row_hash) VALUES ({placeholders}, ?)',
        [row[k] for k in keys] + [row_hash],
    )
