<template>
  <ErrorBoundary fallback-title="盈亏平衡图表加载失败">
    <div class="break-even-charts">
      <el-row :gutter="20">
        <!-- 成本构成饼图 -->
        <el-col :span="12">
          <el-card class="chart-card">
            <template #header>
              <div class="chart-header">
                <span>成本构成</span>
              </div>
            </template>
            <div ref="costPieChartRef" class="chart-container"></div>
          </el-card>
        </el-col>

        <!-- 利润分布柱状图 -->
        <el-col :span="12">
          <el-card class="chart-card">
            <template #header>
              <div class="chart-header">
                <span>利润分布</span>
              </div>
            </template>
            <div ref="profitBarChartRef" class="chart-container"></div>
          </el-card>
        </el-col>
      </el-row>

      <el-row :gutter="20" class="mt-20">
        <!-- 资金成本明细 -->
        <el-col :span="12">
          <el-card class="chart-card">
            <template #header>
              <div class="chart-header">
                <span>资金成本明细</span>
              </div>
            </template>
            <div ref="fundCostChartRef" class="chart-container"></div>
          </el-card>
        </el-col>

        <!-- 盈亏平衡分析 -->
        <el-col :span="12">
          <el-card class="chart-card">
            <template #header>
              <div class="chart-header">
                <span>盈亏平衡分析</span>
              </div>
            </template>
            <div ref="breakEvenChartRef" class="chart-container"></div>
          </el-card>
        </el-col>
      </el-row>
    </div>
  </ErrorBoundary>
</template>

