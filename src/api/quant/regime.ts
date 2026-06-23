/**
 * 市场环境识别 API（前端客户端）
 * 对接后端 /api/v1/regime/* 路由
 */

import { createApi } from '@/utils/http/api-base'
import { API_PREFIX } from '@/config/app.config'

const { post, get } = createApi(API_PREFIX.REGIME)

export interface RegimeAnalyzeParams {
  symbol: string
  start_date: string
  end_date: string
}

export const analyzeRegime = (data: RegimeAnalyzeParams) => post('/analyze', data)
export const detectRegime = (data: { symbol: string }) => post('/detect', data)
export const getRegimeHistory = (params: { symbol: string }) => get('/history', params)
