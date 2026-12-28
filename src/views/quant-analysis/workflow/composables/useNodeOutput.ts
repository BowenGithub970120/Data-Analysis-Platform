/**
 * useNodeOutput — 节点输出抽屉 / ECharts 渲染 / 格式化
 * 从 workflow/index.vue 巨石组件拆分
 */

import { ref, computed, nextTick } from 'vue'
import { ElMessage } from '@/utils/element'
import { useQuantWorkflowStore } from '@/store/modules/quant-workflow'
import { echarts } from '@/plugins/echarts'
import type { NodeOutputItem, NodeOutputEntry, NodeMetric } from '../types'
import { primaryColor, withAlpha } from '@/utils/ui/runtime-theme'

export function useNodeOutput() {
  const store = useQuantWorkflowStore()

  const nodeOutputDrawerVisible = ref(false)
  const nodeOutputData = ref<Record<string, unknown> | null>(null)
  const nodeOutputChartEls = ref<Record<number, HTMLElement>>({})
  const nodeOutputChartInstances = ref<Record<number, ReturnType<typeof echarts.init>>>({})

  /** 判断输出是否为对象 */
  function isObjectOutput(output: unknown): boolean {
    return output != null && typeof output === 'object' && !Array.isArray(output)
  }

  /** 展开对象输出为扁平键值对（跳过 chart_data） */
  function flattenOutput(output: unknown): Record<string, unknown> {
    if (!isObjectOutput(output)) return {}
    const obj = output as Record<string, unknown>
    const result: Record<string, unknown> = {}
    for (const [key, val] of Object.entries(obj)) {
      if (key === 'chart_data') continue
      if (typeof val === 'object' && val !== null && !Array.isArray(val)) {
        result[key] = JSON.stringify(val)
      } else {
        result[key] = val
      }
    }
    return result
  }

  /** 格式化输出值为可读字符串 */
  function formatOutputValue(val: unknown): string {
    if (val == null) return '-'
    if (typeof val === 'string') return val
    if (typeof val === 'number') return val.toFixed(4)
    return String(val)
  }

  /** 格式化 JSON 输出 */
  function formatJsonOutput(output: unknown): string {
    if (output == null) return '-'
    try {
      return JSON.stringify(output, null, 2)
    } catch (error: unknown) {
      console.error('[useNodeOutput->formatJsonOutput] error:', error)
      return String(output)
    }
  }

  /** 从节点输出中提取结构化指标 */
  function extractMetrics(
    nodeType: string,
    nodeName: string | undefined,
    out: Record<string, unknown> | null
  ): NodeMetric[] {
    if (!out) return []
    const metrics: NodeMetric[] = []

    // 回测节点
    if (nodeType.includes('backtest') || nodeName?.includes('回测')) {
      const totalReturn = Number(out.total_return ?? out.totalReturn ?? 0)
      const sharpe = Number(out.sharpe_ratio ?? out.sharpeRatio ?? 0)
      const maxDD = Number(out.max_drawdown ?? out.maxDrawdown ?? 0)
      const winRate = Number(out.win_rate ?? out.winRate ?? 0)
      const profitFactor = Number(out.profit_factor ?? out.profitFactor ?? 0)
      metrics.push(
        {
          label: '总收益率',
          value: `${(totalReturn * 100).toFixed(2)}%`,
          type: totalReturn >= 0 ? 'profit' : 'loss'
        },
        { label: '夏普比率', value: sharpe.toFixed(2), type: sharpe >= 1 ? 'profit' : 'neutral' },
        { label: '最大回撤', value: `${(Math.abs(maxDD) * 100).toFixed(2)}%`, type: 'loss' }
      )
      if (winRate)
        metrics.push({
          label: '胜率',
          value: `${(winRate * 100).toFixed(1)}%`,
          type: winRate > 0.5 ? 'profit' : 'neutral'
        })
      if (profitFactor)
        metrics.push({
          label: '盈亏比',
          value: profitFactor.toFixed(2),
          type: profitFactor > 1 ? 'profit' : 'loss'
        })
    }
    // 评分节点
    else if (nodeType.includes('scoring') || nodeName?.includes('评分')) {
      const score = Number(out.score ?? out.final_score ?? 0)
      const grade = out.grade ?? out.level
      metrics.push({
        label: '综合评分',
        value: score.toFixed(2),
        type: score >= 60 ? 'profit' : 'loss'
      })
      if (grade)
        metrics.push({
          label: '等级',
          value: String(grade),
          type: score >= 80 ? 'profit' : 'neutral'
        })
      if (out.rank) metrics.push({ label: '排名', value: String(out.rank), type: 'neutral' })
    }
    // 因子节点
    else if (nodeType.includes('factor') || nodeName?.includes('因子')) {
      const ic = Number(out.ic ?? out.information_coefficient ?? 0)
      metrics.push({
        label: 'IC 值',
        value: ic.toFixed(4),
        type: Math.abs(ic) > 0.03 ? 'profit' : 'neutral'
      })
      if (out.ic_ir)
        metrics.push({ label: 'IC IR', value: Number(out.ic_ir).toFixed(4), type: 'neutral' })
      if (out.rank_ic)
        metrics.push({ label: 'Rank IC', value: Number(out.rank_ic).toFixed(4), type: 'neutral' })
      if (out.factor_count)
        metrics.push({ label: '因子数', value: String(out.factor_count), type: 'neutral' })
    }
    // 数据源节点
    else if (nodeType.includes('data') || nodeName?.includes('数据')) {
      const sampleCount = Number(out.sample_count ?? out.count ?? out.rows ?? 0)
      const dateRange = String(out.date_range ?? out.period ?? '')
      const symbol = out.symbol ?? out.code
      if (sampleCount)
        metrics.push({ label: '样本数', value: String(sampleCount), type: 'neutral' })
      if (dateRange && dateRange !== 'undefined')
        metrics.push({ label: '时间范围', value: dateRange, type: 'neutral' })
      if (symbol) metrics.push({ label: '标的', value: String(symbol), type: 'neutral' })
    }
    // 策略节点
    else if (nodeType.includes('strategy') || nodeName?.includes('策略')) {
      const signalCount = Number(out.signal_count ?? out.signals ?? 0)
      const longCount = Number(out.long_count ?? 0)
      const shortCount = Number(out.short_count ?? 0)
      if (signalCount)
        metrics.push({ label: '信号数', value: String(signalCount), type: 'neutral' })
      if (longCount) metrics.push({ label: '做多', value: String(longCount), type: 'profit' })
      if (shortCount) metrics.push({ label: '做空', value: String(shortCount), type: 'loss' })
    }
    // 环境过滤节点
    else if (nodeType.includes('regime') || nodeName?.includes('环境')) {
      const currentRegime = out.current_regime ?? out.regime
      if (currentRegime)
        metrics.push({ label: '当前环境', value: String(currentRegime), type: 'neutral' })
      if (out.regime_count)
        metrics.push({ label: '环境数', value: String(out.regime_count), type: 'neutral' })
    }

    return metrics
  }

  /** 构建单个节点的输出展示项 */
  function buildItem(node: NodeOutputEntry, fallbackName: string): NodeOutputItem {
    const output = node.output ?? node.result ?? {}
    const nodeType = String(node.node_type || node.node_name || node.type || '')
    const out = isObjectOutput(output) ? (output as Record<string, unknown>) : null

    // 提取结构化指标
    const metrics = extractMetrics(nodeType, node.name, out)

    // 构建 chartData：优先用 chart_data，回测节点回退到 equity_curve
    let chartData: Record<string, unknown> | undefined = out?.chart_data as
      | Record<string, unknown>
      | undefined
    if (!chartData && nodeType.includes('backtest') && out?.equity_curve) {
      chartData = { equity_curve: out.equity_curve } as unknown as Record<string, unknown>
    }

    return {
      name: String(node.name || node.node_name || node.type || fallbackName),
      nodeType,
      status: String(node.status || 'unknown'),
      output,
      chartData,
      metrics: metrics.length > 0 ? metrics : undefined
    }
  }

  /** 计算节点输出列表 */
  const nodeOutputItems = computed<NodeOutputItem[]>(() => {
    if (!nodeOutputData.value) return []
    const nodeOutputs = nodeOutputData.value.node_output ?? nodeOutputData.value.nodeOutput
    if (!nodeOutputs || typeof nodeOutputs !== 'object') return []

    // node_output 可能是数组或对象
    if (Array.isArray(nodeOutputs)) {
      return nodeOutputs.map((item: unknown) => buildItem(item as NodeOutputEntry, '未命名节点'))
    }
    // 对象格式：{ nodeId: { output, status, ... } }
    return Object.entries(nodeOutputs as Record<string, unknown>).map(([key, val]) => {
      return buildItem((val as NodeOutputEntry) ?? ({} as NodeOutputEntry), key)
    })
  })

  /** 查看指定运行的输出 */
  async function viewRunOutput(runId: string) {
    nodeOutputData.value = null
    nodeOutputDrawerVisible.value = true
    try {
      await store.fetchWorkflowRun(runId)
      nodeOutputData.value = store.runStatus as unknown as Record<string, unknown> | null
      await nextTick()
      renderNodeOutputCharts()
    } catch (error: unknown) {
      console.error('[useNodeOutput->viewRunOutput] error:', error)
      nodeOutputData.value = null
    }
  }

  /** 查看最后一次运行的输出 */
  async function viewLastRunOutput() {
    const runId = (store.runStatus as Record<string, unknown>)?.run_id as string | undefined
    if (runId) {
      await viewRunOutput(runId)
    } else {
      ElMessage.info('暂无运行结果可查看')
    }
  }

  /** 渲染节点输出中的 ECharts 图表 */
  function renderNodeOutputCharts() {
    // 清理旧图表
    for (const inst of Object.values(nodeOutputChartInstances.value)) {
      inst?.dispose()
    }
    nodeOutputChartInstances.value = {}

    nodeOutputItems.value.forEach((item, index) => {
      const el = nodeOutputChartEls.value[index]
      if (!el || !item.chartData) return
      const chartInstance = echarts.init(el)

      // 如果 chartData 包含 equity_curve（回测节点收益曲线）
      const equityCurve = item.chartData.equity_curve as Array<Record<string, unknown>> | undefined
      if (Array.isArray(equityCurve) && equityCurve.length > 0) {
        const dates = equityCurve.map((p) => String(p.date ?? ''))
        const equities = equityCurve.map((p) => Number(p.equity ?? p.value ?? 0))
        const benchmarks = equityCurve.map((p) =>
          p.benchmark != null ? Number(p.benchmark) : undefined
        )
        const hasBenchmark = benchmarks.some((v) => v != null)

        const series: Array<Record<string, unknown>> = [
          {
            name: '策略收益',
            type: 'line',
            data: equities,
            smooth: true,
            lineStyle: { width: 2 },
            itemStyle: { color: primaryColor() },
            areaStyle: {
              color: new echarts.graphic.LinearGradient(0, 0, 0, 1, [
                { offset: 0, color: withAlpha(primaryColor(), 0.25) },
                { offset: 1, color: withAlpha(primaryColor(), 0.02) }
              ])
            }
          }
        ]
        if (hasBenchmark) {
          series.push({
            name: '基准',
            type: 'line',
            data: benchmarks,
            smooth: true,
            lineStyle: { width: 1.5, type: 'dashed' as const },
            itemStyle: { color: '#E6A23C' }
          })
        }

        chartInstance.setOption({
          tooltip: { trigger: 'axis' },
          legend: { data: hasBenchmark ? ['策略收益', '基准'] : ['策略收益'], bottom: 0 },
          grid: { left: 50, right: 16, top: 16, bottom: 36 },
          xAxis: {
            type: 'category',
            data: dates,
            axisLabel: {
              fontSize: 10,
              formatter: (val: string) => (val.length > 10 ? val.slice(5, 10) : val)
            },
            boundaryGap: false
          },
          yAxis: {
            type: 'value',
            axisLabel: { fontSize: 10 },
            splitLine: { lineStyle: { type: 'dashed' } }
          },
          series
        })
      } else {
        // 默认使用原始 chartData 作为 ECharts option
        chartInstance.setOption(item.chartData as Parameters<typeof chartInstance.setOption>[0])
      }

      nodeOutputChartInstances.value[index] = chartInstance
    })
  }

  return {
    nodeOutputDrawerVisible,
    nodeOutputData,
    nodeOutputChartEls,
    nodeOutputItems,
    isObjectOutput,
    flattenOutput,
    formatOutputValue,
    formatJsonOutput,
    viewRunOutput,
    viewLastRunOutput,
    renderNodeOutputCharts
  }
}
