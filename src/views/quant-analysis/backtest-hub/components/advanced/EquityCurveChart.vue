<template>
  <div class="equity-curve-chart">
    <EChartsWrapper :option="chartOption" :height="height" :lazy="false" />
  </div>
</template>

<script setup lang="ts">
  /**
   * EquityCurveChart — 权益曲线 ECharts 折线图
   *
   * 接收 points 数组（{timestamp, value}）渲染权益走势。
   * 颜色使用 var(--art-primary) 主品牌色。
   * hover 显示具体时间与权益值。
   */
  import { computed } from 'vue'
  import EChartsWrapper from '@/views/market-analysis/_shared/EChartsWrapper.vue'
  import type { EChartsCoreOption } from '@/plugins/echarts'

  export interface EquityPoint {
    timestamp: string
    value: number
  }

  const props = withDefaults(
    defineProps<{
      points: EquityPoint[]
      title?: string
      height?: string
    }>(),
    { title: '权益曲线', height: '320px' }
  )

  // ── 计算图表配置 ──────────────────────────────────────────────
  const chartOption = computed<EChartsCoreOption>(() => {
    const series = props.points.map((p) => [p.timestamp, Number(p.value.toFixed(2))])
    const hasData = series.length > 0
    const values = props.points.map((p) => p.value)
    const minVal = values.length ? Math.min(...values) : 0
    const maxVal = values.length ? Math.max(...values) : 1
    const padding = (maxVal - minVal) * 0.05 || 1
    return {
      title: {
        text: props.title,
        left: 'left',
        textStyle: {
          color: 'var(--text-primary)',
          fontSize: 14,
          fontWeight: 600
        }
      },
      tooltip: {
        trigger: 'axis',
        backgroundColor: 'var(--bg-card, #fff)',
        borderColor: 'var(--art-border-color, #ebeef5)',
        textStyle: { color: 'var(--text-primary)' },
        formatter: (params: unknown) => {
          const arr = params as Array<{ axisValue: string; data: [string, number] }>
          if (!arr.length) return ''
          const p = arr[0]
          return `<div style="font-size:12px"><div>${p.axisValue}</div><div style="margin-top:4px;font-weight:600">权益: ${p.data[1]}</div></div>`
        }
      },
      grid: { left: 50, right: 24, top: 48, bottom: 40 },
      xAxis: {
        type: 'time',
        axisLine: { lineStyle: { color: 'var(--art-border-color, #dcdfe6)' } },
        axisLabel: { color: 'var(--text-secondary)' }
      },
      yAxis: {
        type: 'value',
        scale: true,
        min: minVal - padding,
        max: maxVal + padding,
        axisLine: { lineStyle: { color: 'var(--art-border-color, #dcdfe6)' } },
        axisLabel: { color: 'var(--text-secondary)' },
        splitLine: { lineStyle: { color: 'var(--art-border-color, #ebeef5)', type: 'dashed' } }
      },
      series: [
        {
          name: '权益',
          type: 'line',
          data: series,
          showSymbol: false,
          smooth: true,
          lineStyle: {
            color: 'var(--art-primary)',
            width: 2
          },
          areaStyle: {
            color: {
              type: 'linear',
              x: 0,
              y: 0,
              x2: 0,
              y2: 1,
              colorStops: [
                { offset: 0, color: 'rgba(91, 141, 239, 0.35)' },
                { offset: 1, color: 'rgba(91, 141, 239, 0.02)' }
              ]
            }
          }
        }
      ],
      animation: hasData
    }
  })
</script>

<style lang="scss" scoped>
  .equity-curve-chart {
    width: 100%;
  }
</style>
