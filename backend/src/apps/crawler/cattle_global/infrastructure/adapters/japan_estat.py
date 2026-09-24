"""Japan e-Stat API 数据获取适配器。

数据来源：
- 主: e-Stat API v3.0 (https://api.e-stat.go.jp/rest/3.0/app/json/)
  - 统计表: MAFF（农林水产省）畜产统计数据
  - 涵盖: 牛肉生产、价格、贸易、存栏等
- 降级: UN Comtrade

写入 cattle_japan.db（与 japan_maff.py 共享同一数据库，但表名不同）。
"""

from __future__ import annotations

import asyncio
import json
import logging
import os as _os
import re as _re
import sqlite3
from pathlib import Path
from typing import Any

import aiohttp

from backend.src.shared.core.ssrf import guarded_session
from backend.src.apps.crawler.cattle_global.infrastructure.adapters.http_client import (
    request_fallback,
)
from backend.src.apps.crawler.cattle_global.infrastructure.shared.incremental_utils import (
    _is_safe_identifier,
    get_last_date,
    record_fetch_meta,
    should_skip_api_call,
)

logger = logging.getLogger(__name__)

SOURCE_NAME = "japan_estat"

# ── e-Stat API 配置 ──────────────────────────────────────────────────

_ESTAT_BASE: str = "https://api.e-stat.go.jp/rest/3.0/app/json"

# 默认 appId（测试用，后续替换为正式 appId）
_DEFAULT_APP_ID: str = "9f29f4258cb7d9e596b2b2bc8921bab82f71a2b5"

# statsField: 04 = 农林业/渔业（MAFF 领域）
_STATS_FIELD: str = "04"

# MAFF 政府统计代码（5位机构码 + 8位统计码）
# 00500 = 农林水产省
_STATS_CODE: str = "00500"

# ── 日本年号 → 西历转换 ──────────────────────────────────────────────

# base_year = 年号开始西历年份 - 1（因为"元"年映射为 1）
# 令和N年 = 2018 + N（令和元年=2019, 令和6年=2024）
# 平成N年 = 1988 + N（平成元年=1989, 平成30年=2018）
# 昭和N年 = 1925 + N（昭和元年=1926, 昭和64年=1989）
# 大正N年 = 1911 + N（大正元年=1912, 大正15年=1926）
# 明治N年 = 1867 + N（明治元年=1868, 明治45年=1912）
_ERA_PATTERNS: list[tuple[str, int]] = [
    (r"令和(\d+)年?", 2018),
    (r"平成(\d+)年?", 1988),
    (r"昭和(\d+)年?", 1925),
    (r"大正(\d+)年?", 1911),
    (r"明治(\d+)年?", 1867),
]


def _normalize_fullwidth(s: str) -> str:
    """全角数字 → 半角。"""
    return s.translate(str.maketrans("０１２３４５６７８９", "0123456789"))


def _is_ton_unit(u: str | None) -> bool:
    """判断 e-Stat @unit 是否为重量单位「吨」。

    产量表(0001874751 等枝肉生産量) 的 @unit == 'ｔ'（全角 t），是真实胴体产量；
    头数表(0003368795 等) 的 @unit == '頭'，无官方产量字段。
    不同时态/编码下可能出现 't' / 'T' / 'トン' / '㌧'，一并识别。
    """
    if not u:
        return False
    u = u.strip()
    return u in ("ｔ", "t", "T", "トン", "ton", "TON", "㌧")


def _parse_japanese_era(name: str) -> str:
    """日本年号名称 → 西历年字符串。

    支持: "令和５年" → "2023", "昭和35年" → "1960",
          "昭.60(1985)" → "1985", "平.元(1989)" → "1989",
          "2017年" → "2017", "2020" → "2020",
          "令和元年" → "2019", "平成元年" → "1989"
    """
    if not name:
        return ""
    name = _normalize_fullwidth(name)
    # 先尝试 "昭.60(1985)" 格式（括号内已有西历）
    m = _re.search(r"\((\d{4})\)", name)
    if m:
        return m.group(1)
    # "元" 年 = 第 1 年
    for pattern, base_year in _ERA_PATTERNS:
        m = _re.search(pattern.replace(r"(\d+)", r"(\d+|元)"), name)
        if m:
            year_num = 1 if m.group(1) == "元" else int(m.group(1))
            return str(base_year + year_num)
    # 最后尝试纯数字年份
    m = _re.match(r"(\d{4})", name)
    if m:
        return m.group(1)
    return ""


def _parse_year_from_title(title: str) -> str:
    """从统计表标题中提取年份。

    例: "畜産物流通調査 確報 令和２年畜産物流通統計" → "2020"
        "畜産統計調査 確報 平成28年畜産統計" → "2016"
    """
    return _parse_japanese_era(title)


