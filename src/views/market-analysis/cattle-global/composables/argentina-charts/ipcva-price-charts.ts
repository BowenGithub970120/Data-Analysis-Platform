/**
 * useArgentinaLiveCattleCharts 拆分模块 — IPCVA / MAGyP 价格类图表
 *
 * 覆盖：C1 公牛价双轴、B8b 分品类活牛价、B8c 犊牛与轻型牛价、
 *       C3 活体价格（按重量/产地/国际参照）、C2 屠钩价格、
 *       B8a IGMAG 指数、C5 南共市对比、C6 国际对比。
 */
import { computed } from 'vue'
import type { PriceSeries } from '@/types/cattle-global'
import type { ArgentinaDashboardData } from '@/utils/cattle-global/argentina-data'
import { buildPriceSeries } from '@/utils/cattle-global/argentina-data'
import { GANCHO_LABELS, PIE_LABELS } from '@/utils/cattle-global/argentina-labels'
import { buildMultiLineChart, buildDualAxisLineChart } from '@/utils/cattle-global/echarts-builder'
import { filterKeysByViewMode, type ArgentinaChartControls } from './series-selection'

export function useArgentinaPriceCharts(
  data: () => ArgentinaDashboardData,
  controls: ArgentinaChartControls
) {
  // ── 1. C1: 公牛价 Novillos ARS+USD 双Y轴 ──
  const c1Option = computed(() => {
    const d = data()
    if (!d) return null
    const ind = d.industryIndicators
    // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
    const timeArrRaw: any[] = ind['period'] || []
    // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
    const timeArr: string[] = timeArrRaw.map((t: any) => String(t || ''))
    const ars = ind['novillos / precio (kgvivo en pesos)'] || []
    const usd = ind['novillos / precio (kg vivo en dolares)'] || []

    const validIdx = timeArr.map((_, i) => i).filter((i) => !isNaN(ars[i]) || !isNaN(usd[i]))
    if (!validIdx.length) return null

    const arsPoints = validIdx
      .map((i) => ({ date: timeArr[i], value: ars[i] }))
      .filter((p) => !isNaN(p.value))
    const usdPoints = validIdx
      .map((i) => ({ date: timeArr[i], value: usd[i] }))
      .filter((p) => !isNaN(p.value))

    return buildDualAxisLineChart(
      arsPoints,
      usdPoints,
      'Novillos ARS',
      'Novillos USD',
      undefined,
      undefined,
      'ARS/kg',
      'USD/kg',
      {
        frequency: '月度',
        source: 'MAGyP',
        unit: 'ARS/kg / USD/kg',
        updateFrequency: '每月15号左右'
      }
    )
  })

  // ── B8b: monthly_summary 分品类价格（ARS/kg）──
  const b8bCattlePriceOption = computed(() => {
    const d = data()
    if (!d) return null
    const ms = d.monthlySummaryData
    const keys = ['novillos', 'novillitos', 'vacas', 'vaquillonas', 'toros', 'mej']
    const series = buildPriceSeries(ms, 'PeriodoMonth', keys, {
      novillos: '阉公牛',
      novillitos: '小阉公牛',
      vacas: '母牛',
      vaquillonas: '青年母牛',
      toros: '公牛',
      mej: '肉用幼牛'
    })
    if (!series.length) return null
    return buildMultiLineChart(series, '分品类活牛价格', {
      frequency: '月度',
      source: 'MAGyP',
      unit: 'ARS/kg'
    })
  })

  // ── B8c: magyp_cattle_price 犊牛+轻型牛价格（ARS/kg）──
  const cattlePriceOption = computed(() => {
    const d = data()
    if (!d) return null
    const cp = d.cattlePriceData
    if (!cp || !Object.keys(cp).length) return null

    const timeKey = 'period'
    const allKeys = Object.keys(cp).filter(
      (k) =>
        k !== timeKey && !k.startsWith('id') && !k.startsWith('row_') && !k.startsWith('crawled')
    )
    if (!allKeys.length) return null

    const labelMap: Record<string, string> = {
      'ternero / precio (kgvivo en pesos)': '犊牛 160-180kg',
      'liviano hasta 390 kg vivo / precio (kgvivo en pesos)': '轻型牛 ≤390kg',
      'novillos / precio (kgvivo en pesos)': '阉牛 ARS',
      'novillos / precio (kg vivo en dolares)': '阉牛 USD',
      'minorista / precio integrado 4 cortes indec [$/kg]': '零售 4部位均价'
    }

    const series = buildPriceSeries(cp, timeKey, allKeys, labelMap)
    if (!series.length) return null
    return buildMultiLineChart(series, '犊牛与轻型牛活重价格', {
      frequency: '月度',
      source: 'MAGyP',
      unit: 'ARS/kg'
    })
  })

  // ── 3. C3: 活体价格 — 按重量/产地/国际参照 ──
  const c3Title = computed(() => {
    const labels: Record<string, string> = {
      weight: '活体价格 — 按重量',
      origin: '活体价格 — 按产地',
      intl: '活体价格 — 国际参照'
    }
    return labels[controls.c3Tab.value] || '活体价格'
  })

  const c3Option = computed(() => {
    const d = data()
    if (!d) return null
    const pd = d.ipcvaPieData
    const allKeys = Object.keys(pd).filter(
      (k) =>
        k !== 'date' && !k.startsWith('id') && !k.startsWith('row_') && !k.startsWith('crawled')
    )

    const weightKeys = allKeys.filter((k) =>
      /kg|kilo|peso|liviano|pesado|ternero|menos|mas_|^[0-9]/.test(k)
    )
    const originKeys = allKeys.filter((k) =>
      /provincia|buenos|cordoba|santa_fe|entre_rios|la_pampa/.test(k)
    )
    const intlKeys = allKeys.filter((k) => /uruguay|paraguay|brasil|chile|eeuu/i.test(k))

    let baseKeys: string[]
    switch (controls.c3Tab.value) {
      case 'weight':
        baseKeys = weightKeys.length ? weightKeys : allKeys
        break
      case 'origin':
        baseKeys = originKeys.length ? originKeys : allKeys
        break
      case 'intl':
        baseKeys = intlKeys.length ? intlKeys : allKeys.slice(13, 18)
        break
    }

    const keys =
      controls.c3Tab.value === 'intl'
        ? baseKeys
        : filterKeysByViewMode(
            baseKeys,
            controls.c3ViewMode.value,
            controls.c3SelectedSeries.value,
            pd
          )

    const series = buildPriceSeries(pd, 'date', keys, PIE_LABELS)
    if (!series.length) return null

    if (controls.c3Tab.value === 'intl') {
      const isArgSeries = (s: PriceSeries) => s.name.includes('阿根廷') || /argentina/i.test(s.name)
      const arsSeries = series.find(isArgSeries)
      const usdSeriesList = series.filter((s) => !isArgSeries(s))
      if (arsSeries && usdSeriesList.length > 0) {
        return buildDualAxisLineChart(
          arsSeries.data,
          usdSeriesList[0].data,
          arsSeries.name,
          usdSeriesList[0].name,
          undefined,
          undefined,
          'ARS/kg',
          'USD/kg',
          {
            frequency: '日度',
            source: 'IPCVA',
            unit: 'ARS/kg / USD/kg',
            updateFrequency: '每日（交易日），滞后1天'
          }
        )
      }
      if (arsSeries) {
        return buildMultiLineChart([arsSeries], c3Title.value, {
          frequency: '日度',
          source: 'IPCVA',
          unit: 'ARS/kg (活体)'
        })
      }
      if (!arsSeries && usdSeriesList.length > 0) {
        return buildMultiLineChart(usdSeriesList, c3Title.value, {
          frequency: '日度',
          source: 'IPCVA',
          unit: 'USD/kg (活体)'
        })
      }
    }

    return buildMultiLineChart(series, c3Title.value, {
      frequency: '日度',
      source: 'IPCVA',
      unit: 'ARS/kg (活重)'
    })
  })

  // ── 4. C2: 屠钩价格（日度，品类多选 + 视图模式）──
  const c2Option = computed(() => {
    const d = data()
    if (!d) return null
    const gd = d.ipcvaGanchoData
    const allKeys = Object.keys(gd).filter(
      (k) =>
        k !== 'date' && !k.startsWith('id') && !k.startsWith('row_') && !k.startsWith('crawled')
    )

    let keys: string[]
    if (controls.c2ViewMode.value === 'custom') {
      keys = controls.c2SelectedSeries.value.filter((s) => allKeys.includes(s))
    } else if (controls.c2ViewMode.value === 'top10') {
      const scored = allKeys.map((k) => {
        const arr = gd[k] || []
        let lastVal = NaN
        for (let i = arr.length - 1; i >= 0; i--) {
          if (!isNaN(arr[i])) {
            lastVal = arr[i]
            break
          }
        }
        return { key: k, value: lastVal }
      })
      scored.sort((a, b) => b.value - a.value)
      keys = scored.slice(0, 10).map((s) => s.key)
    } else {
      keys = allKeys
    }

    if (!keys.length) return null

    const series = buildPriceSeries(gd, 'date', keys, GANCHO_LABELS)
    if (!series.length) return null
    return buildMultiLineChart(series, '屠钩价格', {
      frequency: '日度',
      source: 'IPCVA',
      unit: 'ARS/kg (活重参考)'
    })
  })

  // ── 5. B8a: IGMAG 价格指数 ──
  const b8aIgmagOption = computed(() => {
    const d = data()
    if (!d) return null
    const ms = d.monthlySummaryData
    const keys = ['igmag']
    const series = buildPriceSeries(ms, 'PeriodoMonth', keys, { igmag: 'MAG价格指数' })
    if (!series.length) return null
    return buildMultiLineChart(series, '价格指数（IGMAG）', {
      frequency: '月度',
      source: 'MAGyP',
      unit: '指数'
    })
  })

  // ── 6. C5: 南共市牛价对比（USD/kg）──
  const c5Option = computed(() => {
    const d = data()
    if (!d) return null
    const mp = d.mercosurPriceData
    const keys = Object.keys(mp).filter(
      (k) =>
        k !== 'period' &&
        !k.startsWith('id') &&
        !k.startsWith('row_') &&
        !k.startsWith('crawled') &&
        !k.startsWith('normalized_')
    )
    const series = buildPriceSeries(mp, 'period', keys, {
      argentina: '阿根廷',
      'brasil - sp (san pablo)': '巴西(圣保罗)',
      'brasil - mt (rondonopolis)': '巴西(龙多诺波利斯)',
      'brasil - ms (tres lagoas)': '巴西(特里斯拉瓜斯)',
      uruguay: '乌拉圭',
      paraguay: '巴拉圭'
    })
    if (!series.length) return null
    return buildMultiLineChart(series, '南共市牛价对比', {
      frequency: '月度',
      source: 'MAGyP',
      unit: 'USD/kg'
    })
  })

  // ── 7. C6: 国际牛价对比（USD/kg）──
  const c6Option = computed(() => {
    const d = data()
    if (!d) return null
    const ip = d.intlPriceData
    const keys = Object.keys(ip).filter(
      (k) =>
        k !== 'period' &&
        !k.startsWith('id') &&
        !k.startsWith('row_') &&
        !k.startsWith('crawled') &&
        !k.startsWith('normalized_')
    )
    const series = buildPriceSeries(ip, 'period', keys, {
      'ee.uu / novillo choice': '美国阉公牛(Choice)',
      'ee.uu / vaquillona choice': '美国青年母牛(Choice)',
      'canada / novillo': '加拿大阉公牛',
      'canada / vaquillona': '加拿大青年母牛',
      'australia / novillo (1)': '澳大利亚阉公牛(1)',
      'australia / novillo (2)': '澳大利亚阉公牛(2)'
    })
    if (!series.length) return null
    return buildMultiLineChart(series, '国际牛价对比', {
      frequency: '月度',
      source: 'MAGyP',
      unit: 'USD/kg'
    })
  })

  return {
    c1Option,
    b8bCattlePriceOption,
    cattlePriceOption,
    c3Title,
    c3Option,
    c2Option,
    b8aIgmagOption,
    c5Option,
    c6Option
  }
}
