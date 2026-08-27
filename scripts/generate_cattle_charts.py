"""
cattle-global 全库图表生成器
===========================
按 4 个时间粒度 Tab 组织所有数据图表：
  1. Daily   - 日度指标（YYYY-MM-DD 横轴）
  2. Weekly  - 周度指标（每周起始日期）
  3. Monthly - 月度指标（YYYY-MM 横轴）
  4. Annual  - 年度指标（YYYY 横轴）

数据源：data/cattle_global/cattle_*.db 共 11 个
输出：deliverables/engineering-assurance/cattle-charts-by-granularity.html
"""

import os
import re
import sqlite3
from collections import defaultdict
from datetime import datetime, timedelta

import plotly.graph_objects as go
import plotly.io as pio

DB_DIR = "data/cattle_global"
OUT_HTML = "deliverables/engineering-assurance/cattle-charts-by-granularity.html"
os.makedirs("deliverables/engineering-assurance", exist_ok=True)

# ── 数据源清单 ────────────────────────────────────────────────────────────
SOURCES = {
    "brazil": {
        "label": "巴西 Brazil",
        "type": "country",
        "tables": {
            "cepea_precos": "CEPEA 活牛价格（日度）",
            "b3_bgi_futures": "B3 活牛期货（日度）",
            "ipea_abate12_abqubo12": "IPEA 阉牛屠宰量（头数，日度）",
            "ipea_abate12_abqubv12": "IPEA 公牛屠宰量（头数，日度）",
            "ipea_abate12_abquva12": "IPEA 母牛屠宰量（头数，日度）",
            "ipea_abate12_abquno12": "IPEA 母犊屠宰量（头数，日度）",
            "ipea_abate12_abpebo12": "IPEA 阉牛屠宰量（重量吨，日度）",
            "ipea_abate12_abpebv12": "IPEA 公牛屠宰量（重量吨，日度）",
            "ipea_abate12_abpeva12": "IPEA 母牛屠宰量（重量吨，日度）",
            "ipea_abate12_abpeno12": "IPEA 母犊屠宰量（重量吨，日度）",
            "ipea_deral12_prbgo12": "IPEA 牛肉/活牛价比（日度）",
            "ipea_ifs12_beefb12": "IPEA 牛肉批发价指数（日度）",
            "ibge_slaughter_monthly": "IBGE 全国屠宰量（季度）",
            "ibge_slaughter_state": "IBGE 各州屠宰量（季度）",
        },
    },
    "argentina": {
        "label": "阿根廷 Argentina",
        "type": "country",
        "tables": {
            "magyp_cattle_price": "MAGyP 牛价（月度）",
            "magyp_cattle_slaughter": "MAGyP 屠宰量（月度）",
            "magyp_cattle_indicators": "MAGyP 行业指标（月度）",
            "magyp_industry_indicators": "MAGyP 行业综合（月度）",
            "magyp_mercosur_price": "MAGyP 南共市价格（月度）",
            "magyp_international_price": "MAGyP 国际价格（月度）",
            "magyp_monthly_summary": "MAGyP 月度汇总（月度）",
            "mercosur_price": "南共市价格（月度）",
            "monthly_summary": "月度汇总（月度）",
            "senasa_carne_pais": "SENASA 出口目的地（年度）",
            "senasa_carne_rubro_mes": "SENASA 品类出口（月度）",
            "senasa_crns_operaci_n_por_especie": "SENASA 物种运营（月度）",
            "senasa_crns_pais_por_operaci_n": "SENASA 国别运营（月度）",
            "senasa_lacteos_pais": "SENASA 乳制品出口（年度）",
            "ipcva_avg_weights": "IPCVA 平均胴体重（月度）",
            "ipcva_consumer_prices": "IPCVA 消费者价格（月度）",
            "ipcva_precios_gancho": "IPCVA 屠钩价格（日度）",
            "ipcva_precios_pie": "IPCVA 活体价格（日度）",
            "ipcva_production": "IPCVA 产量（月度）",
            "international_price": "国际价格（月度）",
        },
    },
    "uruguay": {
        "label": "乌拉圭 Uruguay",
        "type": "country",
        "tables": {
            "inac_precios": "INAC 价格（年度）",
            "inac_faena_bovinos_mensual": "INAC 屠宰量（年度，含月字段）",
            "inac_faena_edad": "INAC 屠宰（按年龄，年度）",
            "inac_faena_especie": "INAC 屠宰（按物种，年度）",
            "inac_faena_establecimiento": "INAC 屠宰（按场，年度）",
            "inac_faena_establecimiento_mes": "INAC 屠宰（按场-月）",
            "inac_faena_peso_categoria": "INAC 屠宰（按重分类，年度）",
            "inac_faena_peso_especie": "INAC 屠宰（按重物种，年度）",
            "inac_precios_meta": "INAC 价格元数据（年度）",
            "inac_exportacion_destino": "INAC 出口目的地（年度）",
            "inac_exportacion_evolucion": "INAC 出口演变（年度）",
            "inac_exportacion_mercados": "INAC 出口市场（年度）",
            "inac_exportacion_exportador": "INAC 出口商（年度）",
            "inac_exportacion_producto": "INAC 出口产品（年度）",
            "inac_monthly_slaughter_serie_faena": "INAC 月度屠宰系列（年度）",
            "inac_monthly_slaughter_tabla_din_mica_1": "INAC 月度动态表1（年度）",
            "inac_monthly_slaughter_tabla_din_mica_2": "INAC 月度动态表2（年度）",
            "inac_monthly_weights_bovinos": "INAC 月度牛重（年度）",
            "inac_monthly_weights_tabla_din_mica": "INAC 月度动态表（重量，年度）",
            "inac_weekly_slaughter_bovinos": "INAC 周度牛屠宰（年度）",
            "inac_weekly_slaughter_ovinos": "INAC 周度羊屠宰（年度）",
            "inac_weekly_dressing_dcp3_bdd": "INAC 周度 Dressing（年度）",
            "inac_weekly_dressing_grafico": "INAC 周度图表（年度）",
            "inac_annual_slaughter_faenaxdpto_1991_al_2000": "INAC 年屠宰按州 1991-2000（年度）",
            "inac_annual_slaughter_faenaxdpto_2001": "INAC 年屠宰按州 2001（年度）",
            "inac_annual_slaughter_faenaxdpto_2002_en_adelante": "INAC 年屠宰按州 2002+（年度）",
            "inac_annual_slaughter_tabla_din_mica_1": "INAC 年动态表1（年度）",
            "inac_annual_slaughter_tabla_din_mica_2": "INAC 年动态表2（年度）",
        },
    },
    "usa": {
        "label": "美国 USA",
        "type": "country",
        "tables": {
            "usda_livestock_prices": "USDA 牛价（年度）",
            "usda_meat_supply": "USDA 牛肉供给（年度）",
            "nass_cattle_data": "USDA NASS 牛数据（年度）",
            "usda_cattle_feeding": "USDA 牛只育肥（季度）",
            "usda_cattle_inventory": "USDA 牛存栏（年度）",
            "usda_cattle_all_inventory": "USDA 牛存栏总量（年度）",
            "usda_cattle_calf_crop": "USDA 犊牛产量（年度）",
            "usda_cattle_cows": "USDA 母牛（年度）",
            "usda_cattle_heifers": "USDA 青年母牛（年度）",
            "usda_cattle_inshipments": "USDA 调入（年度）",
            "usda_cattle_marketings": "USDA 上市量（年度）",
            "usda_cattle_operations": "USDA 牛场数（年度）",
            "usda_cattle_steers": "USDA 阉牛（年度）",
            "usda_dairy_annual": "USDA 奶业年度（年度）",
            "usda_dairy_cows_state": "USDA 奶牛按州（年度）",
            "usda_dairy_milk_prod": "USDA 牛奶产量（年度）",
            "usda_dairy_milk_supply": "USDA 牛奶供给（年度）",
            "usda_dairy_product_supply": "USDA 奶制品供给（年度）",
            "usda_dairy_situation": "USDA 奶业形势（年度）",
            "usda_feeder_supply": "USDA 育肥供给（年度）",
            "usda_heifers_herd": "USDA 青年母牛群（年度）",
            "usda_livestock_slaughter": "USDA 牲畜屠宰（年度）",
            "usda_meat_stats": "USDA 肉统计（年度）",
            "usda_slaughter_avg_dressed_weight": "USDA 平均胴体重（年度）",
            "usda_slaughter_avg_live_weight": "USDA 平均活体重（年度）",
            "usda_slaughter_calves_commercial": "USDA 犊牛商业屠宰（年度）",
            "usda_slaughter_cattle_commercial": "USDA 牛商业屠宰（年度）",
            "usda_slaughter_cattle_fi": "USDA 牛 FI 屠宰（年度）",
            "usda_slaughter_hogs_fi": "USDA 猪 FI 屠宰（年度）",
            "usda_slaughter_pct_change": "USDA 屠宰同比（年度）",
            "usda_slaughter_red_meat_comm": "USDA 红肉商业（年度）",
            "usda_slaughter_red_meat_prod": "USDA 红肉产量（年度）",
            "usda_slaughter_red_meat_prod_state": "USDA 红肉按州（年度）",
            "usda_slaughter_sheep_fi": "USDA 羊 FI 屠宰（年度）",
            "usda_weekly_meat_production": "USDA 周度肉产量（年度）",
            "usda_wholesale_prices": "USDA 批发价（年度）",
        },
    },
    "australia": {
        "label": "澳大利亚 Australia",
        "type": "country",
        "tables": {
            "aus_export_price_idx": "ABS 出口价格指数（季度）",
            "aus_slaughter_v2": "ABS 屠宰量（季度）",
            "aus_meat_prod_v2": "ABS 肉产量（季度）",
        },
    },
    "canada": {
        "label": "加拿大 Canada",
        "type": "country",
        "tables": {
            "statcan_livestock_value_per_head": "StatCan 牛只价值（年度）",
            "statcan_cattle_supply_disp": "StatCan 牛供需（年度）",
            "statcan_cattle_inventory": "StatCan 牛存栏（年度）",
            "statcan_farm_product_prices": "StatCan 农产品价格（月度）",
            "statcan_crop_acreage": "StatCan 作物面积（年度）",
            "statcan_hog_carcass_grades": "StatCan 猪胴体等级（年度）",
            "statcan_hog_stats": "StatCan 猪统计（年度）",
            "statcan_seed_crush": "StatCan 种子加工（年度）",
            "statcan_sheep_supply_disp": "StatCan 羊供需（年度）",
        },
    },
    "new_zealand": {
        "label": "新西兰 New Zealand",
        "type": "country",
        "tables": {
            "nz_livestock": "NZ 牲畜存栏（年度，June 30 快照）",
            "nz_weekly_slaughter": "NZ 周度屠宰（季节内按周）",
        },
    },
    "europe": {
        "label": "欧盟 Europe",
        "type": "country",
        "tables": {
            "euro_meat_prod": "Eurostat 牛肉产量（月度）",
            "euro_slaughter": "Eurostat 屠宰量（半年段）",
            "euro_milk": "Eurostat 牛奶产量（年度）",
        },
    },
    "climate": {
        "label": "气候 Climate",
        "type": "climate",
        "tables": {
            "nasa_gistemp": "NASA GISTEMP 全球温度距平（年度）",
            "oni": "NOAA ONI ENSO 指数（3 月滑动 → 年内序列）",
            "soi": "NOAA SOI 南方涛动指数（月度）",
            "ao_aao": "AO/AAO 北/南极涛动（年度）",
            "atl_sst": "Atlantic SST 大西洋海温（年度）",
            "ea_wr": "EA/WR 东大西洋/西俄罗斯（年度）",
            "iod": "IOD 印度洋偶极（年度）",
            "mei": "MEI 多变量 ENSO（年度）",
            "mjo_vp200": "MJO VP200  Madden-Julian（年度）",
            "nao": "NAO 北大西洋涛动（年度）",
            "nino_sst": "Nino SST 区域海温（年度）",
            "nino_weekly": "Nino 周度（年度）",
            "olr": "OLR 出射长波辐射（年度）",
            "pac_warmpool": "Pac Warm Pool 太平洋暖池（年度）",
            "pdo": "PDO 太平洋年代际振荡（年度）",
            "qbo": "QBO 准两年振荡（年度）",
            "teleconn": "Teleconnection 遥相关（年度）",
            "tna_tsa": "TNA/TSA 北大/南大西洋（年度）",
            "tni": "TNI 跨尼诺指数（年度）",
            "whwp": "WHWP 西半球暖池（年度）",
        },
    },
    "comtrade": {
        "label": "全球贸易 UN Comtrade",
        "type": "global",
        "tables": {
            "comtrade_trade": "UN Comtrade 进出口（年度，按 reporter 过滤）",
        },
    },
    "fao": {
        "label": "FAO 农产品价格",
        "type": "global",
        "tables": {
            "fao_prices": "FAO Producer Price Index（年度）",
        },
    },
}


