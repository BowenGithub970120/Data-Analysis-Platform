/**
 * useArgentinaLiveCattleCharts 拆分模块 — MAG RUCA 各品类日均价
 *
 * 支持两种视图：'grouped'（大类聚合，默认） / 'detail'（子品类明细）。
 */
import { computed } from 'vue'
import type { ArgentinaDashboardData } from '@/utils/cattle-global/argentina-data'
import { buildMultiLineChart } from '@/utils/cattle-global/echarts-builder'
import { RUCA_PREFIXES, type ArgentinaChartControls } from './series-selection'

export function useArgentinaMagRucaCharts(
  data: () => ArgentinaDashboardData,
  controls: ArgentinaChartControls
) {
  // 大类聚合视图：同一大类下的多个子品类按日期取均价，合并为一条折线
  const magRucaGroupedOption = computed(() => {
    const d = data()
    if (!d || !d.magPreciosRucaRows.length) return null

    const aggMap = new Map<string, Map<string, { sum: number; count: number }>>()
    for (const { prefix } of RUCA_PREFIXES) {
      aggMap.set(prefix, new Map())
    }
    for (const r of d.magPreciosRucaRows) {
      const rawCat = String(r.categoria || r.categoría || '')
      const fecha = String(r.fecha || '')
      const val = Number(r.precios_promedio)
      if (!rawCat || !fecha || isNaN(val)) continue
      const upperCat = rawCat.trim().toUpperCase()
      const match = RUCA_PREFIXES.find((p) => upperCat.startsWith(p.prefix))
      if (!match) continue
      const dateMap = aggMap.get(match.prefix)!
      const prev = dateMap.get(fecha)
      if (prev) {
        prev.sum += val
        prev.count += 1
      } else {
        dateMap.set(fecha, { sum: val, count: 1 })
      }
    }

    const series = RUCA_PREFIXES.map(({ label, prefix }) => {
      const dateMap = aggMap.get(prefix)!
      const data = Array.from(dateMap.entries())
        .map(([date, { sum, count }]) => ({
          date,
          value: count > 0 ? sum / count : NaN
        }))
        .filter((p) => !isNaN(p.value))
        .sort((a, b) => a.date.localeCompare(b.date))
      return { name: label, data, unit: '' }
    }).filter((s) => s.data.length > 0)

    if (!series.length) return null
    return buildMultiLineChart(series, 'RUCA 各品类日均价（大类）', {
      frequency: '日度',
      source: 'MAG',
      unit: 'ARS/kg'
    })
  })

  // 子品类明细视图：按原始 categoria 展示每条折线，名字带大类前缀便于识别
  const magRucaDetailOption = computed(() => {
    const d = data()
    if (!d || !d.magPreciosRucaRows.length) return null

    const categorySeries = new Map<string, Map<string, { sum: number; count: number }>>()
    for (const r of d.magPreciosRucaRows) {
      const rawCat = String(r.categoria || r.categoría || '')
      const fecha = String(r.fecha || '')
      const val = Number(r.precios_promedio)
      if (!rawCat || !fecha || isNaN(val)) continue
      const upperCat = rawCat.trim().toUpperCase()
      const match = RUCA_PREFIXES.find((p) => upperCat.startsWith(p.prefix))
      if (!match) continue
      const displayName = match.label + ' · ' + rawCat.slice(match.prefix.length).trim()
      if (!categorySeries.has(displayName)) {
        categorySeries.set(displayName, new Map())
      }
      const dateMap = categorySeries.get(displayName)!
      const prev = dateMap.get(fecha)
      if (prev) {
        prev.sum += val
        prev.count += 1
      } else {
        dateMap.set(fecha, { sum: val, count: 1 })
      }
    }

    const series = Array.from(categorySeries.entries())
      .map(([name, dateMap]) => {
        const data = Array.from(dateMap.entries())
          .map(([date, { sum, count }]) => ({
            date,
            value: count > 0 ? sum / count : NaN
          }))
          .filter((p) => !isNaN(p.value))
          .sort((a, b) => a.date.localeCompare(b.date))
        return { name, data, unit: '' }
      })
      .filter((s) => s.data.length > 0)
      .sort((a, b) => a.name.localeCompare(b.name))

    if (!series.length) return null
    return buildMultiLineChart(series, 'RUCA 各品类日均价（子品类明细）', {
      frequency: '日度',
      source: 'MAG',
      unit: 'ARS/kg'
    })
  })

  const magRucaOption = computed(() => {
    return controls.rucaViewMode.value === 'grouped'
      ? magRucaGroupedOption.value
      : magRucaDetailOption.value
  })

  return { magRucaOption }
}
