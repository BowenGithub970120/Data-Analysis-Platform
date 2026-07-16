// ── 国家/地区标识 ──

/** 7 个目标国家的 source 标识 */
export type CountryId =
  | 'brazil'
  | 'argentina'
  | 'uruguay'
  | 'usa'
  | 'canada'
  | 'australia'
  | 'new_zealand'
  | 'europe'

/** 外层 Tab 名称 */
export type OuterTabName = CountryId | 'climate' | 'global' | 'china' | 'pasture'

/** 内层子 Tab 名称（产业链段维度：上游/中游/下游/出口） */
export type SubTabName = 'upstream' | 'midstream' | 'downstream' | 'trade'

// ── 外层 Tab 配置 ──

export interface OuterTabConfig {
  name: OuterTabName
  label: string
  /** 移动端短标签（用于横向滚动标签栏） */
  shortLabel?: string
  countryId: CountryId | null
  hasSubTabs: boolean
}

// ── 内层子 Tab 配置 ──

export interface SubTabConfig {
  name: SubTabName
  label: string
}

// ── KPI 数据 ──

export interface KpiItem {
  label: string
  value: number
  unit: string
  yoy: number | null
  yoyLabel: string | null
  trend: 'up' | 'down' | 'flat'
  /** 近 N 期趋势数据（用于卡片内迷你折线图 sparkline），按时间升序 */
  sparkline?: Array<{ date: string; value: number }>
  /** 数据源（用于 meta 显示） */
  source?: string
}

// ── 价格数据 ──

export interface PricePoint {
  date: string
  value: number
}

export interface PriceSeries {
  name: string
  data: PricePoint[]
  unit: string
  /** 数据频率：日度/周度/月度/季度/年度 */
  frequency?: string
  /** 数据源（中文） */
  source?: string
  /**
   * 强制 yAxis 索引（0=左轴，1=右轴）。不传时由 chart builder 按数据量级自动分配。
   * 用法：多条 series 数量级差距 > 5 倍时，把低量级放右轴避免被压扁。
   */
  yAxisIndex?: number
}

/** 图表元数据 */
export interface ChartMeta {
  /** 数据频率：日度/周度/月度/季度/年度 */
  frequency: string
  /** 数据源（中文）：如 CEPEA、USDA、OWID、COMTRADE 等 */
  source: string
  /** 计量单位（中文）：如 BRL/arroba、USD/cwt、吨、头 等 */
  unit: string
  /** 静态解读文字：指标含义 + 关键阈值 + 对牛肉/牧区的影响 */
  interpretation?: string
  /** 动态解读函数：接收最新值，返回当前状态解读 */
  interpretLatest?: (latest: number | null) => string
}

export interface OHLCPoint {
  date: string
  open: number
  high: number
  low: number
  close: number
}

export interface CalendarHeatmapPoint {
  date: string
  value: number
}

// ── 生产数据 ──

export interface ProductionItem {
  date: string
  slaughter: number
  production: number
  inventory: number
}

export interface ProductionStackItem {
  date: string
  categories: Record<string, number>
}

// ── 贸易数据 ──

export interface TradeFlowItem {
  date: string
  exportValue: number
  exportVolume: number
  importValue: number
  importVolume: number
}

export interface TradePartnerItem {
  name: string
  value: number
  parent?: string
}

