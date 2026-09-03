"""将 UN Comtrade 真实按伙伴贸易数据物化（materialize）到某国的 *_exports 表。

数据流（2026-08-28 改为直连 UN Comtrade，去除"二手投影"）：
- 三国适配器在 fetch() 中直接 await comtrade_adapter.fetch_comtrade_by_partner(reporter)
  （规范的、带重试/代理的 Comtrade 客户端），由本国适配器触发抓取，而非读
  别人 resync 出来的过期权威库快照；
- 抓取写入规范权威库 cattle_comtrade.db（comtrade_trade_by_partner），同时服务
  fas_gats 等下游；
- 本模块负责把该表按 (reporter, HS 0201/0202, flow=X) 物化进本国 *_exports 表
  （M49→ISO3 目的地映射、年度粒度 YYYY-01-01、HS 描述、幂等 upsert）。
- 三国 exports 来源链：UN Comtrade API → fetch_comtrade_by_partner（由三国适配器
  触发）→ cattle_comtrade.db → 物化进 *_exports，单一真实来源、无二手快照。
"""

from __future__ import annotations

import logging
import os
import sqlite3
from typing import Any

logger = logging.getLogger(__name__)

# M49 (Comtrade partnerCode) → ISO3 目的地代码，匹配 *_exports.destination 既有约定
# （既有数据使用 ISO3: JPN / CAN / USA ...）。未命中则回退 partner_name_en。
# 覆盖三国(484/600/710)牛肉出口出现的所有真实国家 M49；Comtrade 特殊区
# （Partner-XXX / Other* / Areas / Unspecified，M49∈{175,490,527,530,654,699,736,757,837,839,899}）
# 无国家 ISO3，故意不映射，保留英文描述名。2026-08-27 全量补全。
_M49_TO_ISO3: dict[int, str] = {
    8: "ALB",
    10: "ATA",
    16: "ASM",
    20: "AND",
    24: "AGO",
    28: "ATG",
    31: "AZE",
    32: "ARG",
    36: "AUS",
    40: "AUT",
    44: "BHS",
    48: "BHR",
    50: "BGD",
    56: "BEL",
    60: "BMU",
    68: "BOL",
    70: "BIH",
    72: "BWA",
    76: "BRA",
    100: "BGR",
    108: "BDI",
    112: "BLR",
    116: "KHM",
    120: "CMR",
    124: "CAN",
    132: "CPV",
    140: "CAF",
    148: "TCD",
    152: "CHL",
    156: "CHN",
    158: "TWN",
    170: "COL",
    174: "COM",
    178: "COG",
    180: "COD",
    188: "CRI",
    191: "HRV",
    192: "CUB",
    196: "CYP",
    203: "CZE",
    204: "BEN",
    208: "DNK",
    214: "DOM",
    218: "ECU",
    222: "SLV",
    226: "GNQ",
    231: "ETH",
    232: "ERI",
    233: "EST",
    238: "FLK",
    246: "FIN",
    250: "FRA",
    251: "FRA",
    258: "PYF",
    262: "DJI",
    266: "GAB",
    268: "GEO",
    270: "GMB",
    275: "PSE",
    276: "DEU",
    288: "GHA",
    300: "GRC",
    308: "GRD",
    320: "GTM",
    324: "GIN",
    328: "GUY",
    332: "HTI",
    340: "HND",
    344: "HKG",
    348: "HUN",
    356: "IND",
    360: "IDN",
    364: "IRN",
    368: "IRQ",
    372: "IRL",
    376: "ISR",
    380: "ITA",
    384: "CIV",
    392: "JPN",
    398: "KAZ",
    400: "JOR",
    404: "KEN",
    410: "KOR",
    414: "KWT",
    422: "LBN",
    426: "LSO",
    428: "LVA",
    430: "LBR",
    434: "LBY",
    440: "LTU",
    442: "LUX",
    450: "MDG",
    454: "MWI",
    458: "MYS",
    462: "MDV",
    466: "MLI",
    470: "MLT",
    478: "MRT",
    480: "MUS",
    484: "MEX",
    498: "MNE",
    499: "MNE",
    504: "MAR",
    508: "MOZ",
    512: "OMN",
    516: "NAM",
    528: "NLD",
    531: "CUW",
    533: "ABW",
    554: "NZL",
    562: "NER",
    566: "NGA",
    578: "NOR",
    579: "PRI",
    586: "PAK",
    591: "PAN",
    598: "PNG",
    600: "PRY",
    604: "PER",
    608: "PHL",
    616: "POL",
    620: "POR",
    634: "QAT",
    643: "RUS",
    646: "RWA",
    678: "STP",
    682: "SAU",
    686: "SEN",
    688: "SRB",
    690: "SYC",
    694: "SLE",
    702: "SGP",
    703: "SVK",
    704: "VNM",
    705: "SVN",
    706: "SOM",
    710: "ZAF",
    716: "ZWE",
    724: "ESP",
    728: "SSD",
    729: "SDN",
    748: "SWZ",
    752: "SWE",
    756: "CHE",
    760: "SYR",
    762: "TJK",
    764: "THA",
    768: "TGO",
    784: "ARE",
    788: "TUN",
    792: "TUR",
    800: "UGA",
    804: "UKR",
    807: "MKD",
    818: "EGY",
    826: "GBR",
    834: "TZA",
    840: "USA",
    842: "USA",
    854: "BFA",
    858: "URY",
    862: "VEN",
    887: "YEM",
    894: "ZMB",
}

