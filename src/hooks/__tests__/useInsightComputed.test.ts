/**
 * useInsightComputed - 关键 computed 属性精选测试
 *
 * 测试策略：vi.mock Pinia Store，Mock 后验证 critical 业务逻辑
 */
import { describe, it, expect, vi, beforeEach } from 'vitest'
import { reactive } from 'vue'

// ── 模拟 Pinia Store ──────────────────────────────────────
const mockStore = reactive({
  targetMonth: '',
  modelMode: 'auto' as string,
  historyWindow: 24,
  seasonalPeriod: 12,
  seasonalModel: 'additive',
  // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
  summary: null as any,
  // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
  insightControls: null as any,
  // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
  runtimeConfig: null as any,
  // eslint-disable-next-line @typescript-eslint/no-explicit-any -- API 数据行（schema 未知，raw 行边界）
  totalSeriesRows: [] as any[],
  // eslint-disable-next-line @typescript-eslint/no-explicit-any -- API 数据行（schema 未知，raw 行边界）
  forecastTimelineRows: [] as any[],
  // eslint-disable-next-line @typescript-eslint/no-explicit-any -- API 数据行（schema 未知，raw 行边界）
  countryStructureRows: [] as any[],
  loading: false,
  selectedBackcastTargets: [] as string[],
  // eslint-disable-next-line @typescript-eslint/no-explicit-any -- API 数据行（schema 未知，raw 行边界）
  backcastRows: [] as any[],
  selectedSeasonalSeries: [] as string[],
  // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
  seasonalDecompositionMap: {} as Record<string, any>,
  // eslint-disable-next-line @typescript-eslint/no-explicit-any -- API 数据行（schema 未知，raw 行边界）
  availableColumns: [] as any[],
  // eslint-disable-next-line @typescript-eslint/no-explicit-any -- API 数据行（schema 未知，raw 行边界）
  availableModels: [] as any[],
  availableHistoryWindows: [] as number[],
  availableTargetMonths: [] as string[],
  availableBackcastMonths: [] as string[],
  availableSeasonalPeriods: [] as number[],
  availableSeasonalModels: [] as string[],
  chartShowFittedLines: true,
  chartShowCountryShare: true
})

vi.mock('@/store/modules/market-insight', () => ({
  useMarketInsightStore: () => mockStore
}))

// ── 需要外部注入的函数 ───────────────────────────────────
const fakeBuildMonthRangeFromList = (values: string[]) => {
  if (!values.length) return []
  const sorted = [...values].sort()
  return sorted // 简化，返回排序后的月份
}

const fakeCalculateForecastHorizon = (_selectedTargetMonth?: string | string[]) => {
  return 12
}

import { useInsightComputed } from '@/views/market-analysis/insight/composables/useInsightComputed'