# ── 时间粒度判定器 ─────────────────────────────────────────────────────────
def parse_date_value(v, field_name=""):
    """返回 (granularity, parsed_value) 之一：
    ('day', '2020-01-15')
    ('month', '2020-01')
    ('year', 2020)
    ('week', date)  # 周度
    ('halfyear', '2020-01-01' or '2020-07-01')
    ('season', 'DJF' or '2025-2026')
    (None, original)
    """
    if v is None:
        return (None, None)
    s = str(v).strip()
    if not s:
        return (None, None)

    # ISO date
    m = re.match(r"^(\d{4})-(\d{2})-(\d{2})", s)
    if m:
        return ("day", f"{m.group(1)}-{m.group(2)}-{m.group(3)}")

    # YYYY-MM
    m = re.match(r"^(\d{4})-(\d{2})$", s)
    if m:
        return ("month", s)

    # YYYY-Qn
    m = re.match(r"^(\d{4})-Q([1-4])$", s)
    if m:
        q = int(m.group(2))
        # 季度中月：1→03, 2→06, 3→09, 4→12
        mid_month = q * 3
        return ("month", f"{m.group(1)}-{mid_month:02d}")

    # YYYY only
    m = re.match(r"^(\d{4})$", s)
    if m and field_name.lower() in ("year", "year_id", "ref_date"):
        return ("year", int(m.group(1)))

    # NZ style: "As at June 30 YYYY"
    m = re.match(r"^As at .* (\d{4})$", s)
    if m:
        return ("year", int(m.group(1)))

    # Season format: "2025-2026"
    m = re.match(r"^(\d{4})-(\d{4})$", s)
    if m and "season" in field_name.lower():
        return ("year", int(m.group(1)))

    # ONI season label: "DJF", "JFM", "FMA", "MAM", "AMJ", "MJJ", "JJA", "JAS", "ASO", "SON", "OND", "NDJ"
    if s.upper() in ("DJF", "JFM", "FMA", "MAM", "AMJ", "MJJ", "JJA", "JAS", "ASO", "SON", "OND", "NDJ"):
        return ("season_label", s.upper())

    # Eurostat half-year period: "May-June" / "Sep-Oct"
    if re.match(r"^[A-Z][a-z]+-[A-Z]", s) and field_name.lower() in ("month_period",):
        return ("halfyear", s)

    # Period like "1º trimestre 1997" (Brazilian)
    m = re.match(r"^(\d). trimestre (\d{4})$", s)
    if m:
        q = int(m.group(1))
        return ("quarter_label", f"{m.group(2)}Q{q}")

    return (None, s)


