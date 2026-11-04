/**
 * Worker 侧基础数据快照端口（纯模块，不得 import 任何前端 API 层）。
 *
 * 反算迭代中税率 / 银行费率不随变量变化，因此主线程在投递任务前一次性
 * 预取并序列化为快照，Worker 用内存查表替代网络请求：既切断前端依赖图，
 * 也避免一次反算里数百次重复 fetch。
 */
import type { BankFeeInfo } from '../../views/business-analysis/profit-analysis/utils/types'
import type { TaxRateInfo } from '../../views/business-analysis/profit-analysis/utils/calculations/calc-data-port'
import { setCalcDataPort } from '../../views/business-analysis/profit-analysis/utils/calculations/calc-data-port'

export interface ReverseCalcBaseData {
  taxRates: TaxRateInfo
  vatRateByCategory: Record<string, number>
  bankFeeInfo: Record<string, BankFeeInfo>
}

export function installSnapshotCalcDataPort(snapshot: ReverseCalcBaseData): void {
  setCalcDataPort({
    async getTaxRates(): Promise<TaxRateInfo> {
      return snapshot.taxRates
    },
    async getVatRateByCategory(category: string): Promise<number> {
      return snapshot.vatRateByCategory[category] ?? 0
    },
    async getBankFeeInfoBatch(names: string[]): Promise<Record<string, BankFeeInfo>> {
      const out: Record<string, BankFeeInfo> = {}
      for (const name of names) {
        const info = snapshot.bankFeeInfo[name]
        if (info) out[name] = info
      }
      return out
    }
  })
}
