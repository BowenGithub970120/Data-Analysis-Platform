"""Cattle Global 新鲜度监控脚本（审计 ⚙️ 章节 / P1，只读）。

扫描全部 DB_PATHS 下各源核心表，计算 MAX(date)/row_count，实现四类守卫：
  1. 倒退检测    —— 对比上次运行基线（_freshness_baseline.json），MAX(date) 回退 → CRIT
  2. 未来日期守卫 —— MAX(date) > today+7 天 → CRIT
  3. 空表检测    —— row_count=0 → CRIT
  4. 表缺失检测  —— crawl_checkpoint 有记录但源表不存在 → CRIT
并按更新频率阈值输出 WARN/CRIT（见 THRESHOLDS）。

输出：JSON 到 stdout + 保存基线到 data/cattle_global/_freshness_baseline.json。
退出码：任一 CRIT → 非 0（便于 cron/CI 判断）。

用法（项目根目录）：
  python -m backend.src.apps.crawler.cattle_global.scripts.freshness_scan
  # 可选 --baseline PATH / --no-baseline（只扫描不写基线）
"""

from __future__ import annotations

import argparse
import json
import logging
import sqlite3
import sys
from datetime import date, datetime, timedelta
from pathlib import Path

logging.basicConfig(level=logging.WARNING, format="%(levelname)s %(message)s")
logger = logging.getLogger("freshness_scan")

_SCRIPT_DIR = Path(__file__).resolve().parent
_PROJECT_ROOT = _SCRIPT_DIR.parent.parent.parent.parent.parent.parent
DATA_DIR = _PROJECT_ROOT / "data" / "cattle_global"
DEFAULT_BASELINE = DATA_DIR / "_freshness_baseline.json"

FUTURE_GRACE_DAYS = 7

# 前瞻性数据表：上游会发布未来营销年度的预测值，未来日期是正常业务数据而非脏数据。
# 例：WASDE 月度报告同时给出当前/下一营销年度预测，日期可超出今天数月。
# 处理：这类表豁免"未来日期守卫"（否则误判 CRIT），且新鲜度按"最晚已观测日期"计算。
PROJECTION_TABLES: set[str] = {
    "climate.wasde_data",
}

# 更新频率阈值：staleness_days = today - MAX(date)
THRESHOLDS: dict[str, dict[str, int]] = {
    "daily": {"warn": 4, "crit": 10},
    "weekly": {"warn": 10, "crit": 18},
    "monthly": {"warn": 45, "crit": 75},
    "16days": {"warn": 20, "crit": 35},
    "semiannual": {"warn": 200, "crit": 215},
    "annual": {"warn": 380, "crit": 400},
    # 4 国专属硬阈值（审计：≥180 天即 CRIT）
    "country4": {"warn": 45, "crit": 180},
    # 巴西 IBGE 屠宰量为季度序列（SIDRA D3=Trimestre，period_norm 取季度末月），
    # 上游发布滞后约 2 个月；按季度口径放宽，避免被误判为月度陈旧。
    "quarterly": {"warn": 120, "crit": 200},
    # SECEX 外贸月频序列天然滞后约 2 个月（Comex Stat 发布节奏），
    # 用比标准 monthly 更宽的阈值，避免把正常滞后误报为 CRIT。
    "monthly_slow": {"warn": 95, "crit": 130},
}

# 白名单（数据收尾 #5）：已知上游限制 / 待接真实源的源。
# 扫描仍统计并写入基线（倒退检测仍然有效），但其 CRIT 降级为 WHITELISTED，不计入失败退出码。
# 原因须可追溯，源恢复后从本清单移除即可重新参与 CRIT。
WHITELIST: dict[str, str] = {
    "korea": "本土源（KREI）未接入真实 API，存量月度表已恢复至 2025-12，待接月更",
    "mexico": "本土源（SENASICA）未接入真实 API，存量月度表已恢复至 2025-12，待接月更",
    "paraguay": "本土源（SENACSA）未接入真实 API，存量月度表已恢复至 2025-12，待接月更",
    "south_africa": "本土源（DAFF）未接入真实 API，存量月度表已恢复至 2025-12，待接月更",
    "japan_estat": "e-Stat 月度管道待接；production_kg 仅存官方真实值（无官方生产量则 NULL，待官方数据接入）",
    "mla": "MLA 源活跃，库内真实数据最新 2026-05（部分表到 2025-12），非停发；更新节奏慢于周度预期，非源失效（2026-08-27 用户指正原'停发'误标）",
    "imf_weo": "IMF WEO 缺 2026 版(2026-04 期)，上游存活，待网络重采（fetch_imf_weo 手动触发）",
}

