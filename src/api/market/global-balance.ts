/**
 * 全球供需平衡表 API 层
 * ======================
 * 封装后端 /api/v1/cattle-global/global/* 端点。
 *
 * 端点映射:
 *   GET  /global/balance                → getGlobalBalance()
 *   GET  /global/balance/countries      → getGlobalCountries()
 *   GET  /global/balance/metrics        → getGlobalMetrics()
 *   GET  /global/balance/country/{code} → getCountryBalance(code)
 *   GET  /global/china/years            → getChinaYears()
 *   GET  /global/china/table-data       → getChinaTableData()
 *   GET  /global/china/kpi              → getChinaKpi()
 */
import { createRawApi } from '@/utils/http/api-base'
import { API_PREFIX } from '@/config/app.config'
import type {
  GlobalBalanceData,
  CountryBalanceData,
  ChinaBeefTableData,
  ChinaBeefKpi,
  GlobalCountryMeta,
  GlobalMetricMeta
} from '@/types/cattle-global'

const api = createRawApi(API_PREFIX.CATTLE_GLOBAL)

/** 获取 7 国供需平衡表(USDA FAS PS&D 5 指标) */
export async function getGlobalBalance(): Promise<GlobalBalanceData> {
  return (await api.get('/global/balance')) as GlobalBalanceData
}

/** 获取 7 国列表 */
export async function getGlobalCountries(): Promise<GlobalCountryMeta[]> {
  const res = (await api.get('/global/balance/countries')) as { countries: GlobalCountryMeta[] }
  return res.countries
}

/** 获取平衡表指标定义 */
export async function getGlobalMetrics(): Promise<GlobalMetricMeta[]> {
  const res = (await api.get('/global/balance/metrics')) as { metrics: GlobalMetricMeta[] }
  return res.metrics
}

/**
 * 获取单国多年×5 指标数据(4 段 deep dive 视图)
 * @param countryCode ISO 国家代码 (US/BR/AR/UY/AU/NZ/CN)
 */
export async function getCountryBalance(countryCode: string): Promise<CountryBalanceData> {
  return (await api.get(
    `/global/balance/country/${encodeURIComponent(countryCode)}`
  )) as CountryBalanceData
}

/** 获取中国平衡表年度列表 */
export async function getChinaYears(): Promise<string[]> {
  const res = (await api.get('/global/china/years')) as { years: string[] }
  return res.years
}

/** 获取中国 4 段公式表 */
export async function getChinaTableData(): Promise<ChinaBeefTableData> {
  return (await api.get('/global/china/table-data')) as ChinaBeefTableData
}

/** 获取中国最新年度 KPI */
export async function getChinaKpi(): Promise<ChinaBeefKpi> {
  return (await api.get('/global/china/kpi')) as ChinaBeefKpi
}
