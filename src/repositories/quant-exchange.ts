// 审计#9批次8: 类型错误已修复
/**
 * Quant Exchange Repository — 交易所对接领域数据访问层
 * 封装 @/api/quant/exchange 调用，解耦 Store 与 API 直连
 */
import * as exchangeApi from '@/api/quant/exchange'

export class QuantExchangeRepository {
  // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
  async listAccounts(): Promise<any[]> {
    const result = await exchangeApi.listAccounts()
    return Array.isArray(result) ? result : []
  }

  // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
  async createAccount(data: any) {
    await exchangeApi.createAccount(data)
  }

  async deleteAccount(id: string) {
    await exchangeApi.deleteAccount(id)
  }

  async testConnection(id: string) {
    return await exchangeApi.testConnection(id)
  }

  // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
  async getPositions(accountId: string): Promise<any[]> {
    const result = await exchangeApi.getPositions(accountId)
    return Array.isArray(result) ? result : []
  }
}

let _instance: QuantExchangeRepository | null = null
export const useQuantExchangeRepository = () => {
  if (!_instance) _instance = new QuantExchangeRepository()
  return _instance
}