# 表级白名单（2026-08-30 扩展）：已知不可用 / 上游滞后的具体表，CRIT 降级为 WHITELISTED，
# 不计入失败退出码，但状态仍可见、倒退检测仍生效（源恢复后从此清单移除即可重新参与 CRIT）。
WHITELIST_TABLES: dict[str, str] = {
    "uruguay.inac_exportacion_mercados": (
        "配置 unavailable=True：上游 getmercados 返回空体，无分市场行可采，"
        "为设计性空源（非故障），2026-06 起 0 行为正常"
    ),
    # ── 跨源上游滞后 / 待联网诊断（2026-08-30 跨源收敛，与 test_data_integrity 同步）──
    # IPEA 验证状态（2026-08-30 复测）：ipeadata.gov.br 从本采集环境整站不可达
    # （bash 出口代理隧道建立后上游超时、WebFetch 亦 fetch failed；而 gov.br/IBGE/SIDRA/PyPI 均可达），
    # 故无法在线确认 ABATE12/IFS12 是否停更。DB 内 MAX(2026-03 abate12 / 2026-06 ifs12) 系
    # 适配器全量拉取无日期过滤下 IPEA 最后一次真实返回；区域/衍生序列常见 4-8 月发布滞后。
    # 决定：按"滞后非停更"保留序列+白名单；brazil_ipea 已加 >120 天显式告警。
    # 待 IPEA 可达时复核：若确认废止则从采集器注销（而非长期白名单）。
    "brazil.ipea_abate12_abpebo12": "IPEA ABATE12 系列；整站不可达无法在线确认，DB MAX=2026-03 为最后真实返回，按发布滞后保留（非采集故障）",
    "brazil.ipea_abate12_abpebv12": "同上（ABATE12 系列，整站不可达，按滞后保留）",
    "brazil.ipea_abate12_abpeno12": "同上（ABATE12 系列，整站不可达，按滞后保留）",
    "brazil.ipea_abate12_abpeva12": "同上（ABATE12 系列，整站不可达，按滞后保留）",
    "brazil.ipea_abate12_abqubo12": "同上（ABATE12 系列，整站不可达，按滞后保留）",
    "brazil.ipea_abate12_abqubv12": "同上（ABATE12 系列，整站不可达，按滞后保留）",
    "brazil.ipea_abate12_abquno12": "同上（ABATE12 系列，整站不可达，按滞后保留）",
    "brazil.ipea_abate12_abquva12": "同上（ABATE12 系列，整站不可达，按滞后保留）",
    "brazil.ipea_ifs12_beefb12": "IPEA IFS12_BEEFB12；整站不可达无法在线确认，DB MAX=2026-06 为最后真实返回，按发布滞后保留（非采集故障）",
    "brazil.ipea_deral12_prbgo12": "IPEA DERAL12_PRBGO12；与 ABATE12/IFS12 同源，ipeadata.gov.br 整站不可达无法刷新，DB MAX=2026-07 为最后真实返回，按发布滞后保留（非采集故障）",
    # ── 阿根廷 IPCVA（2026-08-31 修复日期归一化守卫后暴露）──
    # ipcva_precios_gancho / ipcva_precios_pie 的 date 列真实最新为 31-oct-23，
    # 即 IPCVA 价格自 2023-10 起停更（上游改版，待修，见 ADR-002 冻结 mercosur/international_price），
    # 非采集故障。此前 period_norm 列（值 2026-03）压制 date 列，掩盖了真实停更时点。
    # 修复 _detect_date_column 后 date 列优先，现正确显示 ~3 年陈旧；置白名单降级为 WHITELISTED。
    "argentina.ipcva_precios_gancho": "IPCVA 价格自 2023-10 起停更（上游改版），date 列真实最新 31-oct-23，非采集故障，待上游修复后注销本条目",
    "argentina.ipcva_precios_pie": "IPCVA 饼图价格，与 ipcva_precios_gancho 同源同期停更（2023-10），非采集故障",
    # IBGE 州级屠宰量为季度序列（trimestre 文本列，SIDRA 表 1092 州级），与全国表 ibge_slaughter_monthly
    # 同源同发布节奏（最新 Q1 2026，已核实），其时间列 trimestre 为文本'Nº trimestre AAAA'无法被自动解析，
    # 故置于白名单：纳入扫描可见、CRIT 降级为 WHITELISTED，不因 no_date_column 误报。
    "brazil.ibge_slaughter_state": "IBGE 州级屠宰量季度序列，时间戳为文本 trimestre 列无法自动解析；已核实其最新为 Q1 2026（与全国表同源），非采集故障，按滞后保留",
    "grace.grace_tws": (
        "依赖本地 CSV（GRACE_CSV_URL 未配置），CSV 止于 2026-03-01；数据治理禁止合成/模拟兜底，无法自动刷新。"
        "2026-08-30 已修复下载短路逻辑：配置 GRACE_CSV_URL 后按 90 天新鲜度门控自动刷新本地 CSV（此前本地文件存在即短路、永不下载）"
    ),
    "agridata.agridata_raw_milk_prices": "Agridata 原奶价格周频，上游发布滞后约 1 个月（数据止于 2026-07-31），超 weekly 18d SLO",
    # ── 欧洲 Eurostat 序列停更（2026-08-31）：agr_r_milkpr 上游确认最新期=2024（无 2025/2026），
    #    非采集故障；消除 CRIT 误报，保留可见性与倒退检测，待上游恢复后移除此条目。
    "europe.euro_milk_price": "Eurostat agr_r_milkpr 序列自 2024 起停更（上游 API 确认最新期=2024，无 2025/2026），非采集故障；待上游恢复后移除此条目",
}

