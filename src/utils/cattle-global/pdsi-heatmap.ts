/**
 * pdsi-heatmap.ts — PDSI 州×月均值热力图公共配置
 *
 * 从已删除的 GlobalClimateSection.vue 的 pdsiHeatmapOption 逻辑抽取，
 * 供 PasturePdsiSection / UsaPdsiSection 复用（消除三处重复实现）。
 *
 * 逻辑与原版完全一致：
 *   - 按州字母排序、固定 12 个月份
 *   - 州×月均值矩阵（同州同月多年度数据取均值）
 *   - tooltip 严重度分级（PDSI ≤-4 极端干旱 … ≥+4 极端湿润）
 *   - visualMap 9 级色阶（干旱 → 湿润，min:-6 ~ max:6）
 */

import type { EChartsCoreOption } from 'echarts/core'

/** 热力图数据点：某州某月的 PDSI 值（可含多年度，函数内部按月取均值） */
export interface PdsiHeatmapPoint {
  /** 州代码（如 'TX'） */
  state: string
  /** 月份 1-12 */
  month: number
  /** PDSI 指数值 */
  value: number
}

/** 12 个月份轴标签 */
export const PDSI_MONTH_LABELS: string[] = [
  '1月',
  '2月',
  '3月',
  '4月',
  '5月',
  '6月',
  '7月',
  '8月',
  '9月',
  '10月',
  '11月',
  '12月'
]

/** PDSI 热力图 9 级色阶（自左向右：极端干旱 → 极端湿润） */
export const PDSI_HEATMAP_COLORS: string[] = [
  '#8b0000',
  '#d73027',
  '#fc8d59',
  '#fee08b',
  '#ffffbf',
  '#d9ef8b',
  '#91cf60',
  '#1a9850',
  '#006837'
]

/**
 * 构建 PDSI 州×月均值热力图 ECharts option。
 *
 * @param points 州×月×年 PDSI 数据点（month 取值 1-12）
 * @returns ECharts option；无数据时返回 null
 */
export function buildPdsiHeatmapOption(points: PdsiHeatmapPoint[]): EChartsCoreOption | null {
  if (!points || points.length === 0) return null

  const states = Array.from(new Set(points.map((p) => p.state))).sort()
  const months = Array.from({ length: 12 }, (_, i) => i + 1)

  // 州×月均值矩阵：同州同月多年度数据取平均，缺失月份填 0
  const matrix: number[][] = []
  for (const state of states) {
    const row: number[] = []
    for (const month of months) {
      const vals = points.filter((p) => p.state === state && p.month === month).map((p) => p.value)
      row.push(vals.length === 0 ? 0 : vals.reduce((a, b) => a + b, 0) / vals.length)
    }
    matrix.push(row)
  }

  // 生成 series 数据：ECharts heatmap 数据格式为 [xIndex, yIndex, value]
  const heatmapData: number[][] = []
  for (let si = 0; si < states.length; si++) {
    for (let mi = 0; mi < months.length; mi++) {
      heatmapData.push([mi, si, matrix[si][mi]])
    }
  }

  return {
    tooltip: {
      position: 'top',
      // eslint-disable-next-line @typescript-eslint/no-explicit-any -- echarts formatter/option 宽松类型（图表配置边界）
      formatter: (params: any) => {
        const data = params.data
        if (!data || data.length < 3) return ''
        // series data 为 [monthIdx, stateIdx, value]（x 轴=12 个月、y 轴=州）
        const monthIdx = data[0]
        const stateIdx = data[1]
        const value = data[2]
        const stateName = states[stateIdx]
        const monthName = PDSI_MONTH_LABELS[monthIdx]
        const severity =
          value <= -4
            ? '极端干旱'
            : value <= -3
              ? '严重干旱'
              : value <= -2
                ? '中度干旱'
                : value <= -1
                  ? '轻微干旱'
                  : value >= 4
                    ? '极端湿润'
                    : value >= 3
                      ? '严重湿润'
                      : value >= 2
                        ? '中度湿润'
                        : value >= 1
                          ? '轻微湿润'
                          : '正常'
        return `${stateName} · ${monthName}<br/>PDSI: ${value.toFixed(2)} (${severity})`
      }
    },
    grid: { left: 80, right: 20, top: 10, bottom: 40 },
    xAxis: {
      type: 'category',
      data: PDSI_MONTH_LABELS,
      axisLabel: { fontSize: 11 },
      splitArea: { show: true }
    },
    yAxis: {
      type: 'category',
      data: states,
      axisLabel: { fontSize: 11 },
      splitArea: { show: true }
    },
    visualMap: {
      min: -6,
      max: 6,
      calculable: true,
      orient: 'horizontal',
      left: 'center',
      bottom: 0,
      inRange: {
        color: PDSI_HEATMAP_COLORS
      },
      text: ['湿润', '干旱'],
      textStyle: { fontSize: 11 }
    },
    series: [
      {
        type: 'heatmap',
        data: heatmapData,
        label: { show: false },
        emphasis: {
          itemStyle: { shadowBlur: 10, shadowColor: 'rgba(0, 0, 0, 0.5)' }
        }
      }
    ]
  } as EChartsCoreOption
}
