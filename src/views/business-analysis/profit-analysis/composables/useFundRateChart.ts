/**
 * useFundRateChart.ts — 资金利润率分析图表 composable
 */

import { getCssVar } from '@/utils/ui/colors'
import { ref, computed, type ComputedRef } from 'vue'
import { ElMessage } from '@/utils/element'
import { echarts } from '@/plugins/echarts'
import {
  calculateFundProfitRateTimeSeries,
  clearCalculationCache,
  DEFAULT_SENSITIVITY_CONFIG,
  type TimePointData,
  type SensitivityConfig
} from '../utils/sensitivityAnalysis'
import {
  normalizeTooltipParams,
  getThemeColor,
  getThemeColorAlpha,
  calculateInitialZoomEnd,
  type BusinessTableRow,
  type TooltipSeriesParam
} from './sharedChartTypes'

export function useFundRateChart(businessData: ComputedRef<BusinessTableRow>) {
  // ─── 状态 ──────────────────────────────────────────────────

  const fundRateChartRef = ref<HTMLElement>()
  let fundRateChartInstance: echarts.ECharts | null = null
  const timeSeriesData = ref<TimePointData[]>([])
  const sensitivityConfig = ref<SensitivityConfig>({ ...DEFAULT_SENSITIVITY_CONFIG })

  // ─── 计算属性 ──────────────────────────────────────────────

  const currentRate = computed(() => {
    if (timeSeriesData.value.length === 0) return '0.00'
    const todayDate = businessData.value.calculationDate
    const todayPoint = timeSeriesData.value.find((item) => item.date === todayDate)
    if (todayPoint) {
      return todayPoint.fundProfitRate.toFixed(2)
    }
    return timeSeriesData.value[timeSeriesData.value.length - 1].fundProfitRate.toFixed(2)
  })

  const currentRateClass = computed(() => {
    const rate = parseFloat(currentRate.value)
    if (rate > 0) return 'positive'
    if (rate < 0) return 'negative'
    return ''
  })

  // ─── 数据加载 ──────────────────────────────────────────────

  const loadTimeSeriesData = async (
    loading: ReturnType<typeof ref<boolean>>,
    loadingProgress: ReturnType<typeof ref<number>>,
    loadingTotal: ReturnType<typeof ref<number>>
  ) => {
    loading.value = true
    loadingProgress.value = 0
    loadingTotal.value = 0

    try {
      const formData = businessData.value._formData
      if (!formData) {
        ElMessage.error('无法获取表单数据')
        return
      }

      clearCalculationCache()

      timeSeriesData.value = await calculateFundProfitRateTimeSeries(formData, {
        ...sensitivityConfig.value,
        onProgress: (current: number, total: number) => {
          loadingProgress.value = current
          loadingTotal.value = total
        }
      })

      if (timeSeriesData.value.length === 0) {
        ElMessage.warning('没有可分析的数据')
        return
      }

      initFundRateChart()
    } catch (error) {
      console.error('加载时间序列数据失败:', error)
      ElMessage.error('加载数据失败')
    } finally {
      loading.value = false
    }
  }

  // ─── 图表初始化 ────────────────────────────────────────────

  const initFundRateChart = () => {
    if (!fundRateChartRef.value) return

    fundRateChartInstance = echarts.init(fundRateChartRef.value)

    const dates = timeSeriesData.value.map((item) => item.date)
    const rates = timeSeriesData.value.map((item) => item.fundProfitRate)
    const grossRates = timeSeriesData.value.map((item) => item.grossProfitRate ?? 0)
    const netRates = timeSeriesData.value.map((item) => item.netProfitRate ?? 0)
    const fundRevenueRates = timeSeriesData.value.map((item) => item.fundRevenueRate ?? 0)

    const todayDate = businessData.value.calculationDate
    const todayIndex = dates.findIndex((date) => date === todayDate)

    const option: echarts.EChartsCoreOption = {
      tooltip: {
        trigger: 'axis',
        formatter: (rawParams: unknown) => {
          const params = normalizeTooltipParams(rawParams)
          if (params.length === 0) return ''
          const point = timeSeriesData.value[params[0].dataIndex]
          const colorMap: Record<string, string> = {}
          params.forEach((p: TooltipSeriesParam) => {
            colorMap[p.seriesName] = p.color
          })
          return `
          <div style="font-weight: bold; margin-bottom: 8px;">${params[0].axisValue}</div>
          <div style="margin: 3px 0;">资金利润率: <span style="color: ${colorMap['资金利润率']}; font-weight: bold;">${point.fundProfitRate.toFixed(2)}%</span></div>
          <div style="margin: 3px 0;">毛利率: <span style="color: ${colorMap['毛利率']}; font-weight: bold;">${(point.grossProfitRate ?? 0).toFixed(2)}%</span></div>
          <div style="margin: 3px 0;">净利率: <span style="color: ${colorMap['净利率']}; font-weight: bold;">${(point.netProfitRate ?? 0).toFixed(2)}%</span></div>
          <div style="margin: 3px 0;">资金收益率: <span style="color: ${colorMap['资金收益率']}; font-weight: bold;">${(point.fundRevenueRate ?? 0).toFixed(2)}%</span></div>
          <div style="margin: 3px 0; color: #999;">净利润: ¥${point.netProfit.toFixed(2)}</div>
          <div style="margin: 3px 0; color: #999;">持有天数: ${point.holdingDays}天</div>
        `
        }
      },
      legend: {
        data: ['资金利润率', '毛利率', '净利率', '资金收益率'],
        top: 10,
        textStyle: { fontSize: 12 }
      },
      grid: {
        left: '3%',
        right: '4%',
        bottom: 50,
        top: 50,
        containLabel: true
      },
      dataZoom: [
        {
          type: 'slider',
          show: true,
          xAxisIndex: [0],
          start: 0,
          end: calculateInitialZoomEnd(dates.length),
          height: 20,
          bottom: 10,
          borderColor: '#ddd',
          fillerColor: getThemeColorAlpha(0.15),
          handleStyle: { color: getThemeColor() },
          textStyle: { color: '#666' }
        },
        {
          type: 'inside',
          xAxisIndex: [0],
          start: 0,
          end: calculateInitialZoomEnd(dates.length)
        }
      ],
      xAxis: {
        type: 'category',
        data: dates,
        axisLabel: {
          rotate: 45,
          fontSize: 11,
          interval: 'auto',
          showMinLabel: true,
          showMaxLabel: true
        }
      },
      yAxis: [
        {
          type: 'value',
          name: '资金利润率 (%)',
          position: 'left',
          axisLabel: { formatter: '{value}%' }
        },
        {
          type: 'value',
          name: '毛利率/净利率/资金收益率 (%)',
          position: 'right',
          axisLabel: { formatter: '{value}%' },
          splitLine: { show: false }
        }
      ],
      series: [
        {
          name: '资金利润率',
          type: 'line',
          data: rates,
          smooth: true,
          showSymbol: false,
          symbol: 'none',
          itemStyle: { color: getThemeColor() },
          lineStyle: { width: 2 },
          areaStyle: {
            color: new echarts.graphic.LinearGradient(0, 0, 0, 1, [
              { offset: 0, color: getThemeColorAlpha(0.5) },
              { offset: 1, color: getThemeColorAlpha(0.1) }
            ])
          },
          markLine: {
            silent: true,
            symbol: 'none',
            animation: false,
            data:
              todayIndex >= 0
                ? [
                    {
                      xAxis: todayIndex,
                      label: {
                        formatter: '今天',
                        position: 'end',
                        color: 'rgba(34, 197, 94, 0.8)',
                        fontSize: 12,
                        fontWeight: 'bold'
                      },
                      lineStyle: { color: 'rgba(34, 197, 94, 0.5)', width: 2, type: 'dashed' }
                    }
                  ]
                : []
          }
        },
        {
          name: '毛利率',
          type: 'line',
          yAxisIndex: 1,
          data: grossRates,
          smooth: true,
          showSymbol: false,
          symbol: 'none',
          itemStyle: { color: getCssVar('--art-warning') || '#f59e0b' },
          lineStyle: { width: 2, type: 'dashed' },
          emphasis: { focus: 'series' }
        },
        {
          name: '净利率',
          type: 'line',
          yAxisIndex: 1,
          data: netRates,
          smooth: true,
          showSymbol: false,
          symbol: 'none',
          itemStyle: { color: getCssVar('--chart-2') || '#10b981' },
          lineStyle: { width: 2, type: 'dashed' },
          emphasis: { focus: 'series' }
        },
        {
          name: '资金收益率',
          type: 'line',
          yAxisIndex: 1,
          data: fundRevenueRates,
          smooth: true,
          showSymbol: false,
          symbol: 'none',
          itemStyle: { color: '#a78bfa' },
          lineStyle: { width: 2, type: 'dotted' },
          emphasis: { focus: 'series' }
        }
      ]
    }

    fundRateChartInstance.setOption(option)
  }

  // ─── 生命周期 ──────────────────────────────────────────────

  const disposeFundRateChart = () => {
    fundRateChartInstance?.dispose()
    fundRateChartInstance = null
  }

  const resizeFundRateChart = () => {
    fundRateChartInstance?.resize()
  }

  return {
    fundRateChartRef,
    timeSeriesData,
    currentRate,
    currentRateClass,
    loadTimeSeriesData,
    initFundRateChart,
    get fundRateChartInstance() {
      return fundRateChartInstance
    },
    disposeFundRateChart,
    resizeFundRateChart
  }
}
