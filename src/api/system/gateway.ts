/**
 * Gateway API（前端客户端）
 * 对接后端 /api/v1/gateway/* 路由
 * 使用 /api/v1/ 前缀走 Vite 透传规则，不依赖兜底 rewrite
 */

import { createApi } from '@/utils/http/api-base'
import type { ApiResponse } from '@/types/api'

const GATEWAY_ENGINE_UNAVAILABLE_MESSAGE = '服务端明确提示引擎不可用'

export interface GatewayHealthInfo {
  gateway_key: string
  strategy_name: string
  exchange: string
  asset_type: string
  account_id: string
  state: string
  is_healthy: boolean
  market_connection: string
  trade_connection: string
  uptime_sec: number
  strategy_count: number
  symbol_count: number
  tick_count: number
  order_count: number
  heartbeat_age_sec: number | null
  ref_count: number
  instances: string[]
  recent_errors?: Array<{ source?: string; message: string }>
}

export interface GatewayHealthResponse extends ApiResponse<GatewayHealthInfo[]> {
  gateways: GatewayHealthInfo[]
}

export interface GatewayOrderPayload {
  symbol: string
  price: number
  volume: number
  side: 'buy' | 'sell'
}

export interface GatewayStopOrderPayload {
  symbol: string
  trigger_price: number
  volume: number
  remark?: string
}

export interface GatewayConditionOrder {
  condition_id?: string
  id?: string | number
  order_id?: string | number
  symbol?: string
  trigger_price?: number
  volume?: number
  remark?: string
  status?: string
}

/** 风控参数（P0 新增：与后端 AdvancedTradeAPI 字段对齐） */
export interface RiskParams {
  max_single_order_value: number
  max_daily_loss: number
  max_position_pct: number
  allow_market_open: boolean
  allow_trading_time_check: boolean
  morning_start: string
  morning_end: string
  afternoon_start: string
  afternoon_end: string
  /** 实时追踪字段 */
  daily_pnl?: number
  daily_pnl_date?: string
}

export interface RiskParamsResponse extends ApiResponse<RiskParams> {}

function normalizeGatewayErrorMessage(message: string, status: number) {
  if (status === 503) {
    return GATEWAY_ENGINE_UNAVAILABLE_MESSAGE
  }

  if (!message) {
    return ''
  }

  if (/gateway\s*连接失败/i.test(message)) {
    return message
  }

  if (/engine.*unavailable|gateway.*unavailable|引擎.*不可用|服务.*不可用/i.test(message)) {
    return GATEWAY_ENGINE_UNAVAILABLE_MESSAGE
  }

  return message
}

// 使用 createApi + 自定义 extractError，自动提取 data 字段
const api = createApi({
  basePath: '/api/v1/gateway',
  extractError: (result, status) => {
    const rawMessage = String(result?.detail || result?.message || '').trim()
    return normalizeGatewayErrorMessage(rawMessage, status)
  }
})

export const gatewayApi = {
  listHealth() {
    return api.get<GatewayHealthResponse>('/health')
  },

  // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
  connect(payload: { exchange_type: string; credentials: Record<string, any> }) {
    return api.post<{ gateway_key: string; message: string; state: string; account_id: string }>(
      '/connect',
      payload
    )
  },

  disconnect(gatewayKey: string) {
    return api.post<{ gateway_key: string; message: string }>(
      `/${encodeURIComponent(gatewayKey)}/disconnect`
    )
  },

  getOrders(gatewayKey: string) {
    return api.get<unknown[]>(`/${encodeURIComponent(gatewayKey)}/orders`)
  },

  getAccount(gatewayKey: string) {
    return api.get<Record<string, unknown>>(`/${encodeURIComponent(gatewayKey)}/account`)
  },

  getPositions(gatewayKey: string) {
    return api.get<unknown[]>(`/${encodeURIComponent(gatewayKey)}/positions`)
  },

  submitOrder(gatewayKey: string, payload: GatewayOrderPayload) {
    return api.post<Record<string, unknown>>(`/${encodeURIComponent(gatewayKey)}/orders`, payload)
  },

  cancelOrder(gatewayKey: string, orderId: string | number) {
    // 后端 gateway_router.py:176 → {"cancelled": bool}
    return api.del<{ cancelled?: boolean }>(
      `/${encodeURIComponent(gatewayKey)}/orders/${encodeURIComponent(String(orderId))}`
    )
  },

  submitStopLoss(gatewayKey: string, payload: GatewayStopOrderPayload) {
    return api.post<{ condition_id: string }>(
      `/${encodeURIComponent(gatewayKey)}/stop-loss`,
      payload
    )
  },

  submitStopProfit(gatewayKey: string, payload: GatewayStopOrderPayload) {
    return api.post<{ condition_id: string }>(
      `/${encodeURIComponent(gatewayKey)}/stop-profit`,
      payload
    )
  },

  getWebSocketUrl(gatewayKey: string) {
    const protocol = window.location.protocol === 'https:' ? 'wss' : 'ws'
    return `${protocol}://${window.location.host}/ws/gateway/${encodeURIComponent(gatewayKey)}`
  },

  getConditionOrders(gatewayKey: string, symbol?: string) {
    return api.get<GatewayConditionOrder[]>(
      `/${encodeURIComponent(gatewayKey)}/condition-orders`,
      symbol ? { symbol } : undefined
    )
  },

  cancelConditionOrder(gatewayKey: string, conditionId: string | number) {
    // 后端 gateway_router.py:234 → {"cancelled": bool}
    return api.del<{ cancelled?: boolean }>(
      `/${encodeURIComponent(gatewayKey)}/condition-orders/${encodeURIComponent(String(conditionId))}`
    )
  },

  // ── 风控参数 (P0 新增) ──

  /** 获取网关风控参数 */
  getRiskParams(gatewayKey: string) {
    return api.get<RiskParamsResponse>(`/${encodeURIComponent(gatewayKey)}/risk-params`)
  },

  /** 更新网关风控参数 */
  updateRiskParams(gatewayKey: string, params: Partial<RiskParams>) {
    return api.post<RiskParamsResponse>(`/${encodeURIComponent(gatewayKey)}/risk-params`, params)
  }
}

export default gatewayApi
