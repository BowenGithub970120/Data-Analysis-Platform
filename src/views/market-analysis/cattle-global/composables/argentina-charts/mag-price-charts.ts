/**
 * useArgentinaLiveCattleCharts 拆分模块 — MAG 逐笔 / 租赁 / 细分价格图表
 *
 * 覆盖：MAG-6 逐笔加权均价与成交量、MAG-7 牧场租赁指数、
 *       MAG-8 小阉牛 401 日均价、MAG-9 品类×品种×体重段日度汇总。
 */
import { computed } from 'vue'
import type { ArgentinaDashboardData } from '@/utils/cattle-global/argentina-data'
import {
  buildWeightedDailyAvgSeries,
  buildDailyVolumeSeries
} from '@/utils/cattle-global/argentina-data'
import { buildResumenSeries } from '@/utils/cattle-global/argentina-resumen'
import { MAG_CATEGORIA_LABELS } from '@/utils/cattle-global/argentina-labels'
import {
  buildMultiLineChart,
  buildStackedLineChart,
  buildSimpleLineChart
} from '@/utils/cattle-global/echarts-builder'

export function useArgentinaMagPriceCharts(data: () => ArgentinaDashboardData) {
  // ── MAG-6: mag_analitico_precios 加权均价 ──
  const magAnaliticoPriceOption = computed(() => {
    const d = data()
    if (!d || !d.magAnaliticoPreciosRows.length) return null
    const series = buildWeightedDailyAvgSeries(d.magAnaliticoPreciosRows, MAG_CATEGORIA_LABELS)
    if (!series.length) return null
    return buildMultiLineChart(series, '逐笔加权均价', {
      frequency: '日度',
      source: 'MAG',
      unit: 'ARS/kg'
    })
  })

  // ── MAG-6: mag_analitico_precios 成交量 ──
  const magAnaliticoVolumeOption = computed(() => {
    const d = data()
    if (!d || !d.magAnaliticoPreciosRows.length) return null
    const series = buildDailyVolumeSeries(d.magAnaliticoPreciosRows, MAG_CATEGORIA_LABELS)
    if (!series.length) return null
    return buildStackedLineChart(series, '逐笔日成交量', {
      frequency: '日度',
      source: 'MAG',
      unit: '头'
    })
  })

  // ── MAG-7: mag_arrendamientos 牧场租赁指数 ──
  const magArrendamientosOption = computed(() => {
    const d = data()
    if (!d) return null
    const ad = d.magArrendamientosData
    const allKeys = Object.keys(ad).filter(
      (k) =>
        k !== 'fecha' && !k.startsWith('id') && !k.startsWith('row_') && !k.startsWith('crawled')
    )
    if (!allKeys.length) return null

    // 取租赁指数列（índice_arrendamiento），而非字母序第一个列（cab_ingresadas）
    const valKey =
      allKeys.find((k) => k === 'indice_arrendamiento' || k.includes('arrendamiento')) ||
      allKeys[allKeys.length - 1]
    const timeArr = (ad['fecha'] as unknown as string[]) || []
    const valArr = ad[valKey] as number[] | undefined
    if (!timeArr.length || !valArr) return null

    const points = timeArr
      .map((t, i) => ({ date: t, value: valArr[i] }))
      .filter((p) => !isNaN(p.value))
    if (!points.length) return null

    return buildSimpleLineChart(points, '牧场租赁指数', {
      frequency: '日度',
      source: 'MAG',
      unit: '指数'
    })
  })

  // ── MAG-8: mag_novillitos_401 小阉牛日均价 ──
  const magNovillitos401Option = computed(() => {
    const d = data()
    if (!d) return null
    const nd = d.magNovillitos401Data
    const allKeys = Object.keys(nd).filter(
      (k) =>
        k !== 'fecha' && !k.startsWith('id') && !k.startsWith('row_') && !k.startsWith('crawled')
    )
    if (!allKeys.length) return null

    // 取均价列：列名是 p_r_e_c_i_o_s_p_r_e_c_i_o_s_prom（带下划线变体），匹配包含 'prom' 的列
    const valKey = allKeys.find((k) => k.includes('prom')) || allKeys[0]
    const timeArr = (nd['fecha'] as unknown as string[]) || []
    const valArr = nd[valKey] as number[] | undefined
    if (!timeArr.length || !valArr) return null

    const points = timeArr
      .map((t, i) => ({ date: t, value: valArr[i] }))
      .filter((p) => !isNaN(p.value))
    if (!points.length) return null

    return buildSimpleLineChart(points, '小阉牛(401-420kg)日均价', {
      frequency: '日度',
      source: 'MAG',
      unit: 'ARS/kg'
    })
  })

  // ── MAG-9: mag_resumen_precios 品类×品种×体重段 日度多线图 ──
  const resumenPreciosOption = computed(() => {
    // 孤儿数据接回：改用 magResumenPreciosRows（表 mag_resumen_precios），
    // 不再读 magCategoriaRows（那是另一张卡片 magCategoriaOption 的数据源，保持不变）。
    const rows = data()?.magResumenPreciosRows
    if (!rows?.length) return null

    const series = buildResumenSeries(rows)
    if (series.length === 0) return null
    return buildMultiLineChart(series, '日度品类价格汇总（品类×品种×体重段）', {
      frequency: '日度',
      source: 'MAG',
      unit: 'ARS/kg'
    })
  })

  return {
    magAnaliticoPriceOption,
    magAnaliticoVolumeOption,
    magArrendamientosOption,
    magNovillitos401Option,
    resumenPreciosOption
  }
}