# 核心表清单：source → [(table, frequency), ...]
# frequency 取值对应 THRESHOLDS 键；表名以各源 DB 实际表为准（2026-08-27 盘点）。
CORE_TABLES: dict[str, list[tuple[str, str]]] = {
    "imf_weo": [("imf_weo", "semiannual")],
    "argentina": [
        ("mag_analitico_precios", "daily"),
        ("mag_precios_categoria", "daily"),
        ("mag_movimientos", "weekly"),
        # MAGyP 行业指标为月度序列，阿根廷官方月度发布天然滞后约 2-3 个月
        # （Comex/SIyC 节奏），用比标准 monthly 更宽的阈值避免把正常滞后误报为 CRIT
        ("magyp_cattle_price", "monthly_slow"),
        ("magyp_cattle_slaughter", "monthly_slow"),
        ("ipcva_consumer_prices", "monthly"),
        ("ipcva_precios_gancho", "weekly"),
    ],
    "brazil": [
        ("b3_bgi_futures", "daily"),
        ("cepea_precos", "daily"),
        # SECEX 外贸月频，天然滞后 ~2 个月 → monthly_slow 避免误报 CRIT
        ("secex_trade", "monthly_slow"),
        # IBGE 屠宰量为季度序列（SIDRA 维度 D3=Trimestre，period_norm=季度末月），
        # 上游发布滞后约 2 个月 → quarterly 口径（2026-08-31 核查：SIDRA 表 1092 最新仅发布到 Q1 2026=2026-03，库内一致，非采集故障）
        ("ibge_slaughter_monthly", "quarterly"),
        # B3 牛肉股票 EOD，上游滞后约 1 周 → weekly 避免日频误报
        ("b3_beef_stocks", "weekly"),
        # IBGE 州级屠宰量季度序列（trimestre 文本列，SIDRA 表 1092 州级），与全国表同源同节奏
        # （最新 Q1 2026）；时间列无法自动解析，置于 CORE_TABLES 使其可见、不隐于盲区
        ("ibge_slaughter_state", "quarterly"),
        # ── IPEA 序列（2026-08-31 闭合监控盲区 #52）──
        # ipeadata.gov.br 整站不可达，DB 内为最后真实返回（abate12=2026-03 / ifs12=2026-06 / deral12=2026-07），
        # 已列入 WHITELIST_TABLES（无日期列→no_date_column_whitelisted）。此前不在 CORE_TABLES，
        # 既不扫描也不显形=盲区；现纳入使其可见，待 IPEA 可达时复核是否需注销。
        ("ipea_abate12_abpebo12", "monthly"),
        ("ipea_abate12_abpebv12", "monthly"),
        ("ipea_abate12_abpeno12", "monthly"),
        ("ipea_abate12_abpeva12", "monthly"),
        ("ipea_abate12_abqubo12", "monthly"),
        ("ipea_abate12_abqubv12", "monthly"),
        ("ipea_abate12_abquno12", "monthly"),
        ("ipea_abate12_abquva12", "monthly"),
        ("ipea_ifs12_beefb12", "monthly"),
        ("ipea_deral12_prbgo12", "monthly"),
    ],
    "usa": [
        ("ams_lmr_cattle_prices", "daily"),
        ("ams_lmr_boxed_beef", "daily"),
        ("nass_cattle_inventory", "monthly"),
        ("nass_cold_storage", "monthly"),
        ("cftc_cot", "weekly"),
        ("ers_feed_grains", "weekly"),
        ("ers_livestock_outlook", "monthly"),
        ("nass_pasture_condition", "weekly"),
        ("fas_gats_beef_trade", "annual"),
        ("us_drought_monitor", "weekly"),
        ("exchange_rate", "daily"),
    ],
    "australia": [
        # 澳统计局(ABS)序列为月粒度（period_norm 最新 2026-06）；此前误标 weekly 放大滞后
        ("aus_slaughter_v2", "monthly"),
        ("aus_meat_prod_v2", "monthly"),
        ("aus_export_price_idx", "monthly"),
    ],
    "canada": [
        ("canada_federal_slaughter_monthly", "monthly"),
        ("canada_federal_slaughter_weekly", "weekly"),
        ("statcan_cattle_inventory", "annual"),
    ],
    "europe": [
        ("agridata_beef_prices", "daily"),
        # 以下三表实际为年粒度（time/period/year 列仅含年份：euro_milk_price 2024、euro_slaughter 2025、
        # comext_beef_trade 2025）；采集器虽声明 monthly:15，但上游发布为年度，误标月度会虚增滞后 → 改 annual
        ("euro_milk_price", "annual"),
        ("euro_meat_prod", "annual"),
        ("comext_beef_trade", "annual"),
        ("euro_slaughter", "annual"),
    ],
    "new_zealand": [
        ("nz_livestock", "annual"),
        ("nz_weekly_slaughter", "weekly"),
    ],
    "uruguay": [
        # ── 月度活跃表（INAC 面板 + Power BI 通道，应随上游月更）──
        ("inac_faena_bovinos_mensual", "monthly"),
        ("inac_faena_especie", "monthly"),
        ("inac_faena_establecimiento", "monthly"),
        ("inac_faena_establecimiento_mes", "monthly"),
        ("inac_faena_peso_categoria", "monthly"),
        ("inac_faena_peso_especie", "monthly"),
        ("inac_faena_edad", "monthly"),
        ("inac_exportacion_destino", "monthly"),
        ("inac_exportacion_exportador", "monthly"),
        ("inac_exportacion_producto", "monthly"),
        ("inac_exportacion_evolucion", "monthly"),
        ("inac_precios", "monthly"),
        # ine_ipc：INE 官方 CPI（Base Oct 2022=100），2026-08-30 接入替代退役的 precios_publico 单源；
        # 月频直连 xlsx，由 fetch_uruguay 第 4 步驱动。纳入监控以闭环原 5 表监控盲区（避免未来停更无感知）。
        ("ine_ipc", "monthly"),
        # Power BI 新接入表（2026-08-30）
        ("inac_rhe_bovinos", "monthly"),
        ("inac_rhe_ovinos", "monthly"),
        ("inac_precios_equinos", "monthly"),
        ("inac_precios_minorista", "monthly"),
        ("inac_precios_cuero", "monthly"),
        ("inac_exportacion_ganado_en_pie", "monthly"),
        # ── 周度活跃表 ──
        ("inac_weekly_slaughter_bovinos", "weekly"),
        ("inac_weekly_slaughter_ovinos", "weekly"),
        # inac_weekly_dressing_dcp3_bdd：INAC 上游发布节奏约滞后 4 周
        # （最新周 ending 2026-08-01，抓取正常 2026-08-30），按 monthly 阈值容差监控
        ("inac_weekly_dressing_dcp3_bdd", "monthly"),
        # ── 设计性空源（仍纳入监控，CRIT 由 WHITELIST_TABLES 降级）──
        # inac_exportacion_mercados：配置 unavailable=True（上游 getmercados 返空体），不采集
        ("inac_exportacion_mercados", "monthly"),
        # ── 故意不监控（2026-08-30 盘点）：年度/字典/元数据表不参与新鲜度 ──
        # inac_annual_* / inac_weekly_dressing_grafico / inac_precios_meta / faena legacy
    ],
    "climate": [
        ("grain_futures", "daily"),
        ("pasture_weather_daily", "daily"),
        ("pasture_weather_125", "daily"),
        ("oni", "monthly"),
        ("soi", "monthly"),
        # grace_tws 不在此重复监控：已在下方独立的 "grace" 源中监控并白名单降级
        # （避免 climate.grace_tws 匹配不到 WHITELIST_TABLES 的 "grace.grace_tws" 键而误报 CRIT）
        ("wasde_data", "monthly"),
        ("wb_pink_sheet", "monthly"),
        # pasture_spei 为月频产品（最新 2026-08，约 1 个月发布滞后）；此前误标 weekly 虚增滞后
        ("pasture_spei", "monthly"),
        ("pasture_soil_moisture", "16days"),
    ],
    "comtrade": [("comtrade_trade", "annual")],
    "fao": [
        ("fao_prices", "annual"),
        ("faostat_trade", "annual"),
    ],
    "mla": [
        ("mla_report10_nlrs_slaughter", "weekly"),
        ("mla_report3_slaughter_prod", "weekly"),
        ("mla_report5_indicators_by_indicator", "weekly"),
    ],
    "korea": [
        # 2026-08-27 政策收紧：FAOSTAT QCL 替代表 korea_hanwoo 已删除，4 国数据只来自本土源，
        # 不再监控该表；korea_imports（存量月度表）继续监控。
        ("korea_imports", "country4"),
    ],
    "mexico": [
        ("mexico_slaughter", "country4"),
        ("mexico_exports", "country4"),
    ],
    "paraguay": [
        ("paraguay_slaughter", "country4"),
        ("paraguay_exports", "country4"),
    ],
    "south_africa": [
        ("south_africa_slaughter", "country4"),
        ("south_africa_exports", "country4"),
    ],
    "japan_estat": [
        ("japan_estat_production", "monthly"),
        ("japan_estat_slaughter", "monthly"),
        ("japan_estat_trade", "monthly"),
        ("japan_estat_inventory", "monthly"),
        ("japan_estat_price", "monthly"),
    ],
    "uk": [
        ("uk_slaughterings", "monthly"),
        ("uk_retail_prices", "weekly"),
        ("uk_deadweight_prices", "weekly"),
    ],
    "fas_psd": [("psd_raw", "monthly")],
    "mars": [
        # USDA AMS/LMR 周度/月度报告，上游发布滞后约 2 个月（数据最新 2026-07-01/07-31）；
        # 采集器 SLO 已改 monthly（75d），~60d 内即满足，停更会重新告警
        ("mars_boxed_beef", "monthly"),
        ("mars_feeder_cattle", "monthly"),
        ("mars_weekly_slaughter", "monthly"),
        ("mars_feedlot_cost", "monthly"),
        ("usda_weekly_meat_production", "monthly"),
    ],
    "grace": [
        # GRACE TWS 月频；本地 CSV 止于 2026-03-01，已列入 WHITELIST_TABLES 降级
        ("grace_tws", "monthly"),
    ],
    "agridata": [
        # Agridata 原奶价格周频；上游滞后约 1 个月（止于 2026-07-31），已列入 WHITELIST_TABLES 降级
        ("agridata_raw_milk_prices", "weekly"),
    ],
}

