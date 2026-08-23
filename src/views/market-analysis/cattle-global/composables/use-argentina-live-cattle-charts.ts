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
  buildWeightedDailyAvgSeries,
  buildDailyVolumeSeries
} from '@/utils/cattle-global/argentina-data'
import {
  GANCHO_LABELS,
  PIE_LABELS,
  MAG_CATEGORIA_LABELS,
  MAG_PROVINCIA_LABELS,
  SLAUGHTER_LABELS,
  resolveConsignatarioLabel
} from '@/utils/cattle-global/argentina-labels'
import {
  buildMultiLineChart,
  buildDualAxisLineChart,
  buildSimpleLineChart,
  buildStackedLineChart
} from '@/utils/cattle-global/echarts-builder'
import { formatTooltipDate, formatXAxisDate } from '@/utils/cattle-global/date-format'

export function useArgentinaLiveCattleCharts(data: () => ArgentinaDashboardData) {
  // ── 响应式状态 ──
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
  const consignatarioMode = ref<'absolute' | 'share'>('absolute')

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

  // ── 1. C1: 公牛价 Novillos ARS+USD 双Y轴 ──
  const c1Option = computed(() => {
    const d = data()
    if (!d) return null
    const ind = d.industryIndicators
    // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
    const timeArrRaw: any[] = ind['period'] || []
    // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
    const timeArr: string[] = timeArrRaw.map((t: any) => String(t || ''))
    const ars = ind['NOVILLOS / Precio (KgVivo en Pesos)'] || []
    const usd = ind['NOVILLOS / Precio (Kg Vivo en Dólares)'] || []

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

  const b8bCattlePriceOption = computed(() => {
    const d = data()
    if (!d) return null
    const ms = d.monthlySummaryData
    const keys = ['Novillos', 'Novillitos', 'Vacas', 'Vaquillonas', 'Toros', 'MEJ']
    const series = buildPriceSeries(ms, 'PeriodoMonth', keys, {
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
      'TERNERO / Precio (KgVivo en Pesos)': '犊牛 160-180kg',
      'LIVIANO HASTA 390 Kg Vivo / Precio (KgVivo en Pesos)': '轻型牛 ≤390kg',
      'NOVILLOS / Precio (KgVivo en Pesos)': '阉牛 ARS',
      'NOVILLOS / Precio (Kg Vivo en Dólares)': '阉牛 USD',
      'MINORISTA / Precio integrado 4 cortes INDEC [$/Kg]': '零售 4部位均价'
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
    return labels[c3Tab.value] || '活体价格'
  })

  /** 根据 viewMode 过滤 keys */
  function filterKeysByViewMode(
    allKeys: string[],
    mode: 'all' | 'top10' | 'custom',
    selectedKeys: string[],
    // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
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
    const series = buildPriceSeries(ms, 'PeriodoMonth', keys, { IGMAG: 'MAG价格指数' })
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

  // ── 8. MAG-1a: 入场头数 + 总交易额 双轴折线图 ──
  const mag1aOption = computed(() => {
    const d = data()
    if (!d) return null
    const td = d.magTotalesCabezasData

    const fechaArr = (td['fecha'] as unknown as string[]) || []
    const cabArr = (td['cab_ingresadas'] || td['cabezas_ingresadas'] || []) as number[]
    const impArr = (td['importe'] || []) as number[]

    if (!fechaArr.length) return null

    const cabPoints: { date: string; value: number }[] = []
    const impPoints: { date: string; value: number }[] = []

    for (let i = 0; i < fechaArr.length; i++) {
      const fecha = String(fechaArr[i] || '')
      if (!fecha || fecha.toLowerCase() === 'totales') continue
      if (!isNaN(cabArr[i])) cabPoints.push({ date: fecha, value: cabArr[i] })
      if (!isNaN(impArr[i])) impPoints.push({ date: fecha, value: impArr[i] })
    }

    if (!cabPoints.length && !impPoints.length) return null

    return buildDualAxisLineChart(
      cabPoints,
      impPoints,
      '入场头数',
      '总交易额',
      undefined,
      undefined,
      '头',
      'ARS',
      {
        frequency: '日度',
        source: 'MAG',
        unit: '头 / ARS',
        updateFrequency: '每日（交易日），滞后1天'
      }
    )
  })

  const mag1bOption = computed(() => {
    const d = data()
    if (!d) return null
    const td = d.magTotalesCabezasData
    const igd = d.magIgmagData

    const fechaArr = (td['fecha'] as unknown as string[]) || []
    const inmagArr = (td['i_n_m_a_g'] || td['inmag'] || []) as number[]

    const igFechaArr = (igd['fecha'] as unknown as string[]) || []
    const igmagArr = (igd['i_g_m_a_g'] || igd['igmag'] || []) as number[]

    // 构建 INMAG 点（来自 mag_totales_cabezas）
    const inmagPoints: { date: string; value: number }[] = []
    for (let i = 0; i < fechaArr.length; i++) {
      const fecha = String(fechaArr[i] || '')
      if (!fecha || fecha.toLowerCase() === 'totales') continue
      if (!isNaN(inmagArr[i])) inmagPoints.push({ date: fecha, value: inmagArr[i] })
    }

    // 构建 IGMAG 点（来自 mag_igmag）
    const igmagPoints: { date: string; value: number }[] = []
    for (let i = 0; i < igFechaArr.length; i++) {
      const fecha = String(igFechaArr[i] || '')
      if (!fecha || fecha.toLowerCase() === 'totales') continue
      if (!isNaN(igmagArr[i])) igmagPoints.push({ date: fecha, value: igmagArr[i] })
    }

    if (!inmagPoints.length && !igmagPoints.length) return null

    // 按 fecha 合并两个数据源，构建统一的 x 轴
    const allDatesSet = new Set<string>()
    for (const p of inmagPoints) allDatesSet.add(p.date)
    for (const p of igmagPoints) allDatesSet.add(p.date)
    const allDates = [...allDatesSet].sort()

    const inmagMap = new Map(inmagPoints.map((p) => [p.date, p.value]))
    const igmagMap = new Map(igmagPoints.map((p) => [p.date, p.value]))

    const inmagData = allDates.map((d) => inmagMap.get(d) ?? null)
    const igmagData = allDates.map((d) => igmagMap.get(d) ?? null)

    const isMultiYear = allDates.length > 24

    return {
      animation: false,
      tooltip: {
        trigger: 'axis',
        axisPointer: { type: 'cross' },
        // eslint-disable-next-line @typescript-eslint/no-explicit-any -- echarts formatter/option 宽松类型（图表配置边界）
        formatter: (params: any) => {
          if (!Array.isArray(params) || !params.length) return ''
          const rawDate = formatTooltipDate(String(params[0].axisValue ?? ''), allDates)
          const lines = [`<strong>${rawDate}</strong>`]
          for (const p of params) {
            if (p.value == null || isNaN(Number(p.value))) continue
            const formatted =
              typeof p.value === 'number' && Math.abs(p.value) < 10
                ? p.value.toFixed(4)
                : typeof p.value === 'number'
                  ? p.value.toLocaleString('zh-CN', { maximumFractionDigits: 2 })
                  : String(p.value)
            lines.push(`${p.marker} ${p.seriesName}: <strong>${formatted}</strong>`)
          }
          return lines.join('<br/>')
        }
      },
      legend: {
        data: ['INMAG 指数', 'IGMAG 指数'],
        bottom: 0,
        type: 'scroll',
        textStyle: { fontSize: 11, color: '#94a3b8' }
      },
      xAxis: {
        type: 'category',
        data: allDates,
        axisLabel: {
          rotate: allDates.length > 30 ? 45 : 0,
          formatter: (value: string) => formatXAxisDate(value, allDates)
        }
      },
      yAxis: {
        type: 'value',
        scale: true,
        name: '指数',
        nameTextStyle: { fontSize: 11, color: '#888' },
        axisLabel: {
          formatter: (v: number) => {
            if (Math.abs(v) >= 1e6) return (v / 1e6).toFixed(1) + '百万'
            if (Math.abs(v) >= 1e3) return (v / 1e3).toFixed(1) + '千'
            return v.toFixed(2)
          }
        }
      },
      series: [
        {
          name: 'INMAG 指数',
          type: 'line',
          data: inmagData,
          smooth: true,
          connectNulls: true,
          symbol: 'none',
          sampling: 'lttb',
          lineStyle: { width: 2, color: '#5B8DEF' },
          itemStyle: { color: '#5B8DEF' },
          emphasis: { focus: 'series', scale: false }
        },
        {
          name: 'IGMAG 指数',
          type: 'line',
          data: igmagData,
          smooth: true,
          connectNulls: true,
          symbol: 'none',
          sampling: 'lttb',
          lineStyle: { width: 2, color: '#ef4444' },
          itemStyle: { color: '#ef4444' },
          emphasis: { focus: 'series', scale: false }
        }
      ],
      grid: isMultiYear
        ? { left: 70, right: 30, top: 20, bottom: 60, containLabel: true }
        : { left: 60, right: 20, top: 20, bottom: 60, containLabel: true },
      ...(isMultiYear
        ? {
            dataZoom: [
              { type: 'inside', xAxisIndex: 0 },
              { type: 'slider', xAxisIndex: 0, bottom: 28, height: 20 }
            ]
          }
        : {})
    }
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
    return buildMultiLineChart(series, '6大品类均价', {
      frequency: '日度',
      source: 'MAG',
      unit: 'ARS/kg'
    })
  })

  // ── MAG-3: 牛只流动堆积折线图 ──
  const magMovimientosOption = computed(() => {
    const d = data()
    if (!d) return null
    const md = d.magMovimientosData

    // MAG movimientos 表：每行是一个概念（Entrada, Faena, Invernada 等）
    // 列包括 col(概念标签), en_pie, muertos, caidos 等
    const labelArr = (md['col'] || []) as unknown as string[]
    const enPieArr = md['en_pie'] as number[] | undefined
    const _muertosArr = md['muertos'] as number[] | undefined
    const _caidosArr = md['caídos'] as number[] | undefined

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
    return buildStackedLineChart(series, '牛只流动', {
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

  // ── MAG-6: mag_entrada_consignatario 按委托商入场趋势（堆积时间序列，支持绝对值/占比切换）──
  const magConsignatarioOption = computed(() => {
    const d = data()
    if (!d || !d.magEntradaConsignatarioRows.length) return null

    // 构建每日每委托商头数：Map<consignatario_name, Map<fecha, total>>
    const consigData = new Map<string, Map<string, number>>()
    const allDatesSet = new Set<string>()
    for (const r of d.magEntradaConsignatarioRows) {
      const name = String(r.consignatario_name || r.consignatario_code || '?')
      const fecha = String(r.fecha || '')
      const total = Number(r.total || 0)
      if (!fecha || !name) continue
      allDatesSet.add(fecha)
      if (!consigData.has(name)) consigData.set(name, new Map())
      consigData.get(name)!.set(fecha, (consigData.get(name)!.get(fecha) || 0) + total)
    }
    if (!allDatesSet.size || !consigData.size) return null

    const allDates = [...allDatesSet].sort()

    // Top-10 委托商（按总量降序），其余归入"其他"
    const TOP_N = 10
    const consigTotals = Array.from(consigData.entries())
      .map(([name, dm]) => ({ name, total: Array.from(dm.values()).reduce((a, b) => a + b, 0) }))
      .sort((a, b) => b.total - a.total)
    const topNames = consigTotals.slice(0, TOP_N).map((t) => t.name)
    const otherNames = consigTotals.slice(TOP_N).map((t) => t.name)

    const isShare = consignatarioMode.value === 'share'

    // 构建 series：Top-N 委托商 + "其他"（名称翻译为中文）
    const series: PriceSeries[] = topNames.map((name) => ({
      name: resolveConsignatarioLabel(name),
      data: allDates.map((date) => ({ date, value: consigData.get(name)!.get(date) || 0 })),
      unit: isShare ? '%' : '头'
    }))
    if (otherNames.length > 0) {
      series.push({
        name: '其他',
        data: allDates.map((date) => {
          let sum = 0
          for (const name of otherNames) sum += consigData.get(name)!.get(date) || 0
          return { date, value: sum }
        }),
        unit: isShare ? '%' : '头'
      })
    }

    // 占比模式：按每日总和归一化为 %
    if (isShare) {
      for (let i = 0; i < allDates.length; i++) {
        const dailyTotal = series.reduce((sum, s) => sum + (s.data[i]?.value || 0), 0)
        for (const s of series) {
          s.data[i].value =
            dailyTotal > 0 ? Math.round((s.data[i].value / dailyTotal) * 1000) / 10 : 0
        }
      }
    }

    const title = isShare ? '按委托商入场分布占比' : '按委托商入场分布'
    const meta: { frequency: string; source: string; unit: string; updateFrequency?: string } = {
      frequency: '日度',
      source: 'MAG',
      unit: isShare ? '%' : '头',
      updateFrequency: '每日（交易日），滞后1天'
    }
    return isShare
      ? buildStackedLineChart(series, title, meta, 0, 100)
      : buildStackedLineChart(series, title, meta)
  })

  // ── MAG-5: mag_precios_ruca 各品类日均价趋势（多线折线图）──
  // 支持两种视图：'grouped'（大类聚合，默认） / 'detail'（子品类明细）
  const rucaViewMode = ref<'grouped' | 'detail'>('grouped')

  const ruPrefixes = [
    { prefix: 'NOVILLOS', label: '阉牛' },
    { prefix: 'VACAS', label: '母牛' },
    { prefix: 'TOROS', label: '公牛' },
    { prefix: 'TERNEROS', label: '犊牛(公)' },
    { prefix: 'TERNERAS', label: '犊牛(母)' },
    { prefix: 'VAQUILLONAS', label: '小母牛' },
    { prefix: 'NOVILLITOS', label: '小阉牛' },
    { prefix: 'MEJ', label: '肉用幼牛' }
  ]

  // 大类聚合视图：同一大类下的多个子品类按日期取均价，合并为一条折线
  const magRucaGroupedOption = computed(() => {
    const d = data()
    if (!d || !d.magPreciosRucaRows.length) return null

    const aggMap = new Map<string, Map<string, { sum: number; count: number }>>()
    for (const { prefix } of ruPrefixes) {
      aggMap.set(prefix, new Map())
    }
    for (const r of d.magPreciosRucaRows) {
      const rawCat = String(r.categoria || r.categoría || '')
      const fecha = String(r.fecha || '')
      const val = Number(r.precios_promedio)
      if (!rawCat || !fecha || isNaN(val)) continue
      const upperCat = rawCat.trim().toUpperCase()
      const match = ruPrefixes.find((p) => upperCat.startsWith(p.prefix))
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

    const series = ruPrefixes
      .map(({ label, prefix }) => {
        const dateMap = aggMap.get(prefix)!
        const data = Array.from(dateMap.entries())
          .map(([date, { sum, count }]) => ({
            date,
            value: count > 0 ? sum / count : NaN
          }))
          .filter((p) => !isNaN(p.value))
          .sort((a, b) => a.date.localeCompare(b.date))
        return { name: label, data, unit: '' }
      })
      .filter((s) => s.data.length > 0)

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
      const match = ruPrefixes.find((p) => upperCat.startsWith(p.prefix))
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
    return rucaViewMode.value === 'grouped' ? magRucaGroupedOption.value : magRucaDetailOption.value
  })

  // ── MAG-6: mag_analitico_precios 加权均价 + 成交量 ──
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
      allKeys.find((k) => k === 'índice_arrendamiento' || k.includes('arrendamiento')) ||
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

  // ── 辅助函数 ──

  // ── MAG-9: mag_precios_categoria 按 6 大品类分组的日度多线图（取平均价）──
  const resumenPreciosOption = computed(() => {
    const rows = data()?.magCategoriaRows
    if (!rows?.length) return null

    // mag_precios_categoria 原始行：categoría / precios_promedio / fecha
    const mainCategories = ['NOVILLOS', 'NOVILLITOS', 'VAQUILLONAS', 'VACAS', 'TOROS', 'MEJ']
    const categoryMap: Record<string, { date: string; value: number }[]> = {}
    for (const r of rows) {
      const rawCat = String(r['categoría'] || r['categoria'] || '')
        .trim()
        .toUpperCase()
      const date = String(r['fecha'] || '')
      const val = Number(r['precios_promedio'] ?? r['promedio'] ?? NaN)
      if (!date || isNaN(val)) continue
      const mc = mainCategories.find((m) => rawCat.startsWith(m))
      if (!mc || rawCat.includes('---')) continue
      if (!categoryMap[mc]) categoryMap[mc] = []
      categoryMap[mc].push({ date, value: val })
    }

    // SLAUGHTER_LABELS 的 key 是 Title Case（如 Novillos），而数据中是 UPPERCASE（如 NOVILLOS）
    // 构建大小写兼容的查找映射
    const upperLabelMap: Record<string, string> = {}
    for (const [key, label] of Object.entries(SLAUGHTER_LABELS)) {
      upperLabelMap[key.toUpperCase()] = label
    }

    const series: PriceSeries[] = Object.keys(categoryMap).map((mc) => ({
      name: upperLabelMap[mc] || mc,
      data: categoryMap[mc].sort((a, b) => a.date.localeCompare(b.date)),
      unit: 'ARS/kg'
    }))

    if (series.length === 0) return null
    return buildMultiLineChart(series, '日度品类价格汇总', {
      frequency: '日度',
      source: 'MAG',
      unit: 'ARS/kg'
    })
  })

  // ── 图表数量 ──
  const chartCount = computed(() => {
    let n = 0
    if (c1Option.value) n++
    if (b8bCattlePriceOption.value) n++
    if (cattlePriceOption.value) n++
    if (resumenPreciosOption.value) n++
    if (c3Option.value) n++
    if (c2Option.value) n++
    if (b8aIgmagOption.value) n++
    if (c5Option.value) n++
    if (c6Option.value) n++
    if (mag1aOption.value) n++
    if (mag1bOption.value) n++
    if (magCategoriaOption.value) n++
    if (magMovimientosOption.value) n++
    if (magProvinciaOption.value) n++
    if (magConsignatarioOption.value) n++
    if (magRucaOption.value) n++
    if (magAnaliticoPriceOption.value) n++
    if (magAnaliticoVolumeOption.value) n++
    if (magArrendamientosOption.value) n++
    if (magNovillitos401Option.value) n++
    return n
  })

  return {
    c2SelectedSeries,
    c2AvailableSeries,
    c2ViewMode,
    c3Tab,
    c3ViewMode,
    c3SelectedSeries,
    c3AvailableSeries,
    consignatarioMode,
    c1Option,
    b8bCattlePriceOption,
    cattlePriceOption,
    resumenPreciosOption,
    c3Title,
    c3Option,
    c2Option,
    b8aIgmagOption,
    c5Option,
    c6Option,
    mag1aOption,
    mag1bOption,
    magCategoriaOption,
    magMovimientosOption,
    magProvinciaOption,
    magConsignatarioOption,
    rucaViewMode,
    magRucaOption,
    magAnaliticoPriceOption,
    magAnaliticoVolumeOption,
    magArrendamientosOption,
    magNovillitos401Option,
    chartCount,
    PIE_LABELS,
    GANCHO_LABELS
  }
}
