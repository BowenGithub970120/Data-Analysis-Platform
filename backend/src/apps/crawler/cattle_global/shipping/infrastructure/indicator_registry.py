"""指标注册表 —— 将 Excel Row2 指标名称映射到 source/section/route_code。

基于 shipping_data.xlsx 的 Row2 实际指标名称（共147列），
将核心指标映射到 4 个 Section，跳过冗余列（TCI 20GP/40GP 参考运价等）。

IndicatorMeta 包含：
  - source: 数据来源（BDI/BDTI/CDFI/CICFI/SCFI/TSI/SPOT/FBX/TCI/FDI/SCFIS）
  - section: 所属 Section key（global-dry-bulk/china-europe/china-us/other-routes）
  - origin_region: 起运地区
  - destination: 目的地
  - unit: 单位
  - route_code: 航线编码
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass
class IndicatorMeta:
    """指标元数据。

    Attributes:
        source: 数据来源（如 BDI, CICFI, SCFI, SCFIS 等）
        section: 所属 Section key
        origin_region: 起运地区
        destination: 目的地
        unit: 运价单位
        route_code: 航线编码（唯一标识）
    """

    source: str
    section: str
    origin_region: str
    destination: str
    unit: str
    route_code: str


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 指标注册表 —— key 必须与 Excel Row2 的指标名称精确匹配
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

INDICATOR_REGISTRY: dict[str, IndicatorMeta] = {
    # ═══════════════════════════════════════════════════════════════════════════
    # S1: 全球干散货 (global-dry-bulk)
    # ═══════════════════════════════════════════════════════════════════════════
    # -- BDI 系列 --
    "波罗的海运费指数:干散货(BDI)": IndicatorMeta(
        source="BDI",
        section="global-dry-bulk",
        origin_region="Global",
        destination="综合",
        unit="点",
        route_code="BDI:综合",
    ),
    "波罗的海运费指数:巴拿马极限型(BPI)": IndicatorMeta(
        source="BDI",
        section="global-dry-bulk",
        origin_region="Global",
        destination="综合",
        unit="点",
        route_code="BDI:BPI",
    ),
    "波罗的海运费指数:海岬型(BCI)": IndicatorMeta(
        source="BDI",
        section="global-dry-bulk",
        origin_region="Global",
        destination="综合",
        unit="点",
        route_code="BDI:BCI",
    ),
    "波罗的海运费指数:轻便型(BHSI)": IndicatorMeta(
        source="BDI",
        section="global-dry-bulk",
        origin_region="Global",
        destination="综合",
        unit="点",
        route_code="BDI:BHSI",
    ),
    "波罗的海运费指数:轻便极限型(BSI)": IndicatorMeta(
        source="BDI",
        section="global-dry-bulk",
        origin_region="Global",
        destination="综合",
        unit="点",
        route_code="BDI:BSI",
    ),
    # -- BDTI/BCTI 油轮系列 --
    "波罗的海运费指数:原油(BDTI)": IndicatorMeta(
        source="BDTI",
        section="global-dry-bulk",
        origin_region="Global",
        destination="综合",
        unit="点",
        route_code="BDTI:原油",
    ),
    "波罗的海运费指数:成品油(BCTI)": IndicatorMeta(
        source="BDTI",
        section="global-dry-bulk",
        origin_region="Global",
        destination="综合",
        unit="点",
        route_code="BDTI:成品油",
    ),
    # BLING / BAI00 / BLPG — 作为额外 BDI 系列
    "波罗的海运费指数:液化天然气(BLING)": IndicatorMeta(
        source="BDI",
        section="global-dry-bulk",
        origin_region="Global",
        destination="综合",
        unit="点",
        route_code="BDI:BLING",
    ),
    "波罗的海运费指数:航空(BAI00)": IndicatorMeta(
        source="BDI",
        section="global-dry-bulk",
        origin_region="Global",
        destination="综合",
        unit="点",
        route_code="BDI:BAI00",
    ),
    "波罗的海运费指数:液化石油气(BLPG)": IndicatorMeta(
        source="BDI",
        section="global-dry-bulk",
        origin_region="Global",
        destination="综合",
        unit="点",
        route_code="BDI:BLPG",
    ),
    # -- CDFI 系列 --
    "CDFI:综合指数": IndicatorMeta(
        source="CDFI",
        section="global-dry-bulk",
        origin_region="China",
        destination="综合",
        unit="点",
        route_code="CDFI:综合指数",
    ),
    "CDFI:铁矿石运价指数": IndicatorMeta(
        source="CDFI",
        section="global-dry-bulk",
        origin_region="China",
        destination="综合",
        unit="点",
        route_code="CDFI:铁矿石运价指数",
    ),
    "CDFI:煤炭运价指数": IndicatorMeta(
        source="CDFI",
        section="global-dry-bulk",
        origin_region="China",
        destination="综合",
        unit="点",
        route_code="CDFI:煤炭运价指数",
    ),
    "CDFI:粮食(大豆)运价指数": IndicatorMeta(
        source="CDFI",
        section="global-dry-bulk",
        origin_region="China",
        destination="综合",
        unit="点",
        route_code="CDFI:粮食运价指数",
    ),
    "CDFI:镍矿运价指数": IndicatorMeta(
        source="CDFI",
        section="global-dry-bulk",
        origin_region="China",
        destination="综合",
        unit="点",
        route_code="CDFI:镍矿运价指数",
    ),
    "CDFI:程租:铁矿石:西澳大利亚丹皮尔-中国青岛(170000MT/10%)": IndicatorMeta(
        source="CDFI",
        section="global-dry-bulk",
        origin_region="China",
        destination="综合",
        unit="美元/吨",
        route_code="CDFI:铁矿石:西澳-青岛",
    ),
    "CDFI:程租:铁矿石:巴西图巴朗-中国青岛(170000MT/10%)": IndicatorMeta(
        source="CDFI",
        section="global-dry-bulk",
        origin_region="China",
        destination="综合",
        unit="美元/吨",
        route_code="CDFI:铁矿石:巴西-青岛",
    ),
    "CDFI:程租:铁矿石:南非萨尔达尼亚-中国青岛(170000MT/10%)": IndicatorMeta(
        source="CDFI",
        section="global-dry-bulk",
        origin_region="China",
        destination="综合",
        unit="美元/吨",
        route_code="CDFI:铁矿石:南非-青岛",
    ),
    "CDFI:程租:铁矿石:澳大利亚杰拉尔顿-中国青岛(60000MT/10%)": IndicatorMeta(
        source="CDFI",
        section="global-dry-bulk",
        origin_region="China",
        destination="综合",
        unit="美元/吨",
        route_code="CDFI:铁矿石:杰拉尔顿-青岛",
    ),
    "CDFI:粮食:美湾密西西比河-中国北方港口(66000MT/10%)": IndicatorMeta(
        source="CDFI",
        section="global-dry-bulk",
        origin_region="China",
        destination="综合",
        unit="美元/吨",
        route_code="CDFI:粮食:美湾-中国",
    ),
    "CDFI:粮食:美西塔科马-中国北方港口(63000MT/10%)": IndicatorMeta(
        source="CDFI",
        section="global-dry-bulk",
        origin_region="China",
        destination="综合",
        unit="美元/吨",
        route_code="CDFI:粮食:美西-中国",
    ),
    "CDFI:粮食:巴西桑托斯-中国北方港口(66000MT/10%)": IndicatorMeta(
        source="CDFI",
        section="global-dry-bulk",
        origin_region="China",
        destination="综合",
        unit="美元/吨",
        route_code="CDFI:粮食:巴西-中国",
    ),
    "CDFI:程租:煤炭:澳大利亚纽卡斯尔-中国舟山(130000MT/10%)": IndicatorMeta(
        source="CDFI",
        section="global-dry-bulk",
        origin_region="China",
        destination="综合",
        unit="美元/吨",
        route_code="CDFI:煤炭:纽卡斯尔-舟山",
    ),
    "CDFI:程租:煤炭:印尼萨马林达-中国广州(70000MT/10%)": IndicatorMeta(
        source="CDFI",
        section="global-dry-bulk",
        origin_region="China",
        destination="综合",
        unit="美元/吨",
        route_code="CDFI:煤炭:印尼-广州",
    ),
    "CDFI:程租:煤炭:印尼塔巴尼奥-中国广州(50000MT/10%)": IndicatorMeta(
        source="CDFI",
        section="global-dry-bulk",
        origin_region="China",
        destination="综合",
        unit="美元/吨",
        route_code="CDFI:煤炭:塔巴尼奥-广州",
    ),
    "CDFI:程租:煤炭:澳大利亚海波因特-中国舟山(85000MT/10%)": IndicatorMeta(
        source="CDFI",
        section="global-dry-bulk",
        origin_region="China",
        destination="综合",
        unit="美元/吨",
        route_code="CDFI:煤炭:海波因特-舟山",
    ),
    "CDFI:程租:煤炭:印尼塔巴尼奥-中国南通(45000MT/10%)": IndicatorMeta(
        source="CDFI",
        section="global-dry-bulk",
        origin_region="China",
        destination="综合",
        unit="美元/吨",
        route_code="CDFI:煤炭:塔巴尼奥-南通",
    ),
    "CDFI:程租:镍矿:菲律宾苏里高-中国日照(50000MT/10%)": IndicatorMeta(
        source="CDFI",
        section="global-dry-bulk",
        origin_region="China",
        destination="综合",
        unit="美元/吨",
        route_code="CDFI:镍矿:菲律宾-日照",
    ),
    # -- FDI 系列 (干散货运价指数) --
    "FDI:程租:粮食(大豆)(66000/10%):巴西桑托斯—中国北方港口": IndicatorMeta(
        source="FDI",
        section="other-routes",
        origin_region="China",
        destination="综合",
        unit="美元/吨",
        route_code="FDI:程租:粮食:巴西-中国",
    ),
    "FDI:程租:粮食(大豆)(63000/10%):美西塔科马—中国北方港口": IndicatorMeta(
        source="FDI",
        section="other-routes",
        origin_region="China",
        destination="综合",
        unit="美元/吨",
        route_code="FDI:程租:粮食:美西-中国",
    ),
    "FDI:程租:粮食(大豆)(66000/10%):美湾密西西比河—中国北方港口": IndicatorMeta(
        source="FDI",
        section="other-routes",
        origin_region="China",
        destination="综合",
        unit="美元/吨",
        route_code="FDI:程租:粮食:美湾-中国",
    ),
    "FDI:程租:煤炭(85000/10%):澳大利亚海波因特-中国舟山": IndicatorMeta(
        source="FDI",
        section="other-routes",
        origin_region="China",
        destination="综合",
        unit="美元/吨",
        route_code="FDI:程租:煤炭:海波因特-舟山",
    ),
    "FDI:程租:煤炭(130000/10%):澳大利亚纽卡斯尔-中国舟山": IndicatorMeta(
        source="FDI",
        section="other-routes",
        origin_region="China",
        destination="综合",
        unit="美元/吨",
        route_code="FDI:程租:煤炭:纽卡斯尔-舟山",
    ),
    "FDI:程租:铁矿石(60000/10%):澳大利亚杰拉尔顿—中国青岛": IndicatorMeta(
        source="FDI",
        section="other-routes",
        origin_region="China",
        destination="综合",
        unit="美元/吨",
        route_code="FDI:程租:铁矿石:杰拉尔顿-青岛",
    ),
    "FDI:程租:铁矿石(170000/10%):巴西图巴朗-中国青岛": IndicatorMeta(
        source="FDI",
        section="other-routes",
        origin_region="China",
        destination="综合",
        unit="美元/吨",
        route_code="FDI:程租:铁矿石:巴西-青岛",
    ),
    "FDI:程租:铁矿石(170000/10%):西澳大利亚丹皮尔-中国青岛": IndicatorMeta(
        source="FDI",
        section="other-routes",
        origin_region="China",
        destination="综合",
        unit="美元/吨",
        route_code="FDI:程租:铁矿石:西澳-青岛",
    ),
    "FDI:航次期租:海岬型船(180000DWT):中国-日本/太平洋往返航次": IndicatorMeta(
        source="FDI",
        section="other-routes",
        origin_region="China",
        destination="综合",
        unit="美元/天",
        route_code="FDI:航次期租:海岬型船",
    ),
    "FDI:航次期租:卡萨姆型船(82000DWT):中国-日本/太平洋往返航次": IndicatorMeta(
        source="FDI",
        section="other-routes",
        origin_region="China",
        destination="综合",
        unit="美元/天",
        route_code="FDI:航次期租:卡萨姆型船",
    ),
    "FDI:综合指数": IndicatorMeta(
        source="FDI",
        section="other-routes",
        origin_region="China",
        destination="综合",
        unit="点",
        route_code="FDI:综合指数",
    ),
    "FDI:运价指数": IndicatorMeta(
        source="FDI",
        section="other-routes",
        origin_region="China",
        destination="综合",
        unit="点",
        route_code="FDI:运价指数",
    ),
    "FDI:租金指数": IndicatorMeta(
        source="FDI",
        section="other-routes",
        origin_region="China",
        destination="综合",
        unit="点",
        route_code="FDI:租金指数",
    ),
    "FDI:租金指数:海岬型船": IndicatorMeta(
        source="FDI",
        section="other-routes",
        origin_region="China",
        destination="综合",
        unit="点",
        route_code="FDI:租金指数:海岬型船",
    ),
    "FDI:租金指数:巴拿马型船": IndicatorMeta(
        source="FDI",
        section="other-routes",
        origin_region="China",
        destination="综合",
        unit="点",
        route_code="FDI:租金指数:巴拿马型船",
    ),
    "FDI:租金指数:超灵便型船": IndicatorMeta(
        source="FDI",
        section="other-routes",
        origin_region="China",
        destination="综合",
        unit="点",
        route_code="FDI:租金指数:超灵便型船",
    ),
    # ═══════════════════════════════════════════════════════════════════════════
    # S2: 中-欧航线 (china-europe)
    # ═══════════════════════════════════════════════════════════════════════════
    # -- CICFI 欧洲/地中海 --
    "CICFI:综合指数": IndicatorMeta(
        source="CICFI",
        section="china-europe",
        origin_region="China",
        destination="Europe",
        unit="点",
        route_code="CICFI:综合指数",
    ),
    "CICFI:欧洲航线": IndicatorMeta(
        source="CICFI",
        section="china-europe",
        origin_region="China",
        destination="Europe",
        unit="点",
        route_code="CICFI:欧洲航线",
    ),
    "CICFI:地中海航线": IndicatorMeta(
        source="CICFI",
        section="china-europe",
        origin_region="China",
        destination="Europe",
        unit="点",
        route_code="CICFI:地中海航线",
    ),
    # -- SCFI 综合指数 --
    "SCFI:综合指数": IndicatorMeta(
        source="SCFI",
        section="china-europe",
        origin_region="China",
        destination="Europe",
        unit="点",
        route_code="SCFI:综合指数",
    ),
    # -- 即期运价（欧线） --
    "主要航线即期运价:综合运价": IndicatorMeta(
        source="SPOT",
        section="china-europe",
        origin_region="China",
        destination="Europe",
        unit="美元/四十英尺标准箱",
        route_code="SPOT:综合运价",
    ),
    "主要航线即期运价:上海-鹿特丹": IndicatorMeta(
        source="SPOT",
        section="china-europe",
        origin_region="China",
        destination="Europe",
        unit="美元/四十英尺标准箱",
        route_code="SPOT:上海-鹿特丹",
    ),
    "主要航线即期运价:鹿特丹-上海": IndicatorMeta(
        source="SPOT",
        section="china-europe",
        origin_region="Europe",
        destination="China",
        unit="美元/四十英尺标准箱",
        route_code="SPOT:鹿特丹-上海",
    ),
    "主要航线即期运价:上海-热那亚": IndicatorMeta(
        source="SPOT",
        section="china-europe",
        origin_region="China",
        destination="Europe",
        unit="美元/四十英尺标准箱",
        route_code="SPOT:上海-热那亚",
    ),
    # -- FBX 欧洲线 --
    "波罗的海集装箱运价指数:全球": IndicatorMeta(
        source="FBX",
        section="china-europe",
        origin_region="Global",
        destination="Global",
        unit="美元",
        route_code="FBX:全球",
    ),
    "波罗的海集装箱运价指数:中国/东亚-北欧": IndicatorMeta(
        source="FBX",
        section="china-europe",
        origin_region="China",
        destination="Europe",
        unit="美元",
        route_code="FBX:东亚-北欧",
    ),
    "波罗的海集装箱运价指数:北欧-中国/东亚": IndicatorMeta(
        source="FBX",
        section="china-europe",
        origin_region="Europe",
        destination="China",
        unit="美元",
        route_code="FBX:北欧-东亚",
    ),
    "波罗的海集装箱运价指数:中国/东亚-地中海": IndicatorMeta(
        source="FBX",
        section="china-europe",
        origin_region="China",
        destination="Europe",
        unit="美元",
        route_code="FBX:东亚-地中海",
    ),
    "波罗的海集装箱运价指数:地中海-中国/东亚": IndicatorMeta(
        source="FBX",
        section="china-europe",
        origin_region="Europe",
        destination="China",
        unit="美元",
        route_code="FBX:地中海-东亚",
    ),
    # -- SCFIS 期货（特殊处理 → scfis_futures 表） --
    "期货收盘价(活跃):SCFIS欧线": IndicatorMeta(
        source="SCFIS",
        section="china-europe",
        origin_region="China",
        destination="Europe",
        unit="点",
        route_code="SCFIS:活跃:收盘价",
    ),
    "期货结算价(活跃):SCFIS欧线": IndicatorMeta(
        source="SCFIS",
        section="china-europe",
        origin_region="China",
        destination="Europe",
        unit="点",
        route_code="SCFIS:活跃:结算价",
    ),
    "期货成交量(活跃):SCFIS欧线": IndicatorMeta(
        source="SCFIS",
        section="china-europe",
        origin_region="China",
        destination="Europe",
        unit="手",
        route_code="SCFIS:活跃:成交量",
    ),
    "期货持仓量(活跃):SCFIS欧线": IndicatorMeta(
        source="SCFIS",
        section="china-europe",
        origin_region="China",
        destination="Europe",
        unit="手",
        route_code="SCFIS:活跃:持仓量",
    ),
    "期货收盘价(连续):SCFIS欧线": IndicatorMeta(
        source="SCFIS",
        section="china-europe",
        origin_region="China",
        destination="Europe",
        unit="点",
        route_code="SCFIS:连续:收盘价",
    ),
    # ═══════════════════════════════════════════════════════════════════════════
    # S3: 中-美航线 (china-us)
    # ═══════════════════════════════════════════════════════════════════════════
    # -- CICFI 美线 --
    "CICFI:美西航线": IndicatorMeta(
        source="CICFI",
        section="china-us",
        origin_region="China",
        destination="NorthAmerica",
        unit="点",
        route_code="CICFI:美西航线",
    ),
    "CICFI:美东航线": IndicatorMeta(
        source="CICFI",
        section="china-us",
        origin_region="China",
        destination="NorthAmerica",
        unit="点",
        route_code="CICFI:美东航线",
    ),
    # -- FBX 中美线 --
    "波罗的海运费指数:全球集装箱(FBX)": IndicatorMeta(
        source="FBX",
        section="china-us",
        origin_region="Global",
        destination="Global",
        unit="美元",
        route_code="FBX:全球集装箱",
    ),
    "波罗的海集装箱运价指数:中国/东亚-北美西海岸": IndicatorMeta(
        source="FBX",
        section="china-us",
        origin_region="China",
        destination="NorthAmerica",
        unit="美元",
        route_code="FBX:东亚-北美西",
    ),
    "波罗的海集装箱运价指数:北美西海岸-中国/东亚": IndicatorMeta(
        source="FBX",
        section="china-us",
        origin_region="NorthAmerica",
        destination="China",
        unit="美元",
        route_code="FBX:北美西-东亚",
    ),
    "波罗的海集装箱运价指数:中国/东亚-北美东海岸": IndicatorMeta(
        source="FBX",
        section="china-us",
        origin_region="China",
        destination="NorthAmerica",
        unit="美元",
        route_code="FBX:东亚-北美东",
    ),
    "波罗的海集装箱运价指数:北美东海岸-中国/东亚": IndicatorMeta(
        source="FBX",
        section="china-us",
        origin_region="NorthAmerica",
        destination="China",
        unit="美元",
        route_code="FBX:北美东-东亚",
    ),
    "波罗的海集装箱运价指数:北美东海岸-北欧": IndicatorMeta(
        source="FBX",
        section="china-us",
        origin_region="NorthAmerica",
        destination="Europe",
        unit="美元",
        route_code="FBX:北美东-北欧",
    ),
    "波罗的海集装箱运价指数:北欧-北美东海岸": IndicatorMeta(
        source="FBX",
        section="china-us",
        origin_region="Europe",
        destination="NorthAmerica",
        unit="美元",
        route_code="FBX:北欧-北美东",
    ),
    # -- 即期运价（美线） --
    "主要航线即期运价:上海-洛杉矶": IndicatorMeta(
        source="SPOT",
        section="china-us",
        origin_region="China",
        destination="NorthAmerica",
        unit="美元/四十英尺标准箱",
        route_code="SPOT:上海-洛杉矶",
    ),
    "主要航线即期运价:洛杉矶-上海": IndicatorMeta(
        source="SPOT",
        section="china-us",
        origin_region="NorthAmerica",
        destination="China",
        unit="美元/四十英尺标准箱",
        route_code="SPOT:洛杉矶-上海",
    ),
    "主要航线即期运价:上海-纽约": IndicatorMeta(
        source="SPOT",
        section="china-us",
        origin_region="China",
        destination="NorthAmerica",
        unit="美元/四十英尺标准箱",
        route_code="SPOT:上海-纽约",
    ),
    "主要航线即期运价:纽约-鹿特丹": IndicatorMeta(
        source="SPOT",
        section="china-us",
        origin_region="NorthAmerica",
        destination="Europe",
        unit="美元/四十英尺标准箱",
        route_code="SPOT:纽约-鹿特丹",
    ),
    "主要航线即期运价:鹿特丹-纽约": IndicatorMeta(
        source="SPOT",
        section="china-us",
        origin_region="Europe",
        destination="NorthAmerica",
        unit="美元/四十英尺标准箱",
        route_code="SPOT:鹿特丹-纽约",
    ),
    # ═══════════════════════════════════════════════════════════════════════════
    # S4: 其他航线 (other-routes)
    # ═══════════════════════════════════════════════════════════════════════════
    # -- CICFI 剩余航线 --
    "CICFI:澳新航线": IndicatorMeta(
        source="CICFI",
        section="other-routes",
        origin_region="China",
        destination="Oceania",
        unit="点",
        route_code="CICFI:澳新航线",
    ),
    "CICFI:日本航线": IndicatorMeta(
        source="CICFI",
        section="other-routes",
        origin_region="China",
        destination="EastAsia",
        unit="点",
        route_code="CICFI:日本航线",
    ),
    "CICFI:韩国航线": IndicatorMeta(
        source="CICFI",
        section="other-routes",
        origin_region="China",
        destination="EastAsia",
        unit="点",
        route_code="CICFI:韩国航线",
    ),
    "CICFI:东南亚航线": IndicatorMeta(
        source="CICFI",
        section="other-routes",
        origin_region="China",
        destination="SoutheastAsia",
        unit="点",
        route_code="CICFI:东南亚航线",
    ),
    "CICFI:南非航线": IndicatorMeta(
        source="CICFI",
        section="other-routes",
        origin_region="China",
        destination="Africa",
        unit="点",
        route_code="CICFI:南非航线",
    ),
    "CICFI:南美航线": IndicatorMeta(
        source="CICFI",
        section="other-routes",
        origin_region="China",
        destination="SouthAmerica",
        unit="点",
        route_code="CICFI:南美航线",
    ),
    "CICFI:东西非航线": IndicatorMeta(
        source="CICFI",
        section="other-routes",
        origin_region="China",
        destination="Africa",
        unit="点",
        route_code="CICFI:东西非航线",
    ),
    "CICFI:波红航线": IndicatorMeta(
        source="CICFI",
        section="other-routes",
        origin_region="China",
        destination="MiddleEast",
        unit="点",
        route_code="CICFI:波红航线",
    ),
    # -- TSI --
    "天津航运指数(TSI)": IndicatorMeta(
        source="TSI",
        section="other-routes",
        origin_region="China",
        destination="综合",
        unit="点",
        route_code="TSI:综合指数",
    ),
    # -- TCI 综合及分航线指数 --
    "北方国际集装箱运价指数(TCI)": IndicatorMeta(
        source="TCI",
        section="other-routes",
        origin_region="China",
        destination="综合",
        unit="点",
        route_code="TCI:综合指数",
    ),
    "TCI:天津-欧洲基本港": IndicatorMeta(
        source="TCI",
        section="other-routes",
        origin_region="China",
        destination="Europe",
        unit="点",
        route_code="TCI:天津-欧洲",
    ),
    "TCI:天津-地中海东部基本港": IndicatorMeta(
        source="TCI",
        section="other-routes",
        origin_region="China",
        destination="Europe",
        unit="点",
        route_code="TCI:天津-地中海东部",
    ),
    "TCI:天津-地中海西部基本港": IndicatorMeta(
        source="TCI",
        section="other-routes",
        origin_region="China",
        destination="Europe",
        unit="点",
        route_code="TCI:天津-地中海西部",
    ),
    "TCI:天津-美国西岸基本港": IndicatorMeta(
        source="TCI",
        section="other-routes",
        origin_region="China",
        destination="NorthAmerica",
        unit="点",
        route_code="TCI:天津-美西",
    ),
    "TCI:天津-美国东岸基本港": IndicatorMeta(
        source="TCI",
        section="other-routes",
        origin_region="China",
        destination="NorthAmerica",
        unit="点",
        route_code="TCI:天津-美东",
    ),
    "TCI:天津-南美西基本港": IndicatorMeta(
        source="TCI",
        section="other-routes",
        origin_region="China",
        destination="SouthAmerica",
        unit="点",
        route_code="TCI:天津-南美西",
    ),
    "TCI:天津-南美东基本港": IndicatorMeta(
        source="TCI",
        section="other-routes",
        origin_region="China",
        destination="SouthAmerica",
        unit="点",
        route_code="TCI:天津-南美东",
    ),
    "TCI:天津-中南美基本港": IndicatorMeta(
        source="TCI",
        section="other-routes",
        origin_region="China",
        destination="SouthAmerica",
        unit="点",
        route_code="TCI:天津-中南美",
    ),
    "TCI:天津-日本关西基本港": IndicatorMeta(
        source="TCI",
        section="other-routes",
        origin_region="China",
        destination="EastAsia",
        unit="点",
        route_code="TCI:天津-日本关西",
    ),
    "TCI:天津-日本关东基本港": IndicatorMeta(
        source="TCI",
        section="other-routes",
        origin_region="China",
        destination="EastAsia",
        unit="点",
        route_code="TCI:天津-日本关东",
    ),
    "TCI:天津-韩国釜山": IndicatorMeta(
        source="TCI",
        section="other-routes",
        origin_region="China",
        destination="EastAsia",
        unit="点",
        route_code="TCI:天津-韩国釜山",
    ),
    "TCI:天津-韩国仁川": IndicatorMeta(
        source="TCI",
        section="other-routes",
        origin_region="China",
        destination="EastAsia",
        unit="点",
        route_code="TCI:天津-韩国仁川",
    ),
    "TCI:天津-东南亚巴生": IndicatorMeta(
        source="TCI",
        section="other-routes",
        origin_region="China",
        destination="SoutheastAsia",
        unit="点",
        route_code="TCI:天津-东南亚巴生",
    ),
    "TCI:天津-东南亚胡志明": IndicatorMeta(
        source="TCI",
        section="other-routes",
        origin_region="China",
        destination="SoutheastAsia",
        unit="点",
        route_code="TCI:天津-东南亚胡志明",
    ),
    "TCI:天津-波斯湾基本港": IndicatorMeta(
        source="TCI",
        section="other-routes",
        origin_region="China",
        destination="MiddleEast",
        unit="点",
        route_code="TCI:天津-波斯湾",
    ),
    "TCI:天津-印巴基本港": IndicatorMeta(
        source="TCI",
        section="other-routes",
        origin_region="China",
        destination="MiddleEast",
        unit="点",
        route_code="TCI:天津-印巴",
    ),
    "TCI:天津-南非基本港": IndicatorMeta(
        source="TCI",
        section="other-routes",
        origin_region="China",
        destination="Africa",
        unit="点",
        route_code="TCI:天津-南非",
    ),
    "TCI:天津-东非基本港": IndicatorMeta(
        source="TCI",
        section="other-routes",
        origin_region="China",
        destination="Africa",
        unit="点",
        route_code="TCI:天津-东非",
    ),
    "TCI:天津-西非基本港": IndicatorMeta(
        source="TCI",
        section="other-routes",
        origin_region="China",
        destination="Africa",
        unit="点",
        route_code="TCI:天津-西非",
    ),
    # -- FBX 南美线 --
    "波罗的海集装箱运价指数:欧洲-南美东海岸": IndicatorMeta(
        source="FBX",
        section="other-routes",
        origin_region="Europe",
        destination="SouthAmerica",
        unit="美元",
        route_code="FBX:欧洲-南美东",
    ),
    "波罗的海集装箱运价指数:欧洲-南美西海岸": IndicatorMeta(
        source="FBX",
        section="other-routes",
        origin_region="Europe",
        destination="SouthAmerica",
        unit="美元",
        route_code="FBX:欧洲-南美西",
    ),
}

# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 索引表 —— 加速 lookup 和 section 查询
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

# 按 section 分组 → source 去重列表
_SECTION_SOURCES: dict[str, list[str]] = {}
for _meta in INDICATOR_REGISTRY.values():
    _SECTION_SOURCES.setdefault(_meta.section, [])
    if _meta.source not in _SECTION_SOURCES[_meta.section]:
        _SECTION_SOURCES[_meta.section].append(_meta.source)


def lookup(indicator_name: str) -> IndicatorMeta | None:
    """根据 Excel Row2 中的指标名称查找对应的元数据。

    Args:
        indicator_name: Excel 中的指标名称（如 "波罗的海运费指数:干散货(BDI)"）

    Returns:
        IndicatorMeta 或 None（如果指标未注册）
    """
    return INDICATOR_REGISTRY.get(indicator_name)


def get_section_sources(section_key: str) -> list[str]:
    """获取某个 Section 包含的所有数据来源（去重）。

    Args:
        section_key: Section key（如 "global-dry-bulk", "china-europe"）

    Returns:
        数据来源列表（如 ["BDI", "BDTI", "CDFI"]）
    """
    return _SECTION_SOURCES.get(section_key, [])


def get_all_sections() -> list[str]:
    """获取所有已注册的 Section key。

    Returns:
        Section key 列表
    """
    return list(_SECTION_SOURCES.keys())


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# SCFIS 指标名称集合 —— 用于快速判断是否为期货指标
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

SCFIS_INDICATOR_NAMES: set[str] = {name for name, meta in INDICATOR_REGISTRY.items() if meta.source == "SCFIS"}
