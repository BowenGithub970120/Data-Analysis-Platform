/**
 * 海运运价模块 — 前端 TypeScript 类型定义
 *
 * 对应后端 API: /api/v1/cattle-global/shipping/*
 * 响应格式: { success: boolean, data: T, error: string|null }
 */

// ── 航线 ──────────────────────────────────────────────────────────────────

/** 海运航线 */
export interface ShippingRoute {
  id: number
  routeCode: string
  routeName: string
  source: string
  originRegion: string
  /** JSON string 数组，前端使用时需 JSON.parse */
  originCountries: string
  destination: string
  unit: string
}

// ── 运价数据 ──────────────────────────────────────────────────────────────

/** 运价历史数据点 */
export interface ShippingPrice {
  routeId: number
  routeCode: string
  routeName: string
  source: string
  priceDate: string
  indexValue: number
  prevValue: number | null
  changePct: number | null
  unit: string
}

/** 最新运价（用于 KPI 卡片） */
export interface LatestPrice {
  routeId: number
  routeCode: string
  routeName: string
  source: string
  priceDate: string
  indexValue: number
  prevValue: number | null
  changePct: number | null
  unit: string
  originRegion: string
}

// ── 采集日志 ──────────────────────────────────────────────────────────────

/** 采集日志条目 */
export interface CrawlLog {
  source: string
  status: string
  recordsCount: number
  errorMessage: string | null
  crawledAt: string
}

// ── 数据概览 ──────────────────────────────────────────────────────────────

/** 数据概览统计 */
export interface ShippingStats {
  totalRoutes: number
  totalRecords: number
  latestCrawl: string | null
  sources: Record<string, { status: string; lastCrawl: string | null }>
}

// ── 查询参数 ──────────────────────────────────────────────────────────────

/** 运价查询参数 */
export interface PriceQueryParams {
  routeIds?: number[]
  dateStart?: string
  dateEnd?: string
  source?: string
}

/** 涨跌幅排行查询参数 */
export interface RankingQueryParams {
  limit?: number
  sort?: 'change_pct' | '-change_pct'
}

// ── API 原始响应类型（createRawApi 返回完整 JSON） ────────────────────────

/** 后端统一响应包装 */
export interface ShippingApiResponse<T> {
  success: boolean
  data: T
  error: string | null
}

// ── Dashboard 聚合数据类型（用于 cattle-global ShippingDashboard）──────────

/** 运价看板聚合数据（ShippingDashboard 的 data prop 类型） */
export interface ShippingDashboardData {
  /** 最新运价（KPI 卡片数据） */
  latestPrices: LatestPrice[]
  /** 历史运价数据（趋势图用） */
  prices: ShippingPrice[]
  /** 航线列表 */
  routes: ShippingRoute[]
  /** 概览统计 */
  stats: ShippingStats | null
}

// ── V2 类型：Section-based 海运Dashboard ────────────────────────────────────

/** Section Key 枚举 */
export type ShippingSectionKey =
  | 'global-dry-bulk'
  | 'china-europe'
  | 'china-us'
  | 'other-routes'

/** 单指标序列（Section图表的系列数据） */
export interface ShippingPriceSeries {
  /** 指标中文名 */
  name: string
  /** 数据源 BDI/CICFI/SCFI 等 */
  source: string
  /** 航线代码 */
  routeCode: string
  /** 单位 */
  unit: string
  /** 按日期排序的价格点 */
  data: ShippingPricePoint[]
}

/** 价格数据点（Section图表用） */
export interface ShippingPricePoint {
  /** 日期 YYYY-MM-DD */
  date: string
  /** 指数值 */
  value: number
  /** 前一期值 */
  prevValue?: number
  /** 环比变化百分比 */
  changePct?: number
}

/** SCFIS期货数据（蜡烛图用） */
export interface ScfisFuturesPoint {
  /** 交易日 */
  tradeDate: string
  /** 开盘价 */
  open: number
  /** 最高价 */
  high: number
  /** 最低价 */
  low: number
  /** 收盘价 */
  close: number
  /** 结算价 */
  settle?: number
  /** 成交量 */
  volume: number
  /** 持仓量 */
  openInterest: number
  /** 合约类型 */
  contractType: string
}

/** 单个Section的完整数据 */
export interface ShippingSectionData {
  /** Section标识 */
  sectionKey: ShippingSectionKey
  /** 运价系列数据 */
  series: ShippingPriceSeries[]
  /** SCFIS期货数据（仅 china-europe section 有值） */
  scfisFutures?: ScfisFuturesPoint[]
  /** 最后更新时间 ISO-8601 */
  lastUpdate?: string
}

/** Dashboard聚合数据（V2，替换旧的 ShippingDashboardData） */
export interface ShippingDashboardDataV2 {
  /** 按Section分组的运价数据 */
  sections: Record<ShippingSectionKey, ShippingSectionData>
  /** 全局最后更新时间 ISO-8601 */
  lastUpdate?: string
}

/** Excel上传响应 */
export interface UploadResponse {
  /** 是否成功 */
  success: boolean
  /** 创建的航线数 */
  routesCreated: number
  /** 插入的运价记录数 */
  recordsInserted: number
  /** 插入的SCFIS期货记录数 */
  scfisInserted: number
  /** 错误信息列表 */
  errors: string[]
}
