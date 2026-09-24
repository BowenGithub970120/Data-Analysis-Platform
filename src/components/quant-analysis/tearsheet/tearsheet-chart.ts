/**
 * tearsheet-chart — Tear Sheet 图表 option 归一化
 *
 * 从 QuantTearSheetPanel 抽出：后端下发的 ECharts option 只保证图元，
 * 缺少 tooltip / grid / legend / dataZoom 等通用配置，且 scatter 数据点可能带完整时间戳。
 * 此文件负责补齐默认值并规整数据，供 TearSheetChartBlock 使用。
 */

/** 补齐 tooltip/grid/legend/dataZoom 默认值，并规整 scatter 数据点 */
export function normalizeChartOption(option: unknown): Record<string, unknown> {
  if (!option || typeof option !== 'object') return option as unknown as Record<string, unknown>

  // structuredClone 无法序列化函数（如 ECharts formatter），直接用 JSON clone

  let normalized: Record<string, unknown>
  try {
    normalized = JSON.parse(JSON.stringify(option))
  } catch (error: unknown) {
    console.error('[QuantTearSheetPanel->normalizeChartOption] error:', error)
    console.warn('[TearSheet] normalizeChartOption: JSON serialize failed, using original option')
    return option as unknown as Record<string, unknown>
  }
  const hasSeries = Array.isArray(normalized.series) && normalized.series.length > 0

  normalized.tooltip ??= { trigger: 'axis' }
  normalized.grid ??= { left: '8%', right: '4%', top: 32, bottom: 56, containLabel: true }

  if (normalized.legend === undefined && hasSeries) {
    normalized.legend = { top: 0 }
  }

  const xAxisList = Array.isArray(normalized.xAxis)
    ? normalized.xAxis
    : normalized.xAxis
      ? [normalized.xAxis]
      : []

  if (xAxisList.length > 0) {
    normalized.dataZoom = (normalized.dataZoom as unknown[] | undefined)?.length
      ? normalized.dataZoom
      : [
          {
            type: 'inside',
            xAxisIndex: xAxisList.map((_: unknown, index: number) => index),
            start: 0,
            end: 100
          },
          {
            type: 'slider',
            xAxisIndex: xAxisList.map((_: unknown, index: number) => index),
            bottom: 10,
            height: 18,
            start: 0,
            end: 100
          }
        ]
  }

  if (Array.isArray(normalized.series)) {
    normalized.series = (normalized.series as Array<Record<string, unknown>>).map((series) => {
      if (series?.type === 'scatter' && Array.isArray(series.data)) {
        series.data = (series.data as unknown[])
          .map((point) => {
            if (!Array.isArray(point) || point.length < 2) return point
            const dateValue = String(point[0])
            if (point[1] == null) {
              return null
            }
            return [dateValue.slice(0, 10), point[1]]
          })
          .filter(Boolean)
      }
      return series
    })
  }

  return normalized
}