def get_table_data(db_path, table, limit=10000):
    try:
        con = sqlite3.connect(db_path)
        c = con.cursor()
        cols = [r[1] for r in c.execute(f'PRAGMA table_info("{table}")').fetchall()]
        rows = c.execute(f'SELECT * FROM "{table}" LIMIT {limit}').fetchall()
        con.close()
        return cols, [dict(zip(cols, r, strict=False)) for r in rows]
    except Exception:
        return [], []


def build_senasa_horizontal_bar(records, table_label, source_label, granularity, time_field):
    """SENASA 类横向条形图（按 rubro 排序，value 列最多取 1）"""
    if not records:
        return None
    # 找 rubro 列
    rubro_field = None
    for c in ["rubro", "name", "pais"]:
        if c in records[0]:
            rubro_field = c
            break
    # 找数值列（pct/total_ton 优先）
    val_field = None
    for c in ["total_ton", "pct", "acum_pct", "value"]:
        if c in records[0]:
            val_field = c
            break
    if not rubro_field or not val_field:
        return None

    # 排序取前 15
    def safe_num(r):
        v = r.get(val_field)
        try:
            return float(v) if v not in (None, "", "-", "—") else 0
        except (TypeError, ValueError):
            return 0

    sorted_recs = sorted(records, key=safe_num, reverse=True)[:15]
    fig = go.Figure()
    fig.add_trace(
        go.Bar(
            y=[r.get(rubro_field) for r in sorted_recs],
            x=[safe_num(r) for r in sorted_recs],
            orientation="h",
            text=[f"{safe_num(r):.1f}" for r in sorted_recs],
            textposition="outside",
            marker=dict(color="#5B8DEF"),
        )
    )
    fig.update_layout(
        title=dict(
            text=f"<b>{source_label} · {table_label}</b><br><span style='font-size:11px;color:#888'>（{granularity} · Top 15 by {val_field}）</span>",
            x=0.5,
            xanchor="center",
        ),
        xaxis_title=val_field,
        yaxis_title="",
        height=400,
        margin=dict(t=70, b=40, l=180, r=20),
        template="plotly_white",
        yaxis=dict(autorange="reversed"),
    )
    return fig


