/**
 * 全球供需平衡表 API 层
 * ======================
 * 封装后端 /api/v1/cattle-global/global/* 端点。
 *
 * 端点映射:
 *   GET  /global/balance-sheet/countries    → getBalanceSheetCountries()
 *   GET  /global/balance-sheet/{code}       → getCountryBalanceSheet(code)
 *   GET  /global/balance                    → getGlobalBalance()       (7 国矩阵,旧版)
 *   GET  /global/balance/countries          → getGlobalCountries()     (旧版)
 *   GET  /global/balance/metrics            → getGlobalMetrics()       (旧版)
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

/** 获取 10 国供需平衡表国家列表(新接口) */
export async function getBalanceSheetCountries(): Promise<Array<{ code: string; name: string }>> {
  const res = (await api.get('/global/balance-sheet/countries')) as {
    countries: Array<{ code: string; name: string }>
  }
  return res.countries
}

/**
 * 获取单国供需平衡表(2026-07-11 新接口)
 * 含 beef 牛肉层 + indicators 派生 + yoy 同比 + validation 恒等式
 */
export async function getCountryBalanceSheet(countryCode: string): Promise<CountryBalanceSheet> {
  return (await api.get(
    `/global/balance-sheet/${encodeURIComponent(countryCode)}`
  )) as CountryBalanceSheet
}

/** 旧版 7 国 USDA PS&D 矩阵(保留兼容) */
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

/** 旧版单国 PS&D 5 指标(保留兼容) */
export async function getCountryBalance(countryCode: string): Promise<CountryBalanceData> {
  return (await api.get(
    `/global/balance/country/${encodeURIComponent(countryCode)}`
  )) as CountryBalanceData
}

/** 中国 4 段公式表相关 */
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
