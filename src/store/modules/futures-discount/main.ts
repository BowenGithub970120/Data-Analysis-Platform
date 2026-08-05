import { defineStore } from 'pinia'
import { ref, computed } from 'vue'
import type { SpotConvertedPoint, CalculationParams } from '@/api/market/futures-discount'
import { DEFAULT_PARAMS } from '@/views/market-analysis/macro-analysis/futures-discount/composables/useFuturesDiscountState'

export const useFuturesDiscountStore = defineStore(
  'futuresDiscount',
  () => {
    const loading = ref(false)
    const settingsPanelVisible = ref(false)

    // 数据来源已固定 — 期货仅必孚数据，现货为必孚数据/牧集数据/阿巴圭
    // 数据筛选 — 期货
    const futuresDataSources = ref<string[]>(['必孚数据'])
    const futuresOrigin = ref('巴西')
    const futuresPart = ref('牛八件套')
    const futuresPercentile = ref(DEFAULT_PARAMS.futuresPercentile)

    // 数据筛选 — 现货
    const spotDataSources = ref<string[]>(['必孚数据', '牧集数据', '阿巴圭'])
    const spotOrigin = ref('巴西')
    const spotPart = ref('牛前八件套')
    const spotFactoryCode = ref('') // 按 2026-07-03 用户要求新增：现货数据按 数据来源+产地+部位 过滤后的厂号
    const spotPercentile = ref(DEFAULT_PARAMS.spotPercentile)

    // 时间范围（默认跟随全局日期）
    const timeRange = ref(-2)
    const customStartDate = ref('')
    const customEndDate = ref('')

    // 计算参数
    const tariffRate = ref(DEFAULT_PARAMS.tariffRate)
    const vatRate = ref(DEFAULT_PARAMS.vatRate)
    const annualFundingCostRate = ref(DEFAULT_PARAMS.annualFundingCostRate)
    const firstPaymentRatio = ref(DEFAULT_PARAMS.firstPaymentRatio)
    const firstPaymentDays = ref(DEFAULT_PARAMS.firstPaymentDays)
    const secondPaymentRatio = ref(DEFAULT_PARAMS.secondPaymentRatio)
    const secondPaymentDays = ref(DEFAULT_PARAMS.secondPaymentDays)
    const finalPaymentRatio = ref(DEFAULT_PARAMS.finalPaymentRatio)
    const finalPaymentDays = ref(DEFAULT_PARAMS.finalPaymentDays)
    const miscFees = ref(DEFAULT_PARAMS.miscFees)

    // 计算结果
    const result = ref<SpotConvertedPoint[]>([])
    const avgSpread = ref(0)
    const avgSpreadRate = ref(0)

    const latestSpread = computed(() => {
      const pts = result.value
      return pts.length ? pts[pts.length - 1].spread : 0
    })

    const paymentRatioSum = computed(
      () => firstPaymentRatio.value + secondPaymentRatio.value + finalPaymentRatio.value
    )

    const isPaymentRatioValid = computed(() => Math.abs(paymentRatioSum.value - 100) < 0.001)

    function buildCalculationParams(): CalculationParams {
      return {
        futuresDataSources: futuresDataSources.value,
        futuresOrigin: futuresOrigin.value,
        futuresPart: futuresPart.value,
        futuresPercentile: futuresPercentile.value,
        spotDataSources: spotDataSources.value,
        spotOrigin: spotOrigin.value,
        spotPart: spotPart.value,
        spotPercentile: spotPercentile.value,
        tariffRate: tariffRate.value,
        vatRate: vatRate.value,
        annualFundingCostRate: annualFundingCostRate.value,
        firstPaymentRatio: firstPaymentRatio.value,
        firstPaymentDays: firstPaymentDays.value,
        secondPaymentRatio: secondPaymentRatio.value,
        secondPaymentDays: secondPaymentDays.value,
        finalPaymentRatio: finalPaymentRatio.value,
        finalPaymentDays: finalPaymentDays.value,
        miscFees: miscFees.value
      }
    }

    function resetToDefault() {
      futuresOrigin.value = '巴西'
      futuresPart.value = '牛八件套'
      futuresPercentile.value = DEFAULT_PARAMS.futuresPercentile
      spotOrigin.value = '巴西'
      spotPart.value = '牛前八件套'
      spotFactoryCode.value = ''
      spotPercentile.value = DEFAULT_PARAMS.spotPercentile
      tariffRate.value = DEFAULT_PARAMS.tariffRate
      vatRate.value = DEFAULT_PARAMS.vatRate
      annualFundingCostRate.value = DEFAULT_PARAMS.annualFundingCostRate
      firstPaymentRatio.value = DEFAULT_PARAMS.firstPaymentRatio
      firstPaymentDays.value = DEFAULT_PARAMS.firstPaymentDays
      secondPaymentRatio.value = DEFAULT_PARAMS.secondPaymentRatio
      secondPaymentDays.value = DEFAULT_PARAMS.secondPaymentDays
      finalPaymentRatio.value = DEFAULT_PARAMS.finalPaymentRatio
      finalPaymentDays.value = DEFAULT_PARAMS.finalPaymentDays
      miscFees.value = DEFAULT_PARAMS.miscFees
    }

    return {
      loading,
      settingsPanelVisible,
      futuresDataSources,
      futuresOrigin,
      futuresPart,
      futuresPercentile,
      spotDataSources,
      spotOrigin,
      spotPart,
      spotFactoryCode,
      spotPercentile,
      timeRange,
      customStartDate,
      customEndDate,
      tariffRate,
      vatRate,
      annualFundingCostRate,
      firstPaymentRatio,
      firstPaymentDays,
      secondPaymentRatio,
      secondPaymentDays,
      finalPaymentRatio,
      finalPaymentDays,
      miscFees,
      result,
      avgSpread,
      avgSpreadRate,
      latestSpread,
      paymentRatioSum,
      isPaymentRatioValid,
      buildCalculationParams,
      resetToDefault
    }
  },
  {
    persist: {
      pick: [
        'futuresDataSources',
        'futuresOrigin',
        'futuresPart',
        'futuresPercentile',
        'spotDataSources',
        'spotOrigin',
        'spotPart',
        'spotFactoryCode',
        'spotPercentile',
        'timeRange',
        'tariffRate',
        'vatRate',
        'annualFundingCostRate',
        'firstPaymentRatio',
        'firstPaymentDays',
        'secondPaymentRatio',
        'secondPaymentDays',
        'finalPaymentRatio',
        'finalPaymentDays',
        'miscFees'
      ],
      // 修复：persist 从 localStorage 恢复旧版空字符串 '' 时会覆盖新版默认值，
      // 导致 spotOrigin/spotPart 为 ''，进而厂号下拉被 disabled 且不加载厂号数据。
      afterHydrate(ctx) {
        const s = ctx.store
        if (!s.spotOrigin) s.spotOrigin = '巴西'
        if (!s.spotPart) s.spotPart = '牛前八件套'
      }
    }
  }
)