def build_usda_kvtable(records, table_label, source_label, granularity):
    """USDA *_inventory 类：table_id/row_type/value 表，按 row_type 分组堆叠"""
    if not records:
        return None
    # row_type: 't'=title, 'h'=header, 'u'=unit, 'd'=data, 'c'=column, 'f'=foot
    # 只取 'd' 行
    data_rows = [r for r in records if r.get("row_type") == "d"]
    if not data_rows:
        return None
    # 用 value 作为系列值，row_type='d' 的 value 字段=指标名
    # 但 row_type='d' 的 value 是 cell text，需找 numeric
    # 实际：usda_cattle_inventory table_id='31', row_type='d', value='All cattle and calves' (str)
    # 行数据在 row_type='d' 的 value 是 text, 数值列在 row_type='f' 或 row_type='c'
    # 简化：直接显示 value 列的 numeric 派生
    # 实际上这种表已转成 usda_cattle_all_inventory 等宽表，不画
    fig = go.Figure()
    fig.add_trace(
        go.Bar(
            x=list(range(len(data_rows))),
            y=[1] * len(data_rows),
            text=[str(r.get("value", ""))[:40] for r in data_rows],
            textposition="outside",
            marker=dict(color="#5B8DEF"),
        )
    )
    fig.update_layout(
        title=dict(
            text=f"<b>{source_label} · {table_label}</b><br><span style='font-size:11px;color:#888'>（USDA 原始表格，{granularity}）</span>",
            x=0.5,
            xanchor="center",
        ),
        xaxis_title="行号",
        yaxis_title="",
        height=400,
        margin=dict(t=70, b=40, l=50, r=20),
        template="plotly_white",
    )
    return fig


# ── 找主"时间"列和"值"列 ───────────────────────────────────────────────
TIME_FIELD_PATTERNS = [
    "refdate",
    "date",
    "period",
    "year",
    "year_id",
    "month_period",
    "ref_date",
    "season",
    "month_id",
    "timeperiod_desc",
]
VALUE_FIELD_KEYWORDS = [
    "value",
    "amount",
    "qty",
    "value_usd",
    "anom",
    "brl_arroba",
    "open",
    "high",
    "low",
    "close",
    "settlement_price",
    "production",
    "faena",
    "importe",
    "exporte",
    "consumo",
    "toneladas",
    "tonel",
    "kilos",
    "kg",
    "head",
    "cabezas",
    "stock",
    "stocks",
    "inventario",
    "soi",
    "lastperiod",
    "thisperiod",
    "lastcumulative",
    "thiscumulative",
    "cumulativechange",
    "periodchange",
    "valor",
    "animales",
    "peso",
    "faenados",
    "cabezas",
    "faena_total",
    "produc",
    "miles",
    "porcentaje",
    "temperature",
    "anomaly",
    "annual_jd",
    "annual_dn",
    "jan",
    "feb",
    "mar",
    "apr",
    "may",
    "jun",
    "jul",
    "aug",
    "sep",
    "oct",
    "nov",
    "dec",
    "soi_3m",
    "variacion",
    "pct",
    "acum_pct",
    "net_export",
    "exportValue",
    "importValue",
]


