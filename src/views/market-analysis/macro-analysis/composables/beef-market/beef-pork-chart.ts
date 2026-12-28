/**
 * useBeefMarketAnalysis 拆分模块 — 牛肉 vs 猪肉 批发价格对比图
 *
 * 左轴（元/公斤）：牛肉批发价格、猪肉批发价格 折线
 * 右轴①：牛肉 ÷ 猪肉 比值 折线（不强制从 0 起）
 * 右轴②（offset 独立轴）：牛肉-猪肉价差 折线（不锚定左轴、不强制从 0 起，使用自身数值范围）
 * 图例置于图表底部（上方仅标题/副标题）；支持 dataZoom（内置滚轮缩放 + 底部滑块）
 */
import type { EChartsCoreOption } from 'echarts'
import { CHART_COLORS } from './chart-groups'
import { cssVar } from './chart-base'
import { alignSeries } from './series-utils'
import type { MacroTimeSeries } from './types'
import { primaryColor, withAlpha } from '@/utils/ui/runtime-theme'

export function buildBeefPorkComparison(
  dates: string[],
  allData: Record<string, MacroTimeSeries>
): EChartsCoreOption {
  const beef = alignSeries(dates, allData['牛肉批发价格'])
  const pork = alignSeries(dates, allData['猪肉批发价格'])

  // 价差（元/公斤）= 牛肉 − 猪肉
  const diff = dates.map((_, i) => {
    const a = beef[i]
    const b = pork[i]
    if (a == null || b == null || isNaN(Number(a)) || isNaN(Number(b))) return null
    return Number((Number(a) - Number(b)).toFixed(2))
  })
  // 比值 = 牛肉 ÷ 猪肉
  const ratio = dates.map((_, i) => {
    const a = beef[i]
    const b = pork[i]
    if (a == null || b == null || isNaN(Number(a)) || isNaN(Number(b)) || Number(b) === 0)
      return null
    return Number((Number(a) / Number(b)).toFixed(3))
  })

  const series = [
    {
      name: '牛肉批发价格',
      type: 'line',
      yAxisIndex: 0,
      data: beef,
      smooth: true,
      connectNulls: true,
      lineStyle: { color: CHART_COLORS[0], width: 1.8 },
      itemStyle: { color: CHART_COLORS[0] },
      symbol: 'none'
    },
    {
      name: '猪肉批发价格',
      type: 'line',
      yAxisIndex: 1,
      data: pork,
      smooth: true,
      connectNulls: true,
      lineStyle: { color: CHART_COLORS[1], width: 1.8 },
      itemStyle: { color: CHART_COLORS[1] },
      symbol: 'none'
    },
    {
      name: '牛肉-猪肉价差',
      type: 'line',
      yAxisIndex: 3,
      data: diff,
      smooth: true,
      connectNulls: true,
      symbol: 'none',
      lineStyle: { color: 'rgba(250,140,22,0.9)', width: 1.6 },
      itemStyle: { color: 'rgba(250,140,22,0.9)' }
    },
    {
      name: '牛肉/猪肉比值',
      type: 'line',
      yAxisIndex: 2,
      data: ratio,
      smooth: true,
      connectNulls: true,
      lineStyle: { color: CHART_COLORS[4], width: 1.8, type: 'dashed' },
      itemStyle: { color: CHART_COLORS[4] },
      symbol: 'none'
    }
  ]

  return {
    title: {
      text: '牛肉 vs 猪肉 批发价格对比',
      subtext: '左轴：牛肉批发价 / 猪肉批发价 (元/公斤)；右轴：比值 / 价差',
      left: 'center',
      top: 4,
      textStyle: {
        fontSize: 14,
        fontWeight: 600,
        color: cssVar('--el-text-color-primary', '#303133')
      },
      subtextStyle: { fontSize: 11, color: cssVar('--el-text-color-secondary', '#909399') }
    },
    tooltip: {
      trigger: 'axis',
      axisPointer: { type: 'cross' },
      // eslint-disable-next-line @typescript-eslint/no-explicit-any -- echarts formatter/option 宽松类型（图表配置边界）
      formatter: (params: any[]) => {
        if (!Array.isArray(params) || !params.length) return ''
        const date = params[0].axisValue ?? ''
        const lines = [`<strong>${date}</strong>`]
        for (const p of params) {
          if (p.value == null || isNaN(Number(p.value))) continue
          const isRatio = p.seriesName === '牛肉/猪肉比值'
          const decimals = isRatio ? 3 : 2
          const unit = isRatio ? '' : ' 元/公斤'
          lines.push(
            `${p.marker} ${p.seriesName}: <strong>${Number(p.value).toFixed(decimals)}</strong>${unit}`
          )
        }
        return lines.join('<br/>')
      }
    },
    legend: {
      data: ['牛肉批发价格', '猪肉批发价格', '牛肉-猪肉价差', '牛肉/猪肉比值'],
      bottom: 6,
      type: 'scroll'
    },
    grid: { left: '5%', right: '3%', bottom: 58, top: 76, containLabel: true },
    dataZoom: [
      { type: 'inside', start: 0, end: 100 },
      {
        type: 'slider',
        start: 0,
        end: 100,
        bottom: 30,
        height: 18,
        borderColor: cssVar('--el-border-color-lighter', '#ebeef5'),
        fillerColor: withAlpha(primaryColor(), 0.12),
        handleStyle: { color: cssVar('--el-color-primary', '#409eff') }
      }
    ],
    xAxis: {
      type: 'category',
      data: dates,
      boundaryGap: true,
      axisLabel: { formatter: (v: string) => (v ? v.substring(0, 7) : v) }
    },
    yAxis: [
      {
        // 左轴①：牛肉批发价格
        type: 'value',
        name: '牛肉 元/公斤',
        position: 'left',
        scale: true,
        axisLabel: { formatter: (v: number) => v?.toFixed(0) ?? v }
      },
      {
        // 左轴②：猪肉批发价格（offset向右偏移）
        type: 'value',
        name: '猪肉 元/公斤',
        position: 'left',
        offset: 55,
        scale: true,
        splitLine: { show: false },
        axisLabel: { formatter: (v: number) => v?.toFixed(0) ?? v }
      },
      {
        // 右轴①：比值
        type: 'value',
        name: '比值',
        position: 'right',
        scale: true,
        splitLine: { show: false },
        axisLabel: { formatter: (v: number) => v?.toFixed(1) ?? v }
      },
      {
        // 右轴②：价差（offset）
        type: 'value',
        name: '价差(元/公斤)',
        scale: true,
        position: 'right',
        offset: 50,
        splitLine: { show: false },
        axisLabel: { formatter: (v: number) => v?.toFixed(0) ?? v }
      }
    ],
    series
    // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
  } as any
}
