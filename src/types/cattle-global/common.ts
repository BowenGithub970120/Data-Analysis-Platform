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
