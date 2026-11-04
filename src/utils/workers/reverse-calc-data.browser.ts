/**
 * 主线程：投递反算任务前预取计算所需的基础数据快照。
 *
 * 只允许被 reverse-calculation-client.ts 引用，不得进入 Worker 依赖图。
 * 取数口径与 taxData.ts / purchaseData.ts 保持一致：
 * - 税率：supplier.country + goods.category
 * - 销售增值税率：sales.category（回退 goods.category）
 * - 银行费率：payments 中出现的全部银行
 */
import type { ProfitFormData } from '../../views/business-analysis/profit-analysis/utils/types'
import type { ReverseCalcBaseData } from './reverse-calc-data'
import {
  getTaxRates,
  getVatRateByCategory,
  getBankFeeInfoBatch
} from '../../views/business-analysis/profit-analysis/utils/matchingData'

export async function collectReverseCalcBaseData(
  formData: Partial<ProfitFormData>
): Promise<ReverseCalcBaseData> {
  const country = formData.supplier?.country ?? ''
  const goodsCategory = formData.goods?.category ?? ''
  const salesCategory = formData.sales?.category ?? goodsCategory
  const categories = [...new Set([goodsCategory, salesCategory].filter((c) => c.length > 0))]
  const bankNames = [
    ...new Set(
      (formData.payments ?? [])
        .map((payment) => payment.bank)
        .filter((bank): bank is string => typeof bank === 'string' && bank.length > 0)
    )
  ]

  const [taxRates, vatRateEntries, bankFeeInfo] = await Promise.all([
    getTaxRates(country, goodsCategory),
    Promise.all(
      categories.map(async (category) => [category, await getVatRateByCategory(category)] as const)
    ),
    getBankFeeInfoBatch(bankNames)
  ])

  return {
    taxRates,
    vatRateByCategory: Object.fromEntries(vatRateEntries),
    bankFeeInfo
  }
}
