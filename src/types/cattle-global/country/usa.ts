/**
 * USA 专属图表数据类型（奶业 / 批发价 / 肉产量 / 育肥 + Phase 1 新增 + USAExtendedData）
 *
 * 从 types/cattle-global/country.ts（1074 行单体）按国别/主题拆分而来。
 * 原文件退化为 barrel（export *），对外类型 API 完全不变。
 */

import type { PricePoint } from '../common'
import type { GrainFuturesSeries } from '../climate'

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
