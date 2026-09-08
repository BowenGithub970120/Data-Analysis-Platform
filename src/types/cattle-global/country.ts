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
} from './common'
import type { GrainFuturesSeries } from './climate'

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

// ── CP5 T08.1: 6 国 tab 补全（DB 有但前端没做可视化）──

/** 屠宰按年龄 / 物种（乌拉圭）—— 堆叠柱 */
export interface SlaughterByAgeItem {
  date: string
  category: string
  head: number
}

/** 屠宰按物种（乌拉圭）—— 双线（cabezas + cabezas_py）*/
export interface SlaughterByEspecieItem {
  date: string
  category: string
  cabezas: number
  cabezas_py: number
}

/** 屠宰按重量/出肉率（乌拉圭）—— 4 段折线 */
export interface PesoCategoriaItem {
  date: string
  category: string
  kgPie: number
  kg4ta: number
  yield: number
}

/** 出口按大洲（乌拉圭）—— 矩形树图 */
export interface ExportByMercadoItem {
  name: string
  value: number
}

/** 出口按产品（乌拉圭）—— 月度时间序列堆叠（按 n1 顶层分类）*/
export interface ExportByProductoItem {
  date: string
  categories: Record<string, number>
}

/** 出口按出口商（乌拉圭）—— Top 15 月度时间序列堆叠 */
export interface ExportByExporterItem {
  date: string
  categories: Record<string, number>
}

/** 出口月度演变（乌拉圭）—— 堆叠柱（bovinos/ovinos/otros）*/
export interface ExportEvolucionItem {
  date: string
  bovinos: number
  ovinos: number
  otros: number
  total: number
}

// ── CP6 T09.1: 乌拉圭 INAC 扩展覆盖（6 个新 PBI 报告表）图表数据类型 ──

/**
 * 乌拉圭官方 IPC（ine_ipc，INE 国家统计所直采）—— 月度单序列。
 *
 * INE 官方 IPC，基期 Base Octubre 2022=100（2024-12≈114.32）。
 * 乌拉圭 CPI 唯一权威来源。
 * var12m 为官方「Acum. 12 meses」同比变动（%）。
 */
export interface UyIneIpcItem {
  date: string
  indice: number
  varMensual: number | null
  var12m: number | null
}

/** 乌拉圭马匹价格（inac_precios_equinos）—— 单线（USD/kg en pie, ParametroPeso≥380）*/
export interface UyEquinosPriceItem {
  date: string
  kgPriceUsd: number
}

/** 乌拉圭活牛价殖比周度（inac_rhe_bovinos）—— 多线（Novillo/Vacas 含历史基线）*/
export interface UyRheBovinoItem {
  date: string
  series: string
  value: number
}

/** 乌拉圭羊/牛价殖比月度（inac_rhe_ovinos）—— 多线（Cordero/Oveja gancho + Novillo/Vaca/Vaquillona 4ta）*/
export interface UyRheOvinoItem {
  date: string
  series: string
  value: number
}

/** 乌拉圭鲜皮价格（inac_precios_cuero）—— 单线（USD/kg）*/
export interface UyCueroPriceItem {
  date: string
  usdKg: number
}

/** 乌拉圭活畜出口（inac_exportacion_ganado_en_pie）—— 多线（按品类，头）*/
export interface UyGanadoEnPieItem {
  date: string
  category: string
  heads: number
  usdKg: number
}

/** 乌拉圭零售肉价（inac_precios_minorista）—— 多线（按 品类×币种）*/
export interface UyMinoristaPriceItem {
  date: string
  series: string
  precio: number
}

/** 农场产品价格（加拿大）—— 多线（按 Farm_products）*/
export interface FarmPriceSeries {
  name: string
  data: PricePoint[]
  unit: string
}

/** 牛只按州/省存栏（USA 50 州 / Canada 13 省）—— 已存在 inventoryByCountry，这里显式复用 */
export type InventoryByCountryItem = { date: string; geo: string; head: number }

/** 奶业年度（USA）—— 多指标按年 */
export interface DairyAnnualItem {
  date: string
  /** Milk cows, Milk per cow, Milk production, etc. */
  dataItem: string
  value: number
  /** 原生单位（来自 DB units 列）：'Thousand head' / 'Million pounds' 等 */
  unit?: string
  /** USDA category 分类：Production indicators / Milk and feed price indicators 等 */
  category?: string
}

/** 50 州奶用母牛（USA）—— 按州堆叠 */
export interface DairyByStateItem {
  date: string
  state: string
  value: number
}