# 优先顺序: refdate > ref_date > date > data > period > season > year/month
TIME_FIELD_PRIORITY = [
    "refdate",
    "ref_date",
    "data",
    "date",
    "period",
    "month_period",
    "trimestre",
    "season",
    "year_id",
    "year",
    "month_id",
    "timeperiod_desc",
    "ano",
    "mes",
]


def detect_time_field(cols):
    # 优先按 priority 顺序精确匹配
    for pat in TIME_FIELD_PRIORITY:
        for c in cols:
            if c.lower() == pat:
                return c
    # 退化: 模糊匹配
    for pat in TIME_FIELD_PRIORITY:
        for c in cols:
            if pat in c.lower() and c.lower() != pat:
                return c
    return None
    return None


def detect_value_fields(cols, exclude):
    candidates = []
    for c in cols:
        if c in exclude:
            continue
        cl = c.lower()
        if any(k in cl for k in VALUE_FIELD_KEYWORDS):
            candidates.append(c)
    return candidates[:5]  # 最多 5 个 series


# ── 构造 Plotly 图表 ─────────────────────────────────────────────────────
def build_chart(records, time_field, value_fields, source_label, table_label, granularity):
    if not records or not value_fields:
        return None

    # 收集时间戳
    parsed = []
    for r in records:
        g, p = parse_date_value(r.get(time_field), time_field)
        if g and p is not None:
            parsed.append((g, p, r))

    if not parsed:
        return None

    # 按颗粒度归一化
    def norm_x(g, p):
        if g == "day":
            return p
        if g == "month":
            return p
        if g == "year":
            return f"{p}"
        if g == "season_label":
            return p
        if g == "halfyear":
            return p
        if g == "quarter_label":
            return p
        return str(p)

    # 按颗粒度对应 x 轴
    fig = go.Figure()
    has_data = False
    for vf in value_fields:
        xs, ys = [], []
        for g, p, r in parsed:
            v = r.get(vf)
            if v is None:
                continue
            try:
                fv = float(v)
            except (TypeError, ValueError):
                continue
            xs.append(norm_x(g, p))
            ys.append(fv)
        if not xs:
            continue
        # 排序
        pairs = sorted(zip(xs, ys, strict=False), key=lambda x: str(x[0]))
        xs = [p[0] for p in pairs]
        ys = [p[1] for p in pairs]
        fig.add_trace(go.Scatter(x=xs, y=ys, mode="lines+markers", name=vf, marker=dict(size=3), line=dict(width=1.2)))
        has_data = True

    if not has_data:
        return None

    # x 轴标签格式按颗粒度
    if granularity == "year":
        title_suffix = "（年度：YYYY）"
    elif granularity == "month":
        title_suffix = "（月度：YYYY-MM）"
    elif granularity == "day":
        title_suffix = "（日度：YYYY-MM-DD）"
    elif granularity == "week":
        title_suffix = "（周度：周起始日）"
    else:
        title_suffix = ""

    fig.update_layout(
        title=dict(
            text=f"<b>{source_label} · {table_label}</b><br><span style='font-size:11px;color:#888'>{title_suffix}</span>",
            x=0.5,
            xanchor="center",
        ),
        xaxis_title="时间",
        yaxis_title="数值",
        height=320,
        margin=dict(t=70, b=40, l=50, r=20),
        template="plotly_white",
        legend=dict(orientation="h", y=-0.2, x=0.5, xanchor="center"),
        hovermode="x unified",
    )
    return fig