_HS_DESC: dict[str, str] = {
    "0201": "Beef Fresh/Chilled",
    "0202": "Beef Frozen",
}


# 物化目标表 / 价值列白名单（#7 纵深防御：表名与列名以 f-string 拼入 SQL，
# 尽管当前调用点均为硬编码常量，仍强制白名单避免未来误用注入）。
_ALLOWED_TABLES: frozenset[str] = frozenset({"mexico_exports", "paraguay_exports"})
_ALLOWED_VALUE_COLS: frozenset[str] = frozenset({"value_usd"})


def _resolve_dest(pcode: int, pname: str | None) -> str:
    """将 Comtrade partnerCode(M49) 解析为 *_exports.destination。

    - 命中 _M49_TO_ISO3 → 用 ISO3（既有约定 JPN/USA/...）。
    - 未命中但有英文名（Comtrade 特殊区/无 ISO3 伙伴，如 Europe nes）→
      保留英文描述（既有约定，不臆造 ISO3）。
    - 既无映射也无英文名 → 数字串回退并告警（#6）。
    """
    iso3 = _M49_TO_ISO3.get(int(pcode))
    if iso3 is not None:
        return iso3
    if pname and pname.strip():
        return pname  # 特殊区/无 ISO3 伙伴，保留英文描述（既有约定）
    logger.warning(
        "Comtrade 物化: M49=%s 无 ISO3 映射且无英文名，destination 回退为数字串",
        pcode,
    )
    return str(pcode)


