/**
 * useProfitComposition.ts — 总利润构成分析图表 composable
 */

import { getCssVar } from '@/utils/ui/colors'
import { ref, computed, type ComputedRef } from 'vue'
import { ElMessage } from '@/utils/element'
import { echarts } from '@/plugins/echarts'
import { calculateStartDate, calculateEndDate } from '../utils/chartCalculations'
import { getDaysBetweenInclusive } from '../utils/helpers'
import { performCalculations } from '../utils/calculations'
import {
  normalizeTooltipParams,
  parseAmount,
  getThemeColor,
  getThemeColorAlpha,
  calculateInitialZoomEnd,
  type BusinessTableRow,
  type ProfitBreakdownItem,
  type ProfitCompositionPoint,
  type TooltipSeriesParam,
  type EChartSeries
} from './sharedChartTypes'

export function useProfitComposition(businessData: ComputedRef<BusinessTableRow>) {
  // ─── 状态 ──────────────────────────────────────────────────

  const profitCompositionChartRef = ref<HTMLElement>()
  let profitCompositionChartInstance: echarts.ECharts | null = null
  const profitCompositionTimeSeriesData = ref<ProfitCompositionPoint[]>([])

  // ─── 计算属性 ──────────────────────────────────────────────

  const actualNetProfit = computed(() => {
    const netProfit = parseAmount(businessData.value?.netProfit || '0')
    const fundRev = parseAmount(businessData.value?.fundRevenue || '0')
    return (netProfit + fundRev).toFixed(2)
  })

  const fundRevenue = computed(() => {
    return businessData.value?.fundRevenue || '0.00'
  })

  const actualProfitClass = computed(() => {
    const profit = parseFloat(actualNetProfit.value)
    if (profit > 0) return 'positive'
    if (profit < 0) return 'negative'
    return ''
  })

  const profitBreakdown = computed<ProfitBreakdownItem[]>(() => {
    const data = businessData.value
    if (!data) return []

    const formData = data._formData
    const isAgentMode = formData?.sales?.businessMode === 'agent'
    const netProfit = parseAmount(data.netProfit || '0')
    const fundRev = parseAmount(data.fundRevenue || '0')
    const actualProfit = netProfit + fundRev

    const items: ProfitBreakdownItem[] = []

    if (isAgentMode) {
      const clientServiceFeeRevenue = parseAmount(data.clientServiceFeeRevenue || '0')
      const exchangeRateBenefit = parseAmount(data.exchangeRateBenefit || '0')
      const otherFeesRevenue = parseAmount(data.otherFeesRevenue || '0')
      const warehouseFeesRevenue = parseAmount(data.warehouseFeesRevenue || '0')
      const fundCost = parseAmount(data.fundCost || '0')

      items.push(
        {
          name: '服务费收益',
          amount: clientServiceFeeRevenue.toFixed(2),
          percentage:
            actualProfit !== 0
              ? ((clientServiceFeeRevenue / actualProfit) * 100).toFixed(2)
              : '0.00',
          color: getCssVar('--chart-2') || '#10b981',
          description: '按资金占用计息'
        },
        {
          name: '资金成本',
          amount: (-fundCost).toFixed(2),
          percentage: actualProfit !== 0 ? ((-fundCost / actualProfit) * 100).toFixed(2) : '0.00',
          color: getCssVar('--art-error') || '#ef4444',
          description: '资金占用成本'
        },
        {
          name: '汇率优惠收益',
          amount: exchangeRateBenefit.toFixed(2),
          percentage:
            actualProfit !== 0 ? ((exchangeRateBenefit / actualProfit) * 100).toFixed(2) : '0.00',
          color: '#34d399',
          description: '汇率差额收益'
        },
        {
          name: '其他费用收益',
          amount: otherFeesRevenue.toFixed(2),
          percentage:
            actualProfit !== 0 ? ((otherFeesRevenue / actualProfit) * 100).toFixed(2) : '0.00',
          color: '#fbbf24',
          description: '其他费用差额收益'
        },
        {
          name: '仓储费用收益',
          amount: warehouseFeesRevenue.toFixed(2),
          percentage:
            actualProfit !== 0 ? ((warehouseFeesRevenue / actualProfit) * 100).toFixed(2) : '0.00',
          color: '#60a5fa',
          description: '仓储费用差额收益'
        },
        {
          name: '资金收益',
          amount: fundRev.toFixed(2),
          percentage: actualProfit !== 0 ? ((fundRev / actualProfit) * 100).toFixed(2) : '0.00',
          color: '#059669',
          description: '收款资金占用收益'
        }
      )
    } else {
      items.push(
        {
          name: '净利润',
          amount: netProfit.toFixed(2),
          percentage: actualProfit !== 0 ? ((netProfit / actualProfit) * 100).toFixed(2) : '0.00',
          color: getCssVar('--art-info') || '#3b82f6',
          description: '销售收入 - 总成本'
        },
        {
          name: '资金收益',
          amount: fundRev.toFixed(2),
          percentage: actualProfit !== 0 ? ((fundRev / actualProfit) * 100).toFixed(2) : '0.00',
          color: '#059669',
          description: '收款资金占用收益'
        }
      )
    }

    return items
  })

  // ─── 数据加载 ──────────────────────────────────────────────

  const loadProfitCompositionData = async (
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

      const startDate = calculateStartDate(formData)
      const endDate = calculateEndDate(formData)

      if (!startDate) {
        ElMessage.error('无法计算开始日期')
        return
      }

      const totalDays = getDaysBetweenInclusive(startDate, endDate)
      const sampleDates: Date[] = []

      for (let i = 0; i <= totalDays; i++) {
        const date = new Date(startDate)
        date.setDate(date.getDate() + i)
        sampleDates.push(date)
      }

      loadingTotal.value = sampleDates.length
      const results: ProfitCompositionPoint[] = []

      for (let i = 0; i < sampleDates.length; i++) {
        const calcDate = sampleDates[i]
        loadingProgress.value = i + 1

        try {
          const result = await performCalculations(formData, calcDate)

          const netProfit = parseAmount(result.netProfit)
          const fundRev = parseAmount(result.fundRevenue)
          const isAgentMode = formData.sales.businessMode === 'agent'

          const y = calcDate.getFullYear()
          const m = String(calcDate.getMonth() + 1).padStart(2, '0')
          const d = String(calcDate.getDate()).padStart(2, '0')
          results.push({
            date: `${y}/${m}/${d}`,
            netProfit,
            fundRevenue: fundRev,
            actualNetProfit: netProfit + fundRev,
            clientServiceFeeRevenue: isAgentMode
              ? parseAmount(result.clientServiceFeeRevenue || '0')
              : 0,
            exchangeRateBenefit: isAgentMode ? parseAmount(result.exchangeRateBenefit || '0') : 0,
            otherFeesRevenue: isAgentMode ? parseAmount(result.otherFeesRevenue || '0') : 0,
            warehouseFeesRevenue: isAgentMode ? parseAmount(result.warehouseFeesRevenue || '0') : 0,
            fundCost: parseAmount(result.fundCost || '0')
          })
        } catch (error) {
          console.error(
            `计算日期 ${calcDate.getFullYear()}/${String(calcDate.getMonth() + 1).padStart(2, '0')}/${String(calcDate.getDate()).padStart(2, '0')} 失败:`,
            error
          )
        }
      }

      profitCompositionTimeSeriesData.value = results
      initProfitCompositionChart()
    } catch (error) {
      console.error('加载利润构成数据失败:', error)
      ElMessage.error('加载数据失败')
    } finally {
      loading.value = false
    }
  }

  // ─── 图表初始化 ────────────────────────────────────────────

  const initProfitCompositionChart = () => {
    if (!profitCompositionChartRef.value) return

    profitCompositionChartInstance = echarts.init(profitCompositionChartRef.value)

    const dates = profitCompositionTimeSeriesData.value.map((item) => item.date)
    const formData = businessData.value._formData
    const isAgentMode = formData?.sales?.businessMode === 'agent'
    const todayDate = businessData.value.calculationDateDisplay
    const todayIndex = dates.findIndex((date) => date === todayDate)

    let series: EChartSeries[]

    if (isAgentMode) {
      series = [
        {
          name: '服务费收益',
          type: 'line',
          stack: 'Total',
          areaStyle: {},
          data: profitCompositionTimeSeriesData.value.map(
            (item) => item.clientServiceFeeRevenue || 0
          ),
          itemStyle: { color: getCssVar('--chart-2') || '#10b981' },
          showSymbol: false,
          smooth: true
        },
        {
          name: '资金成本',
          type: 'line',
          stack: 'Total',
          areaStyle: {},
          data: profitCompositionTimeSeriesData.value.map((item) => -item.fundCost),
          itemStyle: { color: getCssVar('--art-error') || '#ef4444' },
          showSymbol: false,
          smooth: true
        },
        {
          name: '汇率优惠收益',
          type: 'line',
          stack: 'Total',
          areaStyle: {},
          data: profitCompositionTimeSeriesData.value.map((item) => item.exchangeRateBenefit || 0),
          itemStyle: { color: '#34d399' },
          showSymbol: false,
          smooth: true
        },
        {
          name: '其他费用收益',
          type: 'line',
          stack: 'Total',
          areaStyle: {},
          data: profitCompositionTimeSeriesData.value.map((item) => item.otherFeesRevenue || 0),
          itemStyle: { color: '#fbbf24' },
          showSymbol: false,
          smooth: true
        },
        {
          name: '仓储费用收益',
          type: 'line',
          stack: 'Total',
          areaStyle: {},
          data: profitCompositionTimeSeriesData.value.map((item) => item.warehouseFeesRevenue || 0),
          itemStyle: { color: '#60a5fa' },
          showSymbol: false,
          smooth: true
        },
        {
          name: '资金收益',
          type: 'line',
          stack: 'Total',
          areaStyle: {},
          data: profitCompositionTimeSeriesData.value.map((item) => item.fundRevenue || 0),
          itemStyle: { color: '#059669' },
          showSymbol: false,
          smooth: true
        }
      ]
    } else {
      series = [
        {
          name: '净利润',
          type: 'line',
          stack: 'Total',
          areaStyle: {},
          data: profitCompositionTimeSeriesData.value.map((item) => item.netProfit),
          itemStyle: { color: '#5470c6' },
          showSymbol: false,
          smooth: true
        },
        {
          name: '资金收益',
          type: 'line',
          stack: 'Total',
          areaStyle: {},
          data: profitCompositionTimeSeriesData.value.map((item) => item.fundRevenue),
          itemStyle: { color: '#91cc75' },
          showSymbol: false,
          smooth: true
        }
      ]
    }

    const option: echarts.EChartsCoreOption = {
      tooltip: {
        trigger: 'axis',
        axisPointer: { type: 'cross', label: { backgroundColor: '#6a7985' } },
        formatter: (rawParams: unknown) => {
          const params = normalizeTooltipParams(rawParams)
          if (params.length === 0) return ''
          const dataIndex = params[0].dataIndex
          const point = profitCompositionTimeSeriesData.value[dataIndex]
          if (!point) return ''

          let result = `<div style="font-weight: bold; margin-bottom: 8px;">${point.date}</div>`
          result += `<div style="margin-bottom: 8px;">实际净利润: <span style="font-weight: bold;">¥${point.actualNetProfit.toFixed(2)}</span></div>`

          params.forEach((item: TooltipSeriesParam) => {
            result += `
            <div style="display: flex; justify-content: space-between; align-items: center; margin: 4px 0;">
              <span><span style="display: inline-block; width: 10px; height: 10px; border-radius: 50%; background: ${item.color}; margin-right: 5px;"></span>${item.seriesName}</span>
              <span style="margin-left: 20px; font-weight: bold;">¥${item.value.toFixed(2)}</span>
            </div>`
          })
          return result
        }
      },
      legend: {
        data: series.map((s) => s.name).filter((name): name is string => typeof name === 'string'),
        top: 10,
        textStyle: { fontSize: 12 }
      },
      grid: { left: '3%', right: '4%', bottom: 50, top: 60, containLabel: true },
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
        boundaryGap: false,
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
        name: '金额（元）',
        axisLabel: {
          formatter: (value: number) => {
            if (value >= 10000) return (value / 10000).toFixed(1) + '万'
            return value.toFixed(0)
          }
        }
      },
      series: series.map((s) => ({
        ...s,
        markLine:
          s.name === series[0].name && todayIndex >= 0
            ? {
                silent: true,
                symbol: 'none',
                animation: false,
                data: [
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
              }
            : undefined
      }))
    }

    profitCompositionChartInstance.setOption(option)
  }

  // ─── 生命周期 ──────────────────────────────────────────────

  const disposeProfitCompositionChart = () => {
    profitCompositionChartInstance?.dispose()
    profitCompositionChartInstance = null
  }

  const resizeProfitCompositionChart = () => {
    profitCompositionChartInstance?.resize()
  }

  return {
    profitCompositionChartRef,
    profitCompositionTimeSeriesData,
    actualNetProfit,
    fundRevenue,
    actualProfitClass,
    profitBreakdown,
    loadProfitCompositionData,
    initProfitCompositionChart,
    get profitCompositionChartInstance() {
      return profitCompositionChartInstance
    },
    disposeProfitCompositionChart,
    resizeProfitCompositionChart
  }
}
