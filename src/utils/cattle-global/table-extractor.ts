/**
 * 表格数据提取器
 * ================
 * 从 ECharts option 或原始输入中反向提取表格数据。
 * 供 ChartTableCard 的表格视图使用。
 *
 * 提供两种提取方式：
 * 1. extractFromInput — 直接从原始输入提取（性能更好，推荐）
 * 2. extractFromOption — 从 buildEChartsOption 的输出中反向提取
 */

import type { EChartsCoreOption } from 'echarts/core'
import type { EChartsBuilderInput } from './echarts-builder'
import { extractTableData as extractFromBuilder } from './echarts-builder'

// ── 类型定义 ────────────────────────────────────────────────────────────────────

/** 表格数据 */
export interface TableData {
  /** 列名列表 */
  columns: string[]
  /** 数据行（二维数组） */
  rows: any[][]
}

// ── 导出函数 ────────────────────────────────────────────────────────────────────

/**
 * 从 EChartsBuilderInput 直接提取表格数据（推荐方式）
 * 性能更好，不需要先生成 ECharts option 再反向解析。
 *
 * @param input - 构造器输入（与 buildEChartsOption 相同）
 * @returns 表格数据
 */
export function extractFromInput(input: EChartsBuilderInput): TableData {
  return extractFromBuilder(input)
}

/**
 * 从 EChartsCoreOption 反向提取表格数据
 * 适用于已有 ECharts option 对象的场景。
 *
 * 解析逻辑：
 * - columns: 从 option.series[].name 和 xAxis 推断
 * - rows: 从 option.xAxis.data（X 轴）和 option.series[].data（Y 轴）提取
 *
 * @param option - ECharts option 对象
 * @returns 表格数据
 */
export function extractFromOption(option: EChartsCoreOption): TableData {
  if (!option) {
    return { columns: [], rows: [] }
  }

  // 提取 X 轴数据
  const xAxis = (option as any).xAxis
  const xAxisData: any[] = Array.isArray(xAxis?.data) ? xAxis.data : []

  // 提取系列数据
  const seriesArr = (option as any).series
  if (!Array.isArray(seriesArr) || seriesArr.length === 0) {
    return { columns: [], rows: [] }
  }

  // 推断时间列名（从 X 轴类型或 title 推断）
  const timeColName = (option as any).xAxis?.name || 'Date'

  // 构建列名: [时间列, ...系列名]
  const columns: string[] = [timeColName]
  const seriesNames: string[] = []

  for (const s of seriesArr) {
    const name = s.name || `Series ${seriesNames.length + 1}`
    seriesNames.push(name)
    columns.push(name)
  }

  // 构建行数据
  const rows: any[][] = []

  for (let rowIdx = 0; rowIdx < xAxisData.length; rowIdx++) {
    const row: any[] = [xAxisData[rowIdx]]

    for (const s of seriesArr) {
      const seriesData = s.data
      if (Array.isArray(seriesData) && rowIdx < seriesData.length) {
        const value = seriesData[rowIdx]
        // ECharts series.data 可能是 number, string, null, 或 { value: ... }
        if (
          value !== null &&
          value !== undefined &&
          typeof value === 'object' &&
          'value' in value
        ) {
          row.push(value.value)
        } else {
          row.push(value)
        }
      } else {
        row.push(null)
      }
    }

    rows.push(row)
  }

  return { columns, rows }
}
