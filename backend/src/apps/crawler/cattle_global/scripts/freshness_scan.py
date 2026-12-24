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
import calendar
import json
import logging
import re
import sqlite3
import sys
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from enum import Enum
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
# 例：IMF WEO 每年 4/10 月发布，含未来 2-3 年预测（如 2026-09 时点 LP/NGDPD 预测至 2028），
#     未来日期是正常预测而非脏数据。
# 处理：这类表豁免"未来日期守卫"（否则误判 CRIT），且新鲜度按"最晚已观测日期"计算。
PROJECTION_TABLES: set[str] = {
    "climate.wasde_data",
    "imf_weo.imf_weo",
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
    # NASA POWER 月频产品天然滞后约 9-12 个月（源自身声明 "available to 2025/12/31"，
    # 平台侧"最新"被钉在 2025-12，随真实时间推移陈进度单调增长直至 POWER 发布次年数据）。
    # 按年度窗口监控（crit=400≈13 个月），避免把正常的源滞后误报为 CRIT。
    "monthly_lag": {"warn": 250, "crit": 400},
    # FAOSTAT 外贸年频序列天然滞后约 2.5 年（批量 ZIP 最新完整年=2024，today 距其 ~974 天），
    # 类比 SECEX monthly_slow，用更宽的年度阈值（crit=1100≈3 年）避免把正常滞后误报为 CRIT。
    "annual_slow": {"warn": 700, "crit": 1100},
    # 新西兰周度屠宰（nz_weekly_slaughter）：上游 NZ Meat Board 在统计周结束后约 21 天发布，
    # freshness_scan 解析出的最晚 week-start 日期天然滞后约 28 天（库内已追平上游最新 w45/2025-2026）；
    # 标准 weekly(crit=18) 会把正常滞后误报 CRIT，故用更宽的 weekly_lag 阈值。
    "weekly_lag": {"warn": 35, "crit": 55},
}

# 白名单（数据收尾 #5）：已知上游限制 / 待接真实源的源。
# 扫描仍统计并写入基线（倒退检测仍然有效），但其 CRIT 降级为 WHITELISTED，不计入失败退出码。
# 原因须可追溯，源恢复后从本清单移除即可重新参与 CRIT。
WHITELIST: dict[str, str] = {
    "korea": "本土源（KREI）未接入真实 API，存量月度表已恢复至 2025-12，待接月更",
    "mexico": "本土源（SIAP/SENASICA）无程序化数据接口：SIAP nube（nube.agricultura.gob.mx）2026-09-04 探测无可下载数据文件（data_links=0）；权威源 INEGI『Sacrificio de Ganado en Rastros Municipales』需 BIE API token（免费但需注册）且无公开 CSV；SIACON NG 为 JS 查询系统。存量月度表已恢复至 2025-12，待接入 INEGI 后移除本白名单",
    "japan_estat": "配置 stats ID 均为 確報(確定報)年度表：production/slaughter 最新 R6(令和6年=2024) 已入库(max=2024-01)，price 到 2024-12；e-Stat 约滞后 1.5 年发布 確報→R7(2025) 尚未公开，重抓无法续到 2025+（已验证 2026-09-02 死代理绕过后 full_refresh，inserted=47876 但 max 未变）。trade/inventory 含 2025(独立 stats ID)。待 R7 確報发布或接入 速報(速報)表后移除本白名单。",
}


class WhitelistKind(str, Enum):
    STATIC = "static"  # 默认：静态，需人工移除
    DESIGN_EMPTY = "design_empty"  # 设计性空源（unavailable），永不自动过期
    UNREACHABLE = "unreachable"  # 上游整站不可达，需可达环境复核，不自动过期
    STALE_RECOVERABLE = "stale_recoverable"  # 上游滞后/停更，可自动过期（观测本地库 max date）


@dataclass
class WhitelistEntry:
    reason: str
    kind: WhitelistKind = WhitelistKind.STATIC
    stagnation_ceiling: str | None = None  # YYYY-MM-DD；observed > 此值即视为恢复（仅 STALE_RECOVERABLE）
    date_cols: tuple[str, str] | None = None  # 观测用列，如 ("year","month")；覆盖通用解析不到的场景
    probe: str | None = None  # 扩展点：方案 A 探针标识（本期未启用）


def _as_entry(key: str) -> WhitelistEntry:
    """WHITELIST_TABLES 取值 coerce：str→STATIC 条目，WhitelistEntry 原样返回。"""
    v = WHITELIST_TABLES[key]
    if isinstance(v, WhitelistEntry):
        return v
    return WhitelistEntry(reason=v, kind=WhitelistKind.STATIC)