/** 奶品供给（USA）—— 多线（product × category）*/
export interface DairySupplySeries {
  name: string
  data: PricePoint[]
}

/** 批发价多线（USA）—— Beef/Pork/Turkeys/Lamb 切档 */
export interface WholesalePriceSeries {
  name: string
  data: PricePoint[]
  unit: string
}

/** 肉类产量多指标（USA）—— Cold storage / Commercial production / Federally inspected */
export interface MeatStatSeries {
  name: string
  data: PricePoint[]
  unit: string
}

/** 育肥成本多线（USA）—— High Plains 区域 × attribute */
export interface CattleFeedingSeries {
  name: string
  data: PricePoint[]
  unit: string
}

/** 母牛存栏演变（USA）—— 1月1日 × attribute */
export interface HeifersHerdItem {
  date: string
  attribute: string
  value: number
  /** 原生单位（'1,000 head' 等） */
  unit?: string
}

/** 州肉品产量（澳大利亚）—— 9 州 × meat type */
export interface StateMeatProdItem {
  date: string
  state: string
  value: number
}

/** 出口价格指数多指标（澳大利亚）—— 1989-至今 季度 */
export interface AusPriceIdxItem {
  date: string
  index: string
  value: number
}

/** AUS 屠宰 vs 肉产双线数据 */
export interface AusSlaughterVsMeatSeries {
  slaughter: { name: string; data: PricePoint[] }
  production: { name: string; data: PricePoint[] }
}

/** 屠宰按畜种/地区（新西兰）—— 周度 × type × area */
export interface NzSlaughterItem {
  date: string
  type: string
  area: string
  thisperiod: number
}

/** 欧盟肉品产量多指标 —— year × meat_zh */
export interface EuroMeatProdItem {
  date: string
  meat: string
  value: number
  /** 原生单位（来自 DB unit 列）：'KG_HD' 公斤/头 / 'THS_T' 千吨 等 */
  unit?: string
}

/** 欧盟牛奶多指标 —— year × dairyprod_zh */
export interface EuroMilkItem {
  date: string
  product: string
  value: number
  /** 原生单位（来自 DB unit 列）：'PC' 蛋白 % / 'T' 吨 等 */
  unit?: string
}

/** 乌拉圭 weekly dressing（仅 UY 30K 行，其他国家 null） */
export interface WeeklyDressingItem {
  date: string
  category: string
  head: number
  yield4th: number
  yield3rd?: number
}

// ── CP6 T09.1: 6 国 tab 全量补全字段 — 独立数据源，无则 []/null ──

/** 乌拉圭屠宰按屠宰场（inac_faena_establecimiento top 15）*/
export interface SlaughterByEstablishmentItem {
  /** 时间序列堆叠（按月聚合 Top 15 屠宰场） */
  date: string
  categories: Record<string, number>
}

/** 乌拉圭屠宰按屠宰场月度（inac_faena_establecimiento_mes — 月度单场头数堆叠）*/
export interface SlaughterByEstablecimientoMesItem {
  date: string
  establishment: string
  cabezas: number
}

/** 乌拉圭屠宰按物种×重量/出肉率（inac_faena_peso_especie）*/
export interface PesoEspecieItem {
  date: string
  species: string
  kgPie: number
  kg4ta: number
  yield: number
}

/** 乌拉圭屠宰序列（inac_faena_establecimiento_mes — 月度×屠宰场头数）*/
export interface SlaughterSerieFaenaItem {
  date: string
  establishment: string
  total: number
}

/** 乌拉圭月度体重（inac_faena_peso_categoria — 月度×类别 kg_pie/kg_4ta/rendimiento）*/
export interface MonthlyWeightsBovinosItem {
  date: string
  category: string
  liveWeight: number
  hookWeight: number
  yieldPct: number
}

/** 乌拉圭周度屠宰（inac_weekly_slaughter_bovinos — 周度 5 类）*/
export interface WeeklySlaughterBovinoItem {
  date: string
  novillos: number
  vacas: number
  vaquillonas: number
  terneros: number
  toros: number
  total: number
}

/** 乌拉圭年度屠宰按部门/类别（3 表合一 1991-至今）*/
export interface AnnualSlaughterByDeptItem {
  date: string
  department: string
  category: string
  head: number
}

