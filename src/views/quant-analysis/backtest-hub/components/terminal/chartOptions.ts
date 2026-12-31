/**
 * V3 量化终端风图表配置（纯函数，无 Vue 依赖）
 * ---------------------------------------------------------------------------
 * · JS 配置无法使用 CSS 变量，颜色一律经运行时主题读取（runtime-theme）；
 * · A 股口径：涨/正收益=红（--el-color-danger），跌/负收益=绿（--el-color-success）；
 * · 不使用 oklch/color-mix 直接喂 canvas（Chrome 会序列化成 color(srgb ...)），
 *   统一从 Element Plus 的 hex 令牌取值后用 withAlpha 处理透明度。
 */
import { primaryColor, withAlpha } from '@/utils/ui/runtime-theme'
import { Colors } from '@/config/design-tokens'
import type { EChartsCoreOption } from '@/api/quant/performance'

function cssColor(name: string, fallback: string): string {
  if (typeof document === 'undefined') return fallback
  const value = getComputedStyle(document.documentElement).getPropertyValue(name).trim()
  return value && value.startsWith('#') ? value : fallback
}

export function chartColors() {
  const up = cssColor('--el-color-danger', Colors.chart[5])
  const down = cssColor('--el-color-success', Colors.chart[2])
  const primary = primaryColor()
  return {
    up,
    down,
    primary,
    warning: cssColor('--el-color-warning', Colors.chart[3]),
    text: cssColor('--text-muted', Colors.gray[500]),
    grid: cssColor('--art-gray-300', Colors.gray[200]),
    surface: cssColor('--art-gray-100', Colors.gray[50]),
    upSoft: withAlpha(up, 0.14),
    downSoft: withAlpha(down, 0.14),
    primarySoft: withAlpha(primary, 0.12)
  }
}

const baseTextStyle = () => ({
  fontFamily: "'Fira Code', 'Consolas', ui-monospace, monospace",
  fontSize: 12,
  color: chartColors().text
})

const axisBase = () => ({
  axisLine: { lineStyle: { color: chartColors().grid, width: 1 } },
  axisTick: { show: false },
  axisLabel: { color: chartColors().text, fontSize: 12, hideOverlap: true },
  splitLine: { lineStyle: { color: chartColors().grid, width: 1, type: 'dashed' as const } }
})

const tooltipBase = () => ({
  trigger: 'axis' as const,
  backgroundColor: chartColors().surface,
  borderColor: chartColors().grid,
  borderWidth: 1,
  textStyle: { color: chartColors().text, fontSize: 12 },
  axisPointer: { lineStyle: { color: chartColors().grid, width: 1 } }
})

/** 净值 vs 基准（上 grid）+ 回撤水下区（下 grid），共用一个 x 轴 */
export function equityDrawdownOption(
  dates: string[],
  nav: number[],
  benchmark: number[],
  drawdown: number[]
): EChartsCoreOption {
  const p = chartColors()
  const hasBench = benchmark.length === nav.length && nav.length > 0
  return {
    animation: false,
    textStyle: baseTextStyle(),
    backgroundColor: 'transparent',
    grid: [
      { left: 56, right: 16, top: 24, height: '58%' },
      { left: 56, right: 16, top: '74%', height: '18%' }
    ],
    tooltip: tooltipBase(),
    legend: {
      top: 0,
      right: 8,
      itemWidth: 12,
      itemHeight: 2,
      textStyle: { color: p.text, fontSize: 12 },
      data: hasBench ? ['策略净值', '基准净值'] : ['策略净值']
    },
    xAxis: [
      {
        type: 'category',
        data: dates,
        gridIndex: 0,
        ...axisBase(),
        splitLine: { show: false },
        axisLabel: { show: false }
      },
      {
        type: 'category',
        data: dates,
        gridIndex: 1,
        ...axisBase(),
        splitLine: { show: false },
        axisLabel: { color: p.text, fontSize: 12, hideOverlap: true }
      }
    ],
    yAxis: [
      {
        type: 'value',
        gridIndex: 0,
        ...axisBase(),
        axisLabel: {
          color: p.text,
          fontSize: 12,
          formatter: (v: number) => v.toFixed(2)
        }
      },
      {
        type: 'value',
        gridIndex: 1,
        ...axisBase(),
        max: 0,
        axisLabel: {
          color: p.text,
          fontSize: 12,
          formatter: (v: number) => `${(v * 100).toFixed(0)}%`
        }
      }
    ],
    series: [
      {
        name: '策略净值',
        type: 'line',
        data: nav,
        xAxisIndex: 0,
        yAxisIndex: 0,
        showSymbol: false,
        lineStyle: { color: p.primary, width: 1.8 },
        areaStyle: { color: p.primarySoft }
      },
      ...(hasBench
        ? [
            {
              name: '基准净值',
              type: 'line',
              data: benchmark,
              xAxisIndex: 0,
              yAxisIndex: 0,
              showSymbol: false,
              lineStyle: { color: p.text, width: 1.2, type: 'dashed' as const }
            }
          ]
        : []),
      {
        name: '回撤',
        type: 'line',
        data: drawdown,
        xAxisIndex: 1,
        yAxisIndex: 1,
        showSymbol: false,
        lineStyle: { color: p.down, width: 1 },
        areaStyle: { color: p.downSoft }
      }
    ]
  }
}

