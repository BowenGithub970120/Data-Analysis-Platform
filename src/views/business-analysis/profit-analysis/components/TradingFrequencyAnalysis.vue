<template>
  <ErrorBoundary fallback-title="交易频率分析图表加载失败">
    <div class="tab-content">
      <!-- 模型说明 -->
      <div class="chart-description" style="margin-bottom: 16px">
        <div class="desc-title">
          <i class="ri-information-line"></i>
          模型说明
        </div>
        <ul class="desc-list">
          <li>
            固定利差收入
            <strong>I = (客户服务费率 - 资金考核费率) × 平均资金占用</strong>
            ，是年利润上限（仅代理模式有完整利差参数）
          </li>
          <li>每次交易产生固定成本 <strong>c</strong>，总交易成本 C(n) = c × n 随次数线性累积</li>
          <li>净利润 P(n) = I - C(n)，净利润率、资金利润率、毛利率均随交易次数增加而线性下降</li>
          <li>
            盈亏平衡点 <strong>n* = I / c</strong>，超过则亏损；利润率下降斜率 = c / I（每增加一次
            下降幅度）
          </li>
        </ul>
      </div>

      <!-- 参数展示卡片 -->
      <div class="chart-info" style="flex-wrap: wrap; gap: 12px; margin-bottom: 16px">
        <div class="info-item">
          <span class="label">业务模式：</span>
          <span
            class="value"
            :style="{ color: isAgentMode ? 'var(--el-color-success)' : 'var(--el-color-primary)' }"
          >
            {{ isAgentMode ? '代理' : '自营' }}
          </span>
        </div>
        <div class="info-item">
          <span class="label">客户服务费率：</span>
          <span class="value highlight">{{ params.clientServiceFeeRate.toFixed(2) }}%</span>
        </div>
        <div class="info-item">
          <span class="label">资金考核费率：</span>
          <span class="value highlight">{{ params.fundAssessmentRate.toFixed(2) }}%</span>
        </div>
        <div class="info-item">
          <span class="label">利差（Rc-Rf）：</span>
          <span
            class="value highlight"
            :class="{
              positive: params.clientServiceFeeRate > params.fundAssessmentRate,
              negative: params.clientServiceFeeRate <= params.fundAssessmentRate
            }"
          >
            {{ (params.clientServiceFeeRate - params.fundAssessmentRate).toFixed(2) }}%
          </span>
        </div>
        <div class="info-item">
          <span class="label">平均资金占用：</span>
          <span class="value highlight">¥{{ fmtN(params.avgFundOccupation) }}</span>
        </div>
        <div class="info-item">
          <span class="label">年利差收入 I：</span>
          <span class="value highlight positive">¥{{ fmtN(params.annualSpreadIncome) }}</span>
        </div>
        <div class="info-item">
          <span class="label">盈亏平衡次数 n*：</span>
          <span
            class="value highlight"
            :class="{ negative: params.breakEvenN < 5, positive: params.breakEvenN >= 20 }"
          >
            {{ params.breakEvenN > 0 ? params.breakEvenN.toFixed(1) + ' 次' : '无法盈利' }}
          </span>
        </div>
        <div class="info-item">
          <span class="label">利润率下降斜率：</span>
          <span class="value">
            {{
              params.annualSpreadIncome > 0
                ? ((costPerTrade / params.annualSpreadIncome) * 100).toFixed(4) + ' pp/次'
                : '—'
            }}
          </span>
        </div>
      </div>

      <!-- 参数配置区 -->
      <div class="sensitivity-config" style="margin-bottom: 16px">
        <div class="config-title">参数配置</div>
        <div class="config-items">
          <div class="config-item">
            <span class="label">单次交易成本 c：</span>
            <ElInputNumber
              v-model="costPerTrade"
              :min="0"
              :step="100"
              :precision="0"
              size="small"
              style="width: 140px"
            />
            <span class="unit">元 / 次</span>
          </div>
          <div class="config-item">
            <span class="label">展示最大次数：</span>
            <ElInputNumber
              v-model="maxN"
              :min="10"
              :max="500"
              :step="10"
              size="small"
              style="width: 110px"
            />
            <span class="unit">次</span>
          </div>
          <div class="config-item">
            <span class="label">展示指标：</span>
            <ElCheckboxGroup v-model="selectedMetrics" size="small">
              <ElCheckboxButton value="netProfitRate">净利润率</ElCheckboxButton>
              <ElCheckboxButton value="fundProfitRate">资金利润率</ElCheckboxButton>
              <ElCheckboxButton value="grossMargin">毛利率</ElCheckboxButton>
              <ElCheckboxButton value="revenue">营业收入</ElCheckboxButton>
            </ElCheckboxGroup>
          </div>
        </div>
      </div>

      <!-- 无利差提示 -->
      <div
        v-if="params.annualSpreadIncome <= 0 && isAgentMode"
        style="
          padding: 16px;
          margin-bottom: 16px;
          color: var(--el-color-warning-dark-2);
          background: var(--el-color-warning-light-9);
          border: 1px solid var(--el-color-warning-light-5);
          border-radius: 8px;
        "
      >
        <i class="ri-alert-line"></i>
        当前利差为零或负值（客户服务费率 ≤ 资金考核费率），年利差收入 I ≤ 0，利润分析无意义。 请检查
        <strong>客户服务费率</strong> 和 <strong>资金考核费率</strong> 的设置。
      </div>
      <div
        v-else-if="!isAgentMode"
        style="
          padding: 16px;
          margin-bottom: 16px;
          color: var(--el-color-info);
          background: var(--el-color-info-light-9);
          border: 1px solid var(--el-color-info-light-5);
          border-radius: 8px;
        "
      >
        <i class="ri-information-line"></i>
        当前为
        <strong>自营模式</strong>。交易频次分析模型以利差收入为上限，在自营模式下无客户服务费率，
        年利差收入 I =
        0（资金占用收益已体现在资金利润率分析中）。图表展示的是成本敏感性模型的简化版本， 仅供参考。
      </div>

      <!-- ECharts 图表 -->
      <div ref="chartRef" class="chart-container"></div>

      <!-- 明细表 -->
      <TradingFrequencyTable :table-rows="tableRows" :fmt-n="fmtN" />

      <!-- 图表说明 -->
      <div class="chart-description" style="margin-top: 16px">
        <div class="desc-title">
          <i class="ri-information-line"></i>
          指标说明
        </div>
        <ul class="desc-list">
          <li>
            <strong>净利润率 η(n)</strong> = P(n) / 营业收入 × 100%，随 n 线性下降，斜率 = c /
            营业收入
          </li>
          <li>
            <strong>资金利润率</strong
            >：按净利润与基准资金利润率等比缩放，反映资金使用效率随交易次数的退化
          </li>
          <li>
            <strong>毛利率</strong> = (营业收入 - 基础总成本 - C(n)) /
            营业收入，更保守，已含所有基础成本
          </li>
          <li>
            <strong>营业收入</strong
            >：来自业务本身（代理模式为客户付出的全额费用，自营为不含税销售收入），
            固定不随交易次数变化，柱图仅作参考基准
          </li>
          <li>
            <strong>粉色虚线 n*</strong>：盈亏平衡点，超过后净利润转负；<strong>红色虚线 0%</strong
            >：利润率零轴
          </li>
        </ul>
      </div>
    </div>
  </ErrorBoundary>