# ── 牛肉相关统计表 ID（e-Stat API，2026-08-01 更新）─────────────────────
# 搜索方法：使用 getStatsList API 搜索关键词 "と畜"、"食肉卸売"、"畜産 統計"
# 验证方法：getStatsData API 确认维度结构和数据内容
#
# 维度结构说明:
# - type="time_area_cat01": 有 time/area/cat01 三维度（長期累年と畜統計）
# - type="cat01_cat02": 有 cat01/cat02 两维度（確報/長期累年，无 time/area）
# - type="time_tab_cat01": 有 time/tab/cat01 三维度（長期累年 枝肉卸売価格）
# - type="price_monthly": cat01=市場(28) × cat02=指標+月(52)，年份从标题提取
#
# 令和年度价格表命名规则（R3-R6）:
#   每年有约 35 个子表，按牛种类分开（豚/成牛計/和牛めす/和牛去勢/乳牛めす/交雑牛計等）
#   每个子表 cat01=28市場, cat02=52(4指標×13月)
#   TABLE_SUB_CATEGORY1 标识牛种类，TABLE_SUB_CATEGORY2 标识指标组
#
# R3-R6 屠宰统计 primary ID: 每年有 2 个主表（按市場別+都道府県累年）
_ESTAT_STATS_IDS: list[dict[str, str]] = [
    # ════════════════════════════════════════════════════════════════
    # 屠宰统计（Slaughter）— 长期累年 + H30-R6 年度报告
    # ════════════════════════════════════════════════════════════════
    # と畜統計 長期累年 — 牛合計/成牛_計/和牛/乳牛 等と畜頭数（1985-2017）
    # 维度: cat01(と畜種類 35类) × area(都道府県 48类) × time(年次 33类)
    # 数据量: 55,440 行
    {
        "id": "0003368795",
        "name": "Cattle Slaughter Statistics (Long-term)",
        "name_ja": "畜産物流通調査 長期累年",
        "category": "slaughter",
        "dim_type": "time_area_cat01",
        "desc": "と畜種類別と畜頭数及びと畜場数 1985-2017",
    },
    # 牛肉生产量 = と畜頭数 × 胴体重量（同表，cat01=牛合計用于生产量推算）
    {
        "id": "0003368795",
        "name": "Beef Production Statistics",
        "name_ja": "畜産物流通調査 長期累年（生産量推算）",
        "category": "production",
        "dim_type": "time_area_cat01",
        "desc": "牛肉生産量推算 1985-2017（と畜頭数 × 胴体重量）",
    },
    # ════════════════════════════════════════════════════════════════
    # H30/R1/R2 確報（2018-2020）— 填补 Round 3 缺口
    # 维度: cat01(年次5+47都道府県) × cat02(22类と畜種別)
    # 与 R3/R4 的 cat01_cat02 结构完全相同
    # ════════════════════════════════════════════════════════════════
    # H30 (2018) と畜頭数
    {
        "id": "0001874750",
        "name": "Cattle Slaughter H30 (2018)",
        "name_ja": "畜産物流通調査 確報 平成30年（と畜頭数）",
        "category": "slaughter",
        "dim_type": "cat01_mixed_year_area",
        "desc": "都道府県別と畜頭数及びと畜場数 平成30年",
    },
    # H30 (2018) 枝肉生産量
    {
        "id": "0001874751",
        "name": "Beef Production H30 (2018)",
        "name_ja": "畜産物流通調査 確報 平成30年（枝肉生産量）",
        "category": "production",
        "dim_type": "cat01_mixed_year_area",
        "desc": "都道府県別枝肉生産量 平成30年",
    },
    # R1 (2019) と畜頭数
    {
        "id": "0001875397",
        "name": "Cattle Slaughter R1 (2019)",
        "name_ja": "畜産物流通調査 確報 令和元年（と畜頭数）",
        "category": "slaughter",
        "dim_type": "cat01_mixed_year_area",
        "desc": "都道府県別と畜頭数及びと畜場数 令和元年",
    },
    # R1 (2019) 枝肉生産量
    {
        "id": "0001875398",
        "name": "Beef Production R1 (2019)",
        "name_ja": "畜産物流通調査 確報 令和元年（枝肉生産量）",
        "category": "production",
        "dim_type": "cat01_mixed_year_area",
        "desc": "都道府県別枝肉生産量 令和元年",
    },
    # R2 (2020) と畜頭数
    {
        "id": "0001899313",
        "name": "Cattle Slaughter R2 (2020)",
        "name_ja": "畜産物流通調査 確報 令和2年（と畜頭数）",
        "category": "slaughter",
        "dim_type": "cat01_mixed_year_area",
        "desc": "都道府県別と畜頭数及びと畜場数 令和2年",
    },
    # R2 (2020) 枝肉生産量
    {
        "id": "0001899314",
        "name": "Beef Production R2 (2020)",
        "name_ja": "畜産物流通調査 確報 令和2年（枝肉生産量）",
        "category": "production",
        "dim_type": "cat01_mixed_year_area",
        "desc": "都道府県別枝肉生産量 令和2年",
    },
    # ════════════════════════════════════════════════════════════════
    # H30/R1/R2 价格表（食肉卸売市場別月別 成牛計 1kg単価）
    # cat01=市場层级(31), cat02=年計+月(13), category=price
    # ════════════════════════════════════════════════════════════════
    # H30 (2018) 成牛計 枝肉1kg卸売価格
    {
        "id": "0001874938",
        "name": "Beef Wholesale Price H30 (2018) Adult Cattle",
        "name_ja": "畜産物流通調査 確報 平成30年（成牛計 枝肉1kg価格）",
        "category": "price",
        "dim_type": "cat01_cat02",
        "desc": "食肉卸売市場別月別 成牛計 枝肉1kg単価 平成30年",
    },
    # R1 (2019) 成牛計 枝肉1kg卸売価格
    {
        "id": "0001876185",
        "name": "Beef Wholesale Price R1 (2019) Adult Cattle",
        "name_ja": "畜産物流通調査 確報 令和元年（成牛計 枝肉1kg価格）",
        "category": "price",
        "dim_type": "cat01_cat02",
        "desc": "食肉卸売市場別月別 成牛計 枝肉1kg単価 令和元年",
    },
    # R2 (2020) 成牛計 枝肉1kg卸売価格
    {
        "id": "0001899401",
        "name": "Beef Wholesale Price R2 (2020) Adult Cattle",
        "name_ja": "畜産物流通調査 確報 令和2年（成牛計 枝肉1kg価格）",
        "category": "price",
        "dim_type": "cat01_cat02",
        "desc": "食肉卸売市場別月別 成牛計 枝肉1kg単価 令和2年",
    },
    # R3 屠宰统计 primary（按市場分類: 全国/食肉卸売市場/産地食肉センター/地域別）
    {
        "id": "0001995490",
        "name": "Cattle Slaughter R3 (by market)",
        "name_ja": "畜産物流通調査 確報 令和3年（市場別）",
        "category": "slaughter",
        "dim_type": "cat01_cat02",
        "desc": "と畜種類別と畜頭数 令和3年 市場分類別",
    },
    # R3 屠宰统计 sub（都道府県累年: 5年+47都道府県）
    {
        "id": "0001995481",
        "name": "Cattle Slaughter R3 (prefecture cumul.)",
        "name_ja": "畜産物流通調査 確報 令和3年（都道府県累年）",
        "category": "slaughter",
        "dim_type": "cat01_cat02",
        "desc": "と畜種類別と畜頭数 令和3年 都道府県別累年",
    },
    # R4 屠宰统计
    {
        "id": "0002066132",
        "name": "Cattle Slaughter R4 (by market)",
        "name_ja": "畜産物流通調査 確報 令和4年（市場別）",
        "category": "slaughter",
        "dim_type": "cat01_cat02",
        "desc": "と畜種類別と畜頭数 令和4年 市場分類別",
    },
    {
        "id": "0002066123",
        "name": "Cattle Slaughter R4 (prefecture cumul.)",
        "name_ja": "畜産物流通調査 確報 令和4年（都道府県累年）",
        "category": "slaughter",
        "dim_type": "cat01_cat02",
        "desc": "と畜種類別と畜頭数 令和4年 都道府県別累年",
    },
    # R5 屠宰统计 — 维度变为と畜場規模別（按头数范围）
    {
        "id": "0002111136",
        "name": "Cattle Slaughter R5 (by scale)",
        "name_ja": "畜産物流通調査 確報 令和5年（規模別）",
        "category": "slaughter",
        "dim_type": "cat01_cat02",
        "desc": "と畜場規模別と畜頭数 令和5年",
    },
    {
        "id": "0002111137",
        "name": "Cattle Slaughter R5 (by scale sub)",
        "name_ja": "畜産物流通調査 確報 令和5年（規模別2）",
        "category": "slaughter",
        "dim_type": "cat01_cat02",
        "desc": "と畜場規模別と畜頭数 令和5年（sub）",
    },
    # R6 屠宰统计
    {
        "id": "0004037204",
        "name": "Cattle Slaughter R6 (by scale)",
        "name_ja": "畜産物流通調査 確報 令和6年（規模別）",
        "category": "slaughter",
        "dim_type": "cat01_cat02",
        "desc": "と畜場規模別と畜頭数 令和6年",
    },
    {
        "id": "0004037205",
        "name": "Cattle Slaughter R6 (by scale sub)",
        "name_ja": "畜産物流通調査 確報 令和6年（規模別2）",
        "category": "slaughter",
        "dim_type": "cat01_cat02",
        "desc": "と畜場規模別と畜頭数 令和6年（sub）",
    },
    # ════════════════════════════════════════════════════════════════
    # 价格统计（Price）— 长期累年 + R3-R6 年度报告
    # ════════════════════════════════════════════════════════════════
    # 長期累年 枝肉卸売価格（1996-2017）
    # 维度: tab(9: 入場頭数/上場頭数/取引成立頭数/総重量/総価額/1kg単価) × cat01(23: 牛種別) × time(22年)
    # 数据量: 4,554 行
    {
        "id": "0003368797",
        "name": "Beef Wholesale Price (Long-term 1996-2017)",
        "name_ja": "畜産物流通調査 長期累年（枝肉卸売価格）",
        "category": "price",
        "dim_type": "time_tab_cat01",
        "desc": "食肉卸売市場 枝肉取引 牛種別 1996-2017",
    },
    # R3 价格表（35个子表，按牛种类分，每个子表 cat01=28市場 cat02=52(4指標×13月)）
    # 仅收录成牛計（最全面的汇总指标）和和牛めす/去勢（最有代表性的）
    {
        "id": "0001995492",
        "name": "Beef Wholesale Price R3 (all cattle)",
        "name_ja": "畜産物流通調査 確報 令和3年（枝肉価格）",
        "category": "price",
        "dim_type": "price_monthly",
        "desc": "食肉卸売市場別月別 枝肉取引成立頭数・価格 令和3年 成牛計",
    },
    # R4 价格表
    {
        "id": "0002066133",
        "name": "Beef Wholesale Price R4 (all cattle)",
        "name_ja": "畜産物流通調査 確報 令和4年（枝肉価格）",
        "category": "price",
        "dim_type": "price_monthly",
        "desc": "食肉卸売市場別月別 枝肉取引成立頭数・価格 令和4年 成牛計",
    },
    # R5 价格表
    {
        "id": "0002111149",
        "name": "Beef Wholesale Price R5 (all cattle)",
        "name_ja": "畜産物流通調査 確報 令和5年（枝肉価格）",
        "category": "price",
        "dim_type": "price_monthly",
        "desc": "食肉卸売市場別月別 枝肉取引成立頭数・価格 令和5年 成牛計",
    },
    # R6 价格表
    {
        "id": "0004037209",
        "name": "Beef Wholesale Price R6 (all cattle)",
        "name_ja": "畜産物流通調査 確報 令和6年（枝肉価格）",
        "category": "price",
        "dim_type": "price_monthly",
        "desc": "食肉卸売市場別月別 枝肉取引成立頭数・価格 令和6年 成牛計",
    },
    # ════════════════════════════════════════════════════════════════
    # R5/R6 全国汇总屠宰+生产（都道府県別と畜頭数及びと畜場数）
    # cat01 混合 5年次+47都道府県, cat02 为 牛合計/成牛_計/和牛…22类
    # 与长期累年表(0003368795)结构相同，只是 time/area 合并为 cat01
    #
    # NOTE: R5和R6的覆盖范围有重叠（令和2～5年），R6在列表中排在R5后面，
    # 因此R6的数据会覆盖R5。这是预期行为——以最新年度报告的数据为准。
    # ON CONFLICT DO UPDATE 保证幂等性，重复运行不会产生重复数据。
    # ════════════════════════════════════════════════════════════════
    # R5: と畜頭数 (cat01=令和1~5+47都道府県, cat02=22类)
    {
        "id": "0002111088",
        "name": "Cattle Slaughter R5 (national by prefecture)",
        "name_ja": "畜産物流通調査 確報 令和５年（と畜頭数）",
        "category": "slaughter",
        "dim_type": "cat01_mixed_year_area",
        "desc": "都道府県別と畜頭数 令和1～5年 牛種別",
    },
    # R5: 枝肉生産量 (同表 cat02=枝肉総生産量)
    {
        "id": "0002111089",
        "name": "Beef Production R5 (national by prefecture)",
        "name_ja": "畜産物流通調査 確報 令和５年（枝肉生産量）",
        "category": "production",
        "dim_type": "cat01_mixed_year_area",
        "desc": "都道府県別枝肉生産量 令和1～5年 牛種別",
    },
    # R6: と畜頭数 (与R5重叠令和2～5年，R6值优先)
    {
        "id": "0004037197",
        "name": "Cattle Slaughter R6 (national by prefecture)",
        "name_ja": "畜産物流通調査 確報 令和６年（と畜頭数）",
        "category": "slaughter",
        "dim_type": "cat01_mixed_year_area",
        "desc": "都道府県別と畜頭数 令和2～6年 牛種別",
    },
    # R6: 枝肉生産量 (与R5重叠令和2～5年，R6值优先)
    {
        "id": "0004037198",
        "name": "Beef Production R6 (national by prefecture)",
        "name_ja": "畜産物流通調査 確報 令和６年（枝肉生産量）",
        "category": "production",
        "dim_type": "cat01_mixed_year_area",
        "desc": "都道府県別枝肉生産量 令和2～6年 牛種別",
    },
    # ════════════════════════════════════════════════════════════════
    # 存栏统计（Inventory）
    # ════════════════════════════════════════════════════════════════
    # 畜産統計調査 確報 令和５年 — 肉用牛飼養戸数・頭数 累年統計
    # 维度: cat01(年次 65类 昭和35~令和5) × cat02(飼養戸数・頭数 31类)
    {
        "id": "0002115803",
        "name": "Cattle Inventory Statistics R5",
        "name_ja": "畜産統計調査 確報 令和５年",
        "category": "inventory",
        "dim_type": "cat01_cat02",
        "desc": "肉用牛 飼養戸数・頭数（全国）昭和35年～令和５年（1960-2023）",
    },
    # 畜産統計調査 確報 令和６年 — R6 存栏统计
    # 维度: cat01(地域 62类: 全国/北海道/都府県…) × cat02(指標 77类)
    # 年份从表标题提取（令和６年=2024）
    {
        "id": "0004041844",
        "name": "Cattle Inventory Statistics R6",
        "name_ja": "畜産統計調査 確報 令和６年",
        "category": "inventory",
        "dim_type": "cat01_area_cat02",
        "desc": "肉用牛 飼養戸数・頭数 令和６年（2024）",
    },
    # 畜産統計調査 確報 令和７年 — R7 存栏统计
    {
        "id": "0004047181",
        "name": "Cattle Inventory Statistics R7",
        "name_ja": "畜産統計調査 確報 令和７年",
        "category": "inventory",
        "dim_type": "cat01_area_cat02",
        "desc": "肉用牛 飼養戸数・頭数 令和７年（2025）",
    },
]

