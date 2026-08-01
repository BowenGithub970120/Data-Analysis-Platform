import type {
  ComtradeFlowPoint,
  FaoSupplyDemandPoint,
  PdsiPoint,
  SpeiPoint,
  NdviPoint
} from './country'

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

/** 数据健康摘要（P1-3: 前端数据健康指示器用） */
export interface DataHealthSummary {
  totalWarnings: number
  degradedSections: string[]
  degradedCountryCount: number
  isPartiallyDegraded: boolean
}

/**
 * 全球 dashboard 聚合数据
 * 包含 USDA PS&D 原始数据 + 中国 4 段公式表
 */
export interface GlobalAggregatedData {
  /** 11 国单国供需平衡表(由 aggregator 内部 11 个 API 并行拉取,2026-07-11 升级) */
  countries: Record<string, CountryBalanceSheet>
  /** 中国 4 段公式表 (API 失败时为 null) */
  chinaTable: ChinaBeefTableData | null
  /** 中国 KPI 卡片 (API 失败时为 null) */
  chinaKpi: ChinaBeefKpi | null
  /** 数据加载告警(供 BaseDashboard 展示) */
  warnings: string[]
  /** Phase 1: PDSI/SPEI/NDVI 扩展数据 */
  extended?: GlobalExtendedData
  /** P1-3: 数据健康摘要(前端健康指示器用) */
  _health?: DataHealthSummary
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
  data: {
    records: OecdMeatConsumptionRecord[]
    countries: string[]
    years: number[]
    total: number
  }
}

// ── Global 组件 Props 类型（GlobalDashboard 子组件用）──

/** GlobalProductionSection / GlobalStocksSection / GlobalTradeSection 的 data prop */
export interface GlobalSectionData {
  balance?: {
    countries: Array<{ code: string; name: string }>
    years: string[]
    metrics: Array<{ code: string; name: string; unit: string }>
    data: Record<string, Record<string, Record<string, number>>>
  }
}

/** GlobalKpiCards 的 data prop */
export interface GlobalKpiData {
  chinaKpi?: ChinaBeefKpi
}
