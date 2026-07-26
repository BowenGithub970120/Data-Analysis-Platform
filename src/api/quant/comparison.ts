/**
 * 回测对比 API 客户端
 *
 * 融合来源：backtrader_web-master 对比模块
 * 端点前缀：/api/v1/comparison
 */
import { createApi } from '@/utils/http/api-base'
import { API_PREFIX } from '@/config/app.config'
import type { ApiResponse } from '@/types/api'

const { req } = createApi(API_PREFIX.COMPARISON)

// ── Types ────────────────────────────────────────────────────────────────────

export interface ComparisonItem {
  id: string
  name: string
  description: string
  backtest_task_ids: string[]
  comparison_type: string
  is_public: boolean
  is_favorite: boolean
  user_id: string
  comparison_data: {
    metrics_comparison: Record<string, unknown>
    equity_comparison: Record<string, unknown>
    trades_comparison: Record<string, unknown>
    drawdown_comparison: Record<string, unknown>
  }
  created_at: string
  updated_at: string
}

export interface ComparisonListResponse {
  total: number
  items: ComparisonItem[]
}

export interface ComparisonCreateParams {
  name: string
  description?: string
  backtest_task_ids?: string[]
  comparison_type?: string
}

export interface ComparisonUpdateParams {
  name?: string
  description?: string
  backtest_task_ids?: string[]
  is_favorite?: boolean
}

// ── API Client ───────────────────────────────────────────────────────────────

export const comparisonApi = {
  /** 创建对比 */
  create(params: ComparisonCreateParams) {
    return req<ComparisonItem>('/', {
      method: 'POST',
      body: params
    })
  },

  /** 列表查询 */
  list(options?: { limit?: number; offset?: number }) {
    const params = new URLSearchParams()
    if (options?.limit) params.set('limit', String(options.limit))
    if (options?.offset) params.set('offset', String(options.offset))
    const qs = params.toString()
    return req<ComparisonListResponse>(qs ? `/?${qs}` : '/')
  },

  /** 获取详情 */
  get(comparisonId: string) {
    return req<ComparisonItem>(`/${comparisonId}`)
  },

  /** 更新 */
  update(comparisonId: string, params: ComparisonUpdateParams) {
    return req<ComparisonItem>(`/${comparisonId}`, {
      method: 'PUT',
      body: params
    })
  },

  /** 删除 */
  delete(comparisonId: string) {
    return req<{ message: string }>(`/${comparisonId}`, {
      method: 'DELETE'
    })
  },

  /** 切换收藏 */
  toggleFavorite(comparisonId: string) {
    return req<{ comparison_id: string; is_favorite: boolean }>(
      `/${comparisonId}/toggle-favorite`,
      {
        method: 'POST'
      }
    )
  },

  // ── 4 维度数据获取 ─────────────────────────────────────────────────────

  /** 指标对比 */
  getMetrics(comparisonId: string) {
    return req<Record<string, unknown>>(`/${comparisonId}/metrics`)
  },

  /** 资金曲线 */
  getEquity(comparisonId: string) {
    return req<Record<string, unknown>>(`/${comparisonId}/equity`)
  },

  /** 交易记录 */
  getTrades(comparisonId: string) {
    return req<Record<string, unknown>>(`/${comparisonId}/trades`)
  },

  /** 回撤曲线 */
  getDrawdown(comparisonId: string) {
    return req<Record<string, unknown>>(`/${comparisonId}/drawdown`)
  },

  /** 同步对比数据（从已完成的回测结果拉取计算） */
  syncData(comparisonId: string, data?: Record<string, unknown>) {
    return req<{ message: string; comparison_id: string }>(`/${comparisonId}/sync-data`, {
      method: 'PUT',
      body: data || {}
    })
  }
}
