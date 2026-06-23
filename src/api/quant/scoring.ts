/**
 * 策略评分 API（前端客户端）
 * 对接后端 /api/v1/scoring/* 路由
 */

import { createApi } from '@/utils/http/api-base'
import { API_PREFIX } from '@/config/app.config'

const { post } = createApi(API_PREFIX.SCORING)

export const evaluateStrategy = (data: { backtest_result: Record<string, unknown> }) =>
  post('/evaluate', data)

export const scoreStrategy = (data: {
  strategy_id: string
  backtest_result: Record<string, unknown>
}) => post('/score', data)

export const rankStrategies = (data: {
  strategy_ids: string[]
  backtest_results: Record<string, unknown>[]
}) => post('/rank', data)