export interface NetTradeItem {
  date: string
  netExport: number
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

/** 乌拉圭屠宰序列（inac_monthly_slaughter_serie_faena — 月度×屠宰场）*/
export interface SlaughterSerieFaenaItem {
  date: string
  establishment: string
  total: number
}

/** 乌拉圭月度体重（inac_monthly_weights_bovinos — 月度×类别 kg_pie/gancho/rendimiento）*/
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

/** 乌拉圭周度出肉率（inac_weekly_dressing_grafico — 2013 至今 60+ 周）*/
export interface WeeklyDressingGraficoItem {
  date: string
  yield4th: number
  yield3rd: number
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
    inventoryMeta: ChartMeta
  }
  price: {
    multiLine: PriceSeries[]
    multiLineMeta: ChartMeta
    ohlc: OHLCPoint[]
    ohlcMeta: ChartMeta
    calendarHeatmap: CalendarHeatmapPoint[]
    calendarHeatmapMeta: ChartMeta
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
    /** 农场产品价格多线（加拿大 statcan_farm_product_prices）*/
    farmPrices: FarmPriceSeries[]
    /** 加拿大按头价值多线（statcan_livestock_value_per_head）*/
    canadaLivestockValue: PriceSeries[]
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
    /** URU 屠宰序列（inac_monthly_slaughter_serie_faena）*/
    slaughterSerieFaena: SlaughterSerieFaenaItem[]
    /** URU 月度体重（inac_monthly_weights_bovinos）*/
    monthlyWeightsBovinos: MonthlyWeightsBovinosItem[]
    /** URU 周度屠宰（inac_weekly_slaughter_bovinos）*/
    weeklySlaughterBovinos: WeeklySlaughterBovinoItem[]
    /** URU 周度出肉率（inac_weekly_dressing_grafico）*/
    weeklyDressingGrafico: WeeklyDressingGraficoItem[]
    /** URU 年度屠宰按部门（3 表合一 1991-至今）*/
    annualSlaughterByDept: AnnualSlaughterByDeptItem[]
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
    /** EU 牛存栏 v1（euro_cattle_herds）—— 与 B2 herds_v2 重复但保留 v1 作为对比 */
    euroCattleHerdsV1: ProductionStackItem[]
    /** AUS 出口按品类（HS 码 × 26 年，UN Comtrade）*/
    ausExportByHsCode: ProductionStackItem[]
    /** FAO 饲料原料价格（玉米/大豆/小麦/大麦/燕麦/高粱，USD/tonne） */
    foragePriceUsd: PriceSeries[]
    /** FAO 饲料原料价格指数（PPI） */
    foragePricePpi: PriceSeries[]
    /** USA 各州PDSI干旱指数（从climate.db拉取） */
    usaPdsi: { date: string; state: string; value: number }[]
  }
}

// ── 气候 Tab Section 重组 v2.0 新增类型 ──

/** ENSO 相位枚举 */
export type EnsoPhaseType = 'El Niño' | 'Neutral' | 'La Niña'

/** IOD 相位枚举 */
export type IodPhaseType = 'Positive' | 'Neutral' | 'Negative'

/** 叠加态组合键：ENSO 相位 × IOD 相位的 9 种组合 */
export type SuperpositionKey = `${EnsoPhaseType}_${IodPhaseType}`

/** 气候效应等级 */
export type ClimateEffectLevel =
  | 'strong_enhance'
  | 'enhance'
  | 'neutral'
  | 'suppress'
  | 'strong_suppress'
  | 'mixed'

/** 气候叠加态效应 */
export interface ClimateEffect {
  level: ClimateEffectLevel
  description: string
}

/** 叠加态诊断结果 */
export interface SuperpositionDiagnosis {
  key: SuperpositionKey
  ensoPhase: EnsoPhaseType
  iodPhase: IodPhaseType
  oniValue: number
  dmiValue: number
  climateEffects: Record<string, ClimateEffect>
  summary: string
  historicalFrequency?: number | null
  lastOccurrence?: number | null
}

/** 遥相关信号 */
export interface TeleconnectionSignal {
  name: 'AO' | 'NAO' | 'EAWR' | 'PNA'
  phase: 'Positive' | 'Negative' | 'Neutral'
  value: number
  threshold: number
  climateEffect: string
}

/** 遥相关综合诊断 */
export interface TeleconnectionDiagnosis {
  signals: TeleconnectionSignal[]
  summary: string
}

/** 综合气候判断 */
export interface ClimateJudgment {
  mainText: string
  confidence: 'high' | 'medium' | 'low'
  keyDrivers: string[]
}

