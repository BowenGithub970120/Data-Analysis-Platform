/**
 * useBeefMarketAnalysis 拆分模块 — 通用 ECharts 配置生成器
 *
 * 图表完全继承 CPI 折线图的样式基准：配色体系、坐标轴格式、图例样式、tooltip 交互。
 */
import type { EChartsCoreOption } from 'echarts'
import dayjs from 'dayjs'
import { CHART_COLORS } from './chart-groups'

// ==================== Theme-aware helpers ====================

export function cssVar(name: string, fallback: string): string {
  if (typeof document === 'undefined') return fallback
  return getComputedStyle(document.documentElement).getPropertyValue(name).trim() || fallback
}

/**
 * 裁剪日期范围：去除首尾全为 null 的日期，只从有数据的日期开始/结束显示
 */
export function trimDataRange(
  dates: string[],
  seriesData: { name: string; data: (number | null)[] }[]
): { dates: string[]; seriesData: { name: string; data: (number | null)[] }[] } {
  if (!dates.length || !seriesData.length) return { dates, seriesData }

  let startIdx = 0
  for (let i = 0; i < dates.length; i++) {
    if (seriesData.some((s) => s.data[i] != null)) {
      startIdx = i
      break
    }
  }

  let endIdx = dates.length - 1
  for (let i = dates.length - 1; i >= 0; i--) {
    if (seriesData.some((s) => s.data[i] != null)) {
      endIdx = i
      break
    }
  }

  // 留一点呼吸空间：前后各扩展1个空位（如果有的话）
  const padStart = Math.max(0, startIdx - 1)
  const padEnd = Math.min(dates.length - 1, endIdx + 1)

  return {
    dates: dates.slice(padStart, padEnd + 1),
    seriesData: seriesData.map((s) => ({
      name: s.name,
      data: s.data.slice(padStart, padEnd + 1)
    }))
  }
}

/**
 * 根据日期间隔判断数据更新频率
 */
export function detectFrequency(dates: string[]): string {
  if (dates.length < 2) return '更新频率：未知'
  let totalGap = 0
  let count = 0
  for (let i = 1; i < Math.min(dates.length, 30); i++) {
    const d1 = dayjs(dates[i - 1])
    const d2 = dayjs(dates[i])
    if (d1.isValid() && d2.isValid()) {
      totalGap += d2.diff(d1, 'day', true)
      count++
    }
  }
  if (count === 0) return '更新频率：未知'
  const avgGap = totalGap / count
  if (avgGap <= 2) return '更新频率：日度'
  if (avgGap <= 10) return '更新频率：周度'
  if (avgGap <= 45) return '更新频率：月度'
  if (avgGap <= 100) return '更新频率：季度'
  return '更新频率：年度'
}

export function createBaseOption(
  title: string,
  dates: string[],
  seriesData: { name: string; data: (number | null)[] }[],
  overrides: Partial<EChartsCoreOption> = {}
): EChartsCoreOption {
  // 裁剪空头空尾
  const trimmed = trimDataRange(dates, seriesData)
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  const tooltipOverride = (overrides as any).tooltip
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  const overrideTitleText = (overrides as any).title?.text
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  const overrideFontSize = (overrides as any).title?.textStyle?.fontSize
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  const overrideSubtext = (overrides as any).title?.subtext

  // 动态判断更新频率（基于日期间隔）
  const freqText = overrideSubtext || detectFrequency(trimmed.dates)

  return {
    title: {
      text: overrideTitleText || title,
      subtext: freqText,
      left: 'center',
      top: 4,
      textStyle: {
        fontSize: overrideFontSize || 14,
        fontWeight: 600,
        color: cssVar('--el-text-color-primary', '#303133')
      },
      subtextStyle: {
        fontSize: 11,
        color: cssVar('--el-text-color-secondary', '#909399')
      }
    },
    tooltip: {
      trigger: 'axis',
      axisPointer: { type: 'cross' },
      formatter:
        tooltipOverride?.formatter ||
        ((params: Record<string, unknown>) => {
          if (!Array.isArray(params) || !params.length) return ''
          const date = params[0].axisValue ?? ''
          const lines = [`<strong>${date}</strong>`]
          for (const p of params) {
            if (p.value == null || isNaN(Number(p.value))) continue
            lines.push(
              `${p.marker} ${p.seriesName}: <strong>${Number(p.value).toFixed(2)}</strong>`
            )
          }
          return lines.join('<br/>')
        })
    },
    legend: {
      data: trimmed.seriesData.map((s) => s.name),
      bottom: 0,
      type: 'scroll',
      textStyle: { fontSize: 11 }
    },
    grid: {
      left: '3%',
      right: '4%',
      bottom: 60,
      top: 50,
      containLabel: true
    },
    xAxis: {
      type: 'category',
      data: trimmed.dates,
      boundaryGap: false,
      axisLabel: {
        fontSize: 11,
        formatter: (val: string) => {
          return val?.length > 10 ? val.substring(0, 10) : val
        }
      }
    },
    yAxis: {
      type: 'value',
      // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
      name: (overrides.yAxis as any)?.name,
      axisLabel: {
        fontSize: 11,
        formatter:
          // eslint-disable-next-line @typescript-eslint/no-explicit-any -- echarts formatter/option 宽松类型（图表配置边界）
          (overrides.yAxis as any)?.axisLabel?.formatter || ((val: number) => val.toFixed(2))
      }
    },
    dataZoom: [
      { type: 'slider', start: 0, end: 100, bottom: 32, height: 16 },
      { type: 'inside', start: 0, end: 100 }
    ],
    series: trimmed.seriesData.map((s, i) => ({
      name: s.name,
      type: 'line',
      data: s.data,
      smooth: true,
      connectNulls: true,
      lineStyle: { color: CHART_COLORS[i % CHART_COLORS.length], width: 1.5 },
      itemStyle: { color: CHART_COLORS[i % CHART_COLORS.length] },
      symbol: 'none'
    })),
    ...overrides
  }
}