# ── 主流程：分组到 4 个颗粒度 Tab ────────────────────────────────────────
def main():
    granularity_buckets = {
        "Daily": [],  # day
        "Weekly": [],  # week / season_label
        "Monthly": [],  # month / halfyear / quarter_label
        "Annual": [],  # year
    }

    # 周度特殊处理：nz_weekly_slaughter 单独
    week_special_handled = set()

    for src, info in SOURCES.items():
        db_path = f"{DB_DIR}/cattle_{src}.db"
        if not os.path.exists(db_path):
            continue
        for table, table_label in info["tables"].items():
            cols, records = get_table_data(db_path, table)
            if not records:
                continue
            time_field = detect_time_field(cols)
            if not time_field:
                # SENASA 横向条形图（按 rubro 排序）
                if "rubro" in cols and "total_ton" in cols:
                    fig = build_senasa_horizontal_bar(records, table_label, info["label"], "年度", "rubro")
                    if fig:
                        granularity_buckets["Annual"].append(fig)
                    continue
                # USDA table_id/row_type/value 原始表
                if "table_id" in cols and "row_type" in cols and "value" in cols:
                    fig = build_usda_kvtable(records, table_label, info["label"], "年度")
                    if fig:
                        granularity_buckets["Annual"].append(fig)
                    continue
                continue
            # 排除非数值列
            EXCLUDE_KEYWORDS = [
                "id",
                "row_hash",
                "crawled_at",
                "scraped_at",
                "imported_at",
                "code",
                "name",
                "unit",
                "category",
                "type",
                "area",
                "indicator",
                "indicador",
                "herd_type",
                "inspection_type",
                "variable",
                "territory",
                "uf",
                "variavel",
                "trimestre",
                "tipo_rebanho",
                "tipo_inspecao",
                "referencia_temporal",
                "unidade",
                "datasource",
                "dataset",
                "source_file",
                "item",
                "element",
                "item_code",
                "element_code",
                "flag",
                "description",
                "year",
                "month",
                "week",
                "day",
                "data",
                "period",
                "season",
                "month_period",
                "year_id",
                "month_id",
                "REF_DATE",
                "GEO",
                "Livestock",
                "Supply_and_disposition_of_cattle",
                "DGUID",
                "UOM",
                "UOM_ID",
                "SCALAR_FACTOR",
                "SCALAR_ID",
                "STATUS",
                "SYMBOL",
                "TERMINATED",
                "DECIMALS",
                "Survey_date",
                "Farm_type",
                "lstock_slaught",
                "state",
                "tsest",
                "freq",
                "commodity_desc",
                "geography_desc",
                "attribute_desc",
                "unit_desc",
                "month_desc",
                "timeperiod_id",
                "timeperiod_desc",
                "meat_es",
                "meat_zh",
                "geo_es",
                "geo_zh",
                "animals_es",
                "animals_zh",
                "milkitem_es",
                "dairyprod_es",
                "dairyprod_zh",
                "index",
                "index_desc",
                "measure",
                "mes_es",
                "mes_zh",
                "reporter_code",
                "reporter_name",
                "hs_code",
                "hs_name",
                "flow",
                "area_code",
                "m49_code",
                "area",
                "cpc_code",
                "orden",
                "rubro",
                "carnes",
                "menuden",
                "cueros",
                "harinas",
                "leches",
                "otros",
                "quesos",
                "cortes",
                "grasas",
                "dem_s",
                "cuota",
                "otros_as",
                "row_id",
            ]

            def is_numeric_col(c):
                """启发式：列名是数字结尾（如 expor_480），或含 VALUE_FIELD_KEYWORDS"""
                if any(k in c.lower() for k in VALUE_FIELD_KEYWORDS):
                    return True
                # 字段名以 _数字 结尾（IPCVA 类）
                if re.search(r"_\d{2,4}$", c):
                    return True
                # 字段名是纯数字（IPEA 偶有）
                if re.match(r"^\d+$", c):
                    return True
                return False

            value_fields = [
                c
                for c in cols
                if c not in EXCLUDE_KEYWORDS
                and time_field not in c
                and not c.startswith("_")
                and c.lower() != "id"
                and c not in ("row_hash", "crawled_at", "scraped_at", "imported_at")
                and is_numeric_col(c)
            ]
            if not value_fields:
                continue
            # 太多 series 时过滤：取头 5 个非 ID 数值列
            value_fields = value_fields[:5]

            # 采样第一行判断颗粒度
            g, p = parse_date_value(records[0].get(time_field), time_field)
            if g is None:
                continue

            # NZ 周度：按 ISO 周算起始日
            if src == "new_zealand" and table == "nz_weekly_slaughter" and time_field == "season":
                # 转周度
                rows = []
                for r in records:
                    season = str(r.get("season") or "")
                    week = r.get("week")
                    year_match = re.match(r"^(\d{4})", season)
                    if not year_match:
                        continue
                    year_start = int(year_match.group(1))
                    try:
                        w = int(week) if week is not None else None
                    except (TypeError, ValueError):
                        w = None
                    if w is None:
                        continue
                    try:
                        d = datetime(year_start, 1, 4) + timedelta(days=(w - 1) * 7)
                    except Exception:
                        continue
                    rows.append((d.strftime("%Y-%m-%d"), r))
                if not rows:
                    continue
                rows.sort(key=lambda x: x[0])
                series_by_field = defaultdict(list)
                for x, r in rows:
                    for vf in value_fields:
                        try:
                            series_by_field[vf].append((x, float(r[vf])))
                        except (TypeError, ValueError):
                            pass
                if not series_by_field:
                    continue
                fig = go.Figure()
                for vf, pts in series_by_field.items():
                    pts.sort(key=lambda p: p[0])
                    fig.add_trace(
                        go.Scatter(
                            x=[p[0] for p in pts],
                            y=[p[1] for p in pts],
                            mode="lines+markers",
                            name=vf,
                            marker=dict(size=3),
                            line=dict(width=1.2),
                        )
                    )
                fig.update_layout(
                    title=dict(
                        text=f"<b>{info['label']} · {table_label}</b><br><span style='font-size:11px;color:#888'>（周度：周起始日）</span>",
                        x=0.5,
                        xanchor="center",
                    ),
                    xaxis_title="周起始日",
                    yaxis_title="数值",
                    height=320,
                    margin=dict(t=70, b=40, l=50, r=20),
                    template="plotly_white",
                    legend=dict(orientation="h", y=-0.2, x=0.5, xanchor="center"),
                    hovermode="x unified",
                )
                granularity_buckets["Weekly"].append(fig)
                week_special_handled.add((src, table))
                continue

            # ONI 季节特殊：season_label + year 合成月度序列
            if g == "season_label" and src == "climate" and table == "oni":
                # 用 NOAA 季节中月映射
                SEASON_TO_MID = {
                    "DJF": (1, 2),
                    "JFM": (0, 2),
                    "FMA": (0, 3),
                    "MAM": (0, 4),
                    "AMJ": (0, 5),
                    "MJJ": (0, 6),
                    "JJA": (0, 7),
                    "JAS": (0, 8),
                    "ASO": (0, 9),
                    "SON": (0, 10),
                    "OND": (0, 11),
                    "NDJ": (1, 1),
                }
                rows = []
                for r in records:
                    s = str(r.get("season") or "").upper()
                    y = r.get("year")
                    if s not in SEASON_TO_MID or y is None:
                        continue
                    yoff, mo = SEASON_TO_MID[s]
                    date_str = f"{int(y) + yoff:04d}-{mo:02d}-01"
                    rows.append((date_str, r))
                if not rows:
                    continue
                rows.sort(key=lambda x: x[0])
                series_by_field = defaultdict(list)
                for x, r in rows:
                    for vf in value_fields:
                        try:
                            series_by_field[vf].append((x, float(r[vf])))
                        except (TypeError, ValueError):
                            pass
                fig = go.Figure()
                for vf, pts in series_by_field.items():
                    pts.sort(key=lambda p: p[0])
                    fig.add_trace(
                        go.Scatter(
                            x=[p[0] for p in pts],
                            y=[p[1] for p in pts],
                            mode="lines+markers",
                            name=vf,
                            marker=dict(size=3),
                            line=dict(width=1.2),
                        )
                    )
                fig.update_layout(
                    title=dict(
                        text=f"<b>{info['label']} · {table_label}</b><br><span style='font-size:11px;color:#888'>（ONI 3月滑动 → 映射为月度）</span>",
                        x=0.5,
                        xanchor="center",
                    ),
                    xaxis_title="时间",
                    yaxis_title="SST 距平 (°C)",
                    height=320,
                    margin=dict(t=70, b=40, l=50, r=20),
                    template="plotly_white",
                    legend=dict(orientation="h", y=-0.2, x=0.5, xanchor="center"),
                    hovermode="x unified",
                )
                # ONI 是 3 月滑动（不是真正的月度）但中月映射后是月度
                # 归到 Monthly Tab 但加注释
                granularity_buckets["Monthly"].append(fig)
                continue

            # SOI 月度（year + month 字段）
            if src == "climate" and table == "soi":
                rows = []
                for r in records:
                    y = r.get("year")
                    m = r.get("month")
                    if y is None or m is None:
                        continue
                    try:
                        rows.append((f"{int(y):04d}-{int(m):02d}-15", r))
                    except Exception:
                        continue
                if not rows:
                    continue
                rows.sort(key=lambda x: x[0])
                series_by_field = defaultdict(list)
                for x, r in rows:
                    for vf in value_fields:
                        try:
                            series_by_field[vf].append((x, float(r[vf])))
                        except (TypeError, ValueError):
                            pass
                fig = go.Figure()
                for vf, pts in series_by_field.items():
                    pts.sort(key=lambda p: p[0])
                    fig.add_trace(
                        go.Scatter(
                            x=[p[0] for p in pts],
                            y=[p[1] for p in pts],
                            mode="lines+markers",
                            name=vf,
                            marker=dict(size=3),
                            line=dict(width=1.2),
                        )
                    )
                fig.update_layout(
                    title=dict(text=f"<b>{info['label']} · {table_label}</b>", x=0.5, xanchor="center"),
                    xaxis_title="时间",
                    yaxis_title="SOI 指数",
                    height=320,
                    margin=dict(t=70, b=40, l=50, r=20),
                    template="plotly_white",
                    legend=dict(orientation="h", y=-0.2, x=0.5, xanchor="center"),
                    hovermode="x unified",
                )
                granularity_buckets["Monthly"].append(fig)
                continue

            # 通用
            if g == "day":
                bucket = "Daily"
            elif g == "month" or g == "halfyear" or g == "quarter_label":
                bucket = "Monthly"
            elif g == "year":
                bucket = "Annual"
            elif g == "season_label":
                bucket = "Monthly"  # ONI 默认走前面特判
            else:
                continue

            fig = build_chart(records, time_field, value_fields, info["label"], table_label, bucket.lower())
            if fig:
                granularity_buckets[bucket].append(fig)

    # ── 渲染 HTML ──
    render_tabs(granularity_buckets)