// ── ENSO 诊断 ──

/** ENSO 状态诊断结果（NOAA + BOM 标准交叉验证） */
export interface EnsoDiagnosis {
  phase: 'El Niño' | 'La Niña' | 'Neutral'
  strength: 'Weak' | 'Moderate' | 'Strong' | 'Very Strong' | 'Super' | ''
  oniValue: number // 最近一个季节的 ONI 值
  oniQuarters: number // 当前相位的连续季度数
  roniValue: number // 最近一个季节的 RONI 值（相对 ONI，已去趋势）
  roniQuarters: number // RONI 当前相位的连续季度数
  soiValue: number // 最近月度 SOI
  meiValue: number // 最近双月 MEI
  nino34Anom: number // 最近 Niño-3.4 异常值
  nino34Bom: number // BOM 标准 Relative Niño-3.4
  bomPhase: 'El Niño' | 'La Niña' | 'Neutral' // BOM 标准判定
  verification: 'consistent' | 'divergent' | 'neutral' // NOAA vs BOM 一致性
  summary: string // 一句话中文诊断摘要
}

// ── 气候数据 ──

/** 单点时间序列 */
export interface ClimatePoint {
  date: string
  value: number
}

/** MJO RMM 日度相位诊断数据点 */
export interface MjoRmmPoint {
  date: string
  rmm1: number
  rmm2: number
  phase: number // 1-8 MJO相位, 0=弱MJO
  amplitude: number // sqrt(rmm1²+rmm2²)
}

/** 多指标时间序列（用于多折线图） */
export interface ClimateMultiPoint {
  date: string
  [key: string]: string | number
}

/** 热力图数据点（nino_weekly 等周度/日度多经度数据） */
export interface ClimateHeatmapCell {
  date: string
  /** 经度或类别键 */
  axis: string
  value: number
}

export interface ClimateData {
  // A. ENSO主信号
  /** A1 ONI 海洋尼诺指数（季节） */
  oni: ClimatePoint[]
  /** A1b RONI 相对海洋尼诺指数（季节，距平已去趋势） */
  roni: ClimatePoint[]
  /** A2 SOI 南方涛动指数（月度） */
  soi: ClimatePoint[]
  /** A3 MEI 多变量ENSO指数 */
  mei: ClimatePoint[]
  /** A4 Niño各区SST（异常值）多折线 */
  ninoSstAnom: { date: string; nino12: number; nino3: number; nino34: number; nino4: number }[]
  /** A5 Niño各区SST（周度） */
  ninoWeekly: { date: string; nino12: number; nino3: number; nino34: number; nino4: number }[]

  // B. 放大/衰减
  /** B1 PDO 太平洋年代际振荡 */
  pdo: ClimatePoint[]
  /** B2 太平洋暖池指数 */
  pacWarmpool: ClimatePoint[]
  /** B3 西半球暖池面积异常 */
  whwp: ClimatePoint[]

  // C. 区域冲击
  /** C1 IOD 印度洋偶极子（月度） */
  iod: ClimatePoint[]
  /** C1b IOD 印度洋偶极子（周度 BOM） */
  iodWeekly: ClimatePoint[]
  /** C2 AO/AAO */
  aoAao: { date: string; ao: number; aao: number }[]
  /** C3 NAO */
  nao: ClimatePoint[]
  /** C4 EA/WR */
  eaWr: ClimatePoint[]
  /** C5 遥相关 PNA/WP/EPNP */
  teleconn: { date: string; pna: number; wp: number; epnp: number }[]
  /** C6 大西洋SST（原始+异常） */
  atlSst: {
    date: string
    natl: number
    natlAnom: number
    satl: number
    satlAnom: number
    trop: number
    tropAnom: number
  }[]
  /** C7 TNA/TSA */
  tnaTsa: { date: string; tna: number; tsa: number }[]
  /** C8 TNI */
  tni: ClimatePoint[]

