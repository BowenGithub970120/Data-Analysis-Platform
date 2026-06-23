/**
 * 盈亏平衡分析 API
 */

import { createApi } from '@/utils/http/api-base'
import { API_PREFIX } from '@/config/app.config'
import type {
  BreakEvenScenario,
  CalculationResults
} from '@/views/business-analysis/break-even-analysis/utils/types'

const { get, post, req } = createApi(API_PREFIX.BREAK_EVEN)

/**
 * 获取方案列表
 */
export const getScenarios = async (): Promise<BreakEvenScenario[]> => {
  return get<BreakEvenScenario[]>('/scenarios')
}

/**
 * 获取单个方案
 */
export const getScenario = async (id: string): Promise<BreakEvenScenario> => {
  return get<BreakEvenScenario>(`/scenarios/${id}`)
}

/**
 * 创建方案
 */
export const createScenario = async (
  scenario: Omit<BreakEvenScenario, 'id' | 'created_at' | 'updated_at'>
): Promise<BreakEvenScenario> => {
  return post<BreakEvenScenario>('/scenarios', scenario)
}

/**
 * 更新方案
 */
export const updateScenario = async (
  id: string,
  scenario: Partial<BreakEvenScenario>
): Promise<BreakEvenScenario> => {
  return req<BreakEvenScenario>(`/scenarios/${id}`, {
    method: 'PUT',
    body: scenario
  })
}

/**
 * 删除方案
 */
export const deleteScenario = async (id: string): Promise<void> => {
  await req(`/scenarios/${id}`, {
    method: 'DELETE'
  })
}

/**
 * 执行计算（不保存）
 */
export const calculateBreakEven = async (params: {
  advance_payment_days: number
  final_payment_days: number
  tax_days: number
  storage_days: number
  customs_storage_profit: number
  dividend_ratio: number
  joint_venture_rate: number
  entrusted_rate: number
  joint_margin_ratio: number
  entrusted_margin_ratio: number
  supplier_advance_ratio: number
  tax_rate: number
  unit_price: number
  quantity: number
  storage_unit_cost: number
  customs_fee: number
  other_fees: number
  daily_interest_rate: number
}): Promise<CalculationResults> => {
  return post<CalculationResults>('/calculate', params)
}