# Phase A 动态搜索价格统计表的关键词
_PRICE_SEARCH_KEYWORDS: list[str] = [
    "畜産物流通調査 確報 牛肉",
    "牛肉 卸売価格 確報",
    "牛肉 卸売 価格 確報",
]


def _is_price_stats_title(title: str) -> bool:
    """判断 e-Stat 数据集标题是否为价格相关统计表。

    2020年后 "食肉卸売市場調査" 更名为 "畜産物流通調査"，
    所以需要同时匹配新旧两种名称。
    """
    if not title:
        return False
    return any(
        kw in title
        for kw in [
            "食肉卸売市場",
            "畜産物流通",
            "牛肉 卸売",
        ]
    )


# ── 牛肉相关搜索关键词（用于 getStatsList 搜索）───────────────────────

_SEARCH_KEYWORDS: list[str] = [
    "牛 と畜",
    "牛肉 生産",
    "肉用牛 価格",
    "畜産 統計",
    "牛 飼養頭数",
    "牛肉 輸入",
    "牛肉 輸出",
]

# ── DDL 定义 ────────────────────────────────────────────────────────

_ESTAT_SLAUGHTER_DDL: str = """
CREATE TABLE IF NOT EXISTS japan_estat_slaughter (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    date TEXT NOT NULL,
    area TEXT NOT NULL DEFAULT '全国',
    category TEXT NOT NULL DEFAULT '',
    head_count INTEGER DEFAULT 0,
    carcass_weight_kg REAL,
    inserted_at TEXT NOT NULL DEFAULT (datetime('now')),
    UNIQUE(date, area, category)
)
"""

_ESTAT_PRODUCTION_DDL: str = """
CREATE TABLE IF NOT EXISTS japan_estat_production (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    date TEXT NOT NULL,
    area TEXT NOT NULL DEFAULT '全国',
    category TEXT NOT NULL DEFAULT '',
    -- 数据真实性红线（2026-08-27）：production_kg 仅存官方真实值；
    -- 源文件无官方生产量时置 NULL（不再写入 head_count×400 的派生推算值，
    -- production_kg_derived 列已整体移除，避免加工数据冒充原始）。
    production_kg REAL,
    head_count INTEGER DEFAULT 0,
    inserted_at TEXT NOT NULL DEFAULT (datetime('now')),
    UNIQUE(date, area, category)
)
"""

_ESTAT_PRICE_DDL: str = """
CREATE TABLE IF NOT EXISTS japan_estat_price (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    date TEXT NOT NULL,
    area TEXT NOT NULL DEFAULT '全国',
    category TEXT NOT NULL DEFAULT '',
    price_jpy_per_kg REAL,
    price_jpy_per_head REAL,
    inserted_at TEXT NOT NULL DEFAULT (datetime('now')),
    UNIQUE(date, area, category)
)
"""

_ESTAT_INVENTORY_DDL: str = """
CREATE TABLE IF NOT EXISTS japan_estat_inventory (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    date TEXT NOT NULL,
    area TEXT NOT NULL DEFAULT '全国',
    category TEXT NOT NULL DEFAULT '',
    head_count INTEGER DEFAULT 0,
    inserted_at TEXT NOT NULL DEFAULT (datetime('now')),
    UNIQUE(date, area, category)
)
"""

