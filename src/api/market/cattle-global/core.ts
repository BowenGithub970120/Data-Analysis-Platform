/**
 * Cattle Global API 共享基础层。
 *
 * 拆分自原 `cattle-global.ts`（1044 行，超出前端架构门禁 1000 行上限）。
 * 本模块只承载各业务域共用的基础设施：统一客户端实例、路由路径常量
 * （单一真相来源）、后端统一响应解包类型、查询串构造函数。
 * 业务域模块（catalog / climate / usda-* / supply-demand / secex /
 * sampling）按需从这里 import，不再各自重复声明。
 */

import { createRawApi } from '@/utils/http/api-base'
import { API_PREFIX } from '@/config/app.config'

export const api = createRawApi(API_PREFIX.CATTLE_GLOBAL)

/** 已废弃数据源集合（当前为空，保留用于 fetcher.ts 兼容）。 */
export const DEPRECATED_SOURCES: ReadonlySet<string> = new Set()

export const isDeprecatedSource = (source: string): boolean => DEPRECATED_SOURCES.has(source)

// ── API 路径常量（单一真相来源） ──────────────────────────────────────────────

export const API = {
  SOURCES: '/sources',
  SOURCE_TABLES: (source: string) => `/sources/${source}`,
  TABLE_SCHEMA: (source: string, table: string) => `/schema/${source}/${table}`,
  TABLE_DATA: (source: string, table: string) => `/data/${source}/${table}`,
  FETCH: (source: string) => `/fetch/${source}`,
  FETCH_ALL: '/fetch-all',
  CROSS_SOURCE: (sourceDb: string, tableName: string) => `/cross-source/${sourceDb}/${tableName}`,
  COLD_STORAGE: '/cold-storage/',
  CFTC_COT: '/climate/cftc-cot',
  NASS_CROP: '/climate/nass-crop',
  ERS_FEED_GRAINS: '/ers-feed-grains/',
  ERS_LIVESTOCK_OUTLOOK: '/ers-livestock-outlook/',
  NASS_CATTLE_INVENTORY: '/nass-cattle-inventory/',
  /** FAO 供需平衡数据 */
  FAO_SUPPLY_DEMAND: '/fao/supply-demand',
  WASDE_COMMODITIES: '/wasde/commodities',
  WASDE_METRICS: (commodity: string) => `/wasde/metrics/${commodity}`,
  WASDE_DATA: '/wasde/data',
  WASDE_STOCK_TO_USE: (commodity: string) => `/wasde/stock-to-use/${commodity}`,
  GRACE_REGIONS: '/grace/regions',
  GRACE_SERIES: '/grace/series',
  GRACE_SUMMARY: '/grace/summary',
  GRACE_TREND: (region: string) => `/grace/trend/${region}`,
  // SECEX 月度贸易数据
  SECEX_TRADE_SUMMARY: '/secex/trade-summary',
  SECEX_TRADE_DETAIL: '/secex/trade-detail',
  SECEX_TRADE_BY_TRANSPORT: '/secex/trade-by-transport',
  SECEX_TRADE_BY_CUSTOMS: '/secex/trade-by-customs',
  SECEX_TRADE_FREIGHT_TREND: '/secex/trade-freight-trend',
  // 采样端点
  SAMPLE_USA_NASS: '/usa/nass-cattle-data/sample',
  SAMPLE_EUROPE_MEAT: '/europe/meat-prod/sample',
  SAMPLE_EUROPE_BEEF_YEARLY: '/europe/beef-prod/yearly',
  SAMPLE_AUSTRALIA_MLA: '/australia/mla-saleyard/sample',
  SAMPLE_URUGUAY_DRESSING: '/uruguay/weekly-dressing/sample'
} as const
// ── 类型定义 ────────────────────────────────────────────────────────────────────

/** 统一 API 响应格式（P1-1） */
export interface LegacyApiResponse<T> {
  success: boolean
  data: T | null
  error?: string
}

/** 分页数据容器（P1-1） */
export interface PaginatedData {
  rows: Record<string, unknown>[]
  total: number
  page: number
  page_size: number
}

/** 把对象参数转成 query string（跳过 undefined / 空数组 / 空字符串） */
export function buildQuery(params: Record<string, unknown>): Record<string, string | number> {
  const q: Record<string, string | number> = {}
  for (const [k, v] of Object.entries(params)) {
    if (v == null) continue
    if (Array.isArray(v) && v.length === 0) continue
    if (typeof v === 'string' && v === '') continue
    q[k] = v as string | number
  }
  return q
}