</template>

<script setup lang="ts">
  import { ref, computed, watch, onMounted, onUnmounted, nextTick } from 'vue'
  import { echarts, type SeriesOption, type MarkLineComponentOption } from '@/plugins/echarts'
  import { ElInputNumber, ElCheckboxGroup, ElCheckboxButton } from 'element-plus'
  import { getCssVar } from '@/utils/ui'
  import ErrorBoundary from '@/components/core/feedback/ErrorBoundary.vue'
  import TradingFrequencyTable from './TradingFrequencyTable.vue'
  import type { ProfitFormData } from '../utils/types'

  type TradingFrequencyBusinessData = {
    _formData?: Partial<ProfitFormData>
    _details?: {
      fundOccupation?: {
        total?: string | number
      }
    }
    _raw?: {
      netProfit?: string | number
      revenueBase?: string | number
      totalCost?: string | number
      fundProfitRate?: string | number
    }
    netProfit?: string | number
    revenueBase?: string | number
    totalCost?: string | number
    fundProfitRate?: string | number
    weightedAvgHoldingDays?: string | number
  }

  // ==================== Props ====================

  const props = defineProps<{
    /** 来自 ComprehensiveAnalysisChart 的 props.businessData，即 performCalculations() 的完整返回值 */
    businessData: TradingFrequencyBusinessData
  }>()

  // ==================== 图表实例 ====================

  const chartRef = ref<HTMLElement>()
  let chartInstance: echarts.ECharts | null = null

  // ==================== 用户可配置参数 ====================

  /** 单次交易成本（元），默认 500，用户可修改 */
  const costPerTrade = ref(500)
  /** 展示的最大交易次数 */
  const maxN = ref(100)
  /** 选中的展示指标 */
  const selectedMetrics = ref<string[]>([
    'netProfitRate',
    'fundProfitRate',
    'grossMargin',
    'revenue'
  ])

  // ==================== 工具函数 ====================

  /** 获取主题色 */
  const _getThemeColor = () => getCssVar('--el-color-primary').trim() || '#5D87FF'

  /** 格式化数字（带千分位，保留2位小数） */
  const fmtN = (v: number): string => {
    if (!isFinite(v)) return '—'
    return v.toLocaleString('zh-CN', { minimumFractionDigits: 2, maximumFractionDigits: 2 })
  }

  /** 解析格式化字符串为数字（移除千位分隔符） */
  const parseAmt = (value: string | number): number => {
    if (typeof value === 'number') return isFinite(value) ? value : 0
    if (!value) return 0
    return parseFloat(String(value).replace(/,/g, '')) || 0
  }

  // ==================== 业务模式 ====================

  /** 是否为代理模式 */
  const isAgentMode = computed(() => {
    return props.businessData?._formData?.sales?.businessMode === 'agent'
  })

  // ==================== 核心参数计算 ====================

  /**
   * 从 businessData 提取模型所需参数。
   *
   * 数据来源说明：
   * - clientServiceFeeRate：_formData.sales.clientServiceFeeRate（代理模式的客户服务费年化%）
   * - fundAssessmentRate：_formData.settlement.fundAssessmentRate（资金考核费年化%）
   * - 平均资金占用（元）= 总资金占用额(元·天) / 加权平均持有天数
   *   即 _details.fundOccupation.total / weightedAvgHoldingDays
   * - baseNetProfit / baseRevenue / baseTotalCost：优先取 _raw 中的原始数字，避免解析格式化字符串
   * - baseFundProfitRate：来自 _raw.fundProfitRate，用于等比缩放资金利润率
   */
  const params = computed(() => {
    const data = props.businessData
    const formData = data?._formData

    // 客户服务费率（年化%），非代理模式为 0
    const clientServiceFeeRate = isAgentMode.value
      ? (formData?.sales?.clientServiceFeeRate ?? 0)
      : 0

    // 资金考核费率（年化%）
    const fundAssessmentRate = formData?.settlement?.fundAssessmentRate ?? 0

    // 平均资金占用（元）
    const totalFundOccupation = parseAmt(data?._details?.fundOccupation?.total ?? '0')
    const weightedAvgHoldingDays = parseAmt(data?.weightedAvgHoldingDays ?? '0')
    const avgFundOccupation =
      weightedAvgHoldingDays > 0 ? totalFundOccupation / weightedAvgHoldingDays : 0

    // 年利差收入 I = (Rc - Rf) / 100 × 平均资金占用
    const spreadRate = (clientServiceFeeRate - fundAssessmentRate) / 100
    const annualSpreadIncome = spreadRate * avgFundOccupation

    // 盈亏平衡次数 n* = I / c
    const c = costPerTrade.value
    const breakEvenN = c > 0 && annualSpreadIncome > 0 ? annualSpreadIncome / c : 0

    // 基础利润指标（当前业务，交易次数不变时的基准）
    const baseNetProfit = parseAmt(data?._raw?.netProfit ?? data?.netProfit ?? '0')
    const baseRevenue = parseAmt(data?._raw?.revenueBase ?? data?.revenueBase ?? '0')
    const baseTotalCost = parseAmt(data?._raw?.totalCost ?? data?.totalCost ?? '0')
    const baseFundProfitRate = parseAmt(data?._raw?.fundProfitRate ?? data?.fundProfitRate ?? '0')

    return {
      clientServiceFeeRate,
      fundAssessmentRate,
      avgFundOccupation,
      annualSpreadIncome,
      breakEvenN,
      baseNetProfit,
      baseRevenue,
      baseTotalCost,
      baseFundProfitRate,
      c
    }
  })

  // ==================== 模型核心计算 ====================

  /**
   * 给定交易次数 n，计算各指标。
   *
   * 模型假设：
   *   I（年利差收入，固定天花板） = (Rc - Rf) / 100 × 平均资金占用
   *   C(n)（总交易成本） = c × n
   *   P(n)（净利润） = I - C(n)
   *   η(n)（净利润率） = P(n) / 营业收入 × 100%
   *   毛利率 = (营业收入 - 基础总成本 - C(n)) / 营业收入 × 100%
   *   资金利润率：按净利润占年利差收入的比例，等比缩放基础资金利润率
   *   营业收入：固定，来自当前业务
   */
  function calcAt(n: number) {
    const { annualSpreadIncome, baseRevenue, baseTotalCost, baseFundProfitRate, c } = params.value

    const tradingCost = c * n
    const netProfit = annualSpreadIncome - tradingCost
    const netProfitRate = baseRevenue > 0 ? (netProfit / baseRevenue) * 100 : 0
    const grossMargin =
      baseRevenue > 0 ? ((baseRevenue - baseTotalCost - tradingCost) / baseRevenue) * 100 : 0
    // 资金利润率：等比缩放（当 I=0 时退化为 0）
    const fundProfitRateScaled =
      annualSpreadIncome !== 0 ? baseFundProfitRate * (netProfit / annualSpreadIncome) : 0

    return {
      n,
      tradingCost,
      netProfit,
      netProfitRate,
      grossMargin,
      fundProfitRateScaled,
      revenue: baseRevenue
    }
  }

  // ==================== 序列点生成 ====================

  /** 生成横轴采样点（步长自适应，约 50 个点） */
  function genPoints(max: number): number[] {
    const step = Math.max(1, Math.floor(max / 50))
    const pts: number[] = []
    for (let n = 0; n <= max; n += step) pts.push(n)
    if (pts[pts.length - 1] !== max) pts.push(max)
    return pts
  }

  // ==================== 表格数据 ====================

  const tableRows = computed(() => {
    const p = params.value
    const max = maxN.value
    const interval = Math.max(1, Math.floor(max / 12))
    const pts = new Set<number>()
    for (let n = 0; n <= max; n += interval) pts.add(Math.round(n))
    if (p.breakEvenN > 0 && p.breakEvenN <= max) pts.add(Math.round(p.breakEvenN))
    pts.add(max)

    return [...pts]
      .sort((a, b) => a - b)
      .filter((n) => n >= 0 && n <= max)
      .map((n) => {
        const m = calcAt(n)
        const isBreakEven = p.breakEvenN > 0 && Math.abs(n - p.breakEvenN) < 0.5
        const isLoss = m.netProfit < 0
        return { ...m, isBreakEven, isLoss }
      })
  })

  // ==================== 图表 ====================

  const METRIC_COLORS: Record<string, string> = {
    netProfitRate: '#4361ee',
    fundProfitRate: '#10b981',
    grossMargin: '#f59e0b',
    revenue: '#8b5cf6'
  }

  const METRIC_NAMES: Record<string, string> = {
    netProfitRate: '净利润率(%)',
    fundProfitRate: '资金利润率(%)',
    grossMargin: '毛利率(%)',
    revenue: '营业收入(元)'
  }

  const initChart = () => {
    if (!chartRef.value) return
    chartInstance = echarts.init(chartRef.value)
    updateChart()
  }

  const updateChart = () => {
    if (!chartInstance) return

    const p = params.value
    const max = maxN.value
    const pts = genPoints(max)
    const rows = pts.map((n) => calcAt(n))
    const xData = pts.map(String)
    const hasRevenue = selectedMetrics.value.includes('revenue')
    const rateMetrics = selectedMetrics.value.filter((m) => m !== 'revenue')

    const series: SeriesOption[] = []

    // 利润率折线（左轴）
    rateMetrics.forEach((metric) => {
      const dataKey = metric === 'fundProfitRate' ? 'fundProfitRateScaled' : metric
      series.push({
        name: METRIC_NAMES[metric],
        type: 'line',
        yAxisIndex: 0,
        data: rows.map((r) => {
          const value = r[dataKey as keyof typeof r]
          const numeric = typeof value === 'number' ? value : 0
          return parseFloat(numeric.toFixed(3))
        }),
        smooth: false,
        lineStyle: { width: 2.5, color: METRIC_COLORS[metric] },
        itemStyle: { color: METRIC_COLORS[metric] },
        symbol: pts.length > 40 ? 'none' : 'circle',
        symbolSize: 4,
        emphasis: { focus: 'series' }
      })
    })

    // 营业收入柱（右轴）
    if (hasRevenue) {
      series.push({
        name: METRIC_NAMES['revenue'],
        type: 'bar',
        yAxisIndex: 1,
        data: rows.map((r) => r.revenue),
        barMaxWidth: 16,
        itemStyle: { color: METRIC_COLORS['revenue'], opacity: 0.55 },
        emphasis: { focus: 'series' }
      })
    }

    // 参考线：盈亏平衡点 & 零轴
    if (rateMetrics.length > 0 && series[0]) {
      const markLineData: MarkLineComponentOption['data'] = [
        {
          yAxis: 0,
          label: { formatter: '盈亏线', position: 'insideEndBottom', fontSize: 11 },
          lineStyle: { color: getCssVar('--art-error') || '#ef4444', type: 'dashed', width: 1 }
        }
      ]
      if (p.breakEvenN > 0 && p.breakEvenN <= max) {
        markLineData.push({
          xAxis: String(Math.round(p.breakEvenN)),
          label: {
            formatter: `n*=${p.breakEvenN.toFixed(1)}`,
            position: 'insideEndTop',
            fontSize: 11,
            color: '#f72585'
          },
          lineStyle: { color: '#f72585', type: 'dashed', width: 1.5 }
        })
      }
      series[0].markLine = {
        silent: true,
        symbol: 'none',
        animation: false,
        data: markLineData
      }
    }

    chartInstance.setOption(
      {
        backgroundColor: 'transparent',
        tooltip: {
          trigger: 'axis',
          axisPointer: { type: 'cross' },
          formatter: (params: unknown) => {
            const axisParams = params as Array<{
              axisValue?: string
              seriesName: string
              value: number | string
              color: string
            }>
            if (!axisParams || axisParams.length === 0) return ''
            const nVal = axisParams[0]?.axisValue
            let html = `<div style="font-weight:700;margin-bottom:6px">交易次数：${nVal} 次</div>`
            axisParams.forEach((param) => {
              const isRevenue = param.seriesName.includes('元')
              const v =
                typeof param.value === 'number' ? param.value.toFixed(isRevenue ? 2 : 3) : '—'
              const prefix = isRevenue ? '¥' : ''
              const suffix = isRevenue ? '' : '%'
              html += `
                <div style="display:flex;justify-content:space-between;gap:16px;margin:3px 0;min-width:200px">
                  <span>
                    <span style="display:inline-block;width:8px;height:8px;border-radius:50%;
                      background:${param.color};margin-right:4px;"></span>
                    ${param.seriesName}
                  </span>
                  <b>${prefix}${v}${suffix}</b>
                </div>`
            })
            return html
          }
        },
        legend: {
          top: 4,
          data: series.map((s) => s.name),
          textStyle: { fontSize: 12 }
        },
        grid: { left: 60, right: hasRevenue ? 80 : 24, bottom: 50, top: 50 },
        xAxis: {
          type: 'category',
          data: xData,
          name: '年交易次数 n（次）',
          nameLocation: 'middle',
          nameGap: 32,
          axisLabel: { fontSize: 11, interval: 'auto' }
        },
        yAxis: [
          {
            type: 'value',
            name: '利润率 (%)',
            position: 'left',
            axisLine: { show: true },
            splitLine: { lineStyle: { type: 'dashed', color: '#eee' } },
            axisLabel: { formatter: '{value}%' }
          },
          ...(hasRevenue
            ? [
                {
                  type: 'value',
                  name: '营业收入 (元)',
                  position: 'right',
                  axisLine: { show: true },
                  splitLine: { show: false },
                  axisLabel: {
                    formatter: (v: number) => {
                      if (v >= 1e8) return (v / 1e8).toFixed(1) + '亿'
                      if (v >= 1e4) return (v / 1e4).toFixed(0) + '万'
                      return v.toFixed(0)
                    }
                  }
                }
              ]
            : [])
        ],
        dataZoom: [
          { type: 'inside', xAxisIndex: 0 },
          { type: 'slider', xAxisIndex: 0, bottom: 4, height: 20 }
        ],
        series
      },
      true
    )
  }

  // ==================== 监听 ====================

  watch([costPerTrade, maxN, selectedMetrics], () => {
    updateChart()
  })

  watch(
    () => props.businessData,
    () => {
      updateChart()
    },
    { deep: true }
  )

  // ==================== 生命周期 ====================

  const handleResize = () => chartInstance?.resize()

  onMounted(async () => {
    await nextTick()
    initChart()
    window.addEventListener('resize', handleResize)
  })

  onUnmounted(() => {
    window.removeEventListener('resize', handleResize)
    chartInstance?.dispose()
    chartInstance = null
  })

  // ==================== 暴露（供父组件调用） ====================
  defineExpose({ updateChart })