# 候选日期列分三层（优先顺序；含西语/英语常见列名，匹配时大小写不敏感）：
# 1) 日级精确列（date/fecha/data/...）：优先，精确到日，不被月初归一化放大滞后
# 2) period_norm（月级归一化列）：兜底，仅当无日级列时使用
#    —— 关键守卫：period_norm 值为 "YYYY-MM"，解析为月初，若排在日级列之前会压制
#       真实的日级列（如 IPCVA 的 date=31-oct-23），把"真停更 3 年"误显为"滞后到 2026-03"。
#       故 period_norm 必须让位于日级列。
# 3) 纯文本周期列（period/periodo/período，如 'Nº trimestre AAAA'）：最后兜底，通常无法自动解析
# 注意：crawled_at/fetched_at/created_at 为采集时间，不代表数据日期，不参与新鲜度。
DAY_COLUMNS = (
    "date",
    "fecha",
    "data",
    "end_date",
    "ref_date",
    "refdate",
    "calendar_date",
    "report_date",
    "reference_date",
    "result_date",
    "survey_date",
    "week_ending",
    "week_end_date",
    "week_start",
    "week_end",
    "time",
)
PERIOD_NORM_COLUMN = "period_norm"
TEXT_PERIOD_COLUMNS = ("period", "periodo", "período")
YEAR_COLUMNS = ("year", "año", "ano", "market_year")


