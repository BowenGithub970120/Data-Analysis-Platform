// ── 国家/地区标识 ──

/** 8 个目标国家的 source 标识 */
export type CountryId = 'brazil' | 'argentina' | 'uruguay' | 'usa' | 'canada' | 'australia' | 'new_zealand' | 'europe'

/** 外层 Tab 名称 */
export type OuterTabName = CountryId | 'climate' | 'global'

/** 内层子 Tab 名称 */
export type SubTabName = 'overview' | 'price' | 'production' | 'trade'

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
}

/** 图表元数据 */
export interface ChartMeta {
  /** 数据频率：日度/周度/月度/季度/年度 */
  frequency: string
  /** 数据源（中文）：如 CEPEA、USDA、OWID、COMTRADE 等 */
  source: string
  /** 计量单位（中文）：如 BRL/arroba、USD/cwt、吨、头 等 */
  unit: string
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
  }
  production: {
    stacked: ProductionStackItem[]
    stackedMeta: ChartMeta
    area: PricePoint[]
    areaMeta: ChartMeta
    dualLine: { name: string; data: PricePoint[] }[]
    dualLineMeta: ChartMeta
  }
  trade: {
    mixed: TradeFlowItem[]
    mixedMeta: ChartMeta
    partners: TradePartnerItem[]
    partnersMeta: ChartMeta
    netTrade: NetTradeItem[]
    netTradeMeta: ChartMeta
  }
}

// ── 气候数据 ──

export interface ClimateData {
  temperature: PricePoint[]
  precipitation: PricePoint[]
  enso: PricePoint[]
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
