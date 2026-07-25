// @ts-nocheck — FIXME: 移除 @ts-nocheck，修复类型错误（审计报告 #9）
/**
 * 汇易网图表 computed（堆积面积图 + Top N + 其他）
 */
import { computed, type Ref } from 'vue'
import type { EChartsCoreOption } from 'echarts'
import { CHART_COLORS } from './chartColors'
import {
  createBaseOption,
  getEmptyChartOption,
  extractAllSeries,
  getUnifiedDates,
  alignToDates,
  type ImportTimeSeries,
  type SheetData
} from './chartOptions'

export function useHuiyiChart(
  chartDataSheets: Ref<Record<string, SheetData>>,
  huiyiDimension: Ref<'province' | 'country'>,
  huiyiShowAll: Ref<boolean>,
  huiyiTopN: Ref<number>
) {
  // ---- 图5：汇易网进口走势（堆积面积图，排除合计；支持 Top N + 其他 / 完整明细）----
  const huiyiDualAxisOption = computed<EChartsCoreOption>(() => {
    const dim = huiyiDimension.value
    const dataKey = dim === 'country' ? 'huiyi-country' : 'huiyi-province'
    const sheet = chartDataSheets.value[dataKey]
    if (!sheet) return getEmptyChartOption('牛肉进口数据')
    const all = extractAllSeries(sheet.pivotRows).filter((s) => s.name !== '合计')
    if (!all.length) return getEmptyChartOption('牛肉进口数据')

    const dates = getUnifiedDates(all)
    const isProvince = dim === 'province'
    const titleSuffix = isProvince ? '按省份' : '按产地'

    const totals = all.map((s) => {
      let sum = 0
      for (const v of s.values) {
        if (v != null && !isNaN(Number(v))) sum += Number(v)
      }
      return { name: s.name, sum }
    })
    const sortedDesc = [...totals].sort((a, b) => b.sum - a.sum)
    const n = Math.max(1, Math.min(huiyiTopN.value, sortedDesc.length))
    const topNames = new Set(sortedDesc.slice(0, n).map((t) => t.name))
    const othersNames = sortedDesc.slice(n).map((t) => t.name)

    const finalSeriesNames: string[] = []
    const isTopMode = !huiyiShowAll.value
    if (isTopMode) {
      sortedDesc.slice(0, n).forEach((t) => finalSeriesNames.push(t.name))
      if (othersNames.length) finalSeriesNames.push('其他')
    } else {
      sortedDesc.forEach((t) => finalSeriesNames.push(t.name))
    }

    const seriesByName = new Map(all.map((s) => [s.name, s]))
    const seriesConfigs = finalSeriesNames.map((name, i) => {
      if (name === '其他') {
        const othersSeries = othersNames
          .map((nm) => seriesByName.get(nm))
          .filter(Boolean) as ImportTimeSeries[]
        const aligned = othersSeries.map((s) => alignToDates(s, dates))
        const data = dates.map((_, di) => {
          let sum = 0
          let hasAny = false
          for (const ad of aligned) {
            if (ad[di] != null) {
              sum += ad[di]!
              hasAny = true
            }
          }
          return hasAny ? Math.round(sum * 100) / 100 : null
        })
        return {
          name: '其他',
          data,
          color: '#B4B4B4',
          stack: 'total',
          areaStyle: true
        }
      }
      const s = seriesByName.get(name)!
      return {
        name,
        data: alignToDates(s, dates),
        color: CHART_COLORS[i % CHART_COLORS.length],
        stack: 'total',
        areaStyle: true
      }
    })

    const subTitle = isTopMode
      ? `数据源：汇易网 | ${titleSuffix} | 更新频率：月度 | Top ${n} 明细 + 其他（${othersNames.length} 项）`
      : `数据源：汇易网 | ${titleSuffix} | 更新频率：月度 | 完整明细（${sortedDesc.length} 项）`

    return createBaseOption(`牛肉进口数据（${titleSuffix}）`, dates, seriesConfigs as any, {
      subtitle: subTitle
    })
  })

  /** 当前 Top N 模式下「其他」分组包含的明细项名称（按累计值降序） */
  const huiyiOtherNames = computed<string[]>(() => {
    const dim = huiyiDimension.value
    const dataKey = dim === 'country' ? 'huiyi-country' : 'huiyi-province'
    const sheet = chartDataSheets.value[dataKey]
    if (!sheet) return []
    const all = extractAllSeries(sheet.pivotRows).filter((s) => s.name !== '合计')
    if (!all.length) return []

    const totals = all.map((s) => {
      let sum = 0
      for (const v of s.values) {
        if (v != null && !isNaN(Number(v))) sum += Number(v)
      }
      return { name: s.name, sum }
    })
    const sortedDesc = [...totals].sort((a, b) => b.sum - a.sum)
    const n = Math.max(1, Math.min(huiyiTopN.value, sortedDesc.length))
    return sortedDesc.slice(n).map((t) => t.name)
  })

  /**
   * 返回指定月份下，「其他」分组包含的明细项（按值降序）
   */
  function getHuiyiOtherBreakdown(date: string): Array<{ name: string; value: number }> {
    const dim = huiyiDimension.value
    const dataKey = dim === 'country' ? 'huiyi-country' : 'huiyi-province'
    const sheet = chartDataSheets.value[dataKey]
    if (!sheet) return []
    const all = extractAllSeries(sheet.pivotRows).filter((s) => s.name !== '合计')
    if (!all.length) return []

    const totals = all.map((s) => {
      let sum = 0
      for (const v of s.values) {
        if (v != null && !isNaN(Number(v))) sum += Number(v)
      }
      return { name: s.name, sum }
    })
    const sortedDesc = [...totals].sort((a, b) => b.sum - a.sum)
    const n = Math.max(1, Math.min(huiyiTopN.value, sortedDesc.length))
    const othersNames = sortedDesc.slice(n).map((t) => t.name)
    const seriesByName = new Map(all.map((s) => [s.name, s]))

    const result: Array<{ name: string; value: number }> = []
    for (const nm of othersNames) {
      const s = seriesByName.get(nm)
      if (!s) continue
      const idx = s.dates.findIndex((d) => d === date)
      if (idx < 0) continue
      const v = s.values[idx]
      if (v == null || isNaN(Number(v))) continue
      result.push({ name: nm, value: Math.round(Number(v) * 100) / 100 })
    }
    return result.sort((a, b) => b.value - a.value)
  }

  return { huiyiDualAxisOption, huiyiOtherNames, getHuiyiOtherBreakdown }
}