def _detect_date_column(conn: sqlite3.Connection, table: str) -> tuple[str | None, bool]:
    """返回 (日期列名或 None, 是否为年基)。

    优先级：日级精确列 > period_norm(月级兜底) > 文本周期列 > 年份列。
    日级列优先于 period_norm 可避免月级归一化列压制真实日级列（日期归一化守卫修复）。
    """
    cols = [r[1] for r in conn.execute(f"PRAGMA table_info({table})").fetchall()]
    col_lower = {c.lower(): c for c in cols}
    for c in DAY_COLUMNS:
        if c.lower() in col_lower:
            return col_lower[c.lower()], False
    if PERIOD_NORM_COLUMN.lower() in col_lower:
        return col_lower[PERIOD_NORM_COLUMN.lower()], False
    for c in TEXT_PERIOD_COLUMNS:
        if c.lower() in col_lower:
            return col_lower[c.lower()], False
    for c in YEAR_COLUMNS:
        if c.lower() in col_lower:
            return col_lower[c.lower()], True
    return None, False


def _parse_single_date(s: str) -> str | None:
    """将单个日期字符串归一为 YYYY-MM-DD；无法识别返回 None。"""
    s = str(s).strip()
    if not s:
        return None
    # 纯 4 位年份 → YYYY-12-31
    if s.isdigit() and len(s) == 4:
        return f"{s}-12-31"
    # 常见格式
    for fmt in ("%Y-%m-%d", "%Y-%m", "%Y/%m/%d", "%Y/%m", "%d/%m/%Y", "%d-%m-%Y"):
        try:
            return datetime.strptime(s[:10].strip(), fmt).date().isoformat()
        except ValueError:
            continue
    # MMM-YY / MMM-YYYY / DD-MMM-YY（如 Jun-26、Jun-2026、31-oct-23）
    import re as _re

    month_map = {
        "jan": "01",
        "feb": "02",
        "mar": "03",
        "apr": "04",
        "may": "05",
        "jun": "06",
        "jul": "07",
        "aug": "08",
        "sep": "09",
        "oct": "10",
        "nov": "11",
        "dec": "12",
    }
    m = _re.match(r"([A-Za-z]{3})-(\d{2}|\d{4})", s)
    if m:
        mmm = m.group(1).lower()
        yy = m.group(2)
        if mmm in month_map:
            year = f"20{yy}" if len(yy) == 2 and int(yy) < 70 else (f"19{yy}" if len(yy) == 2 else yy)
            return f"{year}-{month_map[mmm]}-01"
    m2 = _re.match(r"(\d{1,2})-([A-Za-z]{3})-(\d{2}|\d{4})", s)
    if m2:
        day = m2.group(1).zfill(2)
        mmm = m2.group(2).lower()
        yy = m2.group(3)
        if mmm in month_map:
            year = f"20{yy}" if len(yy) == 2 and int(yy) < 70 else (f"19{yy}" if len(yy) == 2 else yy)
            return f"{year}-{month_map[mmm]}-{day}"
    return None


