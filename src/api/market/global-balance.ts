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
 * 中国牛肉供需平衡表(从 /global/china/* 迁移到 /china/*):
 *   GET  /china/years                      → getChinaYears()
 *   GET  /china/table-data                 → getChinaTableData()
 *   GET  /china/kpi                        → getChinaKpi()
 *
 * 安全加固(2026-07):
 *   - 新增 unwrapApiResponse 统一处理 ApiResponse<T> 包装,运行时检测响应格式异常
 *   - Admin 端点后端无 ApiResponse 包装,直接 as cast
 */
import { createRawApi } from '@/utils/http/api-base'
import { API_PREFIX } from '@/config/app.config'
import type { CountryBalanceSheet, ChinaBeefTableData, ChinaBeefKpi } from '@/types/cattle-global'
import type { ApiResponse as SharedApiResponse } from '@/types/api'

const api = createRawApi(API_PREFIX.CATTLE_GLOBAL)

// ━━━ 响应解包工具 ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

/**
 * 统一处理后端 ApiResponse<T> 包装格式。
 *
 * 后端返回格式: { success: boolean, data: T, error?: string }
 * 运行时校验 success 字段和 data 非空,不符合预期时抛出明确错误。
 *
 * @throws {Error} 响应格式异常、success !== true 或 data 为 null/undefined 时抛出
 */
interface LegacyApiResponse<T> {
  success: boolean
  data: T
  error?: string
}

function unwrapApiResponse<T>(res: unknown): T {
  if (!res || typeof res !== 'object') {
    throw new Error('Invalid API response: expected an object')
  }
  const r = res as LegacyApiResponse<T>
  if (r.success !== true) {
    throw new Error(r.error || 'API request failed: success !== true')
  }
  if (r.data === undefined || r.data === null) {
    throw new Error('API returned null data')
  }
  return r.data
}

// ━━━ 10 国（非中国）供需平衡表(2026-07-11 新接口) ━━━━━━━━━━━━━━━━━━━━━━━━━━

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

/**
 * 获取 10 国（非中国）供需平衡表国家列表。
 *
 * 后端响应格式: ApiResponse<{ countries: BalanceSheetCountryItem[] }>
 * @returns 国家列表数组
 */
export async function getBalanceSheetCountries(): Promise<BalanceSheetCountryItem[]> {
  const res = await api.get('/balance-sheet/countries')
  return unwrapApiResponse<{ countries: BalanceSheetCountryItem[] }>(res).countries
}

/**
 * 获取单国原始 PS&D 数据(无派生指标,前端实时计算)。
 *
 * 后端响应格式: ApiResponse<CountryBalanceSheet>
 * @param countryCode ISO 国家代码(如 "AU", "US")
 * @returns 单国供需平衡表原始数据
 */
export async function getCountryBalanceSheet(countryCode: string): Promise<CountryBalanceSheet> {
  const res = await api.get(`/balance-sheet/${encodeURIComponent(countryCode)}`)
  return unwrapApiResponse<CountryBalanceSheet>(res)
}

// ━━━ Admin 端点(2026-07-11 新增,供 /system/crawler-console 调用) ━━━━━━━━━━

/**
 * 查询 USDA PS&D 拉取状态 + 全局概览。
 *
 * 后端直接返回对象,无 ApiResponse 包装。
 * @returns 拉取状态对象
 */
export async function getBalanceSheetStatus(): Promise<UsdaPsdStatus> {
  return (await api.get('/balance-sheet/admin/status')) as UsdaPsdStatus
}

/**
 * 手动触发 USDA PS&D 数据拉取(可指定国家子集)。
 *
 * 后端直接返回对象,无 ApiResponse 包装。
 * @param trigger 触发来源标识(默认 "admin")
 * @param countries 指定国家代码列表,null 表示拉取全部
 * @returns 拉取结果
 */
export async function triggerUsdaPsdPull(
  trigger = 'admin',
  countries: string[] | null = null
): Promise<UsdaPsdPullResult> {
  return (await api.post('/balance-sheet/admin/pull', {
    trigger,
    countries
  })) as UsdaPsdPullResult
}

/**
 * 查询 USDA PS&D 拉取历史日志。
 *
 * 后端直接返回数组,无 ApiResponse 包装。
 * @param limit 返回条数上限(默认 20)
 * @returns 日志条目数组(按时间倒序)
 */
export async function getUsdaPsdPullLogs(limit = 20): Promise<UsdaPsdPullLogEntry[]> {
  return (await api.get(`/balance-sheet/admin/logs?limit=${limit}`)) as UsdaPsdPullLogEntry[]
}

/**
 * 查询某国数据概览(总记录数、年份跨度等)。
 *
 * 后端直接返回对象,无 ApiResponse 包装。
 * @param countryCode ISO 国家代码
 * @returns 国家数据概览
 */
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

// ━━━ 中国 4 段公式表 ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

/**
 * 获取中国牛肉供需平衡表可用年份列表。
 *
 * 后端响应格式: ApiResponse<{ years: string[] }>
 * @returns 年份字符串数组(如 ["2019","2020",...])
 */
export async function getChinaYears(): Promise<string[]> {
  const res = await api.get('/china/years')
  return unwrapApiResponse<{ years: string[] }>(res).years
}

/**
 * 获取中国 4 段公式表完整数据(理论周期/超量淘汰/期末存栏/供需平衡)。
 *
 * 后端响应格式: ApiResponse<ChinaBeefTableData>
 * @returns 中国 4 段公式表数据
 */
export async function getChinaTableData(): Promise<ChinaBeefTableData> {
  const res = await api.get('/china/table-data')
  return unwrapApiResponse<ChinaBeefTableData>(res)
}

/**
 * 获取中国最新年度 KPI 指标(期末存栏/屠宰量/产量/进口量/总供给/供需缺口)。
 *
 * 后端响应格式: ApiResponse<ChinaBeefKpi>
 * @returns 中国牛肉关键指标
 */
export async function getChinaKpi(): Promise<ChinaBeefKpi> {
  const res = await api.get('/china/kpi')
  return unwrapApiResponse<ChinaBeefKpi>(res)
}