</script>

<style scoped lang="scss">
  /* 复用 ComprehensiveAnalysisChart 中已有的样式类，此处仅补充差异部分 */

  .tab-content {
    min-height: 400px;
  }

  .chart-container {
    width: 100%;
    height: 380px;
  }

  /* 参数配置区 */
  .sensitivity-config {
    padding: 14px 16px;
    background: var(--el-fill-color-light);
    border-radius: 8px;

    .config-title {
      margin-bottom: 10px;
      font-size: 14px;
      font-weight: 600;
      color: var(--el-text-color-primary);
    }

    .config-items {
      display: flex;
      flex-wrap: wrap;
      gap: 24px;
      align-items: center;

      .config-item {
        display: flex;
        gap: 8px;
        align-items: center;

        .label {
          font-size: 14px;
          color: var(--el-text-color-secondary);
          white-space: nowrap;
        }

        .unit {
          font-size: 13px;
          color: var(--el-text-color-secondary);
          white-space: nowrap;
        }
      }
    }
  }

  /* 参数卡片信息区 */
  .chart-info {
    display: flex;
    flex-wrap: wrap;
    gap: 32px;
    padding: 14px 16px;
    background: var(--el-fill-color-light);
    border-radius: 8px;

    .info-item {
      display: flex;
      gap: 6px;
      align-items: center;

      .label {
        font-size: 13px;
        color: var(--el-text-color-secondary);
        white-space: nowrap;
      }

      .value {
        font-size: 15px;
        font-weight: 600;
        color: var(--el-text-color-primary);

        &.highlight {
          font-size: 17px;
        }

        &.positive {
          color: var(--el-color-success);
        }

        &.negative {
          color: var(--el-color-danger);
        }
      }
    }
  }

  /* 分段明细标题 */
  .profit-breakdown {
    .breakdown-title {
      padding-left: 10px;
      margin-bottom: 12px;
      font-size: 15px;
      font-weight: 600;
      color: var(--el-text-color-primary);
      border-left: 3px solid var(--el-color-primary);
    }
  }

  /* 说明区 */
  .chart-description {
    padding: 14px 16px;
    background: var(--el-fill-color-light);
    border-radius: 8px;

    .desc-title {
      display: flex;
      gap: 6px;
      align-items: center;
      margin-bottom: 8px;
      font-size: 14px;
      font-weight: 600;
      color: var(--el-text-color-primary);
    }

    .desc-list {
      padding-left: 18px;
      margin: 0;
      font-size: 13px;
      line-height: 1.9;
      color: var(--el-text-color-secondary);

      li strong {
        color: var(--el-text-color-primary);
      }
    }
  }
</style>
