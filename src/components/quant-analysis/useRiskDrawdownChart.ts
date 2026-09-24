/**
 * useRiskDrawdownChart — 水下回撤曲线图表的渲染与生命周期
 *
 * 从 RiskMetricsPanel 抽出：ECharts 实例创建/重绘/销毁 + resize 监听，
 * 数据（净值曲线、时间戳）由外部注入。
 */

import { nextTick, onBeforeUnmount, onMounted, ref, toValue, watch } from 'vue'
import type { MaybeRefOrGetter } from 'vue'
import { echarts } from '@/plugins/echarts'

export function useRiskDrawdownChart(options: {
  hasData: MaybeRefOrGetter<boolean>
  /** 净值曲线 */
  equityCurve: MaybeRefOrGetter<number[] | undefined>
  /** X 轴时间戳 */
  timestamps: MaybeRefOrGetter<string[]>
}) {
  const drawdownChartRef = ref<HTMLElement>()
  let drawdownChart: echarts.ECharts | null = null

  function renderDrawdown() {
    if (!drawdownChartRef.value || !toValue(options.hasData)) return
    if (drawdownChart) {
      drawdownChart.dispose()
    }
    drawdownChart = echarts.init(drawdownChartRef.value)

    const equity = toValue(options.equityCurve) || []
    const timestamps = toValue(options.timestamps)
    const drawdowns: number[] = []
    let peak = equity[0] || 0
    for (const v of equity) {
      if (v > peak) peak = v
      drawdowns.push(peak > 0 ? ((v - peak) / peak) * 100 : 0)
    }

    drawdownChart.setOption({
      backgroundColor: 'transparent',
      tooltip: {
        trigger: 'axis',
        backgroundColor: 'rgba(30,41,59,0.95)',
        textStyle: { color: '#e2e8f0' },
        formatter: (p: Array<{ axisValue: string; value: number }>) =>
          `${p[0].axisValue}<br/>回撤: <strong style="color:var(--art-error)">${p[0].value.toFixed(2)}%</strong>`
      },
      grid: { left: '8%', right: '8%', bottom: '15%', top: '10%', containLabel: true },
      xAxis: {
        type: 'category',
        data: timestamps,
        axisLabel: { color: '#64748b' },
        splitLine: { show: false }
      },
      yAxis: {
        type: 'value',
        min: (value: { min: number }) => Math.min(value.min, 0),
        max: 0,
        axisLabel: { formatter: (v: number) => `${v.toFixed(1)}%`, color: '#64748b' }
      },
      series: [
        {
          type: 'line',
          data: drawdowns,
          smooth: true,
          symbol: 'none',
          lineStyle: { color: 'var(--art-error)', width: 1.5 },
          areaStyle: {
            color: new echarts.graphic.LinearGradient(0, 0, 0, 1, [
              { offset: 0, color: 'rgba(239,68,68,0.4)' },
              { offset: 1, color: 'rgba(239,68,68,0.02)' }
            ])
          }
        }
      ],
      dataZoom: [
        { type: 'inside', start: 0, end: 100, zoomOnMouseWheel: true, moveOnMouseMove: true },
        { type: 'slider', start: 0, end: 100, height: 22, bottom: 8 }
      ]
    })
  }

  function renderAll() {
    nextTick(() => {
      renderDrawdown()
    })
  }

  watch(
    [() => toValue(options.equityCurve), () => toValue(options.timestamps)],
    () => {
      if (toValue(options.hasData)) renderAll()
    },
    { deep: true }
  )

  const onResize = () => {
    drawdownChart?.resize()
  }

  onMounted(() => {
    if (toValue(options.hasData)) renderAll()
    window.addEventListener('resize', onResize)
  })

  onBeforeUnmount(() => {
    window.removeEventListener('resize', onResize)
    drawdownChart?.dispose()
  })

  return {
    drawdownChartRef,
    renderDrawdown
  }
}