_ESTAT_TRADE_DDL: str = """
CREATE TABLE IF NOT EXISTS japan_estat_trade (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    date TEXT NOT NULL,
    flow TEXT NOT NULL DEFAULT 'import',
    partner TEXT NOT NULL DEFAULT '',
    product TEXT NOT NULL DEFAULT 'Beef',
    quantity_kg REAL,
    -- 货币语义修正（2026-08-27）：Comtrade primaryValue 单位为 USD，
    -- 列名由 value_jpy 更正为 value_usd，避免货币单位错置。
    value_usd REAL,
    inserted_at TEXT NOT NULL DEFAULT (datetime('now')),
    UNIQUE(date, flow, partner, product)
)
"""


def _ensure_estat_schema(conn: sqlite3.Connection) -> None:
    """幂等迁移 e-Stat 表结构（2026-08-27 数据真实性红线）。

    - japan_estat_trade 将 `value_jpy` 更名为 `value_usd`（Comtrade primaryValue
      单位为 USD，旧列名货币语义错置）；若已存在 value_usd 则跳过。
    对存量表 CREATE TABLE IF NOT EXISTS 不会生效，必须显式 ALTER。

    2026-08-27 政策收紧：production_kg_derived 派生列已整体移除（不再创建、
    不再引用）。存量表中若仍有该列，由数据清理（Rex）负责删除，本代码不再触碰。
    """
    # value_jpy → value_usd
    try:
        trade_cols = {r[1] for r in conn.execute("PRAGMA table_info(japan_estat_trade)")}
        if "value_usd" not in trade_cols and "value_jpy" in trade_cols:
            conn.execute("ALTER TABLE japan_estat_trade RENAME COLUMN value_jpy TO value_usd")
            logger.warning("japan_estat_trade: renamed value_jpy -> value_usd (currency semantics)")
        elif "value_usd" in trade_cols:
            logger.debug("japan_estat_trade: value_usd already present")
    except sqlite3.Error as exc:
        logger.warning("japan_estat_trade schema migration failed: %s", exc)


# ── ISO2 → UN M49（用于 Comtrade 降级）───────────────────────────────

_ISO2_TO_M49: dict[str, int] = {
    "USA": 842,
    "JPN": 392,
    "KOR": 410,
    "CHN": 156,
    "CAN": 124,
    "MEX": 484,
    "BRA": 76,
    "ARG": 32,
    "AUS": 36,
    "NZL": 554,
    "PRY": 600,
    "IND": 356,
    "ZAF": 710,
    "RUS": 643,
    "CHL": 152,
    "ISR": 376,
    "VNM": 704,
    "MYS": 458,
    "EGY": 818,
    "IDN": 360,
    "SAU": 682,
    "ARE": 784,
    "KWT": 414,
    "QAT": 634,
    "EUU": 918,
}

# 日本主要牛肉进口来源
_JAPAN_SUPPLIERS: list[str] = ["AUS", "USA", "NZL", "CAN", "MEX"]


# ── 主入口 ──────────────────────────────────────────────────────────


async def fetch_japan_estat(
    source_db_path: str,
    full_refresh: bool = False,
) -> dict[str, int]:
    """从 e-Stat API 拉取日本畜产统计数据和 UN Comtrade 贸易数据。

    Args:
        source_db_path: 源 DB 路径（cattle_japan.db）
        full_refresh: 是否全量刷新

    Returns:
        {"inserted": int, "skipped": int, "errors": int}
    """
    from backend.src.apps.crawler.cattle_global.infrastructure.shared.config import _load_env

    _load_env()
    app_id: str = _os.environ.get("ESTAT_APP_ID", _DEFAULT_APP_ID)
    proxy_url: str | None = _os.environ.get("PROXY_HTTP") or _os.environ.get("HTTP_PROXY") or None

    db_path = Path(source_db_path)
    db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(db_path))
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA synchronous=OFF")
    conn.execute("PRAGMA foreign_keys=ON")

    total_inserted, total_skipped, total_errors = 0, 0, 0

    try:
        # 建表
        conn.execute(_ESTAT_SLAUGHTER_DDL)
        conn.execute(_ESTAT_PRODUCTION_DDL)
        conn.execute(_ESTAT_PRICE_DDL)
        conn.execute(_ESTAT_INVENTORY_DDL)
        conn.execute(_ESTAT_TRADE_DDL)
        # 存量表结构迁移（新增派生列 / 列名货币语义更正）
        _ensure_estat_schema(conn)
        conn.commit()

        # ── 增量检查：12 小时内已获取则整体跳过 ──
        if not full_refresh:
            try:
                if should_skip_api_call(conn, SOURCE_NAME, min_interval_hours=12):
                    logger.info("Japan e-Stat: skipped due to recent fetch (< 12h)")
                    return {"inserted": 0, "skipped": 1, "errors": 0}
            except Exception as exc:
                logger.debug("Japan e-Stat: should_skip_api_call error, fallback to full fetch: %s", exc)

        timeout = aiohttp.ClientTimeout(total=120)
        headers = {"User-Agent": "cattle-global/1.0", "Accept": "application/json"}

        async with guarded_session(headers=headers, timeout=timeout) as session:
            # ── Phase A: e-Stat API 统计表搜索 + 动态发现价格 statsDataId ──
            found_price_ids, ins, skp, err = await _fetch_estat_stats_list(session, app_id, proxy_url)
            total_inserted += ins
            total_skipped += skp
            total_errors += err

            # ── Phase B: e-Stat API 统计数据获取 ──
            # 合并硬编码 statsDataId + 动态发现的价格 statsDataId（去重）
            all_stats_ids = list(_ESTAT_STATS_IDS)
            existing_ids = {s["id"] for s in all_stats_ids if s.get("category") == "price"}
            for found in found_price_ids:
                if found["id"] not in existing_ids:
                    all_stats_ids.append(found)
                    existing_ids.add(found["id"])
                    logger.info("Japan e-Stat: added dynamic price statsDataId %s", found["id"])

            for stats_info in all_stats_ids:
                ins, skp, err = await _fetch_estat_stats_data(
                    session,
                    app_id,
                    stats_info,
                    conn,
                    proxy_url,
                    full_refresh=full_refresh,
                )
                total_inserted += ins
                total_skipped += skp
                total_errors += err

            # ── Phase C: Comtrade 降级 —— 日本进口数据（多年份）──
            # 顶层整体 skip 已移除：原逻辑"存在2025年行即跳过全部贸易重抓"会误判
            # 部分数据为已完成（上次中断遗留2025行导致永久跳过）。细粒度行级增量
            # 由下方 _trade_row_exists 按 (年,流向,伙伴,品类) 兜底，更安全。
            _trade_skip = False

            if not _trade_skip:
                # 查询 2015-2025 共 11 年数据
                trade_years = [str(y) for y in range(2015, 2026)]
                for supplier in _JAPAN_SUPPLIERS:
                    for hs_code, hs_desc in [
                        ("0201", "Beef Fresh/Chilled"),
                        ("0202", "Beef Frozen"),
                    ]:
                        for year in trade_years:
                            for flow in ("M", "X"):
                                # 2026-08-25 优化：细粒度增量跳过。已有该 (date,flow,partner,product)
                                # 行则跳过请求和限流 sleep，避免补采后 fetch-all 重跑 220 个 Comtrade
                                # 请求（~48min 限流 sleep）导致 _fetch_timeout(600s) 超时。
                                if _trade_row_exists(conn, year, flow, supplier, hs_desc):
                                    total_skipped += 1
                                    continue
                                try:
                                    ins, skp, err = await _fetch_comtrade_import(
                                        session,
                                        "JPN",
                                        supplier,
                                        hs_code,
                                        hs_desc,
                                        conn,
                                        "japan_estat_trade",
                                        proxy_url,
                                        period=year,
                                        flow=flow,
                                    )
                                    total_inserted += ins
                                    total_skipped += skp
                                    total_errors += err
                                except Exception as exc:
                                    # 2026-09-14: japan_estat_trade 是 Comtrade **镜像补采**
                                    # （主数据已由 comtrade 源独立入库），此处失败不代表
                                    # e-Stat 本体无数据。原实现记为 errors，导致 1 行镜像
                                    # 失败就把整源判 FAIL（本轮 inserted=27 / skipped=146692
                                    # / errors=1 → FAIL）。改为记 skipped + WARNING，
                                    # 保留可观测性但不再把"补采限流"误判为源失败。
                                    logger.warning(
                                        "Japan Comtrade %s %s→JPN %s failed (non-fatal, mirror only): %s",
                                        flow,
                                        supplier,
                                        year,
                                        exc,
                                    )
                                    total_skipped += 1
                                # Comtrade preview 限流 ~5 req/min（仅实际发请求时 sleep）
                                await asyncio.sleep(13)

        # ── 记录获取元数据 ──
        try:
            _meta_last_date = get_last_date(conn, "japan_estat_slaughter", "date") or get_last_date(
                conn, "japan_estat_trade", "date"
            )
            record_fetch_meta(conn, SOURCE_NAME, last_date=_meta_last_date)
        except Exception as exc:
            logger.debug("Japan e-Stat: record_fetch_meta failed: %s", exc)

    finally:
        conn.close()

    logger.info(
        "Japan e-Stat fetch complete: inserted=%d, skipped=%d, errors=%d",
        total_inserted,
        total_skipped,
        total_errors,
    )
    return {"inserted": total_inserted, "skipped": total_skipped, "errors": total_errors}