# 表级白名单（2026-08-30 扩展）：已知不可用 / 上游滞后的具体表，CRIT 降级为 WHITELISTED，
# 不计入失败退出码，但状态仍可见、倒退检测仍生效（源恢复后从此清单移除即可重新参与 CRIT）。
WHITELIST_TABLES: dict[str, WhitelistEntry | str] = {
    # ── 跨源上游滞后（2026-08-30 复测 + 2026-09-04 复核）──
    # IPEA OData API（http://www.ipeadata.gov.br/api/odata4）真实可达，所有 10 个系列
    # 均返回 200；DB MAX（abate12=2026-03 / ifs12=2026-06 / deral12=2026-07）系上游
    # 官方发布滞后（区域/衍生序列常见 4-8 月滞后），非采集故障、非整站不可达。
    # 采集器已加 >120 天显式滞后告警；待上游下次发布自动续更后移除本白名单。
    "brazil.ipea_abate12_abpebo12": "IPEA ABATE12 系列；OData API 可达，DB MAX=2026-03 为上游官方发布滞后（区域序列常见 4-8 月），非采集故障",
    "brazil.ipea_abate12_abpebv12": "同上（ABATE12 系列；上游发布滞后，非采集故障）",
    "brazil.ipea_abate12_abpeno12": "同上（ABATE12 系列；上游发布滞后，非采集故障）",
    "brazil.ipea_abate12_abpeva12": "同上（ABATE12 系列；上游发布滞后，非采集故障）",
    "brazil.ipea_abate12_abqubo12": "同上（ABATE12 系列；上游发布滞后，非采集故障）",
    "brazil.ipea_abate12_abqubv12": "同上（ABATE12 系列；上游发布滞后，非采集故障）",
    "brazil.ipea_abate12_abquno12": "同上（ABATE12 系列；上游发布滞后，非采集故障）",
    "brazil.ipea_abate12_abquva12": "同上（ABATE12 系列；上游发布滞后，非采集故障）",
    "brazil.ipea_ifs12_beefb12": "IPEA IFS12_BEEFB12；OData API 可达，DB MAX=2026-06 为上游官方发布滞后（非采集故障）",
    "brazil.ipea_deral12_prbgo12": "IPEA DERAL12_PRBGO12；与 ABATE12/IFS12 同源（OData API 可达），DB MAX=2026-07 为上游官方发布滞后（非采集故障）",
    # ── 阿根廷 IPCVA（2026-09-06 实测校准）──
    # 真实采集验证（09-06 22:45 增量重抓）：Agrositio vista_precios.php?id=1/2 页面仍可解析
    # 1116 行，但自 2026-03 起无新月份发布（非 URL 失效、非我方故障）。此前"真实最新 31-oct-23 /
    # 2023-10 停更"判定失真（库内实有至 2026-03-10 的行）。09-06 已修复 pie 表头变音漂移
    # （Novillo_de_Exportacion vs Exportación → _clean_col_name 显式别名），pie 不再恒空。
    # 两者数据止于 2026-03，超 weekly 阈值 → 白名单降级（STATIC）；上游恢复发布需人工摘除。
    "argentina.ipcva_precios_gancho": "IPCVA 钩价上游止于 2026-03（页面仍可解析 1116 行、无新月份，非我方故障）",
    "argentina.ipcva_precios_pie": "IPCVA 活重饼价上游止于 2026-03（页面仍可解析、无新月份）；09-06 已修复表头变音漂移，可正常入库",
    # ── 前端引用表（2026-09-02 闭合监控盲区）──
    # MAGyP 跨国对比价表：原始 Excel（Precios_Mercosur_MENSUAL.xlsx / Precios_internacionales_MENSUAL.xlsx）
    # 已 404/删除，采集器 update_comparison_tables 为 no-op（ADR-002：MAGyP 命名空间只承载阿根廷官方数据，
    # 禁止跨源缝合），表冻结于 2025-12。非采集故障 → 白名单降级，恢复条件：上游恢复发布或解除冻结。
    "argentina.magyp_international_price": "MAGyP 国际对比价表按 ADR-002 冻结于 2025-12（原始 Excel 404，采集器 no-op），非采集故障",
    "argentina.magyp_mercosur_price": "MAGyP Mercosur 对比价表按 ADR-002 冻结于 2025-12（原始 Excel 404，采集器 no-op），非采集故障",
    # IPCVA 产量/均重表：上游 Agrositio 改版停更（Periodo/Período 止于 Sep-24=2024-09），
    # 与 ipcva_precios_gancho/pie 同源同停更；非采集故障 → 白名单降级
    "argentina.ipcva_production": "IPCVA 产量表上游自 2024-09 停更（Agrositio 改版），非采集故障",
    "argentina.ipcva_avg_weights": "IPCVA 均重表上游自 2024-09 停更（Agrositio 改版），与 ipcva_production 同源同期",
    # ── 监控盲区闭合（2026-09-06）：无日期列表，纳入扫描可见、不做新鲜度 CRIT ──
    "argentina.mag_entrada_provincia": "MAG 分省入场表：无 fecha 时间列（provincia/en_pie/muertos…），纯参考表，纳入扫描防缺失，不做新鲜度 CRIT",
    "argentina.ipcva_consumption": "IPCVA 消费量宽表（Año + 12 月列），无长格式日期列，纳入扫描防缺失，不做新鲜度 CRIT",
    # euro_pig_herds：Eurostat 猪存栏调查表，month 列全 NULL、freq 列为调查代码，无可用时间列。
    # 纳入扫描可见（防表缺失/清空），但无法做日期新鲜度 → no_date_column 降级。
    "europe.euro_pig_herds": "Eurostat 猪存栏调查表：month 列全 NULL、无可用时间列，字典/调查表无法做新鲜度，纳入扫描可见",
    # mla_saleyards：MLA saleyard 字典表（107 行），无时间列。纳入扫描可见（防表缺失），不做新鲜度。
    "mla.mla_saleyards": "MLA saleyard 字典表：无时间列，纯参考数据，纳入扫描可见",
    "grace.grace_tws": WhitelistEntry(
        reason=(
            "依赖本地 CSV（GRACE_CSV_URL 未配置），CSV 止于 2026-03-01；数据治理禁止合成/模拟兜底，无法自动刷新。"
            "2026-08-30 已修复下载短路逻辑：配置 GRACE_CSV_URL 后按 90 天新鲜度门控自动刷新本地 CSV"
        ),
        kind=WhitelistKind.STALE_RECOVERABLE,
        stagnation_ceiling="2026-03-01",
    ),
    "agridata.agridata_raw_milk_prices": WhitelistEntry(
        reason="Agridata 原奶价格周频，上游发布滞后约 1 个月（数据止于 2026-07-31），超 weekly 18d SLO",
        kind=WhitelistKind.STALE_RECOVERABLE,
        stagnation_ceiling="2026-07-31",
    ),
    # ── 加拿大 StatCan 农产品价格（2026-09-03 核实上游滞后）──
    # StatCan 表 32-10-0077-01 (Farm product prices) 月度发布，发布滞后约 2 个月：
    # June 2026 数据于 2026-08-10 发布，当前最新 REF_DATE=2026-06（全量重采已拉到全部可用数据），
    # 超 monthly 75d SLO 属正常发布节奏，非采集故障。
    # [自动过期] STALE_RECOVERABLE：StatCan 发布 2026-07+ 数据后，观测到 REF_DATE 突破
    # ceiling (2026-06-01) 即自动摘除、回归 CRIT 监控。
    "canada.farm_prices": WhitelistEntry(
        reason="StatCan 32-10-0077-01 农产品价格月度发布滞后约 2 个月（2026-06 数据 2026-08-10 发布），全量重采已确认上游最新=2026-06，非采集故障",
        kind=WhitelistKind.STALE_RECOVERABLE,
        stagnation_ceiling="2026-06-01",
    ),
    # ── 欧洲 Eurostat 序列停更（2026-08-31）：agr_r_milkpr 上游确认最新期=2024（无 2025/2026），
    #    非采集故障；消除 CRIT 误报，保留可见性与倒退检测。
    #    [自动过期] STALE_RECOVERABLE：上游恢复发布 2025+ 数据后，扫描观测到 year/month 突破 ceiling
    #    (2024-12-31) 即自动从白名单摘除、回归 CRIT 监控（写入账本，无需人工移除）。
    "europe.euro_milk_price": WhitelistEntry(
        reason="Eurostat agr_r_milkpr 序列自 2024 起停更（上游 API 确认最新期=2024，无 2025/2026），非采集故障",
        kind=WhitelistKind.STALE_RECOVERABLE,
        stagnation_ceiling="2024-12-31",
        date_cols=("year", "month"),
    ),
    # ── 巴拉圭出口（2026-09-04 SENACSA 接入后暴露）──
    # paraguay_slaughter 已由 SENACSA Google Sheets 真实数据推进至 2026-04（移除源级白名单，
    # 恢复 CRIT 监控）；paraguay_exports 为 UN Comtrade 年度数据（year 列 → date=YYYY-01-01），
    # Comtrade 年度数据约滞后 1 年发布（2026 年数据预计 2027 年才公开），最新完整年=2025 属正常，
    # 非采集故障。STALE_RECOVERABLE：Comtrade 发布 2026 年度数据后观测到 date 突破 ceiling 即自动摘除。
    "paraguay.paraguay_exports": WhitelistEntry(
        reason="paraguay_exports 为 UN Comtrade 年度数据（year→YYYY-01-01），Comtrade 年度发布滞后约 1 年，最新完整年=2025 属正常发布节奏，非采集故障",
        kind=WhitelistKind.STALE_RECOVERABLE,
        stagnation_ceiling="2025-01-01",
    ),
}