def render_tabs(granularity_buckets):
    """渲染 4 个 Tab 的 HTML。"""
    # 国家分类 summary
    country_tabs = {
        "巴西 Brazil": [],
        "阿根廷 Argentina": [],
        "乌拉圭 Uruguay": [],
        "美国 USA": [],
        "澳大利亚 Australia": [],
        "加拿大 Canada": [],
        "新西兰 New Zealand": [],
        "欧盟 Europe": [],
        "气候 Climate": [],
        "全球贸易 Comtrade": [],
        "FAO 价格": [],
    }
    for bucket_name, figs in granularity_buckets.items():
        for f in figs:
            title = f.layout.title.text if f.layout.title else ""
            for k in country_tabs.keys():
                if k in title:
                    country_tabs[k].append((bucket_name, f, title))
                    break

    # 输出 HTML
    html_parts = ['<!DOCTYPE html><html><head><meta charset="utf-8"><title>cattle-global 全部图表</title>']
    html_parts.append("""
<style>
body { font-family: -apple-system, "Segoe UI", sans-serif; margin: 0; padding: 20px; background: #f8f9fa; }
h1 { color: #2c3e50; border-bottom: 2px solid #5B8DEF; padding-bottom: 8px; }
h2 { color: #34495e; margin-top: 30px; }
.tabset { margin-top: 20px; }
.tabs { display: flex; gap: 4px; border-bottom: 2px solid #dee2e6; flex-wrap: wrap; }
.tab { padding: 10px 20px; cursor: pointer; background: #fff; border: 1px solid #dee2e6; border-bottom: none; border-radius: 4px 4px 0 0; font-size: 14px; font-weight: 500; }
.tab:hover { background: #e9ecef; }
.tab.active { background: #5B8DEF; color: #fff; border-color: #5B8DEF; }
.tab-content { display: none; padding: 20px 0; }
.tab-content.active { display: block; }
.summary { background: #fff; padding: 12px 16px; border-radius: 6px; margin: 8px 0; border-left: 3px solid #5B8DEF; font-size: 14px; }
.chart-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(560px, 1fr)); gap: 16px; }
.chart-cell { background: #fff; border-radius: 8px; padding: 8px; box-shadow: 0 1px 3px rgba(0,0,0,0.05); }
</style>
<script>
function openTab(evt, tabId) {
  document.querySelectorAll('.tab-content').forEach(el => el.classList.remove('active'));
  document.querySelectorAll('.tab').forEach(el => el.classList.remove('active'));
  document.getElementById(tabId).classList.add('active');
  evt.target.classList.add('active');
  // 触发 plotly resize
  if (window.Plotly) {
    document.querySelectorAll('.tab-content.active .chart-cell').forEach(cell => {
      const div = cell.querySelector('.plotly-graph-div');
      if (div) Plotly.Plots.resize(div);
    });
  }
}
</script>
""")
    html_parts.append("</head><body>")
    html_parts.append("<h1>📊 cattle-global 全部图表（按时间粒度 Tab）</h1>")
    html_parts.append(f"<p>共 {sum(len(v) for v in granularity_buckets.values())} 张图表</p>")

    # Tab 切换
    html_parts.append('<div class="tabs">')
    tab_names = list(granularity_buckets.keys())
    for i, name in enumerate(tab_names):
        n = len(granularity_buckets[name])
        active = "active" if i == 0 else ""
        html_parts.append(f'<div class="tab {active}" onclick="openTab(event, \'tab-{i}\')">{name} ({n})</div>')
    html_parts.append("</div>")

    # Tab content
    for i, name in enumerate(tab_names):
        figs = granularity_buckets[name]
        active = "active" if i == 0 else ""
        html_parts.append(f'<div class="tab-content {active}" id="tab-{i}">')
        html_parts.append(f"<h2>{name} 粒度图表（{len(figs)} 张）</h2>")
        html_parts.append('<div class="chart-grid">')
        for f in figs:
            title_text = f.layout.title.text if f.layout.title else ""
            html_parts.append(f'<div class="chart-cell" data-title="{title_text}">')
            # 用 plotly html 嵌入
            fig_html = pio.to_html(f, include_plotlyjs=False, full_html=False, div_id=f"fig-{i}-{figs.index(f)}")
            html_parts.append(fig_html)
            html_parts.append("</div>")
        html_parts.append("</div></div>")

    html_parts.append("</body></html>")

    # 合并 plotly.js 一次（CDN）
    plotly_html = pio.to_html(go.Figure(), include_plotlyjs="cdn", full_html=False)
    import re as _re

    js_match = _re.search(r'<script[^>]*src="([^"]+plotly[^"]+)"', plotly_html)
    if js_match:
        cdn = js_match.group(1)
        html_parts.insert(0, f'<script src="{cdn}"></script>')
    with open(OUT_HTML, "w", encoding="utf-8") as f:
        f.write("".join(html_parts))

    print(f"✓ 已生成 {OUT_HTML}")
    print(f"  Daily: {len(granularity_buckets['Daily'])} 张")
    print(f"  Weekly: {len(granularity_buckets['Weekly'])} 张")
    print(f"  Monthly: {len(granularity_buckets['Monthly'])} 张")
    print(f"  Annual: {len(granularity_buckets['Annual'])} 张")


if __name__ == "__main__":
    main()
