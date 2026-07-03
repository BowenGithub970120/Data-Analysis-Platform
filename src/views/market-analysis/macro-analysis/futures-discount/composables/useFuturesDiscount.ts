import { ElMessage } from '@/utils/element'
import { useFuturesDiscountStore } from '@/store/modules/futures-discount/main'
import { useMacroAnalysisStore } from '@/store/modules/macro-analysis/main'
import { calculateFuturesDiscount, getParts } from '@/api/market/futures-discount'
import dayjs from 'dayjs'

export function useFuturesDiscount() {
  const store = useFuturesDiscountStore()
  const macroStore = useMacroAnalysisStore()

  /**
   * 将用户选择的"标准部位名"翻译成后端认识的"原始品名"。
   * 期货折现货的下拉展示的是标准名，但后端 filter / calculate 仍按
   * market_prices.product_name 原始值匹配，所以必须把标准名映射回 raw。
   */
  async function resolveRawPart(
    supplyType: '期货' | '现货',
    origin: string,
    dataSources: string[],
    standardName: string
  ): Promise<string> {
    if (!standardName) return standardName
    const ds = dataSources.join(',')
    const res = await getParts(supplyType, origin, ds)
    const rawParts = res.data?.parts ?? []
    // 在原始品名列表里挑出"标准化后等于用户选择"的那一个；
    // 如果没有命中（说明列表里全是同一标准名），则回退到用户原值。
    const matched = rawParts.find((raw) => normalizePartName(raw) === standardName)
    return matched ?? standardName
  }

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
      // 将标准部位名解析为后端识别的原始品名
      const [rawFuturesPart, rawSpotPart] = await Promise.all([
        resolveRawPart('期货', store.futuresOrigin, store.futuresDataSources, store.futuresPart),
        resolveRawPart('现货', store.spotOrigin, store.spotDataSources, store.spotPart)
      ])
      const result = await calculateFuturesDiscount({
        startDate,
        endDate,
        params: {
          ...store.buildCalculationParams(),
          futuresPart: rawFuturesPart,
          spotPart: rawSpotPart,
          spotFactoryCode: store.spotFactoryCode
        }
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

// 局部 import：避免循环依赖
import { normalizePartName } from '../../composables/usePartNameMap'
