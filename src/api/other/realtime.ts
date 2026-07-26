/**
 * 实时行情 API 客户端
 *
 * 端点前缀：/api/v1/realtime
 * 融合来源：backtrader_web-master realtime_data.py
 */
import { authFetch } from '@/utils/http/auth-fetch'
import type { ApiResponse } from '@/types/api'

export interface TickData {
  symbol: string
  price: number
  change_24h: number
  volume: number
  high: number
  low: number
  open: number
  bid1: number
  ask1: number
  timestamp: string
}

export interface KlineTick {
  datetime: string
  open: number
  high: number
  low: number
  close: number
  volume: number
}

export interface HistoricalDataResponse extends ApiResponse<{
  symbol: string
  frequency: string
  start_date: string
  end_date: string
  ticks: KlineTick[]
}> {
  total: number
}

export const realtimeApi = {
  /** 订阅实时行情 */
  async subscribe(
    brokerId: string,
    symbols: string[]
  ): Promise<{ status: string; message: string }> {
    const res = await authFetch('/api/v1/realtime/ticks/subscribe', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ broker_id: brokerId, symbols })
    })
    return res.json()
  },

  /** 取消订阅 */
  async unsubscribe(brokerId: string, symbols: string[]): Promise<{ status: string }> {
    const res = await authFetch('/api/v1/realtime/ticks/unsubscribe', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ broker_id: brokerId, symbols })
    })
    return res.json()
  },

  /** 获取最新行情（单个或全部已订阅） */
  async getTicks(options?: {
    brokerId?: string
    symbol?: string
  }): Promise<{ tick?: TickData; ticks?: Record<string, TickData> }> {
    const params = new URLSearchParams()
    if (options?.brokerId) params.set('broker_id', options.brokerId)
    if (options?.symbol) params.set('symbol', options.symbol)
    const qs = params.toString()
    const res = await authFetch(`/api/v1/realtime/ticks${qs ? `?${qs}` : ''}`)
    return res.json()
  },

  /** 批量获取 */
  async getBatchTicks(brokerId: string, symbols: string[]): Promise<{ ticks: TickData[] }> {
    const res = await authFetch(
      `/api/v1/realtime/ticks/batch?broker_id=${encodeURIComponent(brokerId)}&symbols=${encodeURIComponent(symbols.join(','))}`
    )
    return res.json()
  },

  /** 历史K线数据 */
  async getHistorical(params: {
    symbol: string
    startDate: string
    endDate: string
    frequency?: string
    brokerId?: string
  }): Promise<HistoricalDataResponse> {
    const p = new URLSearchParams({
      symbol: params.symbol,
      start_date: params.startDate,
      end_date: params.endDate,
      frequency: params.frequency || '1d',
      ...(params.brokerId ? { broker_id: params.brokerId } : {})
    })
    const res = await authFetch(`/api/v1/realtime/ticks/historical?${p.toString()}`)
    return res.json()
  }
}
