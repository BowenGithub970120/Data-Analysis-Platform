import { createRawApi } from '@/utils/http/api-base'
import { API_PREFIX } from '@/config/app.config'
import type { ApiResponse } from '@/types/api'

const api = createRawApi(API_PREFIX.CATTLE_GLOBAL)

/** 单个指标数据行 */
export interface CostBenefitDataItem {
  year: number
  category: string
  indicator: string
  value: number | null
  unit: string
}

/** 分类信息 */
export interface CostBenefitCategoryInfo {
  name: string
  indicators: Array<{ name: string; unit: string }>
}

/** API 返回的完整数据 */
export interface CostBenefitResponse extends ApiResponse<{
  years: number[]
  categories: Record<string, CostBenefitCategoryInfo>
  data: CostBenefitDataItem[]
}> {}

/**
 * 获取国内散养肉牛成本收益完整数据
 *
 * 数据来源：同花顺 iFinD 导出的 Excel（49 个指标 × 19 年）
 */
export function fetchCostBenefitData() {
  return api.get<CostBenefitResponse>('/cost-benefit')
}