# ── e-Stat API 子函数 ────────────────────────────────────────────────


async def _fetch_estat_stats_list(
    session: aiohttp.ClientSession,
    app_id: str,
    proxy_url: str | None = None,
) -> tuple[list[dict[str, str]], int, int, int]:
    """搜索 e-Stat 中 MAFF 畜产相关的统计表。

    使用 getStatsList API 获取可用统计表列表。
    返回动态发现的 statsDataId 列表（供 Phase B 使用）。

    Returns:
        (found_price_stats_ids, inserted, skipped, errors)
    """
    if app_id == _DEFAULT_APP_ID and _os.environ.get("ESTAT_SKIP_DEFAULT"):
        logger.info("Japan e-Stat: ESTAT_SKIP_DEFAULT set, skipping stats list search")
        return [], 0, 0, 0

    inserted, skipped, errors = 0, 0, 0
    found_price_stats: list[dict[str, str]] = []

    # ── 搜索价格统计表（食肉卸売市場調査 確報 各年度）──
    for keyword in _PRICE_SEARCH_KEYWORDS[:2]:  # 限制最多 2 个关键词
        try:
            params = {
                "appId": app_id,
                "searchWord": keyword,
                "statsField": _STATS_FIELD,
                "limit": 50,  # 限制搜索结果数量
                "lang": "J",
            }
            async with request_fallback(
                session, "GET", f"{_ESTAT_BASE}/getStatsList", proxy_url=proxy_url, params=params
            ) as resp:
                if resp.status != 200:
                    logger.warning("e-Stat getStatsList '%s' returned %d", keyword, resp.status)
                    errors += 1
                    continue

                data = await resp.json()
                stats_list = data.get("GET_STATS_LIST", {}).get("DATALIST_INF", {})
                table_infos = stats_list.get("TABLE_INF", [])

                if isinstance(table_infos, dict):
                    table_infos = [table_infos]

                for tbl in table_infos:
                    sid = tbl.get("@id", "")
                    title = tbl.get("STATISTICS_NAME", "")
                    survey_date = tbl.get("SURVEY_DATE", {}).get("@YEAR", "")

                    # 只添加价格相关的 statsDataId
                    # 注意: 2020年后 "食肉卸売市場調査" 更名为 "畜産物流通調査"
                    if sid and _is_price_stats_title(title) and sid not in [s["id"] for s in found_price_stats]:
                        found_price_stats.append(
                            {
                                "id": sid,
                                "name": f"Beef Wholesale Price ({survey_date})",
                                "name_ja": title,
                                "category": "price",
                                "dim_type": "cat01_cat02",
                                "desc": f"食肉卸売市場別月別規格別価格 {survey_date}",
                            }
                        )
                        logger.info(
                            "e-Stat found price table: id=%s, title=%s",
                            sid,
                            title,
                        )

                inserted += len(table_infos)
                await asyncio.sleep(1)

        except Exception as exc:
            logger.debug("e-Stat getStatsList '%s' error: %s", keyword, exc)
            errors += 1

    # ── 常规关键词搜索（日志记录，限制搜索数量）──
    # 最多搜索 3 个关键词，每个 limit=20，避免在无 appId 时浪费大量时间
    _search_limit = 3
    _result_limit = 20
    for keyword in _SEARCH_KEYWORDS[:_search_limit]:
        try:
            params = {
                "appId": app_id,
                "searchWord": keyword,
                "statsField": _STATS_FIELD,
                "limit": _result_limit,
                "lang": "J",
            }
            async with request_fallback(
                session, "GET", f"{_ESTAT_BASE}/getStatsList", proxy_url=proxy_url, params=params
            ) as resp:
                if resp.status != 200:
                    errors += 1
                    continue

                data = await resp.json()
                stats_list = data.get("GET_STATS_LIST", {}).get("DATALIST_INF", {})
                table_infos = stats_list.get("TABLE_INF", [])

                if isinstance(table_infos, dict):
                    table_infos = [table_infos]

                for tbl in table_infos:
                    sid = tbl.get("@id", "")
                    title = tbl.get("STATISTICS_NAME", "")
                    logger.info(
                        "e-Stat found: id=%s, title=%s, keyword=%s",
                        sid,
                        title,
                        keyword,
                    )
                    # 同时检查是否为价格表（2020年后改名，常规搜索也会命中）
                    if sid and _is_price_stats_title(title) and sid not in [s["id"] for s in found_price_stats]:
                        survey_date = tbl.get("SURVEY_DATE", {}).get("@YEAR", "")
                        found_price_stats.append(
                            {
                                "id": sid,
                                "name": f"Beef Wholesale Price ({survey_date})",
                                "name_ja": title,
                                "category": "price",
                                "dim_type": "cat01_cat02",
                                "desc": f"畜産物流通 価格 {survey_date}",
                            }
                        )
                        logger.info(
                            "e-Stat found price table (via regular search): id=%s, title=%s",
                            sid,
                            title,
                        )
                inserted += len(table_infos)
                await asyncio.sleep(1)

        except Exception as exc:
            logger.debug("e-Stat getStatsList '%s' error: %s", keyword, exc)
            errors += 1

    return found_price_stats, inserted, skipped, errors


