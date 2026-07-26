/**
 * useArgentinaLiveCattleCharts — 阿根廷活牛图表 option 计算
 *
 * 从 ArgentinaLiveCattleSection.vue 提取所有 7 张图表的 ECharts option 计算逻辑。
 */
import { ref, computed, watch } from 'vue'
import type { PriceSeries } from '@/types/cattle-global'
import type { ArgentinaDashboardData } from '@/utils/cattle-global/argentina-data'
import {
  buildPriceSeries,
  buildCategorySeries,
  buildWeightedDailyAvgSeries,
  buildDailyVolumeSeries
} from '@/utils/cattle-global/argentina-data'
import {
  GANCHO_LABELS,
  PIE_LABELS,
  MAG_CATEGORIA_LABELS,
  MAG_PROVINCIA_LABELS
} from '@/utils/cattle-global/argentina-labels'
import {
  buildMultiLineChart,
  buildDualAxisLineChart,
  buildSimpleLineChart,
  buildStackedBarChart,
  buildBarChart
} from '@/utils/cattle-global/echarts-builder'

export function useArgentinaLiveCattleCharts(data: () => ArgentinaDashboardData) {
  // ── 响应式状态 ──
  const cantoFilter = ref<[string, string] | null>(null)
  const c2SelectedSeries = ref<string[]>([
    'novillo',
    'vaca',
    'vaquillona',
    'exportacion_manufactura_480kg',
    'consumo_420_440kg'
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
      arsPoints,
      usdPoints,
      'ARS/kg',
      'USD/kg',
      undefined,
      undefined,
      'ARS/kg',
      'USD/kg',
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
          if (!isNaN(arr[i])) {
            lastVal = arr[i]
            break
          }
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
          arsSeries.data,
          usdSeriesList[0].data,
          arsSeries.name,
          usdSeriesList[0].name,
          undefined,
          undefined,
          'ARS/kg',
          'USD/kg',
          { frequency: '日度', source: 'IPCVA', unit: 'ARS/kg / USD/kg' }
        )
      }
      if (arsSeries && usdSeriesList.length === 0) {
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
    if (c2ViewMode.value === 'custom') {
      keys = c2SelectedSeries.value.filter((s) => allKeys.includes(s))
    } else if (c2ViewMode.value === 'top10') {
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
    const keys = ['IGMAG']
    const series = buildPriceSeries(ms, 'Periodo', keys, { IGMAG: 'MAG价格指数' })
    if (!series.length) return null
    return buildMultiLineChart(series, 'MAG价格指数（IGMAG）', {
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
      Argentina: '阿根廷',
      'Brasil - SP (San Pablo)': '巴西(圣保罗)',
      'Brasil - MT (Rondonópolis)': '巴西(龙多诺波利斯)',
      'Brasil - MS (Três Lagoas)': '巴西(特里斯拉瓜斯)',
      Uruguay: '乌拉圭',
      Paraguay: '巴拉圭'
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
      'EE.UU / Novillo Choice': '美国阉公牛(Choice)',
      'EE.UU / Vaquillona Choice': '美国青年母牛(Choice)',
      'Canadá / Novillo': '加拿大阉公牛',
      'Canadá / Vaquillona': '加拿大青年母牛',
      'Australia / Novillo (1)': '澳大利亚阉公牛(1)',
      'Australia / Novillo (2)': '澳大利亚阉公牛(2)'
    })
    if (!series.length) return null
    return buildMultiLineChart(series, '国际牛价对比', {
      frequency: '月度',
      source: 'MAGyP',
      unit: 'USD/kg'
    })
  })

  // ── 8. MAG KPI 卡片 ──
  const magKpiCards = computed(() => {
    const d = data()
    if (!d) return []
    const td = d.magTotalesCabezasData
    const igd = d.magIgmagData

    const cards: { label: string; value: string; sub?: string }[] = []

    // 总头数
    const cabArr = td['cab_ingresadas'] || td['cabezas_ingresadas'] || []
    const lastCab = _lastValid(cabArr)
    if (lastCab !== null) {
      cards.push({ label: '当日入场头数', value: _fmtInt(lastCab), sub: '头' })
    }

    // 总金额
    const impArr = td['importe'] || []
    const lastImp = _lastValid(impArr)
    if (lastImp !== null) {
      cards.push({ label: '当日总金额', value: _fmtCurrency(lastImp), sub: 'ARS' })
    }

    // INMAG
    const inmagArr = td['i_n_m_a_g'] || td['inmag'] || []
    const lastInmag = _lastValid(inmagArr)
    if (lastInmag !== null) {
      cards.push({ label: 'INMAG 指数', value: lastInmag.toFixed(2) })
    }

    // IGMAG
    const igmagArr = igd['i_g_m_a_g'] || igd['igmag'] || []
    const lastIgmag = _lastValid(igmagArr)
    if (lastIgmag !== null) {
      const variacionArr = igd['variacion'] || []
      const variacionIdx = igmagArr.length - 1
      cards.push({
        label: 'IGMAG 指数',
        value: lastIgmag.toFixed(2),
        sub: variacionArr[variacionIdx] ? `变动: ${variacionArr[variacionIdx]}` : undefined
      })
    }

    return cards
  })

  // ── MAG-2: 6大品类均价柱状图 ──
  const magCategoriaOption = computed(() => {
    const d = data()
    if (!d) return null
    const cd = d.magCategoriaData

    // MAG precios_categoria 表结构：每行一个品类，列包括 categoria, precios_promedio 等
    // rowsToRecord 按列聚合：cd['categoria'] = ['NOVILLOS Esp.Joven + 430', ...], cd['precios_promedio'] = [4453.273, ...]
    const catArr = (cd['categoria'] || cd['categoría'] || []) as unknown as string[]
    const promArr = (cd['precios_promedio'] || cd['promedio'] || []) as number[]

    if (!catArr.length || !promArr.length) return null

    // 按6大品类聚合（取非小计行的最新值）
    const categoryMap: Record<string, number> = {}
    const mainCategories = ['NOVILLOS', 'NOVILLITOS', 'VAQUILLONAS', 'VACAS', 'TOROS', 'MEJ']

    for (let i = catArr.length - 1; i >= 0; i--) {
      const cat = String(catArr[i] || '').toUpperCase()
      const val = promArr[i]
      if (isNaN(val)) continue

      for (const mc of mainCategories) {
        if (cat.startsWith(mc) && !(mc in categoryMap)) {
          // 跳过小计行（含 ------- 的）
          if (!String(catArr[i] || '').includes('---')) {
            categoryMap[mc] = val
          }
          break
        }
      }
    }

    const categories: string[] = []
    const values: number[] = []
    for (const mc of mainCategories) {
      if (mc in categoryMap) {
        categories.push(MAG_CATEGORIA_LABELS[mc] || mc)
        values.push(categoryMap[mc])
      }
    }

    if (!categories.length) return null

    const series = [
      {
        name: '均价',
        data: values.map((v, i) => ({ date: categories[i], value: v })),
        unit: 'ARS/kg'
      }
    ]
    // eslint-disable-next-line @typescript-eslint/no-explicit-any
    return (buildBarChart as any)(series, 'MAG 6大品类均价', {
      frequency: '日度',
      source: 'MAG',
      unit: 'ARS/kg'
    })
  })

  // ── MAG-3: 牛只流动堆积柱状图 ──
  const magMovimientosOption = computed(() => {
    const d = data()
    if (!d) return null
    const md = d.magMovimientosData

    // MAG movimientos 表：每行是一个概念（Entrada, Faena, Invernada 等）
    // 列包括 col(概念标签), en_pie, muertos, caidos 等
    const labelArr = (md['col'] || []) as unknown as string[]
    const enPieArr = md['en_pie'] as number[] | undefined
    const muertosArr = md['muertos'] as number[] | undefined
    const caidosArr = md['caídos'] as number[] | undefined

    if (!labelArr.length) return null

    // 构建每个概念的数据点
    const series: { name: string; data: { date: string; value: number }[]; unit: string }[] = []

    const flowMap: Record<string, string> = {
      entrada: '入场',
      faena: '屠宰',
      invernada: '育肥'
    }

    for (let i = 0; i < labelArr.length; i++) {
      const label = String(labelArr[i] || '').toLowerCase()
      let flowName = ''
      for (const [key, cnName] of Object.entries(flowMap)) {
        if (label.includes(key)) {
          flowName = cnName
          break
        }
      }
      if (!flowName) continue

      // 使用 en_pie 列作为主值
      const val = enPieArr ? enPieArr[i] : NaN
      if (!isNaN(val) && val > 0) {
        // 查找是否已有同名 series
        let s = series.find((x) => x.name === flowName)
        if (!s) {
          s = { name: flowName, data: [], unit: '头' }
          series.push(s)
        }
        s.data.push({ date: String(labelArr[i] || ''), value: val })
      }
    }

    if (!series.length) return null
    // eslint-disable-next-line @typescript-eslint/no-explicit-any
    return buildStackedBarChart(series as any, {
      frequency: '日度',
      source: 'MAG',
      unit: '头'
    })
  })

  // ── MAG-4: 省份入场分布饼图 ──
  const magProvinciaOption = computed(() => {
    const d = data()
    if (!d) return null
    const pd = d.magEntradaProvinciaData

    const provKeys = Object.keys(pd).filter(
      (k) => k !== 'fecha' && k !== 'id' && !k.startsWith('row_') && !k.startsWith('crawled')
    )

    // 尝试使用 total 或 en_pie 列
    const valKey =
      provKeys.find((k) => k.includes('total') && !k.includes('porcentaje')) || provKeys[0]
    const provKey = provKeys.find((k) => k.includes('provincia')) || 'provincia'

    const provArr = (pd[provKey] || []) as unknown as string[]
    const valArr = pd[valKey] as number[] | undefined

    if (!provArr.length || !valArr) return null

    const pieData = provArr
      .map((name, i) => ({
        name: MAG_PROVINCIA_LABELS[name] || name,
        value: valArr[i] || 0
      }))
      .filter((p) => p.value > 0 && p.name)
      .sort((a, b) => b.value - a.value)

    if (!pieData.length) return null

    return {
      tooltip: { trigger: 'item', formatter: '{b}: {c} 头 ({d}%)' },
      legend: {
        type: 'scroll',
        orient: 'vertical',
        right: 10,
        top: 40,
        bottom: 20,
        textStyle: { color: '#94a3b8', fontSize: 11 }
      },
      series: [
        {
          type: 'pie',
          radius: ['40%', '70%'],
          center: ['35%', '55%'],
          avoidLabelOverlap: false,
          itemStyle: { borderRadius: 4, borderColor: 'transparent', borderWidth: 2 },
          label: { show: false },
          emphasis: {
            label: { show: true, fontSize: 14, fontWeight: 'bold' }
          },
          data: pieData
        }
      ]
    }
  })

  // ── MAG-5: mag_precios_ruca 各品类日均价趋势（多线折线图）──
  const magRucaOption = computed(() => {
    const d = data()
    if (!d || !d.magPreciosRucaRows.length) return null

    const ruCategories = [
      'NOVILLOS',
      'VACAS',
      'TOROS',
      'TERNEROS',
      'TERNERAS',
      'VAQUILLONAS',
      'NOVILLITOS',
      'MEJ'
    ]
    const labelMap: Record<string, string> = {
      NOVILLOS: '阉牛',
      VACAS: '母牛',
      TOROS: '公牛',
      TERNEROS: '犊牛(公)',
      TERNERAS: '犊牛(母)',
      VAQUILLONAS: '小母牛',
      NOVILLITOS: '小阉牛',
      MEJ: 'MEJ'
    }
    const series = buildCategorySeries(d.magPreciosRucaRows, 'precios_promedio', labelMap)
    if (!series.length) return null
    return buildMultiLineChart(series, 'MAG RUCA 各品类日均价', {
      frequency: '日度',
      source: 'MAG',
      unit: 'ARS/kg'
    })
  })

  // ── MAG-6: mag_analitico_precios 加权均价 + 成交量 ──
  const magAnaliticoPriceOption = computed(() => {
    const d = data()
    if (!d || !d.magAnaliticoPreciosRows.length) return null
    const series = buildWeightedDailyAvgSeries(d.magAnaliticoPreciosRows, MAG_CATEGORIA_LABELS)
    if (!series.length) return null
    return buildMultiLineChart(series, 'MAG 逐笔加权均价', {
      frequency: '日度',
      source: 'MAG',
      unit: 'ARS/kg'
    })
  })

  const magAnaliticoVolumeOption = computed(() => {
    const d = data()
    if (!d || !d.magAnaliticoPreciosRows.length) return null
    const series = buildDailyVolumeSeries(d.magAnaliticoPreciosRows, MAG_CATEGORIA_LABELS)
    if (!series.length) return null
    return buildMultiLineChart(series, 'MAG 逐笔日成交量', {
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
      allKeys.find((k) => k === 'índice_arrendamiento' || k.includes('arrendamiento')) ||
      allKeys[allKeys.length - 1]
    const timeArr = (ad['fecha'] as unknown as string[]) || []
    const valArr = ad[valKey] as number[] | undefined
    if (!timeArr.length || !valArr) return null

    const points = timeArr
      .map((t, i) => ({ date: t, value: valArr[i] }))
      .filter((p) => !isNaN(p.value))
    if (!points.length) return null

    return buildSimpleLineChart(points, 'MAG 牧场租赁指数', {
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

    return buildSimpleLineChart(points, 'MAG 小阉牛 401-420kg 日均价', {
      frequency: '日度',
      source: 'MAG',
      unit: 'ARS/kg'
    })
  })

  // ── MAG-9: mag_resumen_precios 当日快照 KPI ──
  const magResumenSnapshotKpis = computed(() => {
    const d = data()
    if (!d || !d.magResumenSnapshotRows.length) return []

    const rows = d.magResumenSnapshotRows
    const kpis: {
      categoria: string
      raza: string
      cotas: string
      precio: number
      cabezas: number
      kgs: number
      importe: number
    }[] = []

    for (const r of rows) {
      const categoria = String(r.categoria || r.categoría || '')
      const raza = String(r.categoría_raza || r.categoria_raza || '')
      const cotas = String(r.raza_cotas || r['cotas'] || '')
      const precio = Number(r['p_r_e_c_i_o_s_p_r_e_c_i_o_s_prom'] || r.precio_promedio || NaN)
      const cabezas = Number(r['p_r_e_c_i_o_s_total_cabezas'] || r.total_cabezas || NaN)
      const kgs = Number(r['total_total_kgs'] || r.total_kgs || NaN)
      const importe = Number(r['kgs_total_importe'] || r.total_importe || NaN)

      if (categoria) {
        kpis.push({
          categoria: MAG_CATEGORIA_LABELS[categoria] || categoria,
          raza,
          cotas,
          precio: Math.round(precio * 100) / 100,
          cabezas,
          kgs: Math.round(kgs),
          importe
        })
      }
    }

    return kpis
  })

  // ── 辅助函数 ──
  function _lastValid(arr: number[] | undefined): number | null {
    if (!arr || !arr.length) return null
    for (let i = arr.length - 1; i >= 0; i--) {
      if (!isNaN(arr[i]) && arr[i] !== null && arr[i] !== undefined) return arr[i]
    }
    return null
  }

  function _fmtInt(n: number): string {
    return n >= 1e6
      ? (n / 1e6).toFixed(1) + 'M'
      : n >= 1e3
        ? (n / 1e3).toFixed(1) + 'K'
        : n.toLocaleString('en-US')
  }

  function _fmtCurrency(n: number): string {
    if (n >= 1e9) return (n / 1e9).toFixed(2) + 'B'
    if (n >= 1e6) return (n / 1e6).toFixed(2) + 'M'
    return n.toLocaleString('en-US', { maximumFractionDigits: 0 })
  }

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
    if (magKpiCards.value.length) n++
    if (magCategoriaOption.value) n++
    if (magMovimientosOption.value) n++
    if (magProvinciaOption.value) n++
    if (magRucaOption.value) n++
    if (magAnaliticoPriceOption.value) n++
    if (magAnaliticoVolumeOption.value) n++
    if (magArrendamientosOption.value) n++
    if (magNovillitos401Option.value) n++
    if (magResumenSnapshotKpis.value.length) n++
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
    magKpiCards,
    magCategoriaOption,
    magMovimientosOption,
    magProvinciaOption,
    magRucaOption,
    magAnaliticoPriceOption,
    magAnaliticoVolumeOption,
    magArrendamientosOption,
    magNovillitos401Option,
    magResumenSnapshotKpis,
    chartCount,
    PIE_LABELS,
    GANCHO_LABELS
  }
}