# WHITELIST_TABLES 取值统一 coerce 为 WhitelistEntry（旧纯字符串→STATIC），供运行时判定 kind。
WHITELIST_TABLE_ENTRIES: dict[str, WhitelistEntry] = {k: _as_entry(k) for k in WHITELIST_TABLES}

# 核心表清单：source → [(table, frequency), ...]
# frequency 取值对应 THRESHOLDS 键；表名以各源 DB 实际表为准（2026-08-27 盘点）。
CORE_TABLES: dict[str, list[tuple[str, str]]] = {
    # imf_weo 为年度粒度（year 列），WEO 4/10 月发布含未来 2-3 年预测；最新非未来年恒为上年
    # （2026-09 时点=2025，staleness≈277d 属正常结构），且已列入 PROJECTION_TABLES 豁免未来日期守卫。
    # 用 annual（warn380/crit400）避免把正常年度结构误报 CRIT（此前 semiannual crit=215 全年近半时间误报）。
    "imf_weo": [("imf_weo", "annual")],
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
        # IPCVA 活重饼价（id=1）与 gancho 同源同停更时点；2026-09-06 修复表头变音漂移后可正常入库
        # （此前 INSERT 静默失败致表恒空、且不在监控清单内 → 纳入扫描，防倒退）。
        ("ipcva_precios_pie", "weekly"),
        # ── 前端引用表闭合监控盲区（2026-09-02）──
        # MAG 集市价格日频（fecha 列精确到日）
        ("mag_precios_ruca", "daily"),
        ("mag_resumen_precios", "daily"),
        ("mag_entrada_consignatario", "daily"),
        # MAGyP 行业/国际/Mercosur 对比价：月度序列，天然滞后 → monthly_slow 避免误报。
        # 其中 magyp_international_price / magyp_mercosur_price 已按 ADR-002 冻结（原始 Excel 404，
        # 采集器 update_comparison_tables 为 no-op，表冻结于 2025-12），CRIT 由 WHITELIST_TABLES 降级。
        ("magyp_industry_indicators", "monthly_slow"),
        ("magyp_international_price", "monthly"),
        ("magyp_mercosur_price", "monthly"),
        # IPCVA 产量/均重：上游 Agrositio 改版停更（生产/均重止于 2024-09），
        # 非采集故障；置白名单降级，同时纳入扫描可见（与 ipcva_precios_gancho/pie 同源同停更）。
        ("ipcva_production", "monthly"),
        ("ipcva_avg_weights", "monthly"),
        # ── 监控盲区闭合（2026-09-06）：前端引用但此前未纳入扫描的阿根廷表 ──
        ("magyp_monthly_summary", "monthly_slow"),
        ("mag_totales_cabezas", "daily"),
        ("mag_igmag", "daily"),
        ("mag_arrendamientos", "daily"),
        ("mag_novillitos_401", "daily"),
        # 以下两表无可用日期列 → 纳入扫描可见，CRIT 由 WHITELIST_TABLES 降级（no_date_column）
        ("mag_entrada_provincia", "monthly"),
        ("ipcva_consumption", "annual"),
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
        # IBGE 1088 牛生皮收购量（Pesquisa Trimestral do Couro）：与 1092/1093 同源同节奏，
        # 季度序列、period_norm=季度末月，最新 Q1 2026=2026-03（2026-09-05 首次回填 218 行）
        ("ibge_cattle_hides", "quarterly"),
        # ── IPEA 序列（2026-08-31 闭合监控盲区 #52，2026-09-04 复核口径）──
        # IPEA OData v4 API（ipeadata.gov.br/api/odata4）实际可达（2026-09-04 复测 HTTP 200），
        # 非「整站不可达」。DB MAX（abate12=2026-03 / ifs12=2026-06 / deral12=2026-07）系上游
        # 官方发布滞后（区域/衍生序列常见 4-8 月滞后），采集器已加 >120 天显式滞后告警。
        # 已列入 WHITELIST_TABLES（无日期列→no_date_column_whitelisted）。此前不在 CORE_TABLES，
        # 既不扫描也不显形=盲区；现纳入使其可见，待上游下次发布续更后从 WHITELIST_TABLES 注销即可。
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
        # NASS / ERS 为 USDA 年度/季度报告，发布滞后约数月到 1 年（最新 2025 市场年），
        # 误标月/周频会虚增滞后 → 统一改 annual_slow（crit=1100≈3 年）避免误报 CRIT
        ("nass_cattle_inventory", "annual_slow"),
        ("nass_cold_storage", "annual_slow"),
        ("cftc_cot", "weekly"),
        ("ers_feed_grains", "annual_slow"),
        ("ers_livestock_outlook", "annual_slow"),
        ("nass_pasture_condition", "weekly"),
        ("fas_gats_beef_trade", "annual"),
        ("us_drought_monitor", "weekly"),
        # exchange_rate 是年度平均汇率表（year INTEGER PRIMARY KEY，由 market_prices.db
        # 的日度 USD/CNY 按年聚合得年均值），语义为年度而非日频；最新完整年=2025。
        # 此前误标 daily（crit=10）把 244 天误报 CRIT → 改 annual（warn380/crit400）
        ("exchange_rate", "annual"),
        # ── 前端引用表闭合监控盲区（2026-09-02）──
        # NASS 普查/普查参考序列（nass_cattle_data 42 万行 / nass_cattle_on_feed 32 行 /
        # usda_dairy_annual 611 行）均为年基（year 列），发布滞后约数月到 1 年 → annual_slow。
        ("nass_cattle_data", "annual_slow"),
        ("nass_cattle_on_feed", "annual_slow"),
        ("usda_dairy_annual", "annual_slow"),
        # NASS 作物进展为周度（week_ending 列精确到周）→ weekly
        ("nass_crop_progress", "weekly"),
    ],
    "australia": [
        # ABS LSTOCK_SLAUGHT / LSTOCK_MEAT / ITPI_EXP 均为季度序列（period_norm 最新 2026-Q2→2026-06）；
        # 此前误标 monthly（crit=75）导致 92 天即报 CRIT，实为季度正常滞后 → 改 quarterly（crit=200）
        ("aus_slaughter_v2", "quarterly"),
        ("aus_meat_prod_v2", "quarterly"),
        ("aus_export_price_idx", "quarterly"),
    ],
    "canada": [
        ("canada_federal_slaughter_monthly", "monthly"),
        ("canada_federal_slaughter_weekly", "weekly"),
        ("cattle_inventory", "annual"),
        ("cattle_supply_disp", "annual"),
        ("livestock_value_head", "annual"),
        ("farm_prices", "monthly"),
    ],
    "europe": [
        # Agridata 牛肉价格为**周频**序列（上游返回 weekNumber，begin_date 为每周一、
        # end_date 为每周日；库内 5/18→8/17 每周连续无缺口），且欧盟发布滞后约 1 周
        # （实测 week 34 end=08-23 的数据 08-29 才可被采）。
        # 此前误标 daily（crit=10）把正常周频滞后误报为 CRIT（2026-09-02 触发）→ 改 weekly（warn10/crit18）。
        ("agridata_beef_prices", "weekly"),
        # 以下三表实际为年粒度（time/period/year 列仅含年份：euro_milk_price 2024、euro_slaughter 2025、
        # comext_beef_trade 2025）；采集器虽声明 monthly:15，但上游发布为年度，误标月度会虚增滞后 → 改 annual
        ("euro_milk_price", "annual"),
        ("euro_meat_prod", "annual"),
        ("comext_beef_trade", "annual"),
        ("euro_slaughter", "annual"),
        # ── 前端引用表闭合监控盲区（2026-09-02）──
        # Eurostat 年基序列：euro_fatprot/euro_crop_price 最新年=2024（上游年度发布滞后约 1-2 年）
        # → annual_slow（crit=1100≈3 年）避免误报；euro_milk/euro_price_idx 最新年=2025 → annual。
        ("euro_fatprot", "annual_slow"),
        ("euro_milk", "annual"),
        ("euro_crop_price", "annual_slow"),
        ("euro_price_idx", "annual"),
        # euro_pig_herds：无可用时间列（month 列全 NULL、freq 列是调查代码），字典/调查表；
        # CRIT 由 WHITELIST_TABLES 降级（no_date_column），纳入扫描可见但不误报
        ("euro_pig_herds", "monthly"),
    ],
    "new_zealand": [
        # 新西兰存栏为年度公报（每年 6 月 30 日），发布滞后约 1 年（最新 2025-06-30），
        # 误标 annual(crit=400) 会把 428 天误报 CRIT → 改 annual_slow（crit=1100）
        ("nz_livestock", "annual_slow"),
        # nz_weekly_slaughter：NZ Meat Board 周度发布，天然滞后约 28 天（week-start 日期口径），
        # 用 weekly_lag(warn35/crit55) 避免把正常滞后误报 CRIT（2026-09-02）。
        ("nz_weekly_slaughter", "weekly_lag"),
    ],
    "uruguay": [
        # ── 月度活跃表（INAC 面板 + Power BI 通道，应随上游月更）──
        ("inac_faena_bovinos_mensual", "monthly"),
        ("inac_faena_especie", "monthly"),
        ("inac_faena_establecimiento", "monthly"),
        ("inac_faena_establecimiento_mes", "monthly"),
        ("inac_faena_peso_categoria", "monthly"),
        ("inac_faena_peso_especie", "monthly"),
        ("inac_exportacion_destino", "monthly"),
        ("inac_exportacion_exportador", "monthly"),
        ("inac_exportacion_producto", "monthly"),
        ("inac_exportacion_evolucion", "monthly"),
        ("inac_precios", "monthly"),
        # ── 年度活跃表（INAC 年度分部门屠宰 xlsx，由 _load_annual_faena_rows 重接更新）──
        # 2026-09 重接后随上游年更，纳入新鲜度监控（annual warn380/crit400）。
        ("inac_annual_slaughter_faenaxdpto_1991_al_2000", "annual"),
        ("inac_annual_slaughter_faenaxdpto_2001", "annual"),
        ("inac_annual_slaughter_faenaxdpto_2002_en_adelante", "annual"),
        # ine_ipc：INE 官方 CPI（Base Oct 2022=100），2026-08-30 接入替代退役的 precios_publico 单源；
        # 月频直连 xlsx，由 fetch_uruguay 第 4 步驱动。纳入监控以闭环原 5 表监控盲区（避免未来停更无感知）。
        ("ine_ipc", "monthly"),
        # Power BI 新接入表（2026-08-30）
        # inac_rhe_bovinos 为**周度**序列（表含 week 列，date 间隔实测 7 天），
        # 此前按 monthly 监控口径过宽（漏 1 期不告警）→ 改 weekly（warn10/crit18），
        # 与 test_data_integrity.FREQ_OVERRIDES 同步（2026-09-02）。
        # inac_rhe_ovinos 仅有 year/month 列（月频），保持 monthly。
        ("inac_rhe_bovinos", "weekly"),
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
        # ── Power BI 新接入表 ──
        # inac_exportacion_mercados：原 xlsx 面板（getmercados 返空体）停发，
        # 2026-09-04 改由 Power BI 通道 _fetch_powerbi_expo_mercados 采集（YTD 累计口径），
        # 移除 unavailable 配置与表级白名单后恢复正常参与新鲜度监控。
        ("inac_exportacion_mercados", "monthly"),
        # ── 故意不监控（2026-08-30 盘点）：字典/元数据表不参与新鲜度 ──
        # inac_weekly_dressing_grafico（配置已删）/ inac_precios_meta / faena legacy
        # inac_faena_edad（2026-09-08 停写：前端已弃用、改读 inac_faena_bovinos_mensual，DB 历史行保留）
        # （注：inac_annual_* 已于 2026-09 重接更新，移出本清单并纳入上方 annual 监控）
    ],
    "climate": [
        ("grain_futures", "daily"),
        ("pasture_weather_daily", "daily"),
        ("pasture_weather_125", "daily"),
        # ONI 为 NOAA 月度指数，源发布滞后约数月（最新 2025-12，随真实时间推移陈进度单调增长），
        # 类比 pasture_soil_moisture 用月度滞后窗口避免误报 CRIT
        ("oni", "monthly_lag"),
        ("soi", "monthly"),
        # grace_tws 不在此重复监控：已在下方独立的 "grace" 源中监控并白名单降级
        # （避免 climate.grace_tws 匹配不到 WHITELIST_TABLES 的 "grace.grace_tws" 键而误报 CRIT）
        ("wasde_data", "monthly"),
        ("wb_pink_sheet", "monthly"),
        # pasture_spei 为月频产品（最新 2026-08，约 1 个月发布滞后）；此前误标 weekly 虚增滞后
        ("pasture_spei", "monthly"),
        # pasture_soil_moisture 为 NASA POWER 月频产品，源天然滞后约 9-12 个月
        # （2026-09 实测源最新=2025/12/31，422 回退已处理），改 monthly_lag 避免误报 CRIT
        ("pasture_soil_moisture", "monthly_lag"),
        # ── 前端引用表闭合监控盲区（2026-09-02）──
        # NOAA/NASA 气候指数表（year/month/day 分列，月频为主；nino_weekly 周频、soi_daily 日频）。
        # 均为月粒度存储（_detect_date_column 取 year+month 构造月末），用 monthly/weekly 阈值避免误报。
        ("nino_sst", "monthly"),
        ("nino_weekly", "weekly"),
        ("pdo", "monthly"),
        ("mei", "monthly"),
        ("mjo_rmm", "monthly"),
        ("mjo_vp200", "monthly"),
        # nasa_gistemp 为年基（year 列 + 12 月列），年度发布 → annual
        ("nasa_gistemp", "annual"),
        ("soi_daily", "monthly"),
    ],
    "comtrade": [
        ("comtrade_trade", "annual"),
        # 前端引用表：按 partner 维度贸易（74k 行，年基 year 列）→ annual，避免误报
        ("comtrade_trade_by_partner", "annual"),
    ],
    "fao": [
        ("fao_prices", "annual"),
        # FAOSTAT 外贸年频序列天然滞后约 2.5 年（最新完整年=2024），改 annual_slow 避免误报 CRIT
        ("faostat_trade", "annual_slow"),
    ],
    "mla": [
        ("mla_report10_nlrs_slaughter", "weekly"),
        # mla_report3_slaughter_prod（屠宰与产量）：库内日期为季度末（2026-06-01/2026-03-01…），
        # 上游 API 最新即 2026-06-01（2026-09-04 探测确认），为季度节奏；此前误标 weekly 虚增滞后。
        # 改 quarterly（warn120/crit200）后 staleness=95 属正常发布节奏。
        ("mla_report3_slaughter_prod", "quarterly"),
        ("mla_report5_indicators_by_indicator", "weekly"),
        # ── 前端引用表闭合监控盲区（2026-09-02）──
        # mla_report6（1.31M 行大表，calendar_date 列）为周度指标，纳入扫描可见。
        ("mla_report6_indicators_by_saleyard", "weekly"),
        # mla_saleyards：saleyard 字典表（107 行，无时间列）→ 纳入扫描可见，CRIT 由 WHITELIST_TABLES 降级
        ("mla_saleyards", "monthly"),
    ],
    "korea": [
        # 2026-08-27 政策收紧：fao.db 中 FAOSTAT QCL 替代表已删除，4 国数据只来自本土源。
        # korea_hanwoo 已列入 A3「4 国滞留表清理」DROP（任务 #19），表已不存在，
        # 故不加入 CORE_TABLES（避免 MISSING/CRIT 误报）；仅保留 korea_imports 监控。
        ("korea_imports", "country4"),
    ],
    "mexico": [
        ("mexico_slaughter", "country4"),
        ("mexico_exports", "country4"),
    ],
    "paraguay": [
        # 2026-09-04 SENACSA Google Sheets 接入后：paraguay_slaughter 真实数据推进至 2026-04
        # （SENACSA 上游最新发布期，staleness≈156d → WARN，属上游滞后非故障），已移除源级白名单。
        # paraguay_exports 为 Comtrade 年度数据（最新完整年=2025），CRIT 由 WHITELIST_TABLES 降级。
        ("paraguay_slaughter", "country4"),
        ("paraguay_exports", "country4"),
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
    # WASDE/PSD 供需为年度发布（最新完整市场年=2025，滞后约 1 年），改 annual_slow 避免误报 CRIT
    "fas_psd": [("psd_raw", "annual_slow")],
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
        # ── 前端引用表闭合监控盲区（2026-09-02）──
        # Agridata 谷物/乳品价格周频（begin_date/end_date 列，end_date 为每周日，最新 2026-08-23）
        # → weekly 阈值（warn10/crit18），与 agridata_beef_prices 同频
        ("agridata_cereal_prices", "weekly"),
        ("agridata_dairy_prices", "weekly"),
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
    "end_dt",
)
PERIOD_NORM_COLUMN = "period_norm"
TEXT_PERIOD_COLUMNS = ("period", "periodo", "período")
# 季度文本列（如 IBGE 州级屠宰的 trimestre="1º trimestre 2026"），可解析为季度末日期。
TRIMESTRE_COLUMNS = ("trimestre",)
YEAR_COLUMNS = ("year", "año", "ano", "market_year")
MONTH_COLUMNS = ("month", "mes", "mês")
# 生产年度 + 年度内周序（新西兰 nz_weekly_slaughter：season="2025-2026" + week="28"）。
# 无标准日期列，需按领域规则推算，否则该表长期 no_date_column（监控盲区）。
SEASON_COLUMNS = ("season",)
WEEK_COLUMNS = ("week", "week_no", "week_num", "week_number")
# season 值必须形如 "YYYY-YYYY" 才走年度+周序解析，避免误吃其他源的 season 语义列。
_SEASON_PATTERN = re.compile(r"^(\d{4})-(\d{4})$")
# 季度文本（IBGE 州级屠宰 trimestre 列）："1º trimestre 2026" / "2° Trimestre 2025"。
# 兼容 º(序数指示符)/°(度号)/o(字母) 三种季度后缀写法。
_TRIMESTRE_PATTERN = re.compile(r"(\d{1,2})\s*[º°o]\s*trimestre\s+(\d{4})", re.IGNORECASE)
_QUARTER_END: dict[int, str] = {1: "03-31", 2: "06-30", 3: "09-30", 4: "12-31"}
# 新西兰屠宰年度自 10 月 1 日起（week 1 = 10 月第一周），与
# market_insight/.../cattle_feature_bridge.py::_parse_season_week 同口径，须同步修改。
NZ_SEASON_START_MONTH = 10
NZ_SEASON_START_DAY = 1


