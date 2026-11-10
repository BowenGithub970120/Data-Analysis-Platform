/**
 * Quant Backtest Repository — 回测领域数据访问层
 * 封装 @/api/quant/backtrader 调用，解耦 Store 与 API 直连
 *
 * 注意：仅封装 backtraderApi 中 backtest Store 使用的 API 方法，
 * 不影响 EventBus 相关逻辑
 */
import { backtraderApi } from '@/api/quant/backtrader'
import type { BacktestResult } from '@/types/quant-analysis'

/**
 * 兼容 HTTP 层的两种响应形态。
 *
 * createApi.parseResponse 会把后端 {"data": [...]} 信封抽成数组，
 * 而部分 mock / 旧代理路径仍返回 {"list": [...]}。历史上这里只认 .list，
 * 导致 GET /api/backtrader/history 的数据恒为空数组（A5 阻塞项 D2b）。
 */
export function extractHistoryList(remote: unknown): BacktestResult[] {
  if (Array.isArray(remote)) return remote as BacktestResult[]
  const list = (remote as { list?: unknown } | null)?.list
  return Array.isArray(list) ? (list as BacktestResult[]) : []
}

export class QuantBacktestRepository {
  async getBacktestHistory(params?: {
    strategyId?: string
    stockCode?: string
    limit?: number
    offset?: number
  }): Promise<BacktestResult[]> {
    const remote: unknown = await backtraderApi.getBacktestHistory(params)
    return extractHistoryList(remote)
  }

  async saveBacktestRecord(record: Parameters<typeof backtraderApi.saveBacktestRecord>[0]) {
    return await backtraderApi.saveBacktestRecord(record)
  }

  async deleteBacktestRecord(id: string) {
    return await backtraderApi.deleteBacktestRecord(id)
  }
}

let _instance: QuantBacktestRepository | null = null
export const useQuantBacktestRepository = () => {
  if (!_instance) _instance = new QuantBacktestRepository()
  return _instance
}