async def _fetch_estat_stats_data(
    session: aiohttp.ClientSession,
    app_id: str,
    stats_info: dict[str, str],
    conn: sqlite3.Connection,
    proxy_url: str | None = None,
    full_refresh: bool = False,
) -> tuple[int, int, int]:
    """从 e-Stat API 获取指定统计表的数据并写入 DB。

    Args:
        session: aiohttp session
        app_id: e-Stat appId
        stats_info: {"id": "...", "name": "...", "category": "..."}
        conn: sqlite3 连接
        proxy_url: 代理 URL

    Returns:
        (inserted, skipped, errors)
    """
    if app_id == _DEFAULT_APP_ID and _os.environ.get("ESTAT_SKIP_DEFAULT"):
        return 0, 0, 0

    stats_id: str = stats_info["id"]
    category: str = stats_info.get("category", "unknown")
    dim_type: str = stats_info.get("dim_type", "time_area_cat01")

    # 确定目标表
    table_map: dict[str, str] = {
        "slaughter": "japan_estat_slaughter",
        "production": "japan_estat_production",
        "price": "japan_estat_price",
        "inventory": "japan_estat_inventory",
        "trade": "japan_estat_trade",
    }
    table_name: str = table_map.get(category, "japan_estat_production")

    # 增量: 查询目标表已有最大日期，跳过更早的行
    # full_refresh 时跳过增量检查，允许回填历史缺口
    last_date: str | None = None
    if not full_refresh:
        try:
            last_date = get_last_date(conn, table_name, "date")
        except Exception:
            last_date = None
        if last_date:
            logger.info("e-Stat %s: target %s last_date=%s, will skip older rows", stats_id, table_name, last_date)
    else:
        logger.info("e-Stat %s: full_refresh mode, will re-fetch all rows", stats_id)

    inserted, skipped, errors = 0, 0, 0
    start_position = 1
    max_pages = 50  # 防止无限循环
    table_title: str = ""  # 从 API 响应中提取，用于推算年份

    for _page in range(max_pages):
        try:
            params: dict[str, Any] = {
                "appId": app_id,
                "statsDataId": stats_id,
                "lang": "J",
                "metaGetFlg": "Y",
                "startPosition": start_position,
                "limit": 100000,
            }
            async with request_fallback(
                session, "GET", f"{_ESTAT_BASE}/getStatsData", proxy_url=proxy_url, params=params
            ) as resp:
                if resp.status != 200:
                    logger.warning("e-Stat getStatsData %s returned %d", stats_id, resp.status)
                    errors += 1
                    break

                data = await resp.json()
                stat_data = data.get("GET_STATS_DATA", {}).get("STATISTICAL_DATA", {})

                # 解析数据
                table_inf = stat_data.get("TABLE_INF", {})
                class_inf = stat_data.get("CLASS_INF", {})
                data_inf = stat_data.get("DATA_INF", {})

                # 提取表标题（用于从年号推算西历年份）
                if not table_title:
                    table_title = table_inf.get("STATISTICS_NAME", "")

                # 解析 VALUE 数组
                values = _parse_estat_values(data_inf, class_inf)

                page_has_new = False
                for row in values:
                    try:
                        did_insert = _upsert_estat_row(
                            conn,
                            table_name,
                            category,
                            row,
                            dim_type=dim_type,
                            table_title=table_title,
                            last_date=last_date,
                        )
                        if did_insert:
                            inserted += 1
                            page_has_new = True
                        else:
                            skipped += 1
                    except sqlite3.IntegrityError:
                        skipped += 1
                    except Exception as exc:
                        logger.debug("e-Stat insert error: %s", exc)
                        errors += 1

                # 增量: 本页无新数据且已有历史数据，跳过剩余分页
                if last_date and not page_has_new:
                    logger.info(
                        "e-Stat %s: no new data after %s, skipping remaining pages",
                        stats_id,
                        last_date,
                    )
                    break

                # 检查是否有更多页
                next_key = (
                    data.get("GET_STATS_DATA", {}).get("STATISTICAL_DATA", {}).get("RESULT_INF", {}).get("NEXT_KEY")
                )
                if not next_key:
                    break
                start_position = int(next_key)

                await asyncio.sleep(1)

        except Exception as exc:
            logger.warning("e-Stat getStatsData %s error: %s", stats_id, exc)
            errors += 1
            break

    conn.commit()
    logger.info(
        "e-Stat data %s → %s: inserted=%d, skipped=%d, errors=%d",
        stats_id,
        table_name,
        inserted,
        skipped,
        errors,
    )
    return inserted, skipped, errors


def _parse_estat_values(data_inf: dict, class_inf: dict) -> list[dict[str, Any]]:
    """解析 e-Stat API 返回的 DATA_INF/VALUE 结构。

    e-Stat 响应格式：
    {
      "CLASS_INF": {
        "CLASS_OBJ": [
          {"@id": "tab", "@name": "表章項目", "CLASS": [...]},
          {"@id": "cat01", "@name": "分類事項01", "CLASS": [...]},
          {"@id": "time", "@name": "時間軸", "CLASS": [...]},
          {"@id": "area", "@name": "地域", "CLASS": [...]},
        ]
      },
      "DATA_INF": {
        "VALUE": [
          {"@tab": "100", "@cat01": "001", "@time": "2023000000", "@area": "00000", "$": "12345"},
          ...
        ]
      }
    }

    Returns:
        [{tab, cat01, time, area, value}, ...]
    """
    results: list[dict[str, Any]] = []

    # 构建 CLASS 映射（code → name）
    class_map: dict[str, dict[str, str]] = {}
    class_objs = class_inf.get("CLASS_OBJ", [])
    if isinstance(class_objs, dict):
        class_objs = [class_objs]
    for obj in class_objs:
        obj_id = obj.get("@id", "")
        classes = obj.get("CLASS", [])
        if isinstance(classes, dict):
            classes = [classes]
        mapping: dict[str, str] = {}
        for cls in classes:
            code = cls.get("@code", "")
            name = cls.get("@name", "")
            mapping[code] = name
        class_map[obj_id] = mapping

    values = data_inf.get("VALUE", [])
    if isinstance(values, dict):
        values = [values]

    for val in values:
        row: dict[str, Any] = {}
        # 提取各维度
        for key, raw in val.items():
            if key == "$":
                row["value"] = raw
            elif key.startswith("@"):
                dim = key[1:]  # 去掉 @ 前缀
                row[dim] = raw
                # 尝试获取名称
                name_key = f"{dim}_name"
                if dim in class_map:
                    row[name_key] = class_map[dim].get(raw, raw)

        results.append(row)

    return results


