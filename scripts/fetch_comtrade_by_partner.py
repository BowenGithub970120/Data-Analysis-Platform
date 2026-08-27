"""Fetch UN Comtrade by-partner data for 8 cattle-exporting countries.
Removes partnerCode=0 so each row carries partnerCode/Desc.
Writes to comtrade_trade_by_partner table in cattle_comtrade.db.

Usage:
  python scripts/fetch_comtrade_by_partner.py                          # all 8 countries, 2024
  python scripts/fetch_comtrade_by_partner.py --year 2023              # all countries, 2023
  python scripts/fetch_comtrade_by_partner.py --reporter 124           # Canada only
  python scripts/fetch_comtrade_by_partner.py --reporter 842,76        # USA + Brazil

Per-country slices: 11 HS × 2 flow = 22 slices.  All 8 = 176 slices × ~3s ≈ 9 min.
"""

import json
import sqlite3
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
sys.stderr.reconfigure(encoding="utf-8")

COMT_URL = "https://comtradeapi.un.org/public/v1/preview/C/A/HS"
DB_PATH = Path(__file__).resolve().parent.parent / "data" / "cattle_global" / "cattle_comtrade.db"

# ── UN Comtrade partnerCode → English name ──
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

HS_CODES = {
    "0202": "冻牛肉",
    "0201": "鲜冷牛肉",
    "0102": "活牛",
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
    # 2026-07-31: 新增 6 国覆盖
    (826, "英国"),
    (484, "墨西哥"),
    (600, "巴拉圭"),
    (392, "日本"),
    (410, "韩国"),
    (710, "南非"),
]

FLOWS = ("X", "M")
DELAY = 3.0


def fetch_one(reporter_code: int, hs_code: str, flow: str, year: int) -> list:
    url = f"{COMT_URL}?reporterCode={reporter_code}&period={year}&cmdCode={hs_code}&flowCode={flow}"
    for attempt in range(3):
        try:
            req = urllib.request.Request(url)
            with urllib.request.urlopen(req, timeout=30) as resp:
                if resp.status == 429:
                    print("    429 rate limit, waiting 5s...", flush=True)
                    time.sleep(5)
                    continue
                text = resp.read().decode()
                if not text.strip():
                    return []
                data = json.loads(text)
                return data.get("data", [])
        except urllib.error.HTTPError as e:
            if e.code == 429:
                print("    429 (HTTPError), waiting 5s...", flush=True)
                time.sleep(5)
                continue
            print(f"    HTTP {e.code} for {hs_code} {flow}", flush=True)
            return []
        except Exception as e:
            print(f"    Error attempt {attempt + 1}: {e}", flush=True)
            time.sleep(2)
    return []


def main():
    # ── CLI args ──
    year = 2024
    selected_codes = None  # None = all

    i = 1
    while i < len(sys.argv):
        if sys.argv[i] == "--year" and i + 1 < len(sys.argv):
            year = int(sys.argv[i + 1])
            i += 2
        elif sys.argv[i] == "--reporter" and i + 1 < len(sys.argv):
            selected_codes = set(int(x) for x in sys.argv[i + 1].split(","))
            i += 2
        else:
            i += 1

    targets = [(c, n) for c, n in TARGETS if selected_codes is None or c in selected_codes]

    conn = sqlite3.connect(str(DB_PATH))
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
    conn.execute("""
        CREATE TABLE IF NOT EXISTS fetch_state (
            source TEXT, dataset TEXT, slice_key TEXT,
            completed INTEGER DEFAULT 0, row_count INTEGER DEFAULT 0,
            updated_at TEXT,
            PRIMARY KEY (source, dataset, slice_key)
        )
    """)
    conn.commit()

    total_inserted = 0
    total_skipped = 0
    total_errors = 0

    for reporter_code, reporter_name in targets:
        print(f"\n{'=' * 60}")
        print(f"  Reporter: {reporter_name} ({reporter_code}) — Year {year}")
        print(f"{'=' * 60}")

        for flow in FLOWS:
            flow_name = "出口" if flow == "X" else "进口"
            for hs_code, hs_name in HS_CODES.items():
                sid = f"{reporter_code}_{hs_code}_{flow}_{year}_partner"

                cur = conn.execute(
                    "SELECT completed FROM fetch_state WHERE source=? AND dataset=? AND slice_key=?",
                    ("comtrade", "v1", sid),
                )
                row = cur.fetchone()
                if row and row[0] == 1:
                    print(f"  [skip] {sid}", flush=True)
                    total_skipped += 1
                    continue

                print(f"  [fetch] {reporter_name} {year} {hs_name} {flow_name} ...", flush=True)
                items = fetch_one(reporter_code, hs_code, flow, year)
                if not items:
                    print("    -> 0 rows (skip)", flush=True)
                    total_skipped += 1
                    conn.execute(
                        "INSERT OR REPLACE INTO fetch_state VALUES(?,?,?,1,0,datetime('now'))",
                        ("comtrade", "v1", sid),
                    )
                    conn.commit()
                    time.sleep(DELAY)
                    continue

                for it in items:
                    pcode = it.get("partnerCode", 0)
                    if pcode == 0:
                        continue
                    pen = PARTNER_CODE_TO_EN.get(pcode, f"Partner-{pcode}")
                    pcn = PARTNER_CN.get(pen, pen)
                    conn.execute(
                        """INSERT OR REPLACE INTO comtrade_trade_by_partner
                           VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                        (
                            reporter_code,
                            reporter_name,
                            year,
                            hs_code,
                            hs_name,
                            flow,
                            pcode,
                            it.get("partnerISO"),
                            it.get("partnerDesc"),
                            pen,
                            pcn,
                            it.get("netWgt") or 0,
                            it.get("primaryValue") or 0,
                            f"{reporter_code}_{year}_{hs_code}_{flow}_{pcode}",
                        ),
                    )
                    total_inserted += 1

                conn.execute(
                    "INSERT OR REPLACE INTO fetch_state VALUES(?,?,?,1,?,datetime('now'))",
                    ("comtrade", "v1", sid, len(items)),
                )
                conn.commit()
                print(f"    -> {len(items)} rows (filtered out World)", flush=True)
                time.sleep(DELAY)

    conn.commit()
    conn.close()
    print(f"\n{'=' * 60}")
    print("=== DONE ===")
    print(f"  inserted: {total_inserted}")
    print(f"  skipped:  {total_skipped}")
    print(f"  errors:   {total_errors}")
    print(f"{'=' * 60}")


if __name__ == "__main__":
    main()