  // ── P0 新增: AMO / MJO RMM / BOM Niño-3.4 ──
  /** C9 AMO 大西洋多年代际振荡（月度） */
  amo: ClimatePoint[]
  /** C10 BOM Relative Niño-3.4（周度） */
  nino34Bom: ClimatePoint[]
  /** E3 MJO RMM 日度相位诊断 */
  mjoRmm: MjoRmmPoint[]

  // D. 背景趋势
  /** D1 NASA 温度异常 月度热力图（年×月） */
  gistempMonthly: { date: string; value: number }[]
  /** D2 NASA 温度异常 年均趋势（Jones + DN 双线） */
  gistempAnnual: { date: string; jones: number; dn: number }[]

  // E. 高频监测
  /** E1 MJO 200hPa 速度势 经度×时间（按月聚合） */
  mjoVp200: { date: string; axis: string; value: number }[]
  /** E2 OLR 射出长波辐射 */
  olr: ClimatePoint[]

  // F. 扩展数据（谷物期货 / QBO / 牧区干旱 / 牧区天气）
  /** F1 谷物期货（玉米/小麦/大豆） */
  grainFutures: GrainFuturesSeries[]
  /** F2 QBO 准两年振荡 */
  qbo: QboPoint[]
  /** F3 牧区干旱指数 */
  pastureDrought: PastureDroughtPoint[]
  /** F4 牧区 NDVI */
  pastureNdvi: PastureNdviPoint[]
  /** F5 牧区 SPEI */
  pastureSpei: PastureSpeiPoint[]
  /** F6 牧区日度天气 */
  pastureWeatherDaily: PastureWeatherDailyPoint[]
  /** F7 牧区月度天气 */
  pastureWeatherMonthly: PastureWeatherMonthlyPoint[]
  /** F8 NASS 美国牧场状况评级 */
  nassPastureCondition?: NassPastureConditionPoint[]
}

// ── B3 期货连续合约组（BrazilDashboard 用） ──

export interface B3ContractPoint {
  date: string
  symbol: string
}

export interface B3ContractGroup {
  /** 合约标识 (e.g. "BGIK25") */
  monthCode: string
  /** 用户可读标签 (e.g. "5月2025") */
  label: string
  /** K线 OHLC 序列 */
  ohlc: OHLCPoint[]
  /** 成交量序列 */
  volume: PricePoint[]
  /** 每日对应的合约代码（用于 tooltip） */
  contractPoints: B3ContractPoint[]
}

/** B3 同月连续合约：把同月所有年份合约拼接为一条跨年序列 */
export interface B3ContinuousByMonth {
  /** 月份代码 (e.g. "F"=1月) */
  monthCode: string
  /** 中文月份标签 (e.g. "1月") */
  label: string
  /** 月份序号 (1-12) */
  monthNum: number
  /** 拼接后的 K线 OHLC 序列（按日期排序） */
  ohlc: OHLCPoint[]
  /** 拼接后的成交量序列 */
  volume: PricePoint[]
  /** 每日对应的合约代码（用于 tooltip） */
  contractPoints: B3ContractPoint[]
}

// ── 巴西聚合数据（BrazilDashboard 用） ──

