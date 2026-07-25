// @ts-nocheck — FIXME: 移除 @ts-nocheck，修复类型错误（审计报告 #9）
/**
 * Quant Exchange Repository — 交易所对接领域数据访问层
 * 封装 @/api/quant/exchange 调用，解耦 Store 与 API 直连
 */
import * as exchangeApi from '@/api/quant/exchange'

export class QuantExchangeRepository {
  async listAccounts(): Promise<Record<string, unknown>[]> {
    const result = await exchangeApi.listAccounts()
    return Array.isArray(result) ? result : []
  }

  async createAccount(data: Record<string, unknown>) {
    await exchangeApi.createAccount(data)
  }

  async deleteAccount(id: string) {
    await exchangeApi.deleteAccount(id)
  }

  async testConnection(id: string) {
    return await exchangeApi.testConnection(id)
  }

  async getPositions(accountId: string): Promise<Record<string, unknown>[]> {
    const result = await exchangeApi.getPositions(accountId)
    return Array.isArray(result) ? result : []
  }
}

let _instance: QuantExchangeRepository | null = null
export const useQuantExchangeRepository = () => {
  if (!_instance) _instance = new QuantExchangeRepository()
  return _instance
}