def _find_week_column(col_lower: dict[str, str]) -> str | None:
    """在列名小写映射中查找周序列，返回原始列名；无则 None。"""
    for c in WEEK_COLUMNS:
        if c.lower() in col_lower:
            return col_lower[c.lower()]
    return None


def _parse_season_week(season: str, week: str) -> str | None:
    """season("2025-2026") + week("28") → 该周起始日 YYYY-MM-DD；无法解析返回 None。

    口径：新西兰屠宰年度自起始年 10 月 1 日起，week 1 = 10 月第一周，
    第 N 周起始日 = 起始年-10-01 + (N-1)*7 天。与
    market_insight/.../cattle_feature_bridge.py::_parse_season_week 一致。

    严格要求 season 形如 "YYYY-YYYY"、week 为 1..53 的整数，
    避免误吃其他源的 season 语义列或空占位行（源含 season='' 的空行）。
    """
    m = _SEASON_PATTERN.match(str(season).strip())
    if not m:
        return None
    try:
        week_int = int(float(str(week).strip()))
    except (ValueError, TypeError):
        return None
    if not (1 <= week_int <= 53):
        return None
    start_year = int(m.group(1))
    try:
        start = date(start_year, NZ_SEASON_START_MONTH, NZ_SEASON_START_DAY)
    except ValueError:
        return None
    return (start + timedelta(days=(week_int - 1) * 7)).isoformat()


