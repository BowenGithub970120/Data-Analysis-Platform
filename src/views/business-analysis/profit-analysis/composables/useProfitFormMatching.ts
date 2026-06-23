import { ref } from 'vue'
import { ElMessage } from '@/utils/element'
import { getTaxRates, getVatRateByCategory, getBankFeeInfo } from '../utils/matchingData'
import type { ProfitFormData } from '../utils/types'

interface BankFeeInfo {
  费率: number
  最低: number
  最高: number
  电报费: number
  优惠点差: number
}

export function useProfitFormMatching(form: ProfitFormData) {
  const loadingMatchedData = ref(false)
  const matchedDataError = ref('')

  const matchedData = ref<{
    tariffRate: number | null
    vatRate: number | null
    salesVatRate: number | null
    bankFees: BankFeeInfo[]
  }>({
    tariffRate: null,
    vatRate: null,
    salesVatRate: null,
    bankFees: []
  })

  const loadMatchedData = async () => {
    matchedDataError.value = ''
    const f = form
    const banks: BankFeeInfo[] = []

    try {
      // 1. 关税和增值税
      if (f.supplier.country && f.goods.category) {
        try {
          const taxRates = await getTaxRates(f.supplier.country, f.goods.category)
          matchedData.value.tariffRate = taxRates.tariff_rate || 0.12
          matchedData.value.vatRate = taxRates.vat_rate || 0.09
        } catch (error: unknown) {
          console.error('[useProfitFormMatching->taxRates] error:', error)
          matchedData.value.tariffRate = 0.12
          matchedData.value.vatRate = 0.09
          matchedDataError.value = '税率数据获取失败，使用默认值（关税12%，增值税9%）'
        }
      }

      // 2. 销售增值税率
      const salesCategory = f.sales.category || f.goods.category
      if (salesCategory) {
        try {
          matchedData.value.salesVatRate = (await getVatRateByCategory(salesCategory)) || 0.09
        } catch (error: unknown) {
          console.error('[useProfitFormMatching->salesCategory] error:', error)
          matchedData.value.salesVatRate = 0.09
          matchedDataError.value = matchedDataError.value
            ? matchedDataError.value + '；销售增值税率获取失败，使用默认值（9%）'
            : '销售增值税率获取失败，使用默认值（9%）'
        }
      }

      // 3. 银行费率
      for (const payment of f.payments) {
        if (payment.bank) {
          try {
            const bf = await getBankFeeInfo(payment.bank)
            banks.push({
              费率: bf['费率'] || 0.001,
              最低: bf['最低'] || 0,
              最高: bf['最高'] || 0,
              电报费: bf['电报费'] || 0,
              优惠点差: bf['优惠点差'] || 0
            })
          } catch (error: unknown) {
            console.error('[useProfitFormMatching->bf] error:', error)
            banks.push({ 费率: 0.001, 最低: 0, 最高: 0, 电报费: 0, 优惠点差: 0 })
            matchedDataError.value = matchedDataError.value
              ? matchedDataError.value + `；银行 ${payment.bank} 费率获取失败`
              : `银行 ${payment.bank} 费率获取失败，使用默认值`
          }
        } else {
          banks.push({ 费率: 0.001, 最低: 0, 最高: 0, 电报费: 0, 优惠点差: 0 })
        }
      }
      matchedData.value.bankFees = banks

      if (!matchedDataError.value) {
        ElMessage.success('匹配数据加载成功')
      } else {
        ElMessage.warning('部分匹配数据加载失败，将使用默认值')
      }
    } catch (error) {
      console.error('加载匹配数据失败:', error)
      matchedDataError.value = '匹配数据加载失败，将使用默认值进行计算'
    }
  }

  return { loadingMatchedData, matchedDataError, matchedData, loadMatchedData }
}