/** 通用折线（滚动夏普 / 滚动波动） */
export function rollingLineOption(
  dates: string[],
  values: Array<number | null>,
  label: string,
  colorKey: 'primary' | 'warning',
  valueFormatter: (v: number) => string,
  zeroLine = false
): EChartsCoreOption {
  const p = chartColors()
  const color = colorKey === 'primary' ? p.primary : p.warning
  return {
    animation: false,
    textStyle: baseTextStyle(),
    backgroundColor: 'transparent',
    grid: { left: 52, right: 16, top: 16, bottom: 28 },
    tooltip: {
      ...tooltipBase(),
      valueFormatter: (v: unknown) =>
        v === null || v === undefined ? N_A : valueFormatter(Number(v))
    },
    xAxis: { type: 'category', data: dates, ...axisBase(), splitLine: { show: false } },
    yAxis: {
      type: 'value',
      ...axisBase(),
      axisLabel: { color: p.text, fontSize: 12, formatter: (v: number) => valueFormatter(v) }
    },
    series: [
      {
        name: label,
        type: 'line',
        data: values,
        showSymbol: false,
        connectNulls: false,
        lineStyle: { color, width: 1.5 },
        areaStyle: zeroLine ? undefined : { color: withAlpha(color, 0.12) },
        ...(zeroLine
          ? {
              markLine: {
                silent: true,
                symbol: 'none',
                lineStyle: { color: p.grid, width: 1, type: 'dashed' as const },
                data: [{ yAxis: 0 }],
                label: { show: false }
              }
            }
          : {})
      }
    ]
  }
}

const N_A = 'N/A'

/** 通用直方图（日收益 / 单笔盈亏 / 持仓天数） */
export function histogramOption(
  labels: string[],
  values: number[],
  colors: string[],
  label: string,
  mark?: { index: number; text: string }
): EChartsCoreOption {
  const p = chartColors()
  return {
    animation: false,
    textStyle: baseTextStyle(),
    backgroundColor: 'transparent',
    grid: { left: 44, right: 16, top: 16, bottom: 32 },
    tooltip: { ...tooltipBase(), trigger: 'item' },
    xAxis: {
      type: 'category',
      data: labels,
      ...axisBase(),
      splitLine: { show: false },
      axisLabel: { color: p.text, fontSize: 12, hideOverlap: true }
    },
    yAxis: { type: 'value', ...axisBase() },
    series: [
      {
        name: label,
        type: 'bar',
        barCategoryGap: '8%',
        data: values.map((v, i) => ({
          value: v,
          itemStyle: { color: colors[i] ?? p.primary, borderRadius: [2, 2, 0, 0] }
        })),
        ...(mark
          ? {
              markLine: {
                silent: true,
                symbol: 'none',
                lineStyle: { color: p.warning, width: 1, type: 'dashed' as const },
                label: { formatter: mark.text, color: p.text, fontSize: 12, position: 'end' },
                data: [{ xAxis: mark.index }]
              }
            }
          : {})
      }
    ]
  }
}

/** 收益归因瀑布：总收益 = 市场 Beta 贡献 + Alpha 残差 − 交易成本 */
export function waterfallOption(
  items: Array<{ name: string; value: number; total: boolean }>
): EChartsCoreOption {
  const p = chartColors()
  let run = 0
  const bars = items.map((it) => {
    const from = it.total ? 0 : run
    const to = it.total ? it.value : run + it.value
    if (!it.total) run = to
    return { ...it, from, to }
  })
  const labels = bars.map((b) => b.name)
  const transparent = bars.map((b) => Math.min(b.from, b.to))
  const visible = bars.map((b) => Math.abs(b.to - b.from))
  const colors = bars.map((b) => {
    if (b.total) return p.primary
    return b.value >= 0 ? p.up : p.down
  })
  return {
    animation: false,
    textStyle: baseTextStyle(),
    backgroundColor: 'transparent',
    grid: { left: 56, right: 16, top: 16, bottom: 32 },
    tooltip: {
      ...tooltipBase(),
      formatter: (params: unknown) => {
        const list = Array.isArray(params) ? params : [params]
        const item = list.find((x) => {
          const o = x as { seriesName?: string }
          return o?.seriesName === '增量'
        }) as { dataIndex?: number } | undefined
        const idx = item?.dataIndex ?? 0
        const b = bars[idx]
        return b ? `${b.name}<br/>${(b.value * 100).toFixed(2)}%` : N_A
      }
    },
    xAxis: { type: 'category', data: labels, ...axisBase(), splitLine: { show: false } },
    yAxis: {
      type: 'value',
      ...axisBase(),
      axisLabel: {
        color: p.text,
        fontSize: 12,
        formatter: (v: number) => `${(v * 100).toFixed(0)}%`
      }
    },
    series: [
      {
        name: '占位',
        type: 'bar',
        stack: 'waterfall',
        silent: true,
        itemStyle: { color: 'transparent' },
        data: transparent
      },
      {
        name: '增量',
        type: 'bar',
        stack: 'waterfall',
        barCategoryGap: '40%',
        data: visible.map((v, i) => ({ value: v, itemStyle: { color: colors[i] } })),
        label: {
          show: true,
          position: 'top',
          color: p.text,
          fontSize: 12,
          formatter: (params: { dataIndex: number }) =>
            `${(bars[params.dataIndex]?.value * 100).toFixed(2)}%`
        }
      }
    ]
  }
}