def _detect_date_column(conn: sqlite3.Connection, table: str) -> tuple[str | None, bool]:
    """返回 (日期列名或 None, 是否为年基)。

    优先级：日级精确列 > period_norm(月级兜底) > 纯月份列(无年份列时) >
    生产年度+周序(season+week) > 文本周期列 > 年份列。
    日级列优先于 period_norm 可避免月级归一化列压制真实日级列（日期归一化守卫修复）。

    纯月份列（"month"/"mes"，值如 "2026-08"）仅在没有年份列时作为月级日期列使用；
    若同时存在年份列（含西语 ano），优先用年份列（is_year 分支会配套月份列取最细粒度）。
    年份列若实际存文本日期（如 "As at June 30 2025"），仍返回 is_year=True，
    由 _parse_max_date 在解析不出年份时 fallthrough 到文本解析。

    season+week 双列（如 season="2025-2026" + week="28"）返回 season 列，
    由 _parse_max_date 的 season_week 分支按生产年度推算周日期。
    """
    cols = [r[1] for r in conn.execute(f"PRAGMA table_info({table})").fetchall()]
    col_lower = {c.lower(): c for c in cols}
    for c in DAY_COLUMNS:
        if c.lower() in col_lower:
            return col_lower[c.lower()], False
    if PERIOD_NORM_COLUMN.lower() in col_lower:
        return col_lower[PERIOD_NORM_COLUMN.lower()], False
    has_year = any(y.lower() in col_lower for y in YEAR_COLUMNS)
    if not has_year:
        for c in MONTH_COLUMNS:
            if c.lower() in col_lower:
                return col_lower[c.lower()], False
    # 生产年度 + 周序：两列必须同时存在才有意义（单独的 season 无法定位到周）
    if _find_week_column(col_lower) is not None:
        for c in SEASON_COLUMNS:
            if c.lower() in col_lower:
                return col_lower[c.lower()], False
    for c in TEXT_PERIOD_COLUMNS:
        if c.lower() in col_lower:
            return col_lower[c.lower()], False
    for c in TRIMESTRE_COLUMNS:
        if c.lower() in col_lower:
            return col_lower[c.lower()], False
    for c in YEAR_COLUMNS:
        if c.lower() in col_lower:
            return col_lower[c.lower()], True
    return None, False


