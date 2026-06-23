/**
 * 库存分析 API
 *
 * 后端路由 /api/v1/inventory/*，前端直接走 /api/v1 透传代理。
 * 所有接口均为 GET，参数通过 query string 传递。
 */
import { logger } from '@/utils/logger'
import { authFetch } from '@/utils/http/auth-fetch'

type ScaleData = Api.Inventory.ScaleData
type StructureData = Api.Inventory.StructureData
type LocationData = Api.Inventory.LocationData

async function inventoryGet<T>(path: string): Promise<T> {
  const res = await authFetch(path, { retries: 2 })
  if (!res.ok) throw new Error(`HTTP ${res.status}: ${res.statusText}`)
  return res.json() as Promise<T>
}

/**
 * 获取库存规模数据
 * 后端路由：GET /api/v1/inventory/scale
 * 组件传入 dateRange: [startDate, endDate]，统一适配
 */
export async function fetchInventoryScaleData(params: {
  dateRange: [string, string] | null
  dataType?: string
}): Promise<ScaleData> {
  try {
    const [startDate, endDate] = params.dateRange ?? []
    const qs = new URLSearchParams()
    if (startDate) qs.append('start_date', startDate)
    if (endDate) qs.append('end_date', endDate)
    if (params.dataType) qs.append('data_type', params.dataType)
    const query = qs.toString() ? `?${qs.toString()}` : ''
    return await inventoryGet<ScaleData>(`/api/v1/inventory/scale${query}`)
  } catch (e) {
    logger.error('获取库存规模数据失败:', e)
    return {
      cards: [],
      dualAxesData: [[], []],
      gaugePercent: 0,
      gaugeText: '-',
      inOutTrendData: []
    }
  }
}

/**
 * 获取库存结构数据
 * 后端路由：GET /api/v1/inventory/structure
 * 组件传入 dateRange: [startDate, endDate]，统一适配，与 fetchInventoryLocationData 保持一致
 */
export async function fetchInventoryStructureData(params: {
  dateRange: [string, string] | null
  dataType?: string
  pieFilter?: string
  columnFilter?: string
  selectedSeries?: string
  turnoverFilter?: string
  ageTrendFilter?: string
}): Promise<StructureData> {
  try {
    const [startDate, endDate] = params.dateRange ?? []
    const qs = new URLSearchParams()
    if (startDate) qs.append('start_date', startDate)
    if (endDate) qs.append('end_date', endDate)
    if (params.dataType) qs.append('data_type', params.dataType)
    if (params.pieFilter) qs.append('pie_filter', params.pieFilter)
    if (params.columnFilter) qs.append('column_filter', params.columnFilter)
    if (params.selectedSeries) qs.append('selected_series', params.selectedSeries)
    if (params.turnoverFilter) qs.append('turnover_filter', params.turnoverFilter)
    if (params.ageTrendFilter) qs.append('age_trend_filter', params.ageTrendFilter)
    const query = qs.toString() ? `?${qs.toString()}` : ''
    return await inventoryGet<StructureData>(`/api/v1/inventory/structure${query}`)
  } catch (e) {
    logger.error('获取库存结构数据失败:', e)
    return {
      pieData: [],
      pieColorField: 'category',
      columnData: [],
      columnXField: 'customer',
      turnoverTotalData: [],
      turnoverDaysValue: '-',
      turnoverDetailData: [],
      turnoverDetailSeriesField: '',
      weightedAgeTabs: [],
      slowMovingData: [],
      seriesOptions: []
    }
  }
}

/**
 * 获取库存区位数据
 * 后端路由：GET /api/v1/inventory/location（不支持 POST，参数通过 query string 传递）
 */
export async function fetchInventoryLocationData(params: {
  startDate?: string
  endDate?: string
  dateRange?: [string, string]
  dataType?: string
  filterCol?: string
}): Promise<LocationData> {
  try {
    const qs = new URLSearchParams()
    const startDate = params.startDate ?? params.dateRange?.[0]
    const endDate = params.endDate ?? params.dateRange?.[1]
    if (startDate) qs.append('start_date', startDate)
    if (endDate) qs.append('end_date', endDate)
    if (params.dataType) qs.append('data_type', params.dataType)
    if (params.filterCol) qs.append('filter_col', params.filterCol)
    const query = qs.toString() ? `?${qs.toString()}` : ''
    return await inventoryGet<LocationData>(`/api/v1/inventory/location${query}`)
  } catch (e) {
    logger.error('获取库存区位数据失败:', e)
    return { chartData: [] }
  }
}

/**
 * 获取库存概览数据（GET）
 */
export async function fetchInventoryOverview(): Promise<unknown> {
  try {
    return await inventoryGet('/api/v1/inventory/overview')
  } catch (e) {
    logger.error('获取库存概览数据失败:', e)
    return {}
  }
}
