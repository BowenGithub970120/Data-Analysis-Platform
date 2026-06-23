/**
 * useSensitivityChart.ts — 敏感性分析图表 composable
 */

import { ref, watch, type ComputedRef } from 'vue'
import { ElMessage } from '@/utils/element'
import { echarts, type LineSeriesOption } from '@/plugins/echarts'
import {
  calculateSensitivityTimeSeries,
  DEFAULT_SENSITIVITY_CONFIG,
  type TimePointSensitivity,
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

export function useSensitivityChart(businessData: ComputedRef<BusinessTableRow>) {
  // ─── 状态 ──────────────────────────────────────────────────

  const sensitivityChartRef = ref<HTMLElement>()
  let sensitivityChartInstance: echarts.ECharts | null = null
  const sensitivityTimeSeriesData = ref<TimePointSensitivity[]>([])
  const sensitivityTarget = ref<'fundProfitRate' | 'netProfit' | 'profitRate'>('fundProfitRate')
  const displayMetric = ref<'elasticity' | 'absoluteImpact'>('elasticity')
  const sensitivityConfig = ref<SensitivityConfig>({ ...DEFAULT_SENSITIVITY_CONFIG })

  // ─── 数据加载 ──────────────────────────────────────────────

  const loadSensitivityData = async (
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

      sensitivityTimeSeriesData.value = await calculateSensitivityTimeSeries(formData, {
        ...sensitivityConfig.value,
        onProgress: (current: number, total: number) => {
          loadingProgress.value = current
          loadingTotal.value = total
        }
      })

      if (sensitivityTimeSeriesData.value.length === 0) {
        ElMessage.warning('没有可分析的数据')
        return
      }

      initSensitivityChart()
    } catch (error) {
      console.error('加载敏感性数据失败:', error)
      ElMessage.error('加载数据失败')
    } finally {
      loading.value = false
    }
  }

  // ─── 图表初始化 ────────────────────────────────────────────

  const initSensitivityChart = () => {
    if (!sensitivityChartRef.value) return

    sensitivityChartInstance = echarts.init(sensitivityChartRef.value)

    const dates = sensitivityTimeSeriesData.value.map((item) => item.date)

    const costNames = new Set<string>()
    sensitivityTimeSeriesData.value.forEach((item) => {
      Object.keys(item.sensitivities).forEach((name) => costNames.add(name))
    })

    const colors = ['#5470c6', '#91cc75', '#fac858', '#ee6666', '#73c0de', '#3ba272']
    const series: LineSeriesOption[] = Array.from(costNames).map((costName, index) => {
      const metric = displayMetric.value
      const target = sensitivityTarget.value
      return {
        name: costName,
        type: 'line' as const,
        data: sensitivityTimeSeriesData.value.map((item) => {
          const value = item.sensitivities[costName]?.[target]?.[metric] || 0
          return Math.abs(value)
        }),
        smooth: true,
        itemStyle: { color: colors[index % colors.length] },
        lineStyle: { width: 2 },
        showSymbol: false,
        symbol: 'none'
      }
    })

    let yAxisName = ''
    if (sensitivityTarget.value === 'fundProfitRate') {
      yAxisName = displayMetric.value === 'elasticity' ? '弹性系数' : '绝对影响（百分点）'
    } else if (sensitivityTarget.value === 'netProfit') {
      yAxisName = displayMetric.value === 'elasticity' ? '弹性系数' : '绝对影响（元）'
    } else if (sensitivityTarget.value === 'profitRate') {
      yAxisName = displayMetric.value === 'elasticity' ? '弹性系数' : '绝对影响（百分点）'
    }

    const todayDate = businessData.value.calculationDate
    const todayIndex = dates.findIndex((date) => date === todayDate)

    const option: echarts.EChartsCoreOption = {
      tooltip: {
        trigger: 'axis',
        formatter: (rawParams: unknown) => {
          const params = normalizeTooltipParams(rawParams)
          if (params.length === 0) return ''
          const dataIndex = params[0].dataIndex
          const point = sensitivityTimeSeriesData.value[dataIndex]

          let result = `<div style="font-weight: bold; margin-bottom: 8px;">${point.date}</div>`
          result += `<div style="margin-bottom: 4px;">持有天数: ${point.holdingDays}天</div>`

          if (sensitivityTarget.value === 'fundProfitRate') {
            result += `<div style="margin-bottom: 8px;">资金利润率: ${point.fundProfitRate.toFixed(2)}%</div>`
          } else if (sensitivityTarget.value === 'netProfit') {
            result += `<div style="margin-bottom: 8px;">净利润: ¥${(point.netProfit / 10000).toFixed(2)}万元</div>`
          } else if (sensitivityTarget.value === 'profitRate') {
            result += `<div style="margin-bottom: 8px;">净利润率: ${point.profitRate.toFixed(2)}%</div>`
          }

          params.forEach((item: TooltipSeriesParam) => {
            result += `
            <div style="display: flex; justify-content: space-between; align-items: center; margin: 4px 0;">
              <span><span style="display: inline-block; width: 10px; height: 10px; border-radius: 50%; background: ${item.color}; margin-right: 5px;"></span>${item.seriesName}</span>
              <span style="margin-left: 20px; font-weight: bold;">${item.value.toFixed(4)}</span>
            </div>`
          })
          return result
        }
      },
      legend: { data: Array.from(costNames), top: 10, type: 'scroll' },
      grid: { left: '3%', right: '4%', bottom: 50, top: '15%', containLabel: true },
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
        { type: 'inside', xAxisIndex: [0], start: 0, end: calculateInitialZoomEnd(dates.length) }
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
      yAxis: {
        type: 'value',
        name: yAxisName,
        axisLabel: {
          formatter: (value: number) => {
            if (
              sensitivityTarget.value === 'netProfit' &&
              displayMetric.value === 'absoluteImpact'
            ) {
              return (value / 10000).toFixed(1) + '万'
            }
            return value.toFixed(2)
          }
        }
      },
      series: [
        ...series,
        ...(todayIndex !== -1
          ? [
              {
                name: '今天',
                type: 'line' as const,
                data: [],
                markLine: {
                  silent: true,
                  symbol: 'none',
                  label: { show: true, position: 'end' as const, formatter: '今天' },
                  lineStyle: { type: 'dashed' as const, color: 'rgba(34, 197, 94, 0.5)', width: 2 },
                  data: [{ xAxis: todayIndex }]
                }
              }
            ]
          : [])
      ]
    }

    sensitivityChartInstance.setOption(option)
  }

  // ─── 监听器 ────────────────────────────────────────────────

  watch(
    () => [displayMetric.value, sensitivityTarget.value],
    () => {
      if (sensitivityTimeSeriesData.value.length > 0) {
        initSensitivityChart()
      }
    }
  )

  // ─── 生命周期 ──────────────────────────────────────────────

  const disposeSensitivityChart = () => {
    sensitivityChartInstance?.dispose()
    sensitivityChartInstance = null
  }

  const resizeSensitivityChart = () => {
    sensitivityChartInstance?.resize()
  }

  return {
    sensitivityChartRef,
    sensitivityTimeSeriesData,
    sensitivityTarget,
    displayMetric,
    sensitivityConfig,
    loadSensitivityData,
    initSensitivityChart,
    get sensitivityChartInstance() {
      return sensitivityChartInstance
    },
    disposeSensitivityChart,
    resizeSensitivityChart
  }
}
