/**
 * 巴西牛肉出口图表数据。
 *
 * 对应路由：/brazil-export-chart。
 */

import { getErrorMessage } from '@/utils/error'
import { logger } from '@/utils/logger'
import { _api } from './client'

// ============ 巴西牛肉出口图表 ============

export interface BrazilExportChartData {
  dates: string[]
  quantity: (number | null)[]
  price: (number | null)[]
  unit_quantity: string
  unit_price: string
}

export async function getBrazilExportChartData() {
  try {
    const data = await _api.get<BrazilExportChartData>('/brazil-export-chart')
    return { data: data ?? null, error: null }
  } catch (error: unknown) {
    logger.error('获取巴西出口图表数据失败:', error)
    return { data: null, error: getErrorMessage(error) }
  }
}
