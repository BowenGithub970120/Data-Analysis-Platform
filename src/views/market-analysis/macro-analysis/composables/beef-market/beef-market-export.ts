/**
 * useBeefMarketAnalysis 拆分模块 — 数据导出（CSV）
 *
 * 遍历所有图表分组，把每个 factorName 的时间序列对齐到统一日期轴后落盘。
 */
import type { Ref } from 'vue'
import dayjs from 'dayjs'
import { CHART_GROUPS } from './chart-groups'
import type { MacroTimeSeries } from './types'

export function createBeefMarketExporter(
  dates: Ref<string[]> | { value: string[] },
  allData: Ref<Record<string, MacroTimeSeries>>
) {
  function exportToExcel() {
    const allDates = dates.value
    if (allDates.length === 0) return

    // 收集所有图表的数据
    const headers = ['日期']
    const dataMap = new Map<string, Record<string, string | number>>()

    // 初始化行
    for (const d of allDates) {
      dataMap.set(d, { 日期: d })
    }

    // 遍历所有图表分组
    for (const group of CHART_GROUPS) {
      const names = group.subGroups
        ? group.subGroups.flatMap((sg) => sg.factorNames)
        : group.factorNames

      for (const name of names) {
        headers.push(name)
        const series = allData.value[name]
        if (!series) {
          for (const d of allDates) {
            dataMap.get(d)![name] = ''
          }
          continue
        }
        const valueMap = new Map<string, number | null>()
        series.dates.forEach((d, i) => {
          valueMap.set(d?.substring(0, 10), series.values[i])
        })
        for (const d of allDates) {
          const key = d?.substring(0, 10)
          const v = valueMap.get(key)
          dataMap.get(d)![name] = v != null ? v : ''
        }
      }
    }

    const rows = Array.from(dataMap.values())
    const csvContent = [
      headers.join(','),
      ...rows.map((row) => headers.map((h) => row[h] ?? '').join(','))
    ].join('\n')

    const BOM = String.fromCharCode(0xfeff)
    const blob = new Blob([BOM + csvContent], { type: 'text/csv;charset=utf-8' })
    const url = URL.createObjectURL(blob)
    const link = document.createElement('a')
    link.href = url
    link.download = `牛肉市场宏观分析_${dayjs().format('YYYYMMDD_HHmmss')}.csv`
    link.click()
    URL.revokeObjectURL(url)
  }

  return { exportToExcel }
}
