/**
 * 国家聚合结果 CountryAggregatedData 及其细分类型（乳制品分组 / 屠宰细分 / 品级-地区-品类拆分）
 *
 * 从 types/cattle-global/country.ts（1074 行单体）按国别/主题拆分而来。
 * 原文件退化为 barrel（export *），对外类型 API 完全不变。
 */

import type {
  CountryId,
  KpiItem,
  PricePoint,
  PriceSeries,
  ChartMeta,
  OHLCPoint,
  CalendarHeatmapPoint,
  ProductionItem,
  ProductionStackItem,
  TradeFlowItem,
  TradePartnerItem,
  NetTradeItem
} from '../common'
import type { FarmPriceSeries } from './canada'
import type {
  ComextFoodTradeItem,
  EuroBeefTradeItem,
  EuroMeatBalanceResult,
  EuroMeatProdItem,
  EuroMilkItem,
  PriceIndexItem
} from './eu'
import type {
  AusPriceIdxItem,
  AusSlaughterVsMeatSeries,
  NzSlaughterItem,
  StateMeatProdItem
} from './oceania'
import type { TradeByDimensionSeries, UsdaPsdBalanceSheetData } from './trade'
import type {
  AnnualSlaughterByDeptItem,
  ExportByExporterItem,
  ExportByMercadoItem,
  ExportByProductoItem,
  ExportEvolucionItem,
  MonthlyWeightsBovinosItem,
  PesoCategoriaItem,
  PesoEspecieItem,
  SlaughterByAgeItem,
  SlaughterByEspecieItem,
  SlaughterByEstablecimientoMesItem,
  SlaughterByEstablishmentItem,
  SlaughterSerieFaenaItem,
  UyCueroPriceItem,
  UyEquinosPriceItem,
  UyGanadoEnPieItem,
  UyIneIpcItem,
  UyMinoristaPriceItem,
  UyRheBovinoItem,
  UyRheOvinoItem,
  WeeklySlaughterBovinoItem
} from './uruguay'
import type {
  AmsLmrBoxedBeefPoint,
  AmsLmrCattlePricePoint,
  CattleFeedingSeries,
  DairyAnnualItem,
  DairyByStateItem,
  DairyMilkProdItem,
  DairySituationItem,
  DairySupplySeries,
  FeederSupplyItem,
  HeifersHerdItem,
  MeatStatSeries,
  NassCattleOnFeedItem,
  USAExtendedData,
  WholesalePriceSeries
} from './usa'

/**
 * 乳制品按产品分组的系列数据。
 * 每个产品对应一组按成员国分线的 PriceSeries，用于前端产品选择器 + 多线趋势图。
 */
export interface DairyProductGroup {
  /** 产品原始名称（如 "BUTTER", "Raw milk"） */
  productName: string
  /** 产品中文标签（如 "黄油", "原料奶"） */
  productLabel: string
  /** 各成员国的价格时序系列 */
  series: PriceSeries[]
}
export interface WeeklyDressingItem {
  date: string
  category: string
  head: number
  yield4th: number
  yield3rd?: number
}
// ── CP3 T06.1: 屠宰细分（R-05 6 表 → data.midstream.slaughter subkey，架构 §8.2）──
/** 美国 R-05 6 表屠宰细分。加拿大/新西兰为 null，其他 6 国为数组。 */
export interface SlaughterDetail {
  /** usda_slaughter_pct_change 屠宰同比 */
  pctChange: ProductionItem[]
  /** usda_slaughter_calves_commercial 犊牛商业屠宰 */
  calvesCommercial: ProductionItem[]
  /** usda_slaughter_hogs_fi 生猪屠宰 */
  hogsFi: ProductionItem[]
  /** usda_slaughter_sheep_fi 绵羊屠宰 */
  sheepFi: ProductionItem[]
  /** usda_slaughter_red_meat_comm 红肉商业屠宰 */
  redMeatComm: ProductionItem[]
  /** usda_livestock_slaughter 牲畜屠宰汇总 */
  livestockSummary: ProductionItem[]
}

// ── 国家聚合数据 ──