export interface BrazilAggregatedData {
  /** 告警信息（截断/失败等） */
  warnings: string[]
  // ── 上游：国际基准与贸易 ──
  faoPriceUsd: PriceSeries[]
  faoPricePpi: PriceSeries[]
  comtradeBeefExport: PriceSeries[]
  comtradeBeefImport: PriceSeries[]
  comtradeBeefNetTrade: PriceSeries[]
  // ── 上游：饲草与饲料 ──
  /** FAO 饲料原料价格（玉米/大豆/小麦等，USD/tonne） */
  foragePriceUsd: PriceSeries[]
  /** FAO 饲料原料价格指数（PPI） */
  foragePricePpi: PriceSeries[]
  // ── 中游：屠宰与生产 ──
  stateSlaughterQuantity: PriceSeries[]
  stateSlaughterQuantityShare: PriceSeries[]
  stateSlaughterQuantityHalfYear: PriceSeries[]
  stateSlaughterQuantityHalfYearShare: PriceSeries[]
  stateSlaughterQuantityYear: PriceSeries[]
  stateSlaughterQuantityYearShare: PriceSeries[]
  stateSlaughterWeight: PriceSeries[]
  stateSlaughterWeightShare: PriceSeries[]
  stateSlaughterWeightHalfYear: PriceSeries[]
  stateSlaughterWeightHalfYearShare: PriceSeries[]
  stateSlaughterWeightYear: PriceSeries[]
  stateSlaughterWeightYearShare: PriceSeries[]
  stateSlaughterUnits: PriceSeries[]
  stateSlaughterUnitsShare: PriceSeries[]
  stateSlaughterUnitsHalfYear: PriceSeries[]
  stateSlaughterUnitsHalfYearShare: PriceSeries[]
  stateSlaughterUnitsYear: PriceSeries[]
  stateSlaughterUnitsYearShare: PriceSeries[]
  categoryQuantity: PriceSeries[]
  categoryWeight: PriceSeries[]
  categoryAvgWeight: PriceSeries[]
  // ── 下游：价格与期货 ──
  cepeaIpeaDual: { cepea: PricePoint[]; ipea: PricePoint[] }
  cepeaMultiPriceBrl: PriceSeries[]
  cepeaMultiPriceUsd: PriceSeries[]
  cepeaBezerroPeso: PricePoint[]
  beefCattleRatio: PriceSeries[]
  b3Futures: OHLCPoint[]
  b3ContractGroups: B3ContractGroup[]
  /** 同月连续合约：按月份代码（F/G/H/J/K/M/N/Q/U/V/X/Z）聚合同月跨年合约，拼接为一条 K 线 */
  b3ContinuousByMonth: B3ContinuousByMonth[]
  b3AvailableMonths: B3ContractGroup[]
  /** IBGE slaughter_monthly 全国屠宰总量（季度） */
  nationalSlaughterQuantity: PriceSeries[]
  /** IBGE slaughter_monthly 全国胴体总重量（季度） */
  nationalSlaughterWeight: PriceSeries[]
}

// ── 图表组件通用 Props ──

export interface ChartPanelProps {
  title: string
  loading?: boolean
  empty?: boolean
  emptyReason?: string
  height?: string
}

// ── 数据加载状态 ──

export interface DataLoadState<T> {
  data: T | null
  loading: boolean
  error: string | null
  emptyReason: string | null
}

// ── 全球供需平衡表 (GlobalDashboard 用, 2026-07-11 新增) ──

/** 单条牛肉供需平衡表原始记录(2026-07-11 重构,后端只存原始数据)。

字段(千吨 CWE):
    year                年份
    production          产量
    imports             进口量
    beginning_stocks    期初库存(滚动推算:首年=0,之后=上年期末库存)
    ending_stocks       期末库存(USDA 原始)
    domestic_consumption 国内消费量
    exports             出口量
    source              数据来源
    notes               备注
    is_forecast         是否预测年份(>= FORECAST_START_YEAR 时为 true)

派生指标(自给率/进口依存/出口占比/库存消费比) + YoY + 恒等式校验
全部由前端 balance-sheet-calculator.ts 实时计算。
*/
export interface BeefBalanceRecord {
  year: number
  production: number
  imports: number
  beginning_stocks: number
  ending_stocks: number
  domestic_consumption: number
  exports: number
  source: string
  notes: string | null
  is_forecast: boolean
}