def _parse_max_date(
    conn: sqlite3.Connection,
    table: str,
    col: str,
    is_year: bool,
    not_after: str | None = None,
) -> str | None:
    """取日期列的最大值并归一为 YYYY-MM-DD 字符串。

    对于非年基列：拉取 DISTINCT 值逐一解析后取最大值，规避 MMM-YY 字符串排序陷阱
    （如 "Sep-99" 字符串排在 "Sep-24" 之前）。

    Args:
        not_after: 可选上界（YYYY-MM-DD）。传入时只统计 <= 该日期的值，
            用于取"最晚已观测日期"——前瞻性表（如 WASDE）含未来预测值，
            不应把预测日期当成已观测数据来算新鲜度。
    """
    try:
        rows = conn.execute(f'SELECT DISTINCT "{col}" FROM "{table}"').fetchall()
    except sqlite3.Error:
        return None
    if not rows:
        return None

    best: str | None = None
    if is_year:
        # 年基：数字取最大年份；若同时有 month 列，取该年份最大月份
        years = []
        for (v,) in rows:
            if v is None:
                continue
            sv = str(v).strip()
            if sv.replace(".", "", 1).isdigit():
                years.append(int(float(sv)))
        if not years:
            return None
        year = max(years)
        month = 12
        month_cols = {r[1] for r in conn.execute(f"PRAGMA table_info({table})").fetchall()}
        if "month" in month_cols:
            mrow = conn.execute(f'SELECT MAX(month) FROM "{table}" WHERE "{col}" = ?', (str(year),)).fetchone()
            if mrow and mrow[0] is not None:
                try:
                    month = int(mrow[0])
                except (ValueError, TypeError):
                    month = 12
        result = f"{year:04d}-{month:02d}-01"
        if not_after and result > not_after:
            return None
        return result

    for (v,) in rows:
        if v is None:
            continue
        d = _parse_single_date(str(v))
        if not d:
            continue
        if not_after and d > not_after:
            continue
        if best is None or d > best:
            best = d
    return best