def _upsert_estat_row(
    conn: sqlite3.Connection,
    table_name: str,
    category: str,
    row: dict[str, Any],
    dim_type: str = "time_area_cat01",
    table_title: str = "",
    last_date: str | None = None,
) -> bool:
    """将 e-Stat 数据行写入对应的表中。

    根据 dim_type 不同，使用不同的字段提取策略:
    - time_area_cat01: time→date, area→area, cat01_name→category（と畜長期累年）
    - time_tab_cat01: time→date, tab_name→指标, cat01_name→牛种类（長期累年 枝肉卸売価格）
    - cat01_cat02: cat01_name→date(year)/市場, cat02_name→category（確報/累年）
    - price_monthly: cat01_name→市場, cat02_name→指標+月, 年份从标题提取（R3-R6 月度价格）

    Args:
        last_date: 增量阈值，行日期 <= last_date 时跳过写入

    Returns:
        True 表示已写入，False 表示被跳过（非目标数据/重复/早于增量阈值）
    """
    if not _is_safe_identifier(table_name):
        logger.warning("Unsafe table name: %r", table_name)
        return False

    value_str = row.get("value", "")
    unit = row.get("unit", "")

    # 跳过缺失值（"…" / "-" / "X" 等非数值标记）
    if value_str in ("…", "...", "-", "", "－", "―", "X", "・・・", "＊", None):
        return False
    try:
        val = float(value_str)
    except (ValueError, TypeError):
        return False
    # 数据真实性红线（2026-08-27）：不再跳过真实 0 值行 —— 0 值是合法观测
    # （如无屠宰发生的月份），跳过会造成时间序列断点。仅缺失标记在上方跳过。
    # if val == 0:
    #     return False  # 旧行为：跳过 0 值（已废除）

    # ── dim_type = time_area_cat01: と畜長期累年（1985-2017） ──
    if dim_type == "time_area_cat01":
        time_code = row.get("time", "")
        date = _format_estat_time(time_code)
        if not date:
            return False
        if last_date and date <= last_date:
            return False
        area = row.get("area_name", row.get("area", "全国"))
        cat_name = row.get("cat01_name", row.get("cat01", ""))

        # 过滤: 只保留牛相关（跳过豚/羊/馬/やぎ/めん羊）
        skip_keywords = ["豚", "羊", "馬", "やぎ", "めん羊"]
        if any(k in cat_name for k in skip_keywords):
            return False
        if "牛" not in cat_name and "と畜場数" not in cat_name:
            return False

        if category == "slaughter":
            if unit == "場":
                return False
            conn.execute(
                f"""INSERT INTO {table_name} (date, area, category, head_count)
                    VALUES (?, ?, ?, ?)
                    ON CONFLICT(date, area, category) DO UPDATE SET
                    head_count=excluded.head_count""",
                (date, area, cat_name, int(val)),
            )
            return True
        elif category == "production":
            if unit == "場":
                return False
            # 2026-09-08 修复：按 @unit 区分真实产量(吨)与头数(頭)，不再无条件置 NULL。
            # - 长期累年表(0003368795) 牛合計单位=「頭」→ 无官方胴体产量，production_kg 留 NULL；
            # - 若某行单位确为「ｔ」(吨)，则收录为 production_kg(×1000→kg)，不臆造。
            if _is_ton_unit(unit):
                conn.execute(
                    f"""INSERT INTO {table_name} (date, area, category, production_kg, head_count)
                        VALUES (?, ?, ?, ?, ?)
                        ON CONFLICT(date, area, category) DO UPDATE SET
                        production_kg=excluded.production_kg,
                        head_count=excluded.head_count""",
                    (date, area, cat_name, int(val * 1000), None),
                )
                return True
            if unit == "頭":
                conn.execute(
                    f"""INSERT INTO {table_name} (date, area, category, production_kg, head_count)
                        VALUES (?, ?, ?, ?, ?)
                        ON CONFLICT(date, area, category) DO UPDATE SET
                        production_kg=excluded.production_kg,
                        head_count=excluded.head_count""",
                    (date, area, cat_name, None, int(val)),
                )
                return True
            return False

    # ── dim_type = time_tab_cat01: 長期累年 枝肉卸売価格（1996-2017） ──
    # 维度: tab(9: 入場頭数/上場頭数/取引成立頭数/総重量/総価額/1kg単価)
    #       cat01(23: 牛種別) × time(22年)
    elif dim_type == "time_tab_cat01":
        time_code = row.get("time", "")
        date = _format_estat_time(time_code)
        if not date:
            return False
        if last_date and date <= last_date:
            return False

        tab_name = row.get("tab_name", row.get("tab", ""))
        cat_name = row.get("cat01_name", row.get("cat01", ""))

        # 过滤: 只保留牛相关
        skip_keywords = ["豚", "羊", "馬", "やぎ", "めん羊"]
        if any(k in cat_name for k in skip_keywords):
            return False

        if category == "price":
            # 只取 "枝肉の１kg当たり卸売価格" 指标
            if "１kg当たり卸売価格" not in tab_name and "1kg当たり" not in tab_name:
                return False

            conn.execute(
                f"""INSERT INTO {table_name} (date, area, category, price_jpy_per_kg)
                    VALUES (?, ?, ?, ?)
                    ON CONFLICT(date, area, category) DO UPDATE SET
                    price_jpy_per_kg=excluded.price_jpy_per_kg""",
                (date, "全国", cat_name, val),
            )
            return True

    # ── dim_type = price_monthly: R3-R6 月度价格表 ──
    # cat01=市場(28: 合計/各卸売市場), cat02=指標+月(52: 4指標×13月)
    elif dim_type == "price_monthly":
        cat01_name = row.get("cat01_name", row.get("cat01", ""))
        cat02_name = row.get("cat02_name", row.get("cat02", ""))

        # 只保留 "合計"（全国汇总市场）
        if cat01_name != "合計":
            return False

        # cat02 格式: "枝肉の取引成立頭数_年計" / "枝肉の１kg当たり卸売価格_3月" 等
        # 我们只取 1kg当たり卸売価格 指标
        if "１kg当たり卸売価格" not in cat02_name and "1kg当たり" not in cat02_name:
            return False

        # 解析月份
        month = 0
        if "年計" in cat02_name:
            month = 0  # 年度合计（"年計"），用 01-01 表示全年汇总
        else:
            m = _re.search(r"(\d+)月", _normalize_fullwidth(cat02_name))
            if m:
                month = int(m.group(1))

        year = _parse_year_from_title(table_title)
        if not year:
            return False

        date = f"{year}-{month:02d}-01" if month > 0 else f"{year}-01-01"
        if last_date and date <= last_date:
            return False
        cat_label = f"全国合計_{'年計' if month == 0 else f'{month}月'}"

        conn.execute(
            f"""INSERT INTO {table_name} (date, area, category, price_jpy_per_kg)
                VALUES (?, ?, ?, ?)
                ON CONFLICT(date, area, category) DO UPDATE SET
                price_jpy_per_kg=excluded.price_jpy_per_kg""",
            (date, "全国", cat_label, val),
        )
        return True

    # ── dim_type = cat01_mixed_year_area: R5/R6 全国汇总（cat01混合年份+地域） ──
    # cat01: ["令和元年","令和２年",...,"令和５年","北海道","青森",...,"沖縄"]
    # cat02: ["豚","牛合計","成牛_計",...]  — 与长期累年表(0003368795) cat01 结构相同
    elif dim_type == "cat01_mixed_year_area":
        cat01_name = row.get("cat01_name", row.get("cat01", ""))
        cat02_name = row.get("cat02_name", row.get("cat02", ""))

        # 过滤: cat01 必须是年份（不是都道府県名）
        year = _parse_japanese_era(cat01_name)
        if not year:
            return False  # 跳过地域行（都道府県）
        date = f"{year}-01-01"
        if last_date and date <= last_date:
            return False

        # 过滤: cat02 只保留牛相关
        skip_keywords = ["豚", "羊", "馬", "やぎ", "めん羊"]
        if any(k in cat02_name for k in skip_keywords):
            return False
        if "牛" not in cat02_name and "と畜場数" not in cat02_name:
            return False

        if category == "slaughter":
            if unit == "場":
                return False
            conn.execute(
                f"""INSERT INTO {table_name} (date, area, category, head_count)
                    VALUES (?, ?, ?, ?)
                    ON CONFLICT(date, area, category) DO UPDATE SET
                    head_count=excluded.head_count""",
                (date, "全国", cat02_name, int(val)),
            )
            return True
        elif category == "production":
            if unit == "場":
                return False
            # 2026-09-08 修复：枝肉生産量表的 @unit=='ｔ'(吨) 即真实胴体产量，
            # 映射 production_kg(×1000→kg)；头数行(@unit=='頭')只填 head_count。
            # 此前无条件置 NULL 导致日本生产/胴体重图全空白（根因：误判源无产量）。
            if _is_ton_unit(unit):
                conn.execute(
                    f"""INSERT INTO {table_name} (date, area, category, production_kg, head_count)
                        VALUES (?, ?, ?, ?, ?)
                        ON CONFLICT(date, area, category) DO UPDATE SET
                        production_kg=excluded.production_kg,
                        head_count=excluded.head_count""",
                    (date, "全国", cat02_name, int(val * 1000), None),
                )
                return True
            if unit == "頭":
                conn.execute(
                    f"""INSERT INTO {table_name} (date, area, category, production_kg, head_count)
                        VALUES (?, ?, ?, ?, ?)
                        ON CONFLICT(date, area, category) DO UPDATE SET
                        production_kg=excluded.production_kg,
                        head_count=excluded.head_count""",
                    (date, "全国", cat02_name, None, int(val)),
                )
                return True
            return False

    # ── dim_type = cat01_cat02: 確報/累年（无 time/area 维度） ──
    elif dim_type == "cat01_cat02":
        cat01_name = row.get("cat01_name", row.get("cat01", ""))
        cat02_name = row.get("cat02_name", row.get("cat02", ""))

        if category == "price":
            # 旧格式价格表（令和2年）: cat01=食肉卸売市場(448类), cat02=年計・月次(13类)
            market_name = cat01_name
            period_name = cat02_name

            if market_name != "合計":
                return False

            month = 0
            if period_name == "年計":
                month = 0
            else:
                m = _re.search(r"(\d+)月", _normalize_fullwidth(period_name))
                if m:
                    month = int(m.group(1))

            year = _parse_year_from_title(table_title)
            if not year:
                return False

            date = f"{year}-{month:02d}-01" if month > 0 else f"{year}-01-01"
            if last_date and date <= last_date:
                return False
            cat_label = f"全国合計_{'年計' if month == 0 else f'{month}月'}"

            conn.execute(
                f"""INSERT INTO {table_name} (date, area, category, price_jpy_per_kg)
                    VALUES (?, ?, ?, ?)
                    ON CONFLICT(date, area, category) DO UPDATE SET
                    price_jpy_per_kg=excluded.price_jpy_per_kg""",
                (date, "全国", cat_label, val),
            )
            return True

        elif category == "slaughter":
            # R3-R4 屠宰统计 (by market): cat01=市場分類, cat02=と畜種類
            # 只保留 "全国" + 牛合計 的行
            market_name = cat01_name
            cattle_type = cat02_name

            if market_name != "全国":
                return False
            if "牛" not in cattle_type:
                return False
            if "と畜場数" in cattle_type:
                return False
            if unit == "場":
                return False

            year = _parse_year_from_title(table_title)
            if not year:
                return False
            date = f"{year}-01-01"
            if last_date and date <= last_date:
                return False

            conn.execute(
                f"""INSERT INTO {table_name} (date, area, category, head_count)
                    VALUES (?, ?, ?, ?)
                    ON CONFLICT(date, area, category) DO UPDATE SET
                    head_count=excluded.head_count""",
                (date, "全国", cattle_type, int(val)),
            )
            return True

        elif category == "inventory":
            # 在庫表: cat01=年次(65类 昭和35~令和5), cat02=飼養戸数・頭数(31类)
            # 保留所有牛相关头数指标用于前端分类堆积折线图
            year_name = cat01_name
            category_name = cat02_name

            year = _parse_japanese_era(year_name)
            if not year:
                return False
            date = f"{year}-01-01"
            if last_date and date <= last_date:
                return False

            if "頭数" not in category_name:
                return False
            if "対前年比" in category_name:
                return False
            if "割合" in category_name:
                return False

            conn.execute(
                f"""INSERT INTO {table_name} (date, area, category, head_count)
                    VALUES (?, ?, ?, ?)
                    ON CONFLICT(date, area, category) DO UPDATE SET
                    head_count=excluded.head_count""",
                (date, "全国", category_name, int(val)),
            )
            return True

    # ── dim_type = cat01_area_cat02: R6/R7 存栏（cat01=地域, 年份来自标题） ──
    elif dim_type == "cat01_area_cat02":
        cat01_name = row.get("cat01_name", row.get("cat01", ""))
        cat02_name = row.get("cat02_name", row.get("cat02", ""))

        if category == "inventory":
            # 只保留 "全国" 地域
            if cat01_name != "全国":
                return False
            # 只保留头数相关的汇总指标（_合計/_計/_小計 结尾）
            # R6/R7 新分类体系: 成畜(２歳以上)_計, 経産牛_小計, 年齢別飼養頭数_計 等
            if "飼養頭数" not in cat02_name:
                return False
            if "対前年比" in cat02_name:
                return False
            if "割合" in cat02_name:
                return False
            # 匹配汇总指标：_合計、_計、_小計 结尾
            if not (cat02_name.endswith("_合計") or cat02_name.endswith("_計") or cat02_name.endswith("_小計")):
                return False

            year = _parse_year_from_title(table_title)
            if not year:
                return False
            date = f"{year}-01-01"
            if last_date and date <= last_date:
                return False

            conn.execute(
                f"""INSERT INTO {table_name} (date, area, category, head_count)
                    VALUES (?, ?, ?, ?)
                    ON CONFLICT(date, area, category) DO UPDATE SET
                    head_count=excluded.head_count""",
                (date, "全国", cat02_name, int(val)),
            )
            logger.debug(
                "e-Stat inventory: matched cat02=%s, year=%s, head_count=%s",
                cat02_name,
                year,
                int(val),
            )
            return True

    return False