def _parse_single_date(s: str) -> str | None:
    """将单个日期字符串归一为 YYYY-MM-DD；无法识别返回 None。

    支持：ISO 日/月、纯年份、MMM-YY / DD-MMM-YY、以及文本月份
    （"Jul 24, 2026"、"As at June 30 2025"、"June 30, 2025"、"30 June 2025"）。
    """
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
    month_map = {
        "jan": "01",
        "january": "01",
        "feb": "02",
        "february": "02",
        "mar": "03",
        "march": "03",
        "apr": "04",
        "april": "04",
        "may": "05",
        "jun": "06",
        "june": "06",
        "jul": "07",
        "july": "07",
        "aug": "08",
        "august": "08",
        "sep": "09",
        "sept": "09",
        "september": "09",
        "oct": "10",
        "october": "10",
        "nov": "11",
        "november": "11",
        "dec": "12",
        "december": "12",
    }
    # MMM-YY / MMM-YYYY（如 Jun-26、Jun-2026）→ 月初
    m = re.match(r"([A-Za-z]{3})-(\d{2}|\d{4})", s)
    if m and m.group(1).lower() in month_map:
        mmm = m.group(1).lower()
        yy = m.group(2)
        year = f"20{yy}" if len(yy) == 2 and int(yy) < 70 else (f"19{yy}" if len(yy) == 2 else yy)
        return f"{year}-{month_map[mmm]}-01"
    # DD-MMM-YY / DD-MMM-YYYY（如 31-oct-23、30-Aug-25）
    m2 = re.match(r"(\d{1,2})-([A-Za-z]{3})-(\d{2}|\d{4})", s)
    if m2 and m2.group(2).lower() in month_map:
        day = m2.group(1).zfill(2)
        mmm = m2.group(2).lower()
        yy = m2.group(3)
        year = f"20{yy}" if len(yy) == 2 and int(yy) < 70 else (f"19{yy}" if len(yy) == 2 else yy)
        return f"{year}-{month_map[mmm]}-{day}"
    # 文本月份（月日前置）："Month DD, YYYY" / "Month DD YYYY" / "As at June 30 2025"
    s_clean = re.sub(r"^(as at|as of)\s+", "", s, flags=re.I).strip()
    m3 = re.match(r"([A-Za-z]{3,9})\s+(\d{1,2}),?\s+(\d{4})", s_clean)
    if m3 and m3.group(1).lower() in month_map:
        return f"{m3.group(3)}-{month_map[m3.group(1).lower()]}-{int(m3.group(2)):02d}"
    # 文本月份（日后置）："30 June 2025"
    m4 = re.match(r"(\d{1,2})\s+([A-Za-z]{3,9}),?\s+(\d{4})", s_clean)
    if m4 and m4.group(2).lower() in month_map:
        return f"{m4.group(3)}-{month_map[m4.group(2).lower()]}-{int(m4.group(1)):02d}"
    # 季度文本："1º trimestre 2026" / "2° Trimestre 2025" → 季度末日期
    mq = _TRIMESTRE_PATTERN.search(s)
    if mq:
        end = _QUARTER_END.get(int(mq.group(1)))
        if end:
            return f"{mq.group(2)}-{end}"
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
    # ── season + week 分支：col 为 season 列且表内存在周序列时，按生产年度推算周日期 ──
    # 放在最前：该场景无标准日期列，若落到通用文本解析会全部 None（no_date_column 盲区）。
    if col.lower() in {c.lower() for c in SEASON_COLUMNS}:
        try:
            all_cols = [r[1] for r in conn.execute(f"PRAGMA table_info({table})").fetchall()]
        except sqlite3.Error:
            all_cols = []
        week_col = _find_week_column({c.lower(): c for c in all_cols})
        if week_col:
            try:
                pairs_sw = conn.execute(f'SELECT DISTINCT "{col}", "{week_col}" FROM "{table}"').fetchall()
            except sqlite3.Error:
                pairs_sw = []
            best_sw: str | None = None
            for season_v, week_v in pairs_sw:
                if season_v is None or week_v is None:
                    continue
                d = _parse_season_week(str(season_v), str(week_v))
                if not d:
                    continue
                if not_after and d > not_after:
                    continue
                if best_sw is None or d > best_sw:
                    best_sw = d
            if best_sw is not None:
                return best_sw
            # 全部解析失败 → 落到下方通用解析（保持向后兼容，不吞掉其他 season 语义）

    try:
        rows = conn.execute(f'SELECT DISTINCT "{col}" FROM "{table}"').fetchall()
    except sqlite3.Error:
        return None
    if not rows:
        return None

    best: str | None = None
    if is_year:
        # 年基：收集 (年, 月) 对，构造月末日期；支持西语月份列(mes)；
        # 若 not_after 过滤后最大年被排除，回退到 ≤not_after 的最近年；
        # 若年份列值实为文本日期（解析不出年份），fallthrough 到非年基文本解析。
        month_cols = {r[1] for r in conn.execute(f"PRAGMA table_info({table})").fetchall()}
        month_col = None
        for cand in ("month", "mes", "mês"):
            if cand in month_cols:
                month_col = cand
                break
        pairs: list[tuple[int, int]] = []
        for (v,) in rows:
            if v is None:
                continue
            sv = str(v).strip()
            if sv.replace(".", "", 1).isdigit():
                y = int(float(sv))
                if month_col:
                    # 收集该年份下的**所有**月份，而非仅 MAX(month)。
                    # 源常含未来月占位行（如 2026-12 在 2026-09 时点为 0 值）：
                    # 若只取 MAX(month)=12，该年构造的年末日期会被 not_after 排除，
                    # 整年丢失并回退到上一年度，掩盖 2026-01..08 的真实观测月
                    # （INAC inac_faena_* 六表即因此被误判"停在 2025-12"）。
                    try:
                        for (mv,) in conn.execute(
                            f'SELECT DISTINCT "{month_col}" FROM "{table}" WHERE "{col}" = ?', (str(v),)
                        ).fetchall():
                            if mv is None:
                                continue
                            try:
                                pairs.append((y, int(float(str(mv)))))
                            except (ValueError, TypeError):
                                continue
                        continue
                    except sqlite3.Error:
                        pass
                pairs.append((y, 12))
        if pairs:
            best_year = None
            for y, m in pairs:
                if not (1 <= m <= 12):
                    continue
                last = calendar.monthrange(y, m)[1]
                d = f"{y:04d}-{m:02d}-{last:02d}"
                if not_after and d > not_after:
                    continue
                if best_year is None or d > best_year:
                    best_year = d
            return best_year
        # pairs 为空（year 列存文本日期）→ 落到下方非年基解析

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


