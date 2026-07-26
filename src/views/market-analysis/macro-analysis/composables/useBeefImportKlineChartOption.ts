/**
 * BeefImportKlineChart 图表 option 构建逻辑
 *
 * 从 BeefImportKlineChart.vue（1077 行）外提的 buildOption 函数，
 * 将 ECharts option 构建逻辑独立为 composable，便于测试与复用。
 */
import { computed, type ComputedRef } from 'vue'
import { echarts } from '@/plugins/echarts'
import { type KlineItem } from './useBeefImportKline'
import { type IndicatorConfig, type IndicatorResults } from './useKlineIndicators'

export function useBeefImportKlineChartOption(
  klineData: ComputedRef<KlineItem[]>,
  indicatorResults: ComputedRef<IndicatorResults>,
  indicatorConfig: ComputedRef<{
    ma: { enabled: boolean }
    ema: { enabled: boolean; period: number }
    boll: { enabled: boolean }
    rsi: { enabled: boolean; period: number }
    macd: { enabled: boolean }
    kdj: { enabled: boolean }
    atr: { enabled: boolean }
  }>,
  subChartCount: ComputedRef<number>
) {
  /** 图表容器高度（随副图数量变化） */
  const chartStageHeight = computed(() => 460 + subChartCount.value * 110 + 'px')

  function buildOption(items: KlineItem[]): Record<string, unknown> | null {
    if (!items.length) return null

    const dates = items.map((d) => d.date)
    const lows = items.map((d) => d.low)
    const highs = items.map((d) => d.high)
    const ranges = items.map((d) => d.high - d.low)
    const medians = items.map((d, i) => [i, d.median])
    const averages = items.map((d, i) => [i, d.average])

    const subCount = subChartCount.value
    const grids: { top: string; bottom: string }[] = []

    const dataZoomH = 5
    const legendH = 9
    const reservedBottom = dataZoomH + legendH
    const subH = 10
    const gapH = 7
    const mainGapH = 6
    const chartTop = 2

    const chartAreaH = 100 - chartTop - reservedBottom
    const mainH =
      subCount > 0 ? chartAreaH - subCount * subH - (subCount - 1) * gapH - mainGapH : chartAreaH

    grids.push({ top: `${chartTop}%`, bottom: `${100 - chartTop - mainH}%` })

    let cursor = chartTop + mainH + mainGapH
    for (let i = 0; i < subCount; i++) {
      grids.push({ top: `${cursor}%`, bottom: `${100 - cursor - subH}%` })
      cursor += subH + gapH
    }

    const xAxes: unknown[] = []
    const yAxes: unknown[] = []
    const subActive: ('rsi' | 'macd' | 'kdj' | 'atr')[] = []
    if (indicatorConfig.value.rsi.enabled) subActive.push('rsi')
    if (indicatorConfig.value.macd.enabled) subActive.push('macd')
    if (indicatorConfig.value.kdj.enabled) subActive.push('kdj')
    if (indicatorConfig.value.atr.enabled) subActive.push('atr')

    xAxes.push({
      type: 'category',
      data: dates,
      boundaryGap: true,
      gridIndex: 0,
      axisLabel: { formatter: (val: string) => (val.length > 7 ? val.substring(5) : val), fontSize: 10 },
      axisLine: { lineStyle: { color: '#dcdfe6' } },
      splitLine: { show: false }
    })
    yAxes.push({
      type: 'value',
      name: '元/公斤',
      scale: true,
      gridIndex: 0,
      axisLabel: { fontSize: 10 },
      splitArea: { show: true, areaStyle: { color: ['rgba(0,0,0,0.02)', 'rgba(0,0,0,0)'] } }
    })

    for (let i = 0; i < subActive.length; i++) {
      const gi = i + 1
      const nameMap: Record<string, string> = { rsi: 'RSI', macd: 'MACD', kdj: 'KDJ', atr: 'ATR' }
      xAxes.push({
        type: 'category',
        data: dates,
        boundaryGap: true,
        gridIndex: gi,
        axisLabel: {
          show: i === subActive.length - 1,
          formatter: (v: string) => (v.length > 7 ? v.substring(5) : v),
          fontSize: 10
        },
        axisLine: { lineStyle: { color: '#dcdfe6' } },
        splitLine: { show: false }
      })
      const yAxisCfg: Record<string, unknown> = {
        type: 'value',
        name: nameMap[subActive[i]],
        nameTextStyle: { fontSize: 10 },
        nameGap: 3,
        gridIndex: gi,
        scale: true,
        axisLabel: { fontSize: 10 }
      }
      if (subActive[i] === 'rsi') {
        yAxisCfg.min = 0
        yAxisCfg.max = 100
        yAxisCfg.splitLine = { show: true }
      }
      yAxes.push(yAxisCfg)
    }

    const dataZoom: Record<string, unknown>[] = [
      { type: 'slider', xAxisIndex: xAxes.map((_, i) => i), start: 0, end: 100, bottom: 12, height: 14 },
      { type: 'inside', xAxisIndex: xAxes.map((_, i) => i), start: 0, end: 100 }
    ]

    const series: unknown[] = []
    series.push(
      { name: '最低价', type: 'bar', stack: 'price', data: lows, itemStyle: { color: 'transparent' }, xAxisIndex: 0, yAxisIndex: 0, silent: true, tooltip: { show: false } },
      {
        name: '价格区间', type: 'bar', stack: 'price', data: ranges,
        itemStyle: {
          color: new echarts.graphic.LinearGradient(0, 0, 0, 1, [
            { offset: 0, color: 'rgba(59,130,246,0.85)' },
            { offset: 1, color: 'rgba(59,130,246,0.3)' }
          ]),
          borderColor: '#3b82f6', borderWidth: 0.5
        }
      },
      { name: '中位数', type: 'scatter', data: medians, symbol: 'diamond', symbolSize: 8, itemStyle: { color: '#f59e0b' }, z: 5 },
      { name: '平均数', type: 'scatter', data: averages, symbol: 'circle', symbolSize: 7, itemStyle: { color: '#8b5cf6' }, z: 5 }
    )

    if (indicatorResults.value.ma && indicatorConfig.value.ma.enabled) {
      const maShort = indicatorResults.value.ma.short
      const maLong = indicatorResults.value.ma.long
      const visibleShort: (number | null)[] = maShort.ma.map((v: number) => (v === 0 || isNaN(v) ? null : v))
      const visibleLong: (number | null)[] = maLong.ma.map((v: number) => (v === 0 || isNaN(v) ? null : v))
      series.push({ name: maShort.name, type: 'line', data: visibleShort, smooth: true, symbol: 'none', lineStyle: { width: 1.2, color: '#ff8c00' }, xAxisIndex: 0, yAxisIndex: 0 })
      series.push({ name: maLong.name, type: 'line', data: visibleLong, smooth: true, symbol: 'none', lineStyle: { width: 1.5, color: '#ff6b6b' }, xAxisIndex: 0, yAxisIndex: 0 })
    }

    if (indicatorResults.value.ema && indicatorConfig.value.ema.enabled) {
      const ema = indicatorResults.value.ema.ema
      const visible: (number | null)[] = ema.map((v: number) => (v === 0 || isNaN(v) ? null : v))
      series.push({ name: `EMA${indicatorConfig.value.ema.period}`, type: 'line', data: visible, smooth: true, symbol: 'none', lineStyle: { width: 1.5, color: '#1abc9c' }, xAxisIndex: 0, yAxisIndex: 0 })
    }

    if (indicatorResults.value.boll && indicatorConfig.value.boll.enabled) {
      const boll = indicatorResults.value.boll
      series.push({ name: 'BOLL 中轨', type: 'line', data: boll.mid.map((v: number) => (v === 0 ? null : v)), smooth: true, symbol: 'none', lineStyle: { width: 1.2, color: '#2c3e50' } })
      series.push({ name: 'BOLL 上轨', type: 'line', data: boll.upper.map((v: number) => (v === 0 ? null : v)), smooth: true, symbol: 'none', lineStyle: { width: 1, color: '#e67e22', type: 'dashed' } })
      series.push({ name: 'BOLL 下轨', type: 'line', data: boll.lower.map((v: number) => (v === 0 ? null : v)), smooth: true, symbol: 'none', lineStyle: { width: 1, color: '#e67e22', type: 'dashed' } })
    }

    for (let idx = 0; idx < subActive.length; idx++) {
      const gi = idx + 1
      const key = subActive[idx]
      if (key === 'rsi' && indicatorResults.value.rsi) {
        const rsi = indicatorResults.value.rsi.rsi
        series.push({
          name: `RSI${indicatorConfig.value.rsi.period}`, type: 'line',
          data: rsi.map((v: number) => (v === 0 || isNaN(v) ? null : v)),
          smooth: true, symbol: 'none', lineStyle: { width: 1.5, color: '#9b59b6' },
          xAxisIndex: gi, yAxisIndex: gi,
          markLine: { symbol: 'none', lineStyle: { color: '#e74c3c', width: 0.5, type: 'dashed' }, data: [{ yAxis: 70, label: { formatter: '70 超买', color: '#e74c3c' } }, { yAxis: 30, label: { formatter: '30 超卖', color: '#27ae60' } }] }
        })
      } else if (key === 'macd' && indicatorResults.value.macd) {
        const m = indicatorResults.value.macd
        series.push({ name: 'MACD 柱', type: 'bar', data: m.macd.map((v: number) => (v === 0 || isNaN(v) ? null : v)), xAxisIndex: gi, yAxisIndex: gi, itemStyle: { color: (p: Record<string, unknown>) => (p.value as number) >= 0 ? '#e74c3c' : '#27ae60' } })
        series.push({ name: 'DIF', type: 'line', data: m.dif.map((v: number) => (v === 0 || isNaN(v) ? null : v)), smooth: true, symbol: 'none', lineStyle: { width: 1.2, color: '#34495e' }, xAxisIndex: gi, yAxisIndex: gi })
        series.push({ name: 'DEA', type: 'line', data: m.dea.map((v: number) => (v === 0 || isNaN(v) ? null : v)), smooth: true, symbol: 'none', lineStyle: { width: 1.2, color: '#f39c12' }, xAxisIndex: gi, yAxisIndex: gi })
      } else if (key === 'kdj' && indicatorResults.value.kdj) {
        const k = indicatorResults.value.kdj
        series.push({ name: 'K', type: 'line', data: k.k.map((v: number) => (v === 0 || isNaN(v) ? null : v)), smooth: true, symbol: 'none', lineStyle: { width: 1.2, color: '#3498db' }, xAxisIndex: gi, yAxisIndex: gi })
        series.push({ name: 'D', type: 'line', data: k.d.map((v: number) => (v === 0 || isNaN(v) ? null : v)), smooth: true, symbol: 'none', lineStyle: { width: 1.2, color: '#e74c3c' }, xAxisIndex: gi, yAxisIndex: gi })
        series.push({ name: 'J', type: 'line', data: k.j.map((v: number) => (v === 0 || isNaN(v) ? null : v)), smooth: true, symbol: 'none', lineStyle: { width: 1, color: '#f39c12' }, xAxisIndex: gi, yAxisIndex: gi })
      } else if (key === 'atr' && indicatorResults.value.atr) {
        series.push({ name: 'ATR', type: 'line', data: indicatorResults.value.atr.atr.map((v: number) => (v === 0 || isNaN(v) ? null : v)), smooth: true, symbol: 'none', lineStyle: { width: 1.5, color: '#e67e22' }, xAxisIndex: gi, yAxisIndex: gi })
      }
    }

    return {
      tooltip: { trigger: 'axis', axisPointer: { type: 'cross' } },
      legend: { data: series.filter((s) => (s as Record<string, unknown>).name).map((s) => (s as Record<string, unknown>).name), top: 8, left: 'center' },
      grid: grids.map((g, i) => ({ ...g, left: '3%', right: '4%', containLabel: i === 0 })),
      xAxis: xAxes,
      yAxis: yAxes,
      dataZoom,
      series
    }
  }

  return { buildOption, chartStageHeight }
}