def materialize_country_exports_from_comtrade(
    reporter_m49: int,
    country_conn: sqlite3.Connection,
    comtrade_db_path: str,
    table: str,
    value_column: str = "value_usd",
) -> tuple[int, int, int]:
    """将规范权威库 comtrade_trade_by_partner 中指定 reporter 的牛肉出口物化到
    本国 *_exports 表（由调用方在 fetch 前已通过 fetch_comtrade_by_partner 直连抓取）。

    Args:
        reporter_m49: 报告国 M49 代码 (墨西哥=484 / 巴拉圭=600)
        country_conn: 本国 DB 连接（已建表）
        comtrade_db_path: cattle_comtrade.db 路径（已由 fetch_comtrade_by_partner 填充）
        table: 目标表名 (mexico_exports / paraguay_exports)
        value_column: 价值列名 (value_usd)

    Returns:
        (inserted, skipped, errors)
    """
    # #7 输入白名单：表名/列名以 f-string 拼入 SQL，必须受控
    if table not in _ALLOWED_TABLES or value_column not in _ALLOWED_VALUE_COLS:
        logger.error("Comtrade 物化拒绝执行: 非法 table=%r / value_column=%r", table, value_column)
        return 0, 0, 1

    # #2 缺失权威库不得静默建空库 → 0 行 → success=True。
    # 显式校验存在：缺失即报错(errors=1)，不连接、不清空现有数据。
    if not os.path.exists(comtrade_db_path):
        logger.error(
            "Comtrade 物化: 权威库不存在 %s，跳过（未执行投影，未清空现有数据）",
            comtrade_db_path,
        )
        return 0, 0, 1
    cdb = sqlite3.connect(comtrade_db_path)
    try:
        rows = cdb.execute(
            """
            SELECT year, partner_code, partner_name_en, hs_code, qty_kg, value_usd
            FROM comtrade_trade_by_partner
            WHERE reporter_code = ? AND flow = 'X' AND hs_code IN ('0201', '0202')
            """,
            (reporter_m49,),
        ).fetchall()
    except sqlite3.Error as exc:
        logger.warning("Comtrade 物化读取失败 (reporter=%s): %s", reporter_m49, exc)
        return 0, 0, 1
    finally:
        cdb.close()

    if not rows:
        logger.info("Comtrade 物化: 权威库无 reporter=%s 的牛肉出口数据，跳过", reporter_m49)
        return 0, 0, 0

    # #5 聚合：同一 (date, destination, product) 可能因 Comtrade 对同伙伴在
    #     不同年份分别用两个 M49 报（如 840&842→USA / 250&251→FRA）而拆成多行，
    #     先按 (date, destination, product) 聚合 quantity/value，避免 UNIQUE
    #     碰撞导致后到行覆盖前一行、丢失其一。
    agg: dict[tuple[str, str, str], list[float]] = {}
    for year, pcode, pname, hs, qty, val in rows:
        dest = _resolve_dest(pcode, pname)
        date_str = f"{int(year)}-01-01"
        prod = _HS_DESC.get(hs, hs)
        key = (date_str, dest, prod)
        q = _as_float(qty) or 0.0
        v = _as_float(val) or 0.0
        if key in agg:
            agg[key][0] += q
            agg[key][1] += v
        else:
            agg[key] = [q, v]

    inserted = skipped = errors = 0
    for (date_str, dest, prod), (qty, val) in agg.items():
        try:
            # #1 幂等修正：Comtrade 对未报数量返回 0（极常见），原
            #     COALESCE(excluded.x, x) 只防 NULL 不防 0 → 会用 0 覆盖真实值。
            #     改为 0/NULL 视为"无数据"，不覆盖已存在的真实非零值。
            country_conn.execute(
                f"""
                INSERT INTO {table} (date, destination, product, {value_column}, quantity_kg)
                VALUES (?, ?, ?, ?, ?)
                ON CONFLICT(date, destination, product) DO UPDATE SET
                    {value_column} = CASE
                        WHEN excluded.{value_column} IS NULL OR excluded.{value_column} = 0
                        THEN {value_column} ELSE excluded.{value_column} END,
                    quantity_kg = CASE
                        WHEN excluded.quantity_kg IS NULL OR excluded.quantity_kg = 0
                        THEN quantity_kg ELSE excluded.quantity_kg END
                """,
                (date_str, dest, prod, _as_float(val), _as_float(qty)),
            )
            inserted += 1
        except sqlite3.IntegrityError:
            skipped += 1
        except Exception as exc:  # noqa: BLE001
            logger.debug("Comtrade 物化写入 %s 失败: %s", table, exc)
            errors += 1

    country_conn.commit()
    logger.info(
        "Comtrade 物化完成 (reporter=%s → %s): inserted=%d, skipped=%d, errors=%d",
        reporter_m49,
        table,
        inserted,
        skipped,
        errors,
    )
    return inserted, skipped, errors


