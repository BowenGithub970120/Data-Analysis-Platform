// ── 国家/地区标识 ──

/** 8 个目标国家的 source 标识（单一真相来源） */
export const COUNTRY_IDS = [
  'brazil',
  'argentina',
  'uruguay',
  'usa',
  'canada',
  'australia',
  'new_zealand',
  'europe',
  'mexico',
  'paraguay',
  'japan',
  'korea',
  'uk'
] as const

/** 8 个目标国家的 source 标识类型（从 COUNTRY_IDS 数组推导） */
export type CountryId = (typeof COUNTRY_IDS)[number]

// ── 数据源分类常量（单一真相来源） ──

/** 气候类数据源 */
export const CLIMATE_SOURCES = ['climate'] as const

/** 组织型数据源（跨国机构） */
export const ORG_SOURCES = ['comtrade', 'fao', 'mla'] as const

/**
 * 扩展国家数据源：非 CountryId 但后端 COLLECTOR_REGISTRY 中作为数据源存在的国家/地区。
 * 这些不在 8 个核心目标国家之列，但后端有独立的采集器。
 */
export const EXTENDED_COUNTRY_SOURCES = ['bolivia', 'chile', 'china'] as const

/** 所有 cattle-global 数据源标识的并集 */
export const ALL_CATTLE_SOURCES = [
  ...COUNTRY_IDS,
  ...CLIMATE_SOURCES,
  ...ORG_SOURCES,
  ...EXTENDED_COUNTRY_SOURCES
] as const

// ── 外层/内层 Tab 类型 ──

/** 外层 Tab 名称 */
export type OuterTabName = CountryId | 'climate' | 'global' | 'china' | 'pasture' | 'shipping'

/** 内层子 Tab 名称（产业链段维度：上游/中游/下游/出口） */
export type SubTabName = 'upstream' | 'midstream' | 'downstream' | 'trade'

// ── 外层 Tab 配置 ──

export interface OuterTabConfig {
  name: OuterTabName
  label: string
  /** 移动端短标签（用于横向滚动标签栏） */
  shortLabel?: string
  /** 所属国家标识（非国家 Tab 为 null） */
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
  /** 数据发布周期，如 "每周五"、"每月15号"。部分下游（trade/本国价格）用于 meta 展示 */
  updateFrequency?: string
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
  /** 数据发布周期，如 "每周五"、"每月15号"。优先于 lastUpdatedLabel 显示 */
  updateFrequency?: string
  /** 静态解读文字：指标含义 + 关键阈值 + 对牛肉/牧区的影响 */
  interpretation?: string
  /** 动态解读函数：接收最新值，返回当前状态解读 */
  interpretLatest?: (latest: number | null) => string
  /** 停更/缺失警示标注：如"历史数据，截至 YYYY-MM，来源已停更" */
  note?: string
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