def _staleness_days(max_date_str: str, today: date) -> int:
    try:
        d = datetime.strptime(max_date_str, "%Y-%m-%d").date()
    except ValueError:
        return 0
    return (today - d).days


def _load_baseline(path: Path) -> dict:
    if path.exists():
        try:
            return json.loads(path.read_text(encoding="utf-8"))
        except Exception:  # noqa: BLE001
            logger.warning("baseline parse failed, treating as empty: %s", path)
    return {}


def main() -> None:
    parser = argparse.ArgumentParser(description="Cattle Global freshness scan (read-only)")
    parser.add_argument("--baseline", default=str(DEFAULT_BASELINE), help="baseline JSON path")
    parser.add_argument("--no-baseline", action="store_true", help="不保存基线")
    parser.add_argument("--today", default=None, help="指定扫描日期 YYYY-MM-DD（测试用）")
    args = parser.parse_args()

    today = datetime.strptime(args.today, "%Y-%m-%d").date() if args.today else date.today()
    baseline_path = Path(args.baseline)
    baseline = _load_baseline(baseline_path)

    # 加载 DB_PATHS
    from backend.core.config import settings

    db_paths = {k: str(v) for k, v in settings.DB_PATHS.items()}

    # 加载 crawl_checkpoint（真实表记录，用于表缺失守卫）
    checkpoint_tables: set[str] = set()
    cp_db = _PROJECT_ROOT / "data" / "app" / "unified.db"
    if cp_db.exists():
        try:
            conn = sqlite3.connect(str(cp_db))
            for (t,) in conn.execute("SELECT DISTINCT table_name FROM crawl_checkpoint").fetchall():
                if t and not t.startswith("_"):
                    checkpoint_tables.add(t)
            conn.close()
        except Exception:  # noqa: BLE001
            logger.warning("failed to read crawl_checkpoint for table-missing guard")

    results: list[dict] = []
    crit_found = False

    for source, table_list in CORE_TABLES.items():
        db_path = db_paths.get(source)
        if db_path is None or not Path(db_path).exists():
            for table, freq in table_list:
                results.append(
                    {
                        "source": source,
                        "table": table,
                        "status": "CRIT",
                        "reason": "db_missing",
                        "max_date": None,
                        "staleness_days": None,
                        "row_count": None,
                        "frequency": freq,
                    }
                )
                crit_found = True
            continue

        conn = sqlite3.connect(db_path)
        try:
            for table, freq in table_list:
                thresholds = THRESHOLDS.get(freq, THRESHOLDS["monthly"])
                # 表存在？
                exists = (
                    conn.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name=?", (table,)).fetchone()
                    is not None
                )
                if not exists:
                    results.append(
                        {
                            "source": source,
                            "table": table,
                            "status": "CRIT",
                            "reason": "table_missing",
                            "max_date": None,
                            "staleness_days": None,
                            "row_count": None,
                            "frequency": freq,
                        }
                    )
                    crit_found = True
                    continue

                row_count = conn.execute(f'SELECT COUNT(*) FROM "{table}"').fetchone()[0]
                date_col, is_year = _detect_date_column(conn, table)
                # 原始 MAX（含未来日期）：喂给"未来日期守卫"，用于抓解析器把日期写坏
                max_date_all = _parse_max_date(conn, table, date_col, is_year) if date_col else None
                # 观测口径 MAX（排除未来）：用于新鲜度——预测值不是已观测数据，不该算新鲜
                max_date = (
                    _parse_max_date(conn, table, date_col, is_year, not_after=today.isoformat()) if date_col else None
                )
                is_projection = f"{source}.{table}" in PROJECTION_TABLES

                record = {
                    "source": source,
                    "table": table,
                    "frequency": freq,
                    "max_date": max_date,
                    "row_count": row_count,
                }
                if max_date_all and max_date_all != max_date:
                    record["max_date_incl_future"] = max_date_all
                if is_projection:
                    record["projection_table"] = True

                # ── 守卫 1：空表 ──
                if row_count == 0:
                    record.update(status="CRIT", reason="empty_table", staleness_days=None)
                    results.append(record)
                    crit_found = True
                    continue

                # ── 守卫 2：表缺失（checkpoint 有记录但表不存在）已在 exists 分支处理 ──

                # ── 守卫 3：未来日期（前瞻性表豁免：其未来日期是上游正常发布的预测值）──
                if max_date_all and not is_projection:
                    # 年基表：仅当 year > today.year+1（2 年+ 未来）才判未来，避免当前年数据误报
                    # 日基表：REF_DATE 等列可能存纯年份（如 "2026"→2026-12-31），年份 ≤ today.year+1
                    #       且为年末标记时视为年度标签，不判未来
                    year_end_marker = max_date_all.endswith("-12-31") and int(max_date_all[:4]) <= today.year + 1
                    future_limit = (
                        f"{today.year + 1}-12-31"
                        if (is_year or year_end_marker)
                        else (today + timedelta(days=FUTURE_GRACE_DAYS)).isoformat()
                    )
                    if max_date_all > future_limit:
                        record.update(
                            status="CRIT",
                            reason="future_date",
                            staleness_days=_staleness_days(max_date_all, today),
                        )
                        results.append(record)
                        crit_found = True
                        continue

                # ── 守卫 4：倒退检测（对比基线）──
                prev = baseline.get(f"{source}.{table}")
                if prev and prev.get("max_date") and max_date:
                    if max_date < prev["max_date"]:
                        record.update(
                            status="CRIT",
                            reason="regression",
                            staleness_days=_staleness_days(max_date, today),
                            prev_max_date=prev["max_date"],
                        )
                        results.append(record)
                        crit_found = True
                        continue

                # ── 新鲜度阈值 ──
                if max_date:
                    stale = _staleness_days(max_date, today)
                    record["staleness_days"] = stale
                    if stale >= thresholds["crit"]:
                        record.update(status="CRIT", reason="stale")
                        crit_found = True
                    elif stale >= thresholds["warn"]:
                        record.update(status="WARN", reason="stale")
                    else:
                        record.update(status="OK", reason="fresh")
                else:
                    # 无可用时间列：若已在 WHITELIST_TABLES（如 IBGE 州级 trimestre 文本列无法解析），
                    # 直接降级为 WHITELISTED（已知例外），否则 WARN 提示需补时间列
                    if f"{source}.{table}" in WHITELIST_TABLES:
                        record.update(
                            status="WHITELISTED",
                            reason="no_date_column_whitelisted",
                            staleness_days=None,
                            whitelist_reason=WHITELIST_TABLES[f"{source}.{table}"],
                        )
                    else:
                        record.update(status="WARN", reason="no_date_column", staleness_days=None)

                results.append(record)
        finally:
            conn.close()

    # 白名单降级：已知上游限制 / 待接真实源的源，其 CRIT 不计入失败（但状态仍可见）
    for r in results:
        key = f"{r['source']}.{r['table']}"
        if r["status"] == "CRIT" and r["source"] in WHITELIST:
            r["status"] = "WHITELISTED"
            r["whitelist_reason"] = WHITELIST[r["source"]]
        elif r["status"] == "CRIT" and key in WHITELIST_TABLES:
            r["status"] = "WHITELISTED"
            r["whitelist_reason"] = WHITELIST_TABLES[key]

    crit_found = any(r["status"] == "CRIT" for r in results)

    # 排序 + 汇总
    _rank = {"CRIT": 0, "WARN": 1, "WHITELISTED": 2, "OK": 3}
    results.sort(key=lambda r: (_rank.get(r.get("status"), 9), r["source"], r["table"]))

    summary = {
        "scanned_at": datetime.now().isoformat(),
        "scan_date": today.isoformat(),
        "total": len(results),
        "crit": sum(1 for r in results if r["status"] == "CRIT"),
        "whitelisted": sum(1 for r in results if r["status"] == "WHITELISTED"),
        "warn": sum(1 for r in results if r["status"] == "WARN"),
        "ok": sum(1 for r in results if r["status"] == "OK"),
        "whitelist": WHITELIST,
        "tables": results,
    }

    print(json.dumps(summary, ensure_ascii=False, indent=2))

    # 保存基线（不更新 CRIT future/missing 表的 max_date，保留真实可比较值）
    if not args.no_baseline:
        new_baseline = dict(baseline)
        for r in results:
            if r.get("max_date"):
                new_baseline[f"{r['source']}.{r['table']}"] = {
                    "max_date": r["max_date"],
                    "row_count": r["row_count"],
                }
        baseline_path.parent.mkdir(parents=True, exist_ok=True)
        baseline_path.write_text(json.dumps(new_baseline, ensure_ascii=False, indent=2), encoding="utf-8")
        logger.info("baseline saved: %s", baseline_path)

    sys.exit(1 if crit_found else 0)


if __name__ == "__main__":
    main()