<script setup lang="ts">
  import { getCssVar } from '@/utils/ui/colors'

  import { ref, onMounted, onUnmounted, watch } from 'vue'
  import ErrorBoundary from '@/components/core/feedback/ErrorBoundary.vue'
  import { echarts } from '@/plugins/echarts'
  import type { CalculationResults } from '../utils/types'

  /** ECharts tooltip formatter 参数基础类型 */
  interface EChartsParams {
    name?: string
    value?: number | number[] | string | null
    percent?: number
    seriesName?: string
    axisValue?: string | number
    marker?: string
    [key: string]: unknown
  }
  type EChartsFormatterParams = EChartsParams | EChartsParams[]

  interface Props {
    results: CalculationResults
  }

  const props = defineProps<Props>()

  // 图表引用
  const costPieChartRef = ref<HTMLElement>()
  const profitBarChartRef = ref<HTMLElement>()
  const fundCostChartRef = ref<HTMLElement>()
  const breakEvenChartRef = ref<HTMLElement>()

  // 图表实例
  let costPieChart: echarts.ECharts | null = null
  let profitBarChart: echarts.ECharts | null = null
  let fundCostChart: echarts.ECharts | null = null
  let breakEvenChart: echarts.ECharts | null = null

  // 初始化成本构成饼图
  const initCostPieChart = () => {
    if (!costPieChartRef.value) return

    costPieChart = echarts.init(costPieChartRef.value)
    updateCostPieChart()
  }

  // 更新成本构成饼图
  const updateCostPieChart = () => {
    if (!costPieChart) return

    const { intermediate, fundCost, margin } = props.results

    const data = [
      { value: intermediate.totalValue, name: '货物成本' },
      { value: intermediate.storageCost, name: '仓储成本' },
      { value: fundCost.totalFundCost, name: '资金成本' },
      { value: -margin.marginIncome, name: '保证金收入(抵扣)' }
    ]

    const option: echarts.EChartsCoreOption = {
      tooltip: {
        trigger: 'item',
        formatter: (params: EChartsFormatterParams) => {
          const p = Array.isArray(params) ? params[0] : params
          return `${p.name}<br/>金额: ¥${(p.value as number).toLocaleString('zh-CN', { minimumFractionDigits: 2 })}<br/>占比: ${p.percent}%`
        }
      },
      legend: {
        orient: 'vertical',
        left: 'left'
      },
      series: [
        {
          name: '成本构成',
          type: 'pie',
          radius: ['40%', '70%'],
          avoidLabelOverlap: false,
          itemStyle: {
            borderRadius: 10,
            borderColor: getCssVar('--art-gray-900') || '#fff',
            borderWidth: 2
          },
          label: {
            show: true,
            formatter: '{b}\n{d}%'
          },
          emphasis: {
            label: {
              show: true,
              fontSize: 16,
              fontWeight: 'bold'
            }
          },
          data
        }
      ]
    }

    costPieChart.setOption(option)
  }

  // 初始化利润分布柱状图
  const initProfitBarChart = () => {
    if (!profitBarChartRef.value) return

    profitBarChart = echarts.init(profitBarChartRef.value)
    updateProfitBarChart()
  }

  // 更新利润分布柱状图
  const updateProfitBarChart = () => {
    if (!profitBarChart) return

    const { profitAnalysis, entrusted } = props.results

    const option: echarts.EChartsCoreOption = {
      tooltip: {
        trigger: 'axis',
        axisPointer: { type: 'shadow' },
        formatter: (params: EChartsFormatterParams) => {
          const data = (Array.isArray(params) ? params[0] : params) as EChartsParams
          return `${data.name}<br/>金额: ¥${(data.value as number).toLocaleString('zh-CN', { minimumFractionDigits: 2 })}`
        }
      },
      grid: {
        left: '3%',
        right: '4%',
        bottom: '3%',
        containLabel: true
      },
      xAxis: {
        type: 'category',
        data: ['公司利润', '合作方利润', '委托收入', '净利润']
      },
      yAxis: {
        type: 'value',
        axisLabel: {
          formatter: (value: number) => `¥${(value / 10000).toFixed(0)}万`
        }
      },
      series: [
        {
          name: '金额',
          type: 'bar',
          data: [
            {
              value: profitAnalysis.companyProfit,
              itemStyle: { color: 'var(--art-primary)' }
            },
            {
              value: profitAnalysis.partnerProfit,
              itemStyle: { color: 'var(--art-success)' }
            },
            {
              value: entrusted?.entrustedIncome ?? 0,
              itemStyle: { color: 'var(--art-warning)' }
            },
            {
              value: profitAnalysis.netProfit,
              itemStyle: {
                color: profitAnalysis.netProfit >= 0 ? 'var(--art-error)' : 'var(--art-success)'
              }
            }
          ],
          label: {
            show: true,
            position: 'top',
            formatter: (params: EChartsFormatterParams) =>
              `¥${(((Array.isArray(params) ? params[0] : params).value as number) / 10000).toFixed(1)}万`
          }
        }
      ]
    }

    profitBarChart.setOption(option)
  }

  // 初始化资金成本明细图
  const initFundCostChart = () => {
    if (!fundCostChartRef.value) return

    fundCostChart = echarts.init(fundCostChartRef.value)
    updateFundCostChart()
  }

  // 更新资金成本明细图
  const updateFundCostChart = () => {
    if (!fundCostChart) return

    const { fundCost } = props.results

    const option: echarts.EChartsCoreOption = {
      tooltip: {
        trigger: 'item',
        formatter: (params: EChartsFormatterParams) => {
          const p2 = Array.isArray(params) ? params[0] : params
          return `${p2.name}<br/>金额: ¥${(p2.value as number).toLocaleString('zh-CN', { minimumFractionDigits: 2 })}<br/>占比: ${p2.percent}%`
        }
      },
      series: [
        {
          name: '资金成本',
          type: 'pie',
          radius: '65%',
          data: [
            { value: fundCost.advanceFundCost, name: '预付款资金成本' },
            { value: fundCost.finalFundCost, name: '尾款资金成本' },
            { value: fundCost.taxFundCost, name: '税金资金成本' }
          ],
          emphasis: {
            itemStyle: {
              shadowBlur: 10,
              shadowOffsetX: 0,
              shadowColor: 'rgba(0, 0, 0, 0.5)'
            }
          }
        }
      ]
    }

    fundCostChart.setOption(option)
  }

  // 初始化盈亏平衡分析图
  const initBreakEvenChart = () => {
    if (!breakEvenChartRef.value) return

    breakEvenChart = echarts.init(breakEvenChartRef.value)
    updateBreakEvenChart()
  }

  // 更新盈亏平衡分析图
  const updateBreakEvenChart = () => {
    if (!breakEvenChart) return

    const { profitAnalysis, intermediate } = props.results

    const option: echarts.EChartsCoreOption = {
      tooltip: {
        trigger: 'axis',
        axisPointer: { type: 'shadow' }
      },
      grid: {
        left: '3%',
        right: '4%',
        bottom: '3%',
        containLabel: true
      },
      xAxis: {
        type: 'value',
        axisLabel: {
          formatter: (value: number) => `¥${(value / 10000).toFixed(0)}万`
        }
      },
      yAxis: {
        type: 'category',
        data: ['总货值', '营业收入', '公司利润', '净利润']
      },
      series: [
        {
          name: '金额',
          type: 'bar',
          data: [
            {
              value: intermediate.totalValue,
              itemStyle: { color: 'var(--art-primary)' }
            },
            {
              value: profitAnalysis.operatingIncome,
              itemStyle: { color: 'var(--art-success)' }
            },
            {
              value: profitAnalysis.companyProfit,
              itemStyle: { color: 'var(--art-warning)' }
            },
            {
              value: profitAnalysis.netProfit,
              itemStyle: {
                color: profitAnalysis.netProfit >= 0 ? '#73c0de' : 'var(--art-error)'
              }
            }
          ],
          label: {
            show: true,
            position: 'right',
            formatter: (params: EChartsFormatterParams) =>
              `¥${(((Array.isArray(params) ? params[0] : params).value as number) / 10000).toFixed(1)}万`
          }
        }
      ]
    }

    breakEvenChart.setOption(option)
  }

  // 监听数据变化
  watch(
    () => props.results,
    () => {
      updateCostPieChart()
      updateProfitBarChart()
      updateFundCostChart()
      updateBreakEvenChart()
    },
    { deep: true }
  )

  // 窗口大小变化时重新调整图表
  const handleResize = () => {
    costPieChart?.resize()
    profitBarChart?.resize()
    fundCostChart?.resize()
    breakEvenChart?.resize()
  }

  onMounted(() => {
    initCostPieChart()
    initProfitBarChart()
    initFundCostChart()
    initBreakEvenChart()

    window.addEventListener('resize', handleResize)
  })

  onUnmounted(() => {
    window.removeEventListener('resize', handleResize)
    costPieChart?.dispose()
    profitBarChart?.dispose()
    fundCostChart?.dispose()
    breakEvenChart?.dispose()
  })
</script>

<style scoped lang="scss">
  .break-even-charts {
    .mt-20 {
      margin-top: 20px;
    }

    .chart-card {
      .chart-header {
        font-size: 16px;
        font-weight: 600;
      }

      .chart-container {
        height: 300px;
      }
    }
  }
</style>
