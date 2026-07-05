// @ts-nocheck
/**
 * 牛肉进口数据导出（CSV）
 */
import { type SheetData } from './types'
import {
  extractAllSeries,
  getUnifiedDates,
  type ImportTimeSeries
} from './chartOptions'
import dayjs from 'dayjs'

export function exportToExcel(chartDataSheets: Record<string, SheetData>) {
  const exportData: Map<string, Record<string, string | number>> = new Map()

  for (const [dataKey, sheet] of Object.entries(chartDataSheets)) {
    const seriesList = extractAllSeries(sheet.pivotRows)
    const dates = getUnifiedDates(seriesList)

    for (const d of dates) {
      if (!exportData.has(d)) exportData.set(d, { 日期: d })
    }

    for (const s of seriesList) {
      const colName = `[${dataKey}] ${s.name}`
      const valueMap = new Map<string, number | null>()
      s.dates.forEach((d, i) => valueMap.set(d, s.values[i] ?? null))
      for (const d of dates) {
        exportData.get(d)![colName] = valueMap.get(d) ?? ''
      }
    }
  }

  const rows = Array.from(exportData.values())
  if (!rows.length) return

  const headerSet = new Set<string>()
  rows.forEach((r) => Object.keys(r).forEach((k) => headerSet.add(k)))
  const headers = Array.from(headerSet)
  headers.sort((a, b) => {
    if (a === '日期') return -1
    if (b === '日期') return 1
    return a.localeCompare(b)
  })

  const csvContent = [
    headers.join(','),
    ...rows.map((row) => headers.map((h) => row[h] ?? '').join(','))
  ].join('\n')

  const BOM = '\uFEFF'
  const blob = new Blob([BOM + csvContent], { type: 'text/csv;charset=utf-8' })
  const url = URL.createObjectURL(blob)
  const link = document.createElement('a')
  link.href = url
  link.download = `牛肉进口数据分析_${dayjs().format('YYYYMMDD_HHmmss')}.csv`
  link.click()
  URL.revokeObjectURL(url)
}