describe('useInsightComputed', () => {
  let c: ReturnType<typeof useInsightComputed>

  beforeEach(() => {
    // 重置 store
    mockStore.targetMonth = ''
    mockStore.modelMode = 'auto'
    mockStore.historyWindow = 24
    mockStore.seasonalPeriod = 12
    mockStore.seasonalModel = 'additive'
    mockStore.summary = null
    mockStore.insightControls = null
    mockStore.runtimeConfig = null
    mockStore.totalSeriesRows = []
    mockStore.forecastTimelineRows = []
    mockStore.countryStructureRows = []
    mockStore.loading = false
    mockStore.selectedBackcastTargets = []
    mockStore.backcastRows = []
    mockStore.selectedSeasonalSeries = []
    mockStore.seasonalDecompositionMap = {}
    mockStore.availableColumns = []
    mockStore.availableModels = [
      { value: 'seasonal_regression', label: '季节趋势回归' },
      { value: 'moving_average', label: '滚动均值' }
    ]
    mockStore.availableHistoryWindows = [12, 24, 36]
    mockStore.availableTargetMonths = ['2024-06', '2024-07']
    mockStore.availableBackcastMonths = []
    mockStore.availableSeasonalPeriods = [4, 12]
    mockStore.availableSeasonalModels = ['additive', 'multiplicative']
    mockStore.chartShowFittedLines = true
    mockStore.chartShowCountryShare = true

    c = useInsightComputed({
      buildMonthRangeFromList: fakeBuildMonthRangeFromList,
      calculateForecastHorizon: fakeCalculateForecastHorizon
    })
  })

  // ── forecastDirectionLabel ─────────────────────────────
  describe('forecastDirectionLabel', () => {
    it('returns "上行" when forecast_change >= 0', () => {
      mockStore.summary = {
        forecast_compare: { forecast_change: 100, previous_total_forecast: 1000 }
      }
      expect(c.forecastDirectionLabel.value).toBe('上行')
    })

    it('returns "下行" when forecast_change < 0', () => {
      mockStore.summary = {
        forecast_compare: { forecast_change: -50, previous_total_forecast: 1000 }
      }
      expect(c.forecastDirectionLabel.value).toBe('下行')
    })

    it('returns "上行" when delta is 0', () => {
      mockStore.summary = {
        forecast_compare: { forecast_change: 0, previous_total_forecast: 1000 }
      }
      expect(c.forecastDirectionLabel.value).toBe('上行')
    })
  })

  // ── accuracyNarrative ──────────────────────────────────
  describe('accuracyNarrative', () => {
    it('returns wait message when MAPE is missing', () => {
      mockStore.summary = { selected_model_metrics: {} }
      expect(c.accuracyNarrative.value).toBe('误差信息待返回')
    })

    it('returns low-error narrative when MAPE <= 5', () => {
      mockStore.summary = { selected_model_metrics: { mape: 3.5 } }
      expect(c.accuracyNarrative.value).toContain('误差很低')
    })

    it('returns moderate-error narrative when 5 < MAPE <= 10', () => {
      mockStore.summary = { selected_model_metrics: { mape: 8.0 } }
      expect(c.accuracyNarrative.value).toContain('误差可控')
    })

    it('returns high-error narrative when MAPE > 10', () => {
      mockStore.summary = { selected_model_metrics: { mape: 15.2 } }
      expect(c.accuracyNarrative.value).toContain('误差偏高')
    })
  })

  // ── executiveSummary ───────────────────────────────────
  describe('executiveSummary', () => {
    it('builds summary with month + total + direction + confidence', () => {
      mockStore.summary = {
        target_month: '2024-06',
        total_forecast: 50000,
        confidence_level: '高可信度',
        forecast_compare: { forecast_change: 100, previous_total_forecast: 40000 }
      }
      const summary = c.executiveSummary.value
      expect(summary).toContain('2024-06')
      expect(summary).toContain('50,000.00 吨')
      expect(summary).toContain('上行')
      expect(summary).toContain('高可信度')
    })
  })

  // ── emptyStateMessage ──────────────────────────────────
  describe('emptyStateMessage', () => {
    it('returns empty string when loading (preserves cached results with v-loading overlay)', () => {
      mockStore.loading = true
      expect(c.emptyStateMessage.value).toBe('')
      mockStore.loading = false
    })

    it('returns no-summary message when summary is null', () => {
      mockStore.loading = false
      mockStore.summary = null
      expect(c.emptyStateMessage.value).toContain('暂无可展示')
    })

    it('returns empty string when data exists', () => {
      mockStore.summary = { target_month: '2024-06' }
      mockStore.totalSeriesRows = [{ month: '2024-01', total: 100 }]
      expect(c.emptyStateMessage.value).toBe('')
    })

    it('returns no-data message when series rows are empty', () => {
      mockStore.summary = { target_month: '2024-06' }
      mockStore.totalSeriesRows = []
      mockStore.forecastTimelineRows = []
      expect(c.emptyStateMessage.value).toContain('暂无趋势数据')
    })
  })

  // ── selectedVsRecommendedAlert ─────────────────────────
  describe('selectedVsRecommendedAlert', () => {
    it('fires alert when selected and recommended exist (label≠key semantics)', () => {
      // NOTE: selectedVsRecommendedAlert compares selected (model key) vs
      // recommended (model label), so they never equal when both exist
      mockStore.summary = { selected_model: 'seasonal_regression' }
      mockStore.insightControls = {
        recommended_model_mode: 'seasonal_regression',
        model_recommendations: [
          { value: 'seasonal_regression', label: '季节趋势回归', priority: 3 }
        ]
      }
      mockStore.modelMode = 'recommended'
      mockStore.runtimeConfig = {}
      // Alert fires because 'seasonal_regression' !== '季节趋势回归'
      expect(c.selectedVsRecommendedAlert.value).toBeTruthy()
      expect(c.selectedVsRecommendedAlert.value?.title).toContain('不一致')
    })

    it('returns alert when selected != recommended', () => {
      mockStore.summary = { selected_model: 'moving_average' }
      mockStore.insightControls = {
        recommended_model_mode: 'seasonal_regression',
        recommended_model_reason: '误差更低且业务解释性强',
        model_recommendations: [
          { value: 'seasonal_regression', label: '季节趋势回归', priority: 3 }
        ]
      }
      mockStore.modelMode = 'manual'
      mockStore.runtimeConfig = {}
      const alert = c.selectedVsRecommendedAlert.value
      expect(alert).not.toBeNull()
      expect(alert!.title).toContain('不一致')
      expect(alert!.desc).toContain('季节趋势回归')
    })
  })

  // ── parameterSourceShortLabel ──────────────────────────
  describe('parameterSourceShortLabel', () => {
    it('returns "系统推荐" when modelMode is recommended', () => {
      mockStore.modelMode = 'recommended'
      expect(c.parameterSourceShortLabel.value).toContain('系统推荐')
    })

    it('returns "自动优选" when modelMode is auto', () => {
      mockStore.modelMode = 'auto'
      expect(c.parameterSourceShortLabel.value).toContain('自动优选')
    })

    it('returns "人工指定" for manual mode', () => {
      mockStore.modelMode = 'manual'
      expect(c.parameterSourceShortLabel.value).toContain('人工指定')
    })
  })
})
