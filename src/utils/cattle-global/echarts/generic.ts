/**
 * ECharts 通用图表构造器
 * ========================
 * buildEChartsOption / buildMiniChartOption / extractTableData
 * 从 SchemaAnalysis + 二维数据行构建标准 ECharts 配置。
 */

import type { EChartsCoreOption } from 'echarts/core'
import type { SchemaAnalysis, ColumnDef } from '../schema-analyzer'
import {
  PALETTE,
  DEFAULT_GRID,
  MINI_GRID,
  injectEmphasis,
  formatSeriesName,
  extractColumnData,
  sortByTime
} from './common'

/** ECharts 构造器输入 */
export interface EChartsBuilderInput {
  analysis: SchemaAnalysis
  // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
  rows: any[][]
  columns: ColumnDef[]
  title?: string
  chartType?: 'line' | 'bar'
}

export function buildEChartsOption(input: EChartsBuilderInput): EChartsCoreOption {
  const { analysis, rows, columns, title, chartType = 'line' } = input

  if (!analysis.timeColumn || !rows || rows.length === 0) {
    return {
      title: title ? { text: title, left: 'center' } : undefined,
      xAxis: { type: 'category', data: [] },
      yAxis: { type: 'value' },
      series: []
    }
  }

  const timeColIndex = columns.findIndex((col) => col.name === analysis.timeColumn)
  if (timeColIndex === -1) {
    return {
      title: title ? { text: title, left: 'center' } : undefined,
      xAxis: { type: 'category', data: [] },
      yAxis: { type: 'value' },
      series: []
    }
  }

  const timeData = extractColumnData(rows, timeColIndex)
  const sortedIndices = sortByTime(timeData)

  const xAxisData: string[] = sortedIndices.map((ri) => {
    const val = rows[ri][timeColIndex]
    return val !== null && val !== undefined ? String(val) : ''
  })

  const series: EChartsCoreOption['series'] = analysis.numericColumns.map(
    (numColName, seriesIndex) => {
      const numColIndex = columns.findIndex((col) => col.name === numColName)
      if (numColIndex === -1) {
        return {
          name: formatSeriesName(numColName),
          type: chartType,
          data: [] as (number | null)[]
        }
      }

      const data: (number | null)[] = sortedIndices.map((ri) => {
        const val = rows[ri][numColIndex]
        if (val === null || val === undefined) return null
        const num = Number(val)
        return isNaN(num) ? null : num
      })

      return {
        name: formatSeriesName(numColName),
        type: chartType,
        data,
        itemStyle: { color: PALETTE[seriesIndex % PALETTE.length] },
        lineStyle:
          chartType === 'line' ? { color: PALETTE[seriesIndex % PALETTE.length] } : undefined
      }
    }
  )

  return {
    title: title ? { text: title, left: 'center' } : undefined,
    tooltip: { trigger: 'axis' },
    legend: { show: analysis.numericColumns.length > 1, bottom: 0 },
    grid: { ...DEFAULT_GRID },
    xAxis: {
      type: 'time',
      data: xAxisData,
      axisLabel: { rotate: xAxisData.length > 20 ? 45 : 0 }
    },
    yAxis: { type: 'value' },
    // eslint-disable-next-line @typescript-eslint/no-explicit-any -- API 数据行（schema 未知，raw 行边界）
    series: injectEmphasis(series as any[])
  }
}

export function buildMiniChartOption(input: EChartsBuilderInput): EChartsCoreOption {
  const { analysis, rows, columns, chartType = 'line' } = input

  if (!analysis.timeColumn || !rows || rows.length === 0) {
    return {
      xAxis: { type: 'category', data: [], show: false },
      yAxis: { type: 'value', show: false },
      series: []
    }
  }

  const timeColIndex = columns.findIndex((col) => col.name === analysis.timeColumn)
  if (timeColIndex === -1) {
    return {
      xAxis: { type: 'category', data: [], show: false },
      yAxis: { type: 'value', show: false },
      series: []
    }
  }

  const timeData = extractColumnData(rows, timeColIndex)
  const sortedIndices = sortByTime(timeData)

  const xAxisData: string[] = sortedIndices.map((ri) => {
    const val = rows[ri][timeColIndex]
    return val !== null && val !== undefined ? String(val) : ''
  })

  const singleColor = PALETTE[0]

  const series: EChartsCoreOption['series'] = analysis.numericColumns.map((numColName) => {
    const numColIndex = columns.findIndex((col) => col.name === numColName)
    if (numColIndex === -1) {
      return { type: chartType, data: [] as (number | null)[] }
    }

    const data: (number | null)[] = sortedIndices.map((ri) => {
      const val = rows[ri][numColIndex]
      if (val === null || val === undefined) return null
      const num = Number(val)
      return isNaN(num) ? null : num
    })

    return {
      type: chartType,
      data,
      itemStyle: { color: singleColor },
      lineStyle: chartType === 'line' ? { color: singleColor } : undefined,
      symbol: 'none'
    }
  })

  return {
    tooltip: { trigger: 'axis', confine: true },
    legend: { show: false },
    grid: { ...MINI_GRID },
    xAxis: {
      type: 'time',
      data: xAxisData,
      show: true,
      axisLabel: { show: false },
      axisTick: { show: false },
      splitLine: { show: false }
    },
    yAxis: {
      type: 'value',
      show: true,
      axisLabel: { show: false },
      axisTick: { show: false },
      splitLine: { show: false }
    },
    // eslint-disable-next-line @typescript-eslint/no-explicit-any -- API 数据行（schema 未知，raw 行边界）
    series: injectEmphasis(series as any[])
  }
}

// eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
export function extractTableData(input: EChartsBuilderInput): { columns: string[]; rows: any[][] } {
  const { analysis, rows, columns } = input

  if (!analysis.timeColumn || !rows || rows.length === 0) {
    return { columns: [], rows: [] }
  }

  const timeColIndex = columns.findIndex((col) => col.name === analysis.timeColumn)
  if (timeColIndex === -1) {
    return { columns: [], rows: [] }
  }

  const tableColumns = [analysis.timeColumn, ...analysis.numericColumns]
  const outputColIndices = tableColumns.map((colName) =>
    columns.findIndex((col) => col.name === colName)
  )

  const timeData = extractColumnData(rows, timeColIndex)
  const sortedIndices = sortByTime(timeData)

  // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
  const tableRows: any[][] = sortedIndices.map((ri) =>
    outputColIndices.map((ci) => (ci !== -1 ? rows[ri][ci] : null))
  )

  return { columns: tableColumns, rows: tableRows }
}
