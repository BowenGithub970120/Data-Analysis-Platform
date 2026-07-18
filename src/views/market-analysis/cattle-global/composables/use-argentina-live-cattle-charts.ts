/**
 * useArgentinaLiveCattleCharts — 阿根廷活牛图表 option 计算
 *
 * 从 ArgentinaLiveCattleSection.vue 提取所有 7 张图表的 ECharts option 计算逻辑。
 */
import { ref, computed, watch } from 'vue'
import type { PriceSeries } from '@/types/cattle-global'
import type { ArgentinaDashboardData } from '@/utils/cattle-global/argentina-data'
import { buildPriceSeries } from '@/utils/cattle-global/argentina-data'
import { GANCHO_LABELS, PIE_LABELS } from '@/utils/cattle-global/argentina-labels'
import {
  buildMultiLineChart,
  buildDualAxisLineChart,
  buildSimpleLineChart
} from '@/utils/cattle-global/echarts-builder'

export function useArgentinaLiveCattleCharts(data: () => ArgentinaDashboardData) {
  // ── 响应式状态 ──
  const cantoFilter = ref<[string, string] | null>(null)
  const c2SelectedSeries = ref<string[]>([
    'novillo', 'vaca', 'vaquillona', 'exportacion_manufactura_480kg', 'consumo_420_440kg'
  ])
  const c2AvailableSeries = ref<string[]>([])
  const c2ViewMode = ref<'all' | 'top10' | 'custom'>('all')
  const c3Tab = ref<'weight' | 'origin' | 'intl'>('weight')
  const c3ViewMode = ref<'all' | 'top10' | 'custom'>('all')
  const c3SelectedSeries = ref<string[]>([])
  const c3AvailableSeries = ref<string[]>([])

  // 同步可用系列列表
  watch(
    () => data(),
    (d) => {
      if (!d) return
      const gd = d.ipcvaGanchoData
      c2AvailableSeries.value = Object.keys(gd).filter(
        (k) =>
          k !== 'date' && !k.startsWith('id') && !k.startsWith('row_') && !k.startsWith('crawled')
      )
      const pd = d.ipcvaPieData
      c3AvailableSeries.value = Object.keys(pd).filter(
        (k) =>
          k !== 'date' && !k.startsWith('id') && !k.startsWith('row_') && !k.startsWith('crawled')
      )
    },
    { immediate: true }
  )

  // ── 1. C1: 公牛价 Novillos ARS+USD 双Y轴（支持月份筛选）──
  const c1Option = computed(() => {
    const d = data()
    if (!d) return null
    const ind = d.industryIndicators
    const timeArrRaw: any[] = ind['period'] || []
    const timeArr: string[] = timeArrRaw.map((t: any) => String(t || ''))
    const ars = ind['NOVILLOS / Precio (KgVivo en Pesos)'] || []
    const usd = ind['NOVILLOS / Precio (Kg Vivo en Dólares)'] || []

    const filter = cantoFilter.value
    let validIdx: number[]
    if (filter && filter[0] && filter[1]) {
      const [start, end] = filter
      validIdx = timeArr
        .map((_, i) => i)
        .filter((i) => {
          const t = timeArr[i]
          if (!t) return false
          const month7 = t.length >= 7 ? t.substring(0, 7) : t.substring(0, 4)
          return month7 >= start && month7 <= end && (!isNaN(ars[i]) || !isNaN(usd[i]))
        })
    } else {
      validIdx = timeArr.map((_, i) => i).filter((i) => !isNaN(ars[i]) || !isNaN(usd[i]))
    }
    if (!validIdx.length) return null

    const arsPoints = validIdx
      .map((i) => ({ date: timeArr[i], value: ars[i] }))
      .filter((p) => !isNaN(p.value))
    const usdPoints = validIdx
      .map((i) => ({ date: timeArr[i], value: usd[i] }))
      .filter((p) => !isNaN(p.value))

    return buildDualAxisLineChart(
      arsPoints, usdPoints,
      'ARS/kg', 'USD/kg',
      undefined, undefined,
      'ARS/kg', 'USD/kg',
      { frequency: '月度', source: 'MAGyP', unit: 'ARS/kg / USD/kg' }
    )
  })

  // ── 2. B8b: 分品类活牛价格（ARS/kg）──
  const b8bCattlePriceOption = computed(() => {
    const d = data()
    if (!d) return null
    const ms = d.monthlySummaryData
    const keys = ['Novillos', 'Novillitos', 'Vacas', 'Vaquillonas', 'Toros', 'MEJ']
    const series = buildPriceSeries(ms, 'Periodo', keys, {
      Novillos: '阉公牛',
      Novillitos: '小阉公牛',
      Vacas: '母牛',
      Vaquillonas: '青年母牛',
      Toros: '公牛',
      MEJ: '肉用幼牛'
    })
    if (!series.length) return null
    return buildMultiLineChart(series, '分品类活牛价格', {
      frequency: '月度', source: 'MAGyP', unit: 'ARS/kg'
    })
  })

  // ── 3. C3: 活体价格 — 按重量/产地/国际参照 ──
  const c3Title = computed(() => {
    const labels: Record<string, string> = {
      weight: '活体价格 — 按重量',
      origin: '活体价格 — 按产地',
      intl: '活体价格 — 国际参照'
    }
    return labels[c3Tab.value] || '活体价格'
  })

  /** 根据 viewMode 过滤 keys */
  function filterKeysByViewMode(
    allKeys: string[],
    mode: 'all' | 'top10' | 'custom',
    selectedKeys: string[],
    pd: Record<string, any[]>
  ): string[] {
    if (mode === 'custom') {
      return selectedKeys.filter((k) => allKeys.includes(k))
    }
    if (mode === 'top10') {
      const scored = allKeys.map((k) => {
        const arr = pd[k] || []
        let lastVal = NaN
        for (let i = arr.length - 1; i >= 0; i--) {
          if (!isNaN(arr[i])) { lastVal = arr[i]; break }
        }
        return { key: k, value: lastVal }
      })
      scored.sort((a, b) => b.value - a.value)
      return scored.slice(0, 10).map((s) => s.key)
    }
    return allKeys
  }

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
    switch (c3Tab.value) {
      case 'weight': baseKeys = weightKeys.length ? weightKeys : allKeys; break
      case 'origin': baseKeys = originKeys.length ? originKeys : allKeys; break
      case 'intl': baseKeys = intlKeys.length ? intlKeys : allKeys.slice(13, 18); break
    }

    const keys =
      c3Tab.value === 'intl'
        ? baseKeys
        : filterKeysByViewMode(baseKeys, c3ViewMode.value, c3SelectedSeries.value, pd)

    const series = buildPriceSeries(pd, 'date', keys, PIE_LABELS)
    if (!series.length) return null

    if (c3Tab.value === 'intl') {
      const isArgSeries = (s: PriceSeries) => s.name.includes('阿根廷') || /argentina/i.test(s.name)
      const arsSeries = series.find(isArgSeries)
      const usdSeriesList = series.filter((s) => !isArgSeries(s))
      if (arsSeries && usdSeriesList.length > 0) {
        return buildDualAxisLineChart(
          arsSeries.data, usdSeriesList[0].data,
          arsSeries.name, usdSeriesList[0].name,
          undefined, undefined,
          'ARS/kg', 'USD/kg',
          { frequency: '日度', source: 'IPCVA', unit: 'ARS/kg / USD/kg' }
        )
      }
      if (arsSeries && usdSeriesList.length === 0) {
        return buildMultiLineChart([arsSeries], c3Title.value, {
          frequency: '日度', source: 'IPCVA', unit: 'ARS/kg (活体)'
        })
      }
      if (!arsSeries && usdSeriesList.length > 0) {
        return buildMultiLineChart(usdSeriesList, c3Title.value, {
          frequency: '日度', source: 'IPCVA', unit: 'USD/kg (活体)'
        })
      }
    }

    return buildMultiLineChart(series, c3Title.value, {
      frequency: '日度', source: 'IPCVA', unit: 'ARS/kg (活重)'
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
    if (c2ViewMode.value === 'custom') {
      keys = c2SelectedSeries.value.filter((s) => allKeys.includes(s))
    } else if (c2ViewMode.value === 'top10') {
      const scored = allKeys.map((k) => {
        const arr = gd[k] || []
        let lastVal = NaN
        for (let i = arr.length - 1; i >= 0; i--) {
          if (!isNaN(arr[i])) { lastVal = arr[i]; break }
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
      frequency: '日度', source: 'IPCVA', unit: 'ARS/kg (活重参考)'
    })
  })

  // ── 5. B8a: IGMAG 价格指数 ──
  const b8aIgmagOption = computed(() => {
    const d = data()
    if (!d) return null
    const ms = d.monthlySummaryData
    const keys = ['IGMAG']
    const series = buildPriceSeries(ms, 'Periodo', keys, { IGMAG: 'MAG价格指数' })
    if (!series.length) return null
    return buildMultiLineChart(series, 'MAG价格指数（IGMAG）', {
      frequency: '月度', source: 'MAGyP', unit: '指数'
    })
  })

  // ── 6. C5: 南共市牛价对比（USD/kg）──
  const c5Option = computed(() => {
    const d = data()
    if (!d) return null
    const mp = d.mercosurPriceData
    const keys = Object.keys(mp).filter(
      (k) =>
        k !== 'period' && !k.startsWith('id') && !k.startsWith('row_') &&
        !k.startsWith('crawled') && !k.startsWith('normalized_')
    )
    const series = buildPriceSeries(mp, 'period', keys, {
      Argentina: '阿根廷',
      'Brasil - SP (San Pablo)': '巴西(圣保罗)',
      'Brasil - MT (Rondonópolis)': '巴西(龙多诺波利斯)',
      'Brasil - MS (Três Lagoas)': '巴西(特里斯拉瓜斯)',
      Uruguay: '乌拉圭',
      Paraguay: '巴拉圭'
    })
    if (!series.length) return null
    return buildMultiLineChart(series, '南共市牛价对比', {
      frequency: '月度', source: 'MAGyP', unit: 'USD/kg'
    })
  })

  // ── 7. C6: 国际牛价对比（USD/kg）──
  const c6Option = computed(() => {
    const d = data()
    if (!d) return null
    const ip = d.intlPriceData
    const keys = Object.keys(ip).filter(
      (k) =>
        k !== 'period' && !k.startsWith('id') && !k.startsWith('row_') &&
        !k.startsWith('crawled') && !k.startsWith('normalized_')
    )
    const series = buildPriceSeries(ip, 'period', keys, {
      'EE.UU / Novillo Choice': '美国阉公牛(Choice)',
      'EE.UU / Vaquillona Choice': '美国青年母牛(Choice)',
      'Canadá / Novillo': '加拿大阉公牛',
      'Canadá / Vaquillona': '加拿大青年母牛',
      'Australia / Novillo (1)': '澳大利亚阉公牛(1)',
      'Australia / Novillo (2)': '澳大利亚阉公牛(2)'
    })
    if (!series.length) return null
    return buildMultiLineChart(series, '国际牛价对比', {
      frequency: '月度', source: 'MAGyP', unit: 'USD/kg'
    })
  })

  // ── 图表数量 ──
  const chartCount = computed(() => {
    let n = 0
    if (c1Option.value) n++
    if (b8bCattlePriceOption.value) n++
    if (c3Option.value) n++
    if (c2Option.value) n++
    if (b8aIgmagOption.value) n++
    if (c5Option.value) n++
    if (c6Option.value) n++
    return n
  })

  return {
    cantoFilter,
    c2SelectedSeries,
    c2AvailableSeries,
    c2ViewMode,
    c3Tab,
    c3ViewMode,
    c3SelectedSeries,
    c3AvailableSeries,
    c1Option,
    b8bCattlePriceOption,
    c3Title,
    c3Option,
    c2Option,
    b8aIgmagOption,
    c5Option,
    c6Option,
    chartCount,
    PIE_LABELS,
    GANCHO_LABELS
  }
}