/** 单条活牛供需平衡表原始记录(2026-07 新增)。

字段(千头):
    year                 年份
    beginning_stocks     期初库存
    animal_numbers       存栏量
    production           新生牛犊
    imports              进口量
    exports              出口量
    domestic_consumption  国内消费=屠宰
    slaughter_total      屠宰量合计
    imports_slaughter    屠宰用进口
    exports_slaughter    屠宰用出口
    losses               损失量
    ending_stocks        期末库存
    total_distribution   总分配量
    is_forecast          是否预测年份
*/
export interface CattleBalanceRecord {
  year: number
  /** 期初库存 (Total Cattle Beg. Stocks, attr_20) */
  beginning_stocks: number
  /** 奶牛-母牛存栏 (Dairy Cows Beg. Stocks, attr_23) */
  animal_numbers: number
  /** 肉牛-母牛存栏 (Beef Cows Beg. Stocks, attr_25) */
  beef_cows: number
  /** 新生牛犊 (Production / Calf Crop, attr_28) */
  production: number
  /** 进口量 (Total Imports, attr_57) */
  imports: number
  /** 总供应量 (Total Supply, attr_86) */
  total_supply: number
  /** 出口量 (Total Exports, attr_88) */
  exports: number
  /** 屠宰量合计 (Total Slaughter, attr_117) */
  slaughter_total: number
  /** 母牛屠宰 (Cow Slaughter, attr_118) */
  cow_slaughter: number
  /** 小牛屠宰 (Calf Slaughter, attr_122) */
  calf_slaughter: number
  /** 损失量 (Loss and Residual, attr_172) */
  losses: number
  /** 期末库存 (Ending Inventories, attr_176) */
  ending_stocks: number
  /** 总分配量 (Total Distribution, attr_178) */
  total_distribution: number
  is_forecast: boolean
}

/** 派生指标(单年) */
export interface BalanceSheetIndicators {
  year: number
  self_sufficiency: number
  import_dependency: number
  export_ratio: number
  stock_to_consumption: number
  is_forecast: boolean
}

/** YoY 同比(单年) */
export interface BalanceSheetYoy {
  year: number
  production_yoy: number | null
  imports_yoy: number | null
  beginning_stocks_yoy: number | null
  total_supply_yoy: number | null
  domestic_consumption_yoy: number | null
  exports_yoy: number | null
  total_demand_yoy: number | null
  ending_stocks_yoy: number | null
}

/** 恒等式校验(单年) */
export interface BalanceSheetValidation {
  country: string
  year: number
  valid: boolean
  supply_diff: number
  demand_diff: number
  stock_diff: number
}

/** 单国供需平衡表响应(2026-07-11 重构,后端仅返回 raw) */
export interface CountryBalanceSheet {
  country: { code: string; name: string; nameEn?: string; region?: string; isEU: boolean }
  years: number[]
  /** 牛肉层原始记录(按年升序) */
  beef: BeefBalanceRecord[]
  /** 活牛层原始记录(按年升序) */
  cattle?: CattleBalanceRecord[]
  /** 商品元数据 */
  commodity: { code: string; name_zh?: string; nameEn?: string; unit?: string }
  source: string
  dbPath: string
  note: string
}

/** 全球平衡表聚合数据 */
export interface GlobalMetricMeta {
  code: string
  name: string
  unit: string
  color: string
}

// ── 中国牛肉供需平衡表 (GlobalDashboard 中国 section 用) ──

/** 公式表中的一行(对应 Excel 单元格) */
export interface ChinaTableRow {
  label: string
  category: string
  /** 年份 → 值 */
  data: Record<string, number>
  isPercent: boolean
  isCalculated: boolean
  formula: string
}

/**
 * 中国 4 段公式表数据
 * 来自 /api/v1/cattle-global/china/table-data
 */
export interface ChinaBeefTableData {
  years: string[]
  /** 预测起始年份（>= 此年份为预测值，前端据此显示 "E" 后缀） */
  forecastStartYear?: string
  theoreticalCycle: ChinaTableRow[]
  excessCulling: ChinaTableRow[]
  endingInventory: ChinaTableRow[]
  supplyDemand: ChinaTableRow[]
}

