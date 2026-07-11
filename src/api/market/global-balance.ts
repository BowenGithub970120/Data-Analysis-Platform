/**
 * 全球供需平衡表 API 层
 * ======================
 * 封装后端 /api/v1/cattle-global/* 端点。
 *
 * 端点映射(2026-07-11 重构,URL 前缀从 /global/ 改回 /):
 *   GET  /balance-sheet/countries          → getBalanceSheetCountries()
 *   GET  /balance-sheet/{code}             → getCountryBalanceSheet(code)
 *   GET  /balance-sheet/admin/status       → getBalanceSheetStatus()
 *   POST /balance-sheet/admin/pull         → triggerUsdaPsdPull()
 *   GET  /balance-sheet/admin/logs         → getUsdaPsdPullLogs()
 *   GET  /balance-sheet/admin/summary/{code} → getCountrySummary(code)
 *
 * 旧版(7 国矩阵,保留兼容):
 *   GET  /global/balance                    → getGlobalBalance()
 *   GET  /global/balance/countries          → getGlobalCountries()
 *   GET  /global/balance/metrics            → getGlobalMetrics()
 *   GET  /global/china/years                → getChinaYears()
 *   GET  /global/china/table-data           → getChinaTableData()
 *   GET  /global/china/kpi                  → getChinaKpi()
 */
import { createRawApi } from '@/utils/http/api-base'
import { API_PREFIX } from '@/config/app.config'
import type {
  GlobalBalanceData,
  CountryBalanceData,
  CountryBalanceSheet,
  ChinaBeefTableData,
  ChinaBeefKpi,
  GlobalCountryMeta,
  GlobalMetricMeta
} from '@/types/cattle-global'

const api = createRawApi(API_PREFIX.CATTLE_GLOBAL)

// ━━━ 10 国供需平衡表(2026-07-11 新接口)━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

/** 单国元信息(API 响应)*/
export interface BalanceSheetCountryItem {
  code: string
  name: string
  nameEn: string
  region: string
  isEU: boolean
}

/** 拉取日志条目(API 响应)*/
export interface UsdaPsdPullLogEntry {
  id: number
  pull_at: string
  trigger: string
  status: string
  countries_attempted: number
  countries_succeeded: number
  records_inserted: number
  records_updated: number
  error_message: string | null
  duration_seconds: number | null
}

/** 拉取状态(API 响应)*/
export interface UsdaPsdStatus {
  latest: UsdaPsdPullLogEntry | null
  summary: {
    total_records: number
    countries_with_data: number
    last_fetched: string | null
  }
  db_path: string
  api_key_configured: boolean
}

/** 单国拉取结果(API 响应)*/
export interface UsdaPsdCountryResult {
  iso: string
  status: 'success' | 'empty' | 'failed'
  records: number
  inserted: number
  updated: number
  error: string | null
}

/** 拉取响应(API 响应)*/
export interface UsdaPsdPullResult {
  log_id: number
  status: 'success' | 'partial' | 'failed'
  countries_attempted: number
  countries_succeeded: number
  records_inserted: number
  records_updated: number
  duration_seconds: number
  error_message: string | null
  country_results: UsdaPsdCountryResult[]
}

/** 获取 10 国供需平衡表国家列表 */
export async function getBalanceSheetCountries(): Promise<BalanceSheetCountryItem[]> {
  const res = (await api.get('/balance-sheet/countries')) as {
    countries: BalanceSheetCountryItem[]
  }
  return res.countries
}

/** 获取单国原始 PS&D 数据(无派生,前端实时计算) */
export async function getCountryBalanceSheet(countryCode: string): Promise<CountryBalanceSheet> {
  return (await api.get(`/balance-sheet/${encodeURIComponent(countryCode)}`)) as CountryBalanceSheet
}

// ━━━ Admin 端点(2026-07-11 新增,供 /system/crawler-console 调用) ━━━━━━━━━━

/** 查询拉取状态 + 全局概览 */
export async function getBalanceSheetStatus(): Promise<UsdaPsdStatus> {
  return (await api.get('/balance-sheet/admin/status')) as UsdaPsdStatus
}

/** 手动触发拉取(可指定国家子集) */
export async function triggerUsdaPsdPull(
  trigger = 'admin',
  countries: string[] | null = null
): Promise<UsdaPsdPullResult> {
  return (await api.post('/balance-sheet/admin/pull', {
    trigger,
    countries
  })) as UsdaPsdPullResult
}

/** 查询拉取历史 */
export async function getUsdaPsdPullLogs(limit = 20): Promise<UsdaPsdPullLogEntry[]> {
  return (await api.get(`/balance-sheet/admin/logs?limit=${limit}`)) as UsdaPsdPullLogEntry[]
}

/** 查询某国数据概览 */
export async function getCountrySummary(countryCode: string): Promise<{
  iso: string
  total: number
  years: number
  attributes: number
  last_fetched: string | null
}> {
  return (await api.get(`/balance-sheet/admin/summary/${encodeURIComponent(countryCode)}`)) as {
    iso: string
    total: number
    years: number
    attributes: number
    last_fetched: string | null
  }
}

// ━━━ 旧版 7 国(保留兼容) ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

/** 旧版 7 国 USDA PS&D 矩阵 */
export async function getGlobalBalance(): Promise<GlobalBalanceData> {
  return (await api.get('/global/balance')) as GlobalBalanceData
}

export async function getGlobalCountries(): Promise<GlobalCountryMeta[]> {
  const res = (await api.get('/global/balance/countries')) as { countries: GlobalCountryMeta[] }
  return res.countries
}

export async function getGlobalMetrics(): Promise<GlobalMetricMeta[]> {
  const res = (await api.get('/global/balance/metrics')) as { metrics: GlobalMetricMeta[] }
  return res.metrics
}

export async function getCountryBalance(countryCode: string): Promise<CountryBalanceData> {
  return (await api.get(
    `/global/balance/country/${encodeURIComponent(countryCode)}`
  )) as CountryBalanceData
}

// ━━━ 中国 4 段公式表 ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

export async function getChinaYears(): Promise<string[]> {
  const res = (await api.get('/global/china/years')) as { years: string[] }
  return res.years
}

export async function getChinaTableData(): Promise<ChinaBeefTableData> {
  return (await api.get('/global/china/table-data')) as ChinaBeefTableData
}

export async function getChinaKpi(): Promise<ChinaBeefKpi> {
  return (await api.get('/global/china/kpi')) as ChinaBeefKpi
}
