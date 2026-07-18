/**
 * 海运运价模块 — API 调用封装
 *
 * 使用 createRawApi 模式（返回完整 JSON，与 cattle-global.ts 一致），
 * 通过 authFetch 自动携带 JWT、401 重试、refreshSession 兜底。
 *
 * 端点映射：
 *   GET    /routes          → getRoutes()
 *   GET    /prices          → getPrices()
 *   GET    /prices/latest   → getLatestPrices()
 *   GET    /prices/ranking  → getRanking()
 *   POST   /crawl/{source}  → triggerCrawl()
 *   GET    /crawl/logs      → getCrawlLogs()
 *   GET    /stats           → getStats()
 */

import { createRawApi } from '@/utils/http/api-base'
import { API_PREFIX } from '@/config/app.config'
import type {
  ShippingRoute,
  ShippingPrice,
  LatestPrice,
  CrawlLog,
  ShippingStats,
  PriceQueryParams,
  RankingQueryParams,
  ShippingApiResponse
} from '@/types/shipping'

const api = createRawApi(API_PREFIX.SHIPPING)

// ── API 路径常量 ──────────────────────────────────────────────────────────

const API = {
  ROUTES: '/routes',
  PRICES: '/prices',
  PRICES_LATEST: '/prices/latest',
  PRICES_RANKING: '/prices/ranking',
  CRAWL: (source: string) => `/crawl/${source}`,
  CRAWL_LOGS: '/crawl/logs',
  STATS: '/stats'
} as const

// ── 工具函数 ──────────────────────────────────────────────────────────────

/**
 * 将对象参数转为 URLSearchParams 兼容的 Record
 * 过滤掉 undefined / null / 空数组 / 空字符串
 */
function buildQuery(params: Record<string, unknown>): Record<string, string> {
  const q: Record<string, string> = {}
  for (const [k, v] of Object.entries(params)) {
    if (v == null) continue
    if (Array.isArray(v) && v.length === 0) continue
    if (typeof v === 'string' && v === '') continue
    q[k] = Array.isArray(v) ? v.join(',') : String(v)
  }
  return q
}

// ── API 函数 ──────────────────────────────────────────────────────────────

/**
 * 获取航线列表
 * GET /api/v1/shipping/routes?source=
 *
 * @param source - 可选，按数据源筛选（如 "scfi", "ccfi", "wci"）
 * @returns 航线数组（createRawApi 返回完整响应体，需自行提取 data）
 */
export async function getRoutes(source?: string): Promise<ShippingRoute[]> {
  const res = await api.get<ShippingApiResponse<ShippingRoute[]>>(
    API.ROUTES,
    source ? { source } : undefined
  )
  return res.data ?? []
}

/**
 * 查询运价历史数据
 * GET /api/v1/shipping/prices?route_ids=&date_start=&date_end=&source=
 *
 * @param params - 查询参数
 * @returns 运价数据数组
 */
export async function getPrices(params: PriceQueryParams = {}): Promise<ShippingPrice[]> {
  const query = buildQuery(params as Record<string, unknown>)
  // routeIds 需要特殊处理：后端接收逗号分隔的 route_ids
  if (params.routeIds?.length) {
    query.route_ids = params.routeIds.join(',')
    delete query.routeIds
  }
  const res = await api.get<ShippingApiResponse<ShippingPrice[]>>(API.PRICES, query)
  return res.data ?? []
}

/**
 * 获取最新运价（用于 KPI 卡片）
 * GET /api/v1/shipping/prices/latest
 *
 * @returns 最新运价数组
 */
export async function getLatestPrices(): Promise<LatestPrice[]> {
  const res = await api.get<ShippingApiResponse<LatestPrice[]>>(API.PRICES_LATEST)
  return res.data ?? []
}

/**
 * 获取涨跌幅排行
 * GET /api/v1/shipping/prices/ranking?limit=&sort=
 *
 * @param params - 排行参数
 * @returns 排行数据数组
 */
export async function getRanking(params: RankingQueryParams = {}): Promise<LatestPrice[]> {
  const query = buildQuery(params as Record<string, unknown>)
  const res = await api.get<ShippingApiResponse<LatestPrice[]>>(API.PRICES_RANKING, query)
  return res.data ?? []
}

/**
 * 手动触发数据采集
 * POST /api/v1/shipping/crawl/{source}
 *
 * @param source - 数据源标识（如 "scfi", "wci"）
 * @returns 采集结果
 */
export async function triggerCrawl(
  source: string
): Promise<{ recordsCount: number; status: string }> {
  const res = await api.post<ShippingApiResponse<{ recordsCount: number; status: string }>>(
    API.CRAWL(source),
    {}
  )
  return res.data ?? { recordsCount: 0, status: 'unknown' }
}

/**
 * 获取采集日志
 * GET /api/v1/shipping/crawl/logs
 *
 * @returns 采集日志数组
 */
export async function getCrawlLogs(): Promise<CrawlLog[]> {
  const res = await api.get<ShippingApiResponse<CrawlLog[]>>(API.CRAWL_LOGS)
  return res.data ?? []
}

/**
 * 获取数据概览统计
 * GET /api/v1/shipping/stats
 *
 * @returns 概览统计数据
 */
export async function getStats(): Promise<ShippingStats | null> {
  const res = await api.get<ShippingApiResponse<ShippingStats>>(API.STATS)
  return res.data ?? null
}
