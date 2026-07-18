/**
 * 海运运价模块 — 前端 TypeScript 类型定义
 *
 * 对应后端 API: /api/v1/shipping/*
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
  /** 航线列表 */
  routes: ShippingRoute[]
  /** 概览统计 */
  stats: ShippingStats | null
}
