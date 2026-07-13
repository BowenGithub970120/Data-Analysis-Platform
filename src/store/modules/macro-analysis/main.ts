/**
 * 宏观分析 Pinia Store
 * CPI 预测模块：所有响应式状态集中管理
 */
import { defineStore } from 'pinia'
import { ref } from 'vue'
import type {
  MacroRuntimeConfig,
  ForecastReport,
  AvailableColumn,
  SarimaxParams
} from '@/api/market/macro-analysis'

export const useMacroAnalysisStore = defineStore(
  'macroAnalysis',
  () => {
    const loading = ref(false)
    const savingConfig = ref(false)
    const settingsPanelVisible = ref(false)

    const mode = ref<'auto' | 'manual'>('auto')
    const forecastType = ref<'long' | 'short'>('long')
    const dataSourceMode = ref<'upload' | 'database'>('upload')

    const longFoodOrder = ref<SarimaxParams>({ p: 2, d: 1, q: 0, P: 1, D: 0, Q: 1, s: 12 })
    const longFoodSeasonal = ref<SarimaxParams>({ p: 0, d: 0, q: 0, P: 1, D: 0, Q: 1, s: 12 })
    const longNonfoodOrder = ref<SarimaxParams>({ p: 1, d: 0, q: 1, P: 1, D: 1, Q: 1, s: 12 })
    const longNonfoodSeasonal = ref<SarimaxParams>({ p: 0, d: 0, q: 0, P: 1, D: 1, Q: 1, s: 12 })
    const shortFoodOrder = ref<SarimaxParams>({ p: 2, d: 0, q: 1, P: 1, D: 0, Q: 1, s: 12 })
    const shortFoodSeasonal = ref<SarimaxParams>({ p: 0, d: 0, q: 0, P: 1, D: 0, Q: 1, s: 12 })
    const shortNonfoodOrder = ref<SarimaxParams>({ p: 1, d: 1, q: 1, P: 1, D: 0, Q: 1, s: 12 })
    const shortNonfoodSeasonal = ref<SarimaxParams>({ p: 0, d: 0, q: 0, P: 1, D: 0, Q: 1, s: 12 })

    const longFoodExog = ref<string[]>([
      'spring_pre',
      'spring_dur',
      'spring_post',
      'veg_l3',
      'pork_l3'
    ])
    const longNonfoodExog = ref<string[]>([
      'spring_pre',
      'spring_dur',
      'spring_post',
      'crb_l1',
      'pmi_l1'
    ])
    const shortFoodExog = ref<string[]>([
      'spring_pre',
      'spring_dur',
      'spring_post',
      'veg_l1',
      'pork_l3'
    ])
    const shortNonfoodExog = ref<string[]>([
      'spring_pre',
      'spring_dur',
      'spring_post',
      'crude_l1',
      'pmi_l1'
    ])

    const forecastSteps = ref(12)
    const adfAlpha = ref(0.05)
    const grangerMaxlag = ref(12)
    const grangerAlpha = ref(0.1)
    const foodWeight = ref(30.0)
    const trainWindowMonths = ref<number | null>(null)
    const foodSubMode = ref<'sub_synthesis' | 'sub_exog'>('sub_synthesis')

    const report = ref<ForecastReport | null>(null)
    const availableColumns = ref<AvailableColumn[]>([])
    const dataSourceReady = ref(false)
    const uploadedFilename = ref<string | null>(null)

    // 显示日期范围（所有Tab共用）
    const displayDateStart = ref<string | null>(null)
    const displayDateEnd = ref<string | null>(null)

    function buildRuntimeConfig(): MacroRuntimeConfig {
      return {
        mode: mode.value,
        forecast_type: forecastType.value,
        data_source_mode: dataSourceMode.value,
        database_table: null,
        long_food_order: { ...longFoodOrder.value },
        long_food_seasonal: { ...longFoodSeasonal.value },
        long_nonfood_order: { ...longNonfoodOrder.value },
        long_nonfood_seasonal: { ...longNonfoodSeasonal.value },
        short_food_order: { ...shortFoodOrder.value },
        short_food_seasonal: { ...shortFoodSeasonal.value },
        short_nonfood_order: { ...shortNonfoodOrder.value },
        short_nonfood_seasonal: { ...shortNonfoodSeasonal.value },
        long_food_exog: [...longFoodExog.value],
        long_nonfood_exog: [...longNonfoodExog.value],
        short_food_exog: [...shortFoodExog.value],
        short_nonfood_exog: [...shortNonfoodExog.value],
        forecast_steps: forecastSteps.value,
        adf_alpha: adfAlpha.value,
        granger_maxlag: grangerMaxlag.value,
        granger_alpha: grangerAlpha.value,
        food_weight: foodWeight.value,
        train_window_months: trainWindowMonths.value,
        food_sub_mode: foodSubMode.value
      }
    }

    return {
      loading,
      savingConfig,
      settingsPanelVisible,
      mode,
      forecastType,
      dataSourceMode,
      longFoodOrder,
      longFoodSeasonal,
      longNonfoodOrder,
      longNonfoodSeasonal,
      shortFoodOrder,
      shortFoodSeasonal,
      shortNonfoodOrder,
      shortNonfoodSeasonal,
      longFoodExog,
      longNonfoodExog,
      shortFoodExog,
      shortNonfoodExog,
      forecastSteps,
      adfAlpha,
      grangerMaxlag,
      grangerAlpha,
      foodWeight,
      trainWindowMonths,
      foodSubMode,
      report,
      availableColumns,
      dataSourceReady,
      uploadedFilename,
      displayDateStart,
      displayDateEnd,
      buildRuntimeConfig
    }
  },
  {
    persist: {
      pick: [
        'mode',
        'forecastType',
        'dataSourceMode',
        'dataSourceReady',
        'uploadedFilename',
        // 'report' 移除：report 不持久化，每次从后端 /cached-result 拉取，
        // 避免 localStorage 旧缓存覆盖新预测结果
        'longFoodOrder',
        'longFoodSeasonal',
        'longNonfoodOrder',
        'longNonfoodSeasonal',
        'shortFoodOrder',
        'shortFoodSeasonal',
        'shortNonfoodOrder',
        'shortNonfoodSeasonal',
        'longFoodExog',
        'longNonfoodExog',
        'shortFoodExog',
        'shortNonfoodExog',
        'forecastSteps',
        'adfAlpha',
        'grangerMaxlag',
        'grangerAlpha',
        'foodWeight',
        'trainWindowMonths',
        'foodSubMode',
        'displayDateStart',
        'displayDateEnd'
      ]
    }
  }
)
