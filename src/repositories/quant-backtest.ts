/**
 * Quant Backtest Repository — 回测领域数据访问层
 * 封装 @/api/quant/backtrader 调用，解耦 Store 与 API 直连
 *
 * 注意：仅封装 backtraderApi 中 backtest Store 使用的 API 方法，
 * 不影响 EventBus 相关逻辑
 */
import { backtraderApi } from '@/api/quant/backtrader'
import type { BacktestResult } from '@/types/quant-analysis'

export class QuantBacktestRepository {
  async getBacktestHistory(params?: {
    strategyId?: string
    stockCode?: string
    limit?: number
    offset?: number
  }): Promise<BacktestResult[]> {
    const remote = await backtraderApi.getBacktestHistory(params)
    const remoteList = Array.isArray(remote?.list)
      ? (remote.list as unknown as BacktestResult[])
      : []
    return remoteList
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