def _observed_from_cols(conn: sqlite3.Connection, table: str, year_col: str, month_col: str) -> str | None:
    """按 year/month 两列推导最新观测日期（YYYY-MM-01）。用于通用日期解析不到的表（如 period='2024M12'）。

    month=0 视为 12 月（部分年度行未填月份）。返回 None 表示无法推导（观测失败→保守保留白名单）。
    """
    sql = (
        f'SELECT "{year_col}", COALESCE(NULLIF("{month_col}",0),12) '
        f'FROM "{table}" WHERE "{year_col}" > 0 '
        f'ORDER BY "{year_col}" DESC, '
        f'CASE WHEN "{month_col}" = 0 THEN -1 ELSE CAST("{month_col}" AS INTEGER) END DESC LIMIT 1'
    )
    try:
        row = conn.execute(sql).fetchone()
        if not row or row[0] is None:
            return None
        return f"{int(row[0]):04d}-{int(row[1]):02d}-01"
    except Exception:  # noqa: BLE001  列含非数值/表结构异常 → 观测失败，保守保留白名单（fail-safe）
        return None


def _evaluate_auto_expire(record: dict, entry: WhitelistEntry) -> tuple[bool, str | None]:
    """判断 STALE_RECOVERABLE 条目是否应自动过期（上游恢复）。

    observed = record["max_date"]（已含 date_cols 补算结果）。observed 为 None 或 <= ceiling → 保守保留。
    """
    observed = record.get("max_date")
    if observed is None or entry.stagnation_ceiling is None:
        return False, observed
    return (observed > entry.stagnation_ceiling), observed


def _load_ledger(path: Path) -> dict:
    if path.exists():
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            if isinstance(data, dict) and "auto_expired" in data:
                return data
        except Exception:  # noqa: BLE001
            logger.warning("whitelist ledger parse failed, treating as empty: %s", path)
    return {"version": 1, "auto_expired": []}