def _format_estat_time(time_code: str) -> str:
    """将 e-Stat 时间编码转换为 ISO 日期字符串。

    格式示例：
    - "2023000000" → "2023-01-01" (年度)
    - "2023010000" → "2023-01-01" (月度)
    - "2023010100" → "2023-01-01" (日度)
    """
    if not time_code:
        return ""
    tc = str(time_code).strip()
    if len(tc) >= 4:
        year = tc[:4]
        month = tc[4:6] if len(tc) >= 6 else "01"
        day = tc[6:8] if len(tc) >= 8 else "01"
        # 无效月份/日期用 01 替代
        try:
            m = int(month)
            if m < 1 or m > 12:
                month = "01"
        except ValueError:
            month = "01"
        try:
            d = int(day)
            if d < 1 or d > 31:
                day = "01"
        except ValueError:
            day = "01"
        return f"{year}-{month}-{day}"
    return tc


# ── Comtrade 降级（共享逻辑）──────────────────────────────────────────


def _trade_row_exists(conn: sqlite3.Connection, year: str, flow: str, supplier: str, hs_desc: str) -> bool:
    """japan_estat_trade 是否已有该 (year, flow, supplier, product) 行。

    供 Phase C 细粒度增量跳过：已有则无需再调 Comtrade 预览接口（省请求 + 省限流 sleep）。
    """
    flow_text = "import" if flow == "M" else "export"
    cur = conn.execute(
        "SELECT 1 FROM japan_estat_trade WHERE date=? AND flow=? AND partner=? AND product=? LIMIT 1",
        (f"{year}-01-01", flow_text, supplier, hs_desc),
    )
    return cur.fetchone() is not None


async def _fetch_comtrade_import(
    session: aiohttp.ClientSession,
    reporter: str,
    partner: str,
    hs_code: str,
    hs_desc: str,
    conn: sqlite3.Connection,
    table: str,
    proxy_url: str | None = None,
    period: str = "2024",
    flow: str = "M",
) -> tuple[int, int, int]:
    """从 UN Comtrade 获取进出口数据（降级数据源）.

    Args:
        period: 查询年份（如 "2024"）
        flow: 贸易流向 "M"=进口, "X"=出口
    """
    reporter_m49 = _ISO2_TO_M49.get(reporter)
    partner_m49 = _ISO2_TO_M49.get(partner)
    if not reporter_m49 or not partner_m49:
        return 0, 0, 1

    url = "https://comtradeapi.un.org/public/v1/preview/C/A/HS"
    params = {
        "reporterCode": str(reporter_m49),
        "partnerCode": str(partner_m49),
        "cmdCode": hs_code,
        "flowCode": flow,
        "period": period,
    }

    async with request_fallback(session, "GET", url, proxy_url=proxy_url, params=params) as resp:
        if resp.status == 429:
            await asyncio.sleep(3)
            return 0, 0, 1
        if resp.status != 200:
            return 0, 0, 1
        raw_text = await resp.text()
        data = json.loads(raw_text)

    inserted, skipped, errors = 0, 0, 0
    for record in data.get("data", []) or []:
        year = record.get("period", "")
        if not year:
            continue
        try:
            flow_text = "import" if flow == "M" else "export"
            # 货币语义修正（2026-08-27）：Comtrade primaryValue 单位为 USD，
            # 写入 value_usd 列（列名由 value_jpy 更正）。
            conn.execute(
                f"INSERT INTO {table} (date, flow, partner, product, quantity_kg, value_usd) "
                "VALUES (?, ?, ?, ?, ?, ?) "
                "ON CONFLICT(date, flow, partner, product) DO UPDATE SET "
                "quantity_kg=excluded.quantity_kg, value_usd=excluded.value_usd",
                (
                    f"{year}-01-01",
                    flow_text,
                    partner,
                    hs_desc,
                    _sfloat(record.get("netWgt")),
                    _sfloat(record.get("primaryValue")),
                ),
            )
            inserted += 1
        except sqlite3.IntegrityError:
            skipped += 1
        except Exception as exc:
            logger.debug("Comtrade insert: %s", exc)
            errors += 1

    conn.commit()
    return inserted, skipped, errors


def _sfloat(val: Any) -> float | None:
    try:
        return float(val) if val is not None else None
    except (TypeError, ValueError):
        return None