def materialize_country_imports_from_comtrade(
    reporter_m49: int,
    country_conn: sqlite3.Connection,
    comtrade_db_path: str,
    table: str,
    value_column: str = "value_usd",
) -> tuple[int, int, int]:
    """将规范权威库 comtrade_trade_by_partner 中指定 reporter 的牛肉进口物化到
    本国 *_imports 表（与 materialize_country_exports_from_comtrade 对称，flow='M'）。

    韩国(korea_imports) 先前用手写 _fetch_comtrade_import，以 period=当年(2026)
    单年直连 /preview 端点查询，而 Comtrade 对未完成年份返回空数据 → 表永远写不进数。
    现统一走本规范路径：权威库由 fetch_comtrade_by_partner 直连抓取（年份窗口
    [当年,当年-1,当年-2]），此处仅物化，单一真实来源、无二手投影。

    Args:
        reporter_m49: 报告国 M49 代码 (韩国=410)
        country_conn: 本国 DB 连接（已建表）
        comtrade_db_path: cattle_comtrade.db 路径（已由 fetch_comtrade_by_partner 填充）
        table: 目标表名 (korea_imports)
        value_column: 价值列名 (value_usd)

    Returns:
        (inserted, skipped, errors)
    """
    # #7 输入白名单：表名/列名以 f-string 拼入 SQL，必须受控
    _ALLOWED_IMPORT_TABLES: frozenset[str] = frozenset({"korea_imports"})
    _ALLOWED_IMPORT_VALUE_COLS: frozenset[str] = frozenset({"value_usd"})
    if table not in _ALLOWED_IMPORT_TABLES or value_column not in _ALLOWED_IMPORT_VALUE_COLS:
        logger.error("Comtrade 进口物化拒绝执行: 非法 table=%r / value_column=%r", table, value_column)
        return 0, 0, 1

    # #2 缺失权威库不得静默建空库 → 0 行 → success=True
    if not os.path.exists(comtrade_db_path):
        logger.error(
            "Comtrade 进口物化: 权威库不存在 %s，跳过（未执行投影，未清空现有数据）",
            comtrade_db_path,
        )
        return 0, 0, 1
    cdb = sqlite3.connect(comtrade_db_path)
    try:
        rows = cdb.execute(
            """
            SELECT year, partner_code, partner_name_en, hs_code, qty_kg, value_usd
            FROM comtrade_trade_by_partner
            WHERE reporter_code = ? AND flow = 'M' AND hs_code IN ('0201', '0202')
            """,
            (reporter_m49,),
        ).fetchall()
    except sqlite3.Error as exc:
        logger.warning("Comtrade 进口物化读取失败 (reporter=%s): %s", reporter_m49, exc)
        return 0, 0, 1
    finally:
        cdb.close()

    if not rows:
        logger.info("Comtrade 进口物化: 权威库无 reporter=%s 的牛肉进口数据，跳过", reporter_m49)
        return 0, 0, 0

    agg: dict[tuple[str, str, str], list[float]] = {}
    for year, pcode, pname, hs, qty, val in rows:
        origin = _resolve_dest(pcode, pname)
        date_str = f"{int(year)}-01-01"
        prod = _HS_DESC.get(hs, hs)
        key = (date_str, origin, prod)
        q = _as_float(qty) or 0.0
        v = _as_float(val) or 0.0
        if key in agg:
            agg[key][0] += q
            agg[key][1] += v
        else:
            agg[key] = [q, v]

    inserted = skipped = errors = 0
    for (date_str, origin, prod), (qty, val) in agg.items():
        try:
            country_conn.execute(
                f"""
                INSERT INTO {table} (date, origin, product, {value_column}, quantity_kg)
                VALUES (?, ?, ?, ?, ?)
                ON CONFLICT(date, origin, product) DO UPDATE SET
                    {value_column} = CASE
                        WHEN excluded.{value_column} IS NULL OR excluded.{value_column} = 0
                        THEN {value_column} ELSE excluded.{value_column} END,
                    quantity_kg = CASE
                        WHEN excluded.quantity_kg IS NULL OR excluded.quantity_kg = 0
                        THEN quantity_kg ELSE excluded.quantity_kg END
                """,
                (date_str, origin, prod, _as_float(val), _as_float(qty)),
            )
            inserted += 1
        except sqlite3.IntegrityError:
            skipped += 1
        except Exception as exc:  # noqa: BLE001
            logger.debug("Comtrade 进口物化写入 %s 失败: %s", table, exc)
            errors += 1

    country_conn.commit()
    logger.info(
        "Comtrade 进口物化完成 (reporter=%s → %s): inserted=%d, skipped=%d, errors=%d",
        reporter_m49,
        table,
        inserted,
        skipped,
        errors,
    )
    return inserted, skipped, errors


def _as_float(val: Any) -> float | None:
    if val is None:
        return None
    try:
        return float(val)
    except (TypeError, ValueError):
        return None
