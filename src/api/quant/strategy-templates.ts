/**
 * 策略模板库 API（前端客户端）
 * 对接后端 /api/v1/strategy-templates/* 路由
 *
 * 提供预置量化策略模板的查询、详情和克隆功能。
 */

import { createApi } from '@/utils/http/api-base'
import { API_PREFIX } from '@/config/app.config'

const { get, post } = createApi(API_PREFIX.STRATEGY_TEMPLATE)

// ── 类型定义 ─────────────────────────────────────────────────────

export interface StrategyTemplate {
  id: string
  name: string
  category: string
  description: string
  tags: string[]
  difficulty: string
  code: string
  default_params: Record<string, unknown>
  usage_count: number
  created_at: string
}

export interface CloneTemplateResult {
  new_strategy_id: string
}

// ── API 端点 ─────────────────────────────────────────────────────

export const strategyTemplateApi = {
  /** 获取策略模板列表，支持按分类和难度筛选 */
  getTemplates(params?: { category?: string; difficulty?: string }) {
    return get<StrategyTemplate[]>('', params)
  },

  /** 获取模板详情 */
  getTemplateDetail(id: string) {
    return get<StrategyTemplate>(`/${encodeURIComponent(id)}`)
  },

  /** 克隆模板为新策略 */
  cloneTemplate(id: string, name?: string) {
    return post<CloneTemplateResult>(`/${encodeURIComponent(id)}/clone`, {
      template_id: id,
      new_strategy_name: name || ''
    })
  }
}

export default strategyTemplateApi