export interface CountryAggregatedData {
  countryId: CountryId
  /** 数据截断/跨源失败等告警信息 */
  warnings: string[]
  overview: {
    kpis: KpiItem[]
    priceTrend: PricePoint[]
    priceTrendMeta: ChartMeta
    slaughterProduction: ProductionItem[]
    slaughterProductionMeta: ChartMeta
    inventory: ProductionItem[]
    /** 存栏元数据；乌拉圭无存栏数据时为 undefined（由 fetcher 的 inventory 可选键决定） */
    inventoryMeta?: ChartMeta
  }
  price: {
    multiLine: PriceSeries[]
    multiLineMeta: ChartMeta
    ohlc: OHLCPoint[]
    ohlcMeta: ChartMeta
    calendarHeatmap: CalendarHeatmapPoint[]
    calendarHeatmapMeta: ChartMeta
    /** 下游价格元数据 */
    pricesMeta: ChartMeta
    /** 下游价格（EU/NZ = null，其他 = PricePoint[]） */
    prices: PricePoint[] | null
  }
  production: {
    stacked: ProductionStackItem[]
    stackedMeta: ChartMeta
    area: PricePoint[]
    areaMeta: ChartMeta
    dualLine: { name: string; data: PricePoint[] }[]
    dualLineMeta: ChartMeta
    /** 周度产量（美国 B15 0 行时为 []，EmptyState insufficient-data） */
    weekly: ProductionItem[]
  }
  /** 中游（屠宰 / 存栏）—— CP3 T06.1 新增。 */
  midstream: {
    /** 屠宰细分（R-05 6 表）—— CA/NZ = null，其他 = SlaughterDetail */
    slaughter: SlaughterDetail | null
    /** 存栏（年度）—— 全部 6 国 = ProductionItem[]（CP4 新增按国家畜种切换） */
    inventory: ProductionItem[] | null
    /**
     * 存栏按畜种细分（按年龄段/类别）—— 6 国切换面板
     * 各国可用的畜种分类不同：
     *   乌拉圭：Novillos/Terneros/Vacas/Toros
     *   欧盟：  活牛总计/1-2岁公牛/2岁以上公牛/2岁以上母牛
     *   美国：  ALL CLASSES/COWS/COWS BEEF/COWS MILK/HEIFERS/STEERS/CALVES
     *   加拿大：Total cattle (excluding calves)/Beef cows
     *   澳大利亚：Cattle (excl. calves)/Calves
     *   新西兰：Beef cows/Breeding bulls/Steers
     * 统一使用 animals_zh / class / category 等原生字段值；翻译在前端 STACKED_LABEL_MAP
     */
    inventoryByCategory?: Array<{ date: string; category: string; head: number }>
    /**
     * 存栏按国家分（25 国 / 50 州 / 13 省 等）—— 切换面板
     * 统一使用 geo_zh / state_alpha / GEO 等原生字段值
     */
    inventoryByCountry?: Array<{ date: string; geo: string; head: number }>
  }
  trade: {
    mixed: TradeFlowItem[]
    mixedMeta: ChartMeta
    partners: TradePartnerItem[]
    partnersMeta: ChartMeta
    netTrade: NetTradeItem[]
    netTradeMeta: ChartMeta
  }
  /** 乌拉圭 weekly dressing（仅 UY 30K 行，其他国家 null） */
  weeklyDressing?: WeeklyDressingItem[] | null
  /** Phase 1: USA 专属扩展数据（CFTC/NASS） */
  usaExtended?: USAExtendedData | null
  /** 澳大利亚 MLA 专属数据（仅 Australia Tab，其他国 null） */
  mlaData?: Record<string, unknown> | null
  /** 英国专属数据（仅 Europe Tab 内嵌展示养殖/屠宰/消费三段，其他国 null） */
  ukData?: CountryAggregatedData | null
  /** CP5 T08.1: 6 国 tab 补全字段 — 所有字段本国 DB 缺则 []/null，绝不混用跨源兜底 */
  extended: {
    /** 屠宰按年龄（乌拉圭 inac_faena_edad）*/
    slaughterByAge: SlaughterByAgeItem[]
    /** 屠宰按物种（乌拉圭 inac_faena_especie）*/
    slaughterByEspecie: SlaughterByEspecieItem[]
    /** 屠宰按重量/出肉率（乌拉圭 inac_faena_peso_categoria）*/
    pesoCategoria: PesoCategoriaItem[]
    /** 出口按大洲（乌拉圭 inac_exportacion_mercados）*/
    exportByMercado: ExportByMercadoItem[]
    /** 出口按产品（乌拉圭 inac_exportacion_producto）*/
    exportByProducto: ExportByProductoItem[]
    /** 出口按出口商（乌拉圭 inac_exportacion_exportador top 15）*/
    exportByExporter: ExportByExporterItem[]
    /** 出口月度演变（乌拉圭 inac_exportacion_evolucion）*/
    exportEvolucion: ExportEvolucionItem[]
    /** 农场产品价格多线（加拿大 farm_prices，原 statcan_farm_product_prices）*/
    farmPrices: FarmPriceSeries[]
    /** 加拿大饲料作物种植面积多线（statcan_crop_acreage 玉米/大豆）*/
    canadaCropAcreage: PriceSeries[]
    /** 加拿大种子压榨量多线（statcan_seed_crush 大豆/菜籽）*/
    canadaSeedCrush: PriceSeries[]
    /** USA 奶业年度多指标（usda_dairy_annual）*/
    dairyAnnual: DairyAnnualItem[]
    /** USA 50 州奶用母牛（usda_dairy_cows_state）*/
    dairyByState: DairyByStateItem[]
    /** USA 奶品供给多线（usda_dairy_milk_supply + usda_dairy_product_supply）*/
    dairySupply: DairySupplySeries[]
    /** USA 批发价多线（usda_wholesale_prices 切 Beef/Pork）*/
    wholesalePrices: WholesalePriceSeries[]
    /** USA 肉类产量多指标（usda_meat_stats）*/
    meatStats: MeatStatSeries[]
    /** USA 育肥成本多线（usda_cattle_feeding）*/
    cattleFeeding: CattleFeedingSeries[]
    /** USA 母牛存栏演变（usda_heifers_herd）*/
    heifersHerd: HeifersHerdItem[]
    /** AUS 州肉品产量（aus_meat_prod_v2）*/
    stateMeatProd: StateMeatProdItem[]
    /** AUS 出口价格指数多指标（aus_export_price_idx）*/
    ausExportPriceIdx: AusPriceIdxItem[]
    /** NZ 周度屠宰按 type（nz_weekly_slaughter）*/
    nzSlaughterByType: NzSlaughterItem[]
    /** EU 肉品产量多指标（euro_meat_prod）*/
    euroMeatProd: EuroMeatProdItem[]
    /** EU 牛奶多指标（euro_milk）*/
    euroMilk: EuroMilkItem[]
    // ── CP6 T09.1: 6 国全量补全（独立数据源，无则 []） ──
    /** URU 屠宰按屠宰场 top 15（inac_faena_establecimiento）*/
    slaughterByEstablishment: SlaughterByEstablishmentItem[]
    /** URU 屠宰按屠宰场月度（inac_faena_establecimiento_mes）*/
    slaughterByEstablecimientoMes: SlaughterByEstablecimientoMesItem[]
    /** URU 屠宰按物种×重量/出肉率（inac_faena_peso_especie）*/
    pesoEspecie: PesoEspecieItem[]
    /** URU 屠宰序列（inac_faena_establecimiento_mes）*/
    slaughterSerieFaena: SlaughterSerieFaenaItem[]
    /** URU 月度体重（inac_faena_peso_categoria）*/
    monthlyWeightsBovinos: MonthlyWeightsBovinosItem[]
    /** URU 周度屠宰（inac_weekly_slaughter_bovinos）*/
    weeklySlaughterBovinos: WeeklySlaughterBovinoItem[]
    /** URU 年度屠宰按部门（3 表合一 1991-至今）*/
    annualSlaughterByDept: AnnualSlaughterByDeptItem[]
    /** URU 年度屠宰按省份 pivot（3 张年度明细表反透视，取代原 tabla_din_mica_1）*/
    slaughterByDeptPivot: ProductionStackItem[]
    /** USA 奶业多指标（usda_dairy_milk_prod）*/
    dairyMilkProd: DairyMilkProdItem[]
    /** USA 奶业状况（usda_dairy_situation）*/
    dairySituation: DairySituationItem[]
    /** USA 育肥牛供给（usda_feeder_supply）*/
    feederSupply: FeederSupplyItem[]
    // ── 5 国全量补全（2026-07-09 新增） ──
    /** USA 屠宰按年（usda_livestock_slaughter）—— 与 B4 重复但更详细，按 attribute_desc 分类 */
    usaSlaughterByYear: ProductionStackItem[]
    /** AUS 屠宰量 vs 肉产量（双轴） */
    ausSlaughterVsMeat: AusSlaughterVsMeatSeries
    /** NZL 周度屠宰（按类型：牛） */
    nzSlaughterByTypeAndArea: ProductionStackItem[]
    /** AUS 出口按品类（HS 码 × 26 年，UN Comtrade）*/
    ausExportByHsCode: ProductionStackItem[]
    /** FAO 饲料原料价格（玉米/大豆/小麦/大麦/燕麦/高粱，USD/tonne） */
    foragePriceUsd: PriceSeries[]
    /** FAO 饲料原料价格指数（PPI） */
    foragePricePpi: PriceSeries[]
    /** USA 各州PDSI干旱指数（从climate.db拉取） */
    usaPdsi: { date: string; state: string; value: number }[]
    /** Agridata EU 活牛价格（27 成员国堆积图，仅 europe 有值） */
    agridataLivePrices?: PriceSeries[]
    /** Agridata EU 谷物价格（27 成员国堆积图，仅 europe 有值） */
    agridataCereals?: PriceSeries[]
    /** Agridata EU 胴体价格（27 成员国多折线图，仅 europe 有值） */
    agridataCarcassPrices?: PriceSeries[]
    /** AMS LMR 活牛价格（仅 USA 有值） */
    amsLmrCattlePrices?: AmsLmrCattlePricePoint[]
    /** AMS LMR 盒装牛肉价格（仅 USA 有值） */
    amsLmrBoxedBeef?: AmsLmrBoxedBeefPoint[]
    // ── EU Tab 补全：后端有但前端没做图 ──
    /** USDA PSD 供需平衡表（仅 europe 有值） */
    usdaPsdBalanceSheet?: UsdaPsdBalanceSheetData
    /** Eurostat Comext 食品大类贸易明细（SITC 食品/饮料/烟草，非 HS6 牛肉；仅 europe 有值） */
    comextFoodTrade?: ComextFoodTradeItem[]
    /** Eurostat COMEXT 真实牛肉贸易明细（DS-045409 CN8 0201/0202/0206/1502，独立单源；仅 europe 有值） */
    euroBeefTrade?: EuroBeefTradeItem[]
    /** Eurostat 屠宰按年龄/性别细分（仅 europe 有值） */
    euroSlaughterByAge?: SlaughterByAgeItem[]
    /** Eurostat 价格指数（仅 europe 有值） */
    euroPriceIndex?: PriceIndexItem[]
    /** 6 国本国价格多线（JP 和牛 / KR 韩牛 等本地采集表） */
    countryPrices?: PriceSeries[]
    /** KR 韩牛等级分解（1++/1+/1/2/3） */
    gradePrices?: GradePriceSeries[]
    /** MX/IN/ZA 按地区分解的屠宰/产量 */
    regionalBreakdown?: RegionalBreakdownItem[]
    /** 6 国按品类（category/species）分解的屠宰/产量 */
    categoryBreakdown?: CategoryBreakdownItem[]
    /** USA 育肥牛存栏（nass_cattle_on_feed 表） */
    nassCattleOnFeed?: NassCattleOnFeedItem[]
    /** GAP2：日本牛肉产量趋势（production=吨, slaughter=头）；非日本或表缺失时为 [] */
    japanEstatProduction?: ProductionItem[]
    /** GAP3：六国贸易明细按维度聚合（destination/origin/product）；非目标国为 [] */
    tradeByDimension?: TradeByDimensionSeries[]
    // ── 补全：EU 新增表可视化 ──
    /** EU 乳脂肪/蛋白含量（euro_fatprop，EU27_2020 汇总） */
    euroFatprot?: EuroMilkItem[]
    /** EU 原料奶收购价格（euro_milk_price，主要成员国多线） */
    euroMilkPrice?: PriceSeries[]
    /** EU 农作物价格指数（euro_crop_price，主要成员国多线） */
    euroCropPrice?: PriceSeries[]
    /** EU 牛肉屠宰量（euro_meat_balance，B1000×SLAUGHT 分成员国，EU27 趋势 + Top 州） */
    euroMeatBalance?: EuroMeatBalanceResult
    /** Agridata EU 乳制品价格（按产品分组，每组含各成员国多线） */
    agridataDairyPrices?: DairyProductGroup[]
    /** Agridata EU 原料奶价格（按产品分组） */
    agridataRawMilkPrices?: DairyProductGroup[]
    // ── 补全：日本 e-Stat 新增表可视化 ──
    /** 日本 e-Stat 屠宰量趋势（japan_estat_slaughter） */
    japanEstatSlaughter?: ProductionItem[]
    /** 日本 e-Stat 价格趋势（japan_estat_price） */
    japanEstatPricePoints?: PricePoint[]
    /** 日本 e-Stat 存栏量趋势（japan_estat_inventory） */
    japanEstatInventory?: ProductionItem[]
    /** 日本 e-Stat 贸易流（japan_estat_trade） */
    japanEstatTrade?: TradeFlowItem[]
    // ── UK 专属扩展字段 ──
    /** UK 零售价格（按 cut_name 分组，8 种部位） */
    ukRetailPrices?: PriceSeries[]
    /** UK 胴体价格按 EUROP 等级分组 */
    ukDeadweightByEurop?: PriceSeries[]
    /** UK 胴体价格按地区分组 */
    ukDeadweightByRegion?: PriceSeries[]
    /** UK 屠宰按类别分组 */
    ukSlaughterByCategory?: PriceSeries[]
    /** UK 屠宰按地区分组 */
    ukSlaughterByRegion?: PriceSeries[]
    /** 加拿大联邦屠宰按品类拆分（仅 Cattle，不含 Calves，月度） */
    canadaSlaughterByCategory?: CategoryBreakdownItem[]
    /**
     * 加拿大联邦**周度**屠宰按品类拆分（AAFC canada_federal_slaughter_weekly）。
     * 口径红线：上游周报 CSV 只有头数列、无产肉量列；只输出 head，不得臆造产量。
     */
    canadaWeeklySlaughter?: CategoryBreakdownItem[]
    // ── CP6 T09.1: 乌拉圭 INAC 扩展覆盖（6 个新 PBI 报告表）──
    /**
     * 乌拉圭官方 IPC（ine_ipc，INE 直采）。乌拉圭 CPI 唯一来源（INAC 转载序列已退役）。
     */
    ineIpc: UyIneIpcItem[]
    /** 乌拉圭马匹价格（inac_precios_equinos，USD/kg en pie）*/
    equinosPrice: UyEquinosPriceItem[]
    /** 乌拉圭活牛价殖比周度（inac_rhe_bovinos）*/
    rheBovinos: UyRheBovinoItem[]
    /** 乌拉圭羊/牛价殖比月度（inac_rhe_ovinos）*/
    rheOvinos: UyRheOvinoItem[]
    /** 乌拉圭鲜皮价格（inac_precios_cuero，USD/kg）*/
    cueroPrice: UyCueroPriceItem[]
    /** 乌拉圭活畜出口（inac_exportacion_ganado_en_pie，按品类）*/
    ganadoEnPieExport: UyGanadoEnPieItem[]
    /** 乌拉圭零售肉价（inac_precios_minorista，按品类×币种）*/
    minoristaPrice: UyMinoristaPriceItem[]
  }
}
export interface GradePriceSeries {
  grade: string
  data: PricePoint[]
  unit: string
}

/** 按地区（州/邦/省）分解的屠宰/产量 */
export interface RegionalBreakdownItem {
  date: string
  region: string
  head: number
}

/** 按品类（category/species）分解的屠宰/产量 */
export interface CategoryBreakdownItem {
  date: string
  category: string
  head: number
}
