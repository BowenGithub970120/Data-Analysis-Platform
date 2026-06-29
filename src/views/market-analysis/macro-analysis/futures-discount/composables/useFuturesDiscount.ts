import { ElMessage } from '@/utils/element'
import { useFuturesDiscountStore } from '@/store/modules/futures-discount/main'
import { useMacroAnalysisStore } from '@/store/modules/macro-analysis/main'
import { calculateFuturesDiscount } from '@/api/market/futures-discount'
import dayjs from 'dayjs'

export function useFuturesDiscount() {
  const store = useFuturesDiscountStore()
  const macroStore = useMacroAnalysisStore()

  function getDateRange(): { startDate: string; endDate: string } {
    if (store.timeRange === -1) {
      // 自定义日期：使用用户指定的开始和结束日期
      const startDate = store.customStartDate || dayjs().subtract(365, 'day').format('YYYY-MM-DD')
      const endDate = store.customEndDate || dayjs().format('YYYY-MM-DD')
      return { startDate, endDate }
    } else if (store.timeRange === -2) {
      // 全局日期：使用 macro-analysis 的全局日期
      const startDate =
        macroStore.displayDateStart ||
        dayjs().subtract(1, 'year').startOf('month').format('YYYY-MM-DD')
      const endDate = macroStore.displayDateEnd || dayjs().endOf('month').format('YYYY-MM-DD')
      return { startDate, endDate }
    }
    // 预设范围：结束日期用今天，开始日期往前推 N 天
    const endDate = dayjs().format('YYYY-MM-DD')
    const startDate = dayjs().subtract(store.timeRange, 'day').format('YYYY-MM-DD')
    return { startDate, endDate }
  }

  async function handleCalculate() {
    if (!store.futuresOrigin || !store.futuresPart) {
      ElMessage.warning('请选择期货产地和部位')
      return
    }
    if (!store.spotOrigin || !store.spotPart) {
      ElMessage.warning('请选择现货产地和部位')
      return
    }
    if (!store.isPaymentRatioValid) {
      ElMessage.error('付款比例之和必须等于100%')
      return
    }

    store.loading = true
    try {
      const { startDate, endDate } = getDateRange()
      const result = await calculateFuturesDiscount({
        startDate,
        endDate,
        params: store.buildCalculationParams()
      })
      if (result.error) {
        ElMessage.error(`计算失败: ${result.error}`)
        return
      }
      store.result = result.data?.points ?? []
      store.avgSpread = result.data?.avgSpread ?? 0
      store.avgSpreadRate = result.data?.avgSpreadRate ?? 0
    } finally {
      store.loading = false
    }
  }

  return { handleCalculate }
}