/** 中国最新年度 KPI(对应 dashboard 顶部 KPI 卡片) */
export interface ChinaBeefKpi {
  latestYear: string
  实际期末存栏: number
  实际总屠宰量: number
  牛肉总产量: number
  进口量: number
  总供给: number
  供需缺口: number
}

/**
 * 全球 dashboard 聚合数据
 * 包含 USDA PS&D 原始数据 + 中国 4 段公式表
 */
export interface GlobalAggregatedData {
  /** 11 国单国供需平衡表(由 aggregator 内部 11 个 API 并行拉取,2026-07-11 升级) */
  countries: Record<string, CountryBalanceSheet>
  /** 中国 4 段公式表 */
  chinaTable: ChinaBeefTableData
  /** 中国 KPI 卡片 */
  chinaKpi: ChinaBeefKpi
  /** 数据加载告警(供 BaseDashboard 展示) */
  warnings: string[]
  /** Phase 1: PDSI/SPEI/NDVI 扩展数据 */
  extended?: GlobalExtendedData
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
}

/** Global Tab 聚合数据扩展 */
export interface GlobalExtendedData {
  pdsi: PdsiPoint[]
  spei: SpeiPoint[]
  ndvi: NdviPoint[]
  /** COMTRADE 牛肉贸易流向数据 */
  comtradeFlows?: ComtradeFlowPoint[] | null
  /** FAO 各国供需平衡数据 */
  faoSupplyDemand?: FaoSupplyDemandPoint[] | null
}

// ═══ 谷物期货 ═══
export interface GrainFuturesSeries {
  symbol: string // 'ZC'(玉米) | 'ZW'(小麦) | 'ZS'(大豆)
  symbolName: string // '玉米' | '小麦' | '大豆'
  ohlc: OHLCPoint[] // K 线数据
  closeLine: PricePoint[] // 收盘价折线
}

// ═══ QBO ═══
export interface QboPoint {
  date: string
  qbo30: number // 30hPa 层
  qbo50: number // 50hPa 层
}

// ═══ 牧区干旱 ═══
export interface PastureDroughtPoint {
  date: string
  region: string
  droughtScore: number
  precipAnomaly: number
  tempAnomaly: number
}

export interface PastureNdviPoint {
  date: string
  region: string
  soilMoisture: number
  evapotranspiration: number
  temp: number
}

export interface PastureSpeiPoint {
  date: string
  region: string
  spei: number
  pet: number
  waterBalance: number
}

// ═══ 牧区天气 ═══
export interface PastureWeatherDailyPoint {
  date: string
  region: string
  tempMean: number
  precipSum: number
  humidityMean: number
}

export interface PastureWeatherMonthlyPoint {
  date: string
  region: string
  tempMean: number
  precipSum: number
  humidityMean: number
  thiDaysGt72: number // 月内 THI > 72 的天数（热应激指标）
}

/** NASS 美国牧场状况评级（USDA 官方周度数据） */
export interface NassPastureConditionPoint {
  date: string // week_ending
  stateCode: string // state_code (e.g. 'TX', 'US')
  stateName: string // state_name (e.g. 'Texas')
  conditionClass: string // EXCELLENT | GOOD | FAIR | POOR | VERY_POOR
  value: number // 百分比
}

// ── OECD 牛肉人均消费量 (GlobalDashboard 顶端图表用, 2026-07 新增) ──

/** OECD MEAT_CONSUMP 单条记录 */
export interface OecdMeatConsumptionRecord {
  id: number
  country_code: string
  country_name: string
  year: number
  value: number
  is_forecast: boolean
  created_at: string
  updated_at: string
}

/** OECD MEAT_CONSUMP API 响应 */
export interface OecdMeatConsumptionResponse {
  success: boolean
  data: OecdMeatConsumptionRecord[]
  countries: string[]
  years: number[]
  total: number
}
