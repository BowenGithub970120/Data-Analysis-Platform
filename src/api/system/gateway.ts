/**
 * Gateway API（前端客户端）
 * 对接后端 /api/v1/gateway/* 路由
 * 使用 /api/v1/ 前缀走 Vite 透传规则，不依赖兜底 rewrite
 */

import { authFetch } from '@/utils/http/auth-fetch'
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

async function request<T>(url: string, init?: RequestInit): Promise<T> {
  const res = await authFetch(url, init)
  const contentType = res.headers.get('content-type') || ''
  const isJson = contentType.includes('application/json')
  const data = isJson ? await res.json().catch(() => null) : null
  if (!res.ok) {
    const detail = data?.detail
    const message = data?.message
    const rawMessage = String(detail || message || '').trim()
    const normalizedMessage = normalizeGatewayErrorMessage(rawMessage, res.status)
    throw new Error(normalizedMessage || `HTTP ${res.status}`)
  }
  if (!isJson) {
    throw new Error('接口返回了非 JSON 内容，请检查代理或路由配置')
  }
  if (data && typeof data === 'object' && 'data' in data) {
    return data.data as T
  }
  return data as T
}

export const gatewayApi = {
  listHealth() {
    return request<GatewayHealthResponse>('/api/v1/gateway/health')
  },

  // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
  connect(payload: { exchange_type: string; credentials: Record<string, any> }) {
    return request<{ gateway_key: string; message: string; state: string; account_id: string }>(
      '/api/v1/gateway/connect',
      {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(payload)
      }
    )
  },

  disconnect(gatewayKey: string) {
    return request<{ gateway_key: string; message: string }>(
      `/api/v1/gateway/${encodeURIComponent(gatewayKey)}/disconnect`,
      { method: 'POST' }
    )
  },

  getOrders(gatewayKey: string) {
    return request<unknown[]>(`/api/v1/gateway/${encodeURIComponent(gatewayKey)}/orders`)
  },

  getAccount(gatewayKey: string) {
    return request<Record<string, unknown>>(
      `/api/v1/gateway/${encodeURIComponent(gatewayKey)}/account`
    )
  },

  getPositions(gatewayKey: string) {
    return request<unknown[]>(`/api/v1/gateway/${encodeURIComponent(gatewayKey)}/positions`)
  },

  submitOrder(gatewayKey: string, payload: GatewayOrderPayload) {
    return request<Record<string, unknown>>(
      `/api/v1/gateway/${encodeURIComponent(gatewayKey)}/orders`,
      {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(payload)
      }
    )
  },

  cancelOrder(gatewayKey: string, orderId: string | number) {
    return request<{ cancelled: boolean }>(
      `/api/v1/gateway/${encodeURIComponent(gatewayKey)}/orders/${encodeURIComponent(String(orderId))}`,
      { method: 'DELETE' }
    )
  },

  submitStopLoss(gatewayKey: string, payload: GatewayStopOrderPayload) {
    return request<{ condition_id: string }>(
      `/api/v1/gateway/${encodeURIComponent(gatewayKey)}/stop-loss`,
      {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(payload)
      }
    )
  },

  submitStopProfit(gatewayKey: string, payload: GatewayStopOrderPayload) {
    return request<{ condition_id: string }>(
      `/api/v1/gateway/${encodeURIComponent(gatewayKey)}/stop-profit`,
      {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(payload)
      }
    )
  },

  getWebSocketUrl(gatewayKey: string) {
    const protocol = window.location.protocol === 'https:' ? 'wss' : 'ws'
    return `${protocol}://${window.location.host}/ws/gateway/${encodeURIComponent(gatewayKey)}`
  },

  getConditionOrders(gatewayKey: string, symbol?: string) {
    const query = symbol ? `?symbol=${encodeURIComponent(symbol)}` : ''
    return request<GatewayConditionOrder[]>(
      `/api/v1/gateway/${encodeURIComponent(gatewayKey)}/condition-orders${query}`
    )
  },

  cancelConditionOrder(gatewayKey: string, conditionId: string | number) {
    return request<{ cancelled: boolean }>(
      `/api/v1/gateway/${encodeURIComponent(gatewayKey)}/condition-orders/${encodeURIComponent(String(conditionId))}`,
      { method: 'DELETE' }
    )
  },

  // ── 风控参数 (P0 新增) ──

  /** 获取网关风控参数 */
  getRiskParams(gatewayKey: string) {
    return request<RiskParamsResponse>(
      `/api/v1/gateway/${encodeURIComponent(gatewayKey)}/risk-params`
    )
  },

  /** 更新网关风控参数 */
  updateRiskParams(gatewayKey: string, params: Partial<RiskParams>) {
    return request<RiskParamsResponse>(
      `/api/v1/gateway/${encodeURIComponent(gatewayKey)}/risk-params`,
      {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(params)
      }
    )
  }
}

export default gatewayApi