def _save_ledger(path: Path, ledger: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(ledger, ensure_ascii=False, indent=2), encoding="utf-8")
    tmp.replace(path)  # 原子替换，避免并发写损坏


def _ledger_record(ledger: dict, key: str, entry: WhitelistEntry, observed: str | None, today: date) -> None:
    """幂等写入自动过期账本（同 key 不重复）。"""
    for e in ledger["auto_expired"]:
        if e["key"] == key:
            return
    ledger["auto_expired"].append(
        {
            "key": key,
            "kind": entry.kind.value,
            "original_reason": entry.reason,
            "stagnation_ceiling": entry.stagnation_ceiling,
            "observed_max_date": observed,
            "expired_at": datetime.now().isoformat(timespec="seconds"),
            "scan_date": today.isoformat(),
        }
    )


def _effective_whitelist_keys(ledger: dict) -> set[str]:
    """返回剔除已自动过期条目的生效白名单 key 集合。"""
    expired = {e["key"] for e in ledger.get("auto_expired", [])}
    return {k for k in WHITELIST_TABLES if k not in expired}


def main() -> None:
    parser = argparse.ArgumentParser(description="Cattle Global freshness scan (read-only)")
    parser.add_argument("--baseline", default=str(DEFAULT_BASELINE), help="baseline JSON path")
    parser.add_argument("--no-baseline", action="store_true", help="不保存基线")
    parser.add_argument("--today", default=None, help="指定扫描日期 YYYY-MM-DD（测试用）")
    parser.add_argument(
        "--restore-whitelist",
        default=None,
        metavar="SOURCE.TABLE",
        help="从自动过期账本移除指定表（恢复白名单），如 europe.euro_milk_price",
    )
    args = parser.parse_args()

    today = datetime.strptime(args.today, "%Y-%m-%d").date() if args.today else date.today()
    baseline_path = Path(args.baseline)

    # 账本：记录已自动过期的白名单条目（运行时移除，不回改写 .py 源码）
    ledger_path = DATA_DIR / "_whitelist_auto_expired.json"
    ledger = _load_ledger(ledger_path)

    # 手动回滚：从账本移除指定 key，恢复白名单
    if args.restore_whitelist:
        target = args.restore_whitelist
        before = len(ledger["auto_expired"])
        ledger["auto_expired"] = [e for e in ledger["auto_expired"] if e["key"] != target]
        if len(ledger["auto_expired"]) != before:
            _save_ledger(ledger_path, ledger)
            print(f"restored whitelist entry (re-added to WHITELISTED): {target}")
        else:
            print(f"not found in auto-expired ledger: {target}")
        sys.exit(0)

    effective_whitelist_keys = _effective_whitelist_keys(ledger)
    baseline = _load_baseline(baseline_path)
    auto_expired_this_run: list[str] = []

    # 加载 DB_PATHS
    from backend.src.shared.core.config import settings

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

                row = conn.execute(f'SELECT COUNT(*) FROM "{table}"').fetchone()
                row_count = int(row[0]) if row and row[0] is not None else 0
                date_col, is_year = _detect_date_column(conn, table)
                # 原始 MAX（含未来日期）：喂给"未来日期守卫"，用于抓解析器把日期写坏
                max_date_all = _parse_max_date(conn, table, date_col, is_year) if date_col else None
                # 观测口径 MAX（排除未来）：用于新鲜度——预测值不是已观测数据，不该算新鲜
                max_date = (
                    _parse_max_date(conn, table, date_col, is_year, not_after=today.isoformat()) if date_col else None
                )
                # ── 白名单自动过期：STALE_RECOVERABLE 且无解析日期列时，用显式列（year/month）补算 max_date ──
                _key = f"{source}.{table}"
                _entry = WHITELIST_TABLE_ENTRIES.get(_key)
                if (
                    _entry is not None
                    and _entry.kind == WhitelistKind.STALE_RECOVERABLE
                    and max_date is None
                    and _entry.date_cols
                ):
                    _obs = _observed_from_cols(conn, table, _entry.date_cols[0], _entry.date_cols[1])
                    if _obs is not None:
                        max_date = _obs
                        max_date_all = _obs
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
                    # 无可用时间列：若已在生效白名单（如 IBGE 州级 trimestre 文本列无法解析），
                    # 直接降级为 WHITELISTED（已知例外），否则 WARN 提示需补时间列
                    _key = f"{source}.{table}"
                    if _key in effective_whitelist_keys:
                        _e = WHITELIST_TABLE_ENTRIES[_key]
                        record.update(
                            status="WHITELISTED",
                            reason="no_date_column_whitelisted",
                            staleness_days=None,
                            whitelist_reason=_e.reason,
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
        elif r["status"] == "CRIT" and key in effective_whitelist_keys:
            _e = WHITELIST_TABLE_ENTRIES[key]
            if _e.kind == WhitelistKind.STALE_RECOVERABLE:
                _expired, _observed = _evaluate_auto_expire(r, _e)
                if _expired:
                    # 上游已恢复：不降级，回归正常监控（保留 CRIT/WARN/OK），并写入自动过期账本
                    _ledger_record(ledger, key, _e, _observed, today)
                    auto_expired_this_run.append(key)
                    continue
            r["status"] = "WHITELISTED"
            r["whitelist_reason"] = _e.reason

    # 持久化本运行自动过期记录（账本，不回改写 .py）
    if auto_expired_this_run:
        _save_ledger(ledger_path, ledger)
        logger.warning("auto-expired whitelist entries (returned to CRIT monitoring): %s", auto_expired_this_run)

    # known_issues 标注：把 CRIT/WARN 里的已知断点标出来，方便区分"新问题 vs 旧问题"
    # 不降级 status，只附加 known_issue 字段；同时统计 "NEW" 断点数（需要立即排查的）
    new_break_count = 0
    known_break_count = 0
    try:
        from backend.src.apps.crawler.cattle_global.infrastructure.known_issues import (
            classify_scan_table,
        )

        for r in results:
            label = classify_scan_table(r["source"], r["table"], r["status"])
            r["known_issue"] = label  # 'KNOWN' | 'NEW' | 'OK'
            if label == "KNOWN":
                known_break_count += 1
            elif label == "NEW":
                new_break_count += 1
    except Exception:  # noqa: BLE001 — known_issues 挂了不影响扫描
        pass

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
        "auto_expired_whitelist": auto_expired_this_run,
        "warn": sum(1 for r in results if r["status"] == "WARN"),
        "ok": sum(1 for r in results if r["status"] == "OK"),
        "known_breaks": known_break_count,
        "new_breaks": new_break_count,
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