/** 美国奶业多指标（usda_dairy_milk_prod — 5 data_item 年度/季度）*/
export interface DairyMilkProdItem {
  date: string
  dataItem: string
  value: number
  /** 原生单位（用于按 unit 分组） */
  unit?: string
}

/** 美国奶业状况（usda_dairy_situation — 23 data_item × 10 category）*/
export interface DairySituationItem {
  date: string
  category: string
  dataItem: string
  value: number
  /** 原生单位 */
  unit?: string
}

/** 美国育肥牛供给（usda_feeder_supply — 年度 × 16 attribute）*/
export interface FeederSupplyItem {
  date: string
  attribute: string
  value: number
  /** 原生单位 */
  unit?: string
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

// ── 6 国补全：新增类型 ──

/** EU 牛肉屠宰量（euro_meat_balance，B1000×SLAUGHT 分成员国）可视化类型 */
export interface EuroMeatBalanceResult {
  has: boolean
  latestYear: number | null
  /** EU27 总屠宰量趋势（千头） */
  eu27Trend: { date: string; value: number }[]
  /** EU27 总屠宰量趋势（千吨） */
  eu27TrendTonne: { date: string; value: number }[]
  /** 最新年各成员国屠宰量 Top15（千头） */
  topStates: { geo: string; value: number }[]
}

/** KR 韩牛等级价格序列 */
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

// ── GAP3 贸易维度（destination / origin / product） ──

/** 贸易维度键（实测仅有 destination/origin/product 三列） */
export type TradeDimension = 'destination' | 'origin' | 'product'

/**
 * GAP3：某维度的贸易额/量堆叠序列（供堆叠面积图）。
 * byValue 为本地币种百万口径，byVolume 为吨。
 */
export interface TradeByDimensionSeries {
  /** 维度键（destination / origin / product） */
  dimension: TradeDimension
  /** 贸易额堆叠：每个维度值一条 PriceSeries（本地币种，单位已在 meta 标注） */
  byValue: PriceSeries[]
  /** 贸易量堆叠：每个维度值一条 PriceSeries（吨） */
  byVolume: PriceSeries[]
}

// ── Phase 1 新增类型 ──

/** CFTC COT 持仓数据点 */
export interface CftcCotPoint {
  report_date: string
  commodity_code: string
  commodity_name: string
  managed_money_long: number
  managed_money_short: number
  prod_merc_long: number
  prod_merc_short: number
  other_rept_long: number
  other_rept_short: number
  managed_money_spread?: number
  open_interest?: number
  change_oi?: number
  conc_gross_le4_long?: number
  conc_gross_se4_short?: number
  report_type?: string
  source_report?: string
}

/** NASS 作物进度数据点 */
export interface NassCropProgressPoint {
  commodity: string
  state_code: string
  state_name: string
  year: number
  week_ending: string
  stage: string
  value: number
}

/** PDSI 干旱指数数据点 */
export interface PdsiPoint {
  date: string
  state: string
  year: number
  month: number
  pdsi: number
}

/** SPEI 数据点 */
export interface SpeiPoint {
  date: string
  region: string
  year: number
  month: number
  spei: number
}

/** NDVI 数据点 */
export interface NdviPoint {
  date: string
  region: string
  year: number
  month: number
  gwetprof: number
  evland: number
  t2m: number
}

/** AMS LMR 活牛价格数据点 */
export interface AmsLmrCattlePricePoint {
  date: string
  /** 质量等级: Prime/Choice/Select */
  quality_grade: string
  /** 体重范围 */
  weight_range: string
  /** 交易类型 */
  trade_type: string
  /** 价格类型 */
  price_type: string
  /** 均价($/cwt) */
  avg_price_cwt: number
  /** 平均屠宰率(%) */
  avg_dress_pct: number
  /** 头数 */
  head_count: number
  /** 地区 */
  region: string
}

/** AMS LMR 盒装牛肉价格数据点 */
export interface AmsLmrBoxedBeefPoint {
  date: string
  /** 切块名称（如 Choice 600-900 · Primal Rib） */
  cutout_name: string
  /** 质量等级 */
  quality_grade: string
  /** 切割类型 */
  cut_type: string
  /** 装运量 */
  load_count: number
  /** 均价($/cwt) */
  avg_price_cwt: number
  /** 周环比变化 */
  change_prev_week: number
  /** 同比变化 */
  change_prev_year: number
  /** 地区 */
  region: string
}

/** AMS LMR 盒装牛肉明细切块数据点（Choice/Select Cuts、Ground Beef、Trimmings 等） */
export interface AmsLmrBoxedBeefCutPoint {
  date: string
  /** 明细段名：Choice Cuts / Select Cuts / Choice and Select Cuts / Ground Beef / Blended Ground Beef / Beef Trimmings */
  section_name: string
  /** 具体切块描述（item_description / trim_description） */
  cut_description: string
  /** 质量等级：Choice / Select / Choice/Select */
  quality_grade: string
  /** 均价($/cwt)，后端 weighted_average */
  avg_price_cwt: number
  /** 价格区间下界($/cwt) */
  price_range_low: number
  /** 价格区间上界($/cwt) */
  price_range_high: number
  /** 成交笔数 */
  number_trades: number
  /** 总重量(lbs) */
  total_pounds: number
}

/** MARS Boxed Beef 分割肉价格数据点 */
export interface BoxedBeefPoint {
  report_date: string
  cutout_name: string
  cutout_type: string
  price_type: string
  price_dollars_per_cwt: number
  load_count: number
  change_prev_day: number | null
  change_week_ago: number | null
  change_year_ago: number | null
}

/** MARS Feeder Cattle 育肥牛拍卖价格数据点 */
export interface FeederCattlePoint {
  report_date: string
  state: string
  weight_class: string
  price_type: string
  price_dollars_per_cwt: number
  head_count: number
  change_prev_week: number | null
  change_week_ago: number | null
  change_year_ago: number | null
}

/** MARS Weekly Slaughter 周度屠宰数据点 */
export interface WeeklySlaughterPoint {
  report_date: string
  species: string
  category: string
  head_count: number
  change_prev_week: number | null
  change_prev_year: number | null
}

/** MARS Feedlot Cost 育肥成本数据点 */
export interface FeedlotCostPoint {
  report_date: string
  cost_type: string
  cost_category: string
  cost_dollars_per_head: number
  cost_dollars_per_cwt: number
  change_prev_week: number | null
  change_prev_year: number | null
}

/** NASS Cold Storage 冻肉库存数据点 */
export interface ColdStoragePoint {
  year: number
  period_type: string
  period_desc: string
  commodity_desc: string
  short_desc: string
  statisticcat_desc: string
  unit_desc: string
  value: number
  state_name: string
  state_alpha: string
  reference_period_desc: string
}

/** 美国干旱监测数据点（D0-D4 + None 六级堆叠面积图用） */
export interface DroughtMonitorPoint {
  date: string
  /** D4 — 异常干旱 */
  d4: number
  /** D3 — 极端干旱 */
  d3: number
  /** D2 — 严重干旱 */
  d2: number
  /** D1 — 中度干旱 */
  d1: number
  /** D0 — 异常干燥 */
  d0: number
  /** None — 无干旱 */
  none: number
  /** 受影响人口（万人） */
  population_affected?: number
  /** 受干旱影响总面积（平方英里） */
  area_sqmi?: number
  /** 受干旱影响总面积占比（%） */
  total_area_pct?: number
}

/** ERS Feed Grains Yearbook 饲料谷物数据点 */
export interface ErsFeedGrainPoint {
  id: number
  commodity: string
  metric: string
  unit: string
  year: number
  value: number
  source_url: string
  fetched_at: string
}

/** ERS Livestock Outlook 牛肉展望数据点 */
export interface ErsLivestockOutlookPoint {
  id: number
  category: string
  metric: string
  unit: string
  year: number
  quarter: string
  value: number
  is_forecast: boolean
  source_url: string
  fetched_at: string
}

/** NASS Cattle Inventory 牛只存栏数据点 */
export interface NassCattleInventoryPoint {
  id: number
  year: number
  period_type: string
  period_desc: string
  commodity_desc: string
  short_desc: string
  statisticcat_desc: string
  unit_desc: string
  value: number
  state_name: string
  state_alpha: string
  reference_period_desc: string
  inserted_at: string
}

/** NASS 育肥牛存栏（on feed）数据点 */
export interface NassCattleOnFeedItem {
  year: number
  /** 统计类别：INVENTORY（存栏）/ OPERATIONS（养殖场数） */
  category: string
  /** 数值（存栏=头，养殖场=个） */
  value: number
  /** 州名 */
  state: string
}

/** USA Tab 聚合数据扩展 */
export interface USAExtendedData {
  cftcCot: {
    liveCattle: CftcCotPoint[]
    feederCattle: CftcCotPoint[]
  }
  nassCropProgress: NassCropProgressPoint[]
  /** MARS Boxed Beef Cutout 分割肉价格（按 cutout_name 分组） */
  boxedBeefCutout?: BoxedBeefPoint[] | null
  /** MARS Feeder Cattle 育肥牛拍卖价格（按 weight_class 分组） */
  feederCattleMkt?: FeederCattlePoint[] | null
  /** NASS Cold Storage 冻肉库存 */
  coldStorage?: ColdStoragePoint[] | null
  /** 美国干旱监测 D0-D4 六级数据 */
  droughtMonitor?: DroughtMonitorPoint[] | null
  /** 干旱监测数据别名（供 USAFeedComposite.drought 消费，由 loader 从 droughtMonitor 映射） */
  drought?: DroughtMonitorPoint[] | null
  /** MARS P1 市场深度（Weekly Slaughter / Feedlot Cost） */
  marketDepth?: {
    weeklySlaughter?: WeeklySlaughterPoint[] | null
    feedlotCost?: FeedlotCostPoint[] | null
  } | null
  /** ERS Feed Grains Yearbook 饲料谷物数据 */
  ersFeedGrains?: ErsFeedGrainPoint[] | null
  /** ERS Livestock Outlook 牛肉展望数据 */
  ersLivestockOutlook?: ErsLivestockOutlookPoint[] | null
  /** NASS Cattle Inventory 牛只存栏数据 */
  nassCattleInventory?: NassCattleInventoryPoint[] | null
  /** 谷物期货数据（玉米/小麦/大豆，从 climate.db 拉取，供 USAFeedComposite 使用） */
  grainFutures?: GrainFuturesSeries[]
  /** AMS LMR 活牛价格 */
  amsLmrCattlePrices?: AmsLmrCattlePricePoint[] | null
  /** AMS LMR 盒装牛肉价格 */
  amsLmrBoxedBeef?: AmsLmrBoxedBeefPoint[] | null
  /** AMS LMR 盒装牛肉明细切块（Choice/Select Cuts、Ground Beef、Trimmings 等） */
  amsLmrBoxedBeefCuts?: AmsLmrBoxedBeefCutPoint[] | null
}

/** COMTRADE 贸易流向数据点（桑基图用） */
export interface ComtradeFlowPoint {
  reporter: string
  partner: string
  commodity: string
  flow: 'export' | 'import'
  value_usd: number
  netweight_kg: number
  year: number
  month: number
}

/** FAO 供需平衡数据点（分组柱状图用） */
export interface FaoSupplyDemandPoint {
  country: string
  year: number
  production_tonnes: number
  imports_tonnes: number
  exports_tonnes: number
  domestic_supply_tonnes: number
  stock_variation_tonnes: number
  per_capita_kg: number
  /**
   * 牛肉生产者价格（USD/吨）。
   * 后端 fao_router.py 将 Producer Price (USD/tonne) 填充进 production_tonnes，
   * global-aggregator 归一化为本字段，供 FaoSection 只画价格序列。
   */
  price_usd_per_tonne?: number
}

/** D4 全球贸易数据记录（6 国通用） */
export interface CountryTradeRecord {
  id?: number
  report_date: string
  partner_country?: string
  commodity?: string
  value?: number
  quantity_kg?: number
  currency?: string
  flow?: string
}

// ── EU Tab 补全：后端有但前端没做图 ──

/** USDA PSD 供需平衡表数据 */
export interface UsdaPsdBalanceSheetData {
  years: number[]
  beef: Array<{
    year: number
    production: number
    domesticConsumption: number
    exports: number
    imports: number
    is_forecast: boolean
  }>
  cattle: Array<{
    year: number
    beginningStocks: number
    production: number
    imports: number
    totalSupply: number
    exports: number
    totalConsumption: number
    endingStocks: number
    is_forecast: boolean
  }>
  source: string
}

/** Eurostat Comext 食品大类贸易明细（SITC 食品/饮料/烟草，非 HS6 牛肉） */
export interface ComextFoodTradeItem {
  product: string
  productName: string
  flow: 'import' | 'export'
  time: string
  value: number
  unit: string
}

/** Eurostat COMEXT 真实牛肉贸易明细（DS-045409 CN8 0201/0202/0206/1502） */
export interface EuroBeefTradeItem {
  product: string
  productName: string
  flow: 'import' | 'export'
  time: string
  value: number
  unit: string
}

/** Eurostat 价格指数 */
export interface PriceIndexItem {
  year: number
  month: number
  period: string
  item: string
  value: number
  unit: string
}
