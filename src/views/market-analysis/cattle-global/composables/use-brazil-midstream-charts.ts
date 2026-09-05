/**
 * useBrazilMidstreamCharts — 巴西中游屠宰图表 option 计算
 *
 * 从 BrazilMidstream.vue 提取所有图表的 ECharts option 计算逻辑。
 */
import { reactive, ref, computed } from 'vue'
import type {
  BrazilAggregatedData,
  ChartMeta,
  PricePoint,
  PriceSeries
} from '@/types/cattle-global'
import {
  buildMultiLineChart,
  buildStackedLineChart,
  buildAreaChart
} from '@/utils/cattle-global/echarts-builder'
import { formatXAxisDate, formatTooltipDate } from '@/utils/cattle-global/date-format'

/** 频率标签映射 */
const FREQUENCY_LABELS: Record<string, string> = {
  quarterly: '季度',
  halfYear: '半年',
  yearly: '年度'
}

export function useBrazilMidstreamCharts(data: () => BrazilAggregatedData) {
  // ── 中游屠宰图切换模式 ──
  const slaughterMode = reactive({
    quantity: 'absolute' as 'absolute' | 'share',
    weight: 'absolute' as 'absolute' | 'share',
    units: 'absolute' as 'absolute' | 'share',
    /** 合并后各州图的共享模式 */
    state: 'absolute' as 'absolute' | 'share'
  })

  const slaughterFrequency = reactive({
    quantity: 'quarterly' as 'quarterly' | 'halfYear' | 'yearly',
    weight: 'quarterly' as 'quarterly' | 'halfYear' | 'yearly',
    units: 'quarterly' as 'quarterly' | 'halfYear' | 'yearly',
    /** 合并后各州图的共享频率 */
    state: 'quarterly' as 'quarterly' | 'halfYear' | 'yearly'
  })

  // ── 合并后的各州图：头/吨/吨每头 三模式切换 ──
  const stateChartUnit = ref<'head' | 'ton' | 'tonPerHead'>('head')

  const stateChartTitle = computed(() => {
    const _freqLabel = FREQUENCY_LABELS[slaughterFrequency.state]
    const modeLabel = slaughterMode.state === 'share' ? '占比' : ''
    switch (stateChartUnit.value) {
      case 'head':
        return `各州屠宰量${modeLabel}`
      case 'ton':
        return `各州胴体总重量${modeLabel}`
      case 'tonPerHead':
        return '各州屠宰均重'
      default:
        return `各州屠宰量${modeLabel}`
    }
  })

  const stateChartMeta = computed((): ChartMeta => {
    const freqLabel = FREQUENCY_LABELS[slaughterFrequency.state]
    const isShare = slaughterMode.state === 'share'
    switch (stateChartUnit.value) {
      case 'head':
        return {
          frequency: freqLabel,
          source: 'IBGE',
          unit: isShare ? '%' : '头'
        }
      case 'ton':
        return {
          frequency: freqLabel,
          source: 'IBGE',
          unit: isShare ? '%' : '吨'
        }
      case 'tonPerHead':
        return {
          frequency: freqLabel,
          source: 'IBGE',
          unit: '吨/头'
        }
      default:
        return {
          frequency: freqLabel,
          source: 'IBGE',
          unit: isShare ? '%' : '头'
        }
    }
  })

  /**
   * 根据 mode 和 freq 获取 stateSlaughterQuantity 系列的辅助函数。
   */
  function getQuantitySeries(
    d: BrazilAggregatedData,
    isShare: boolean,
    freq: 'quarterly' | 'halfYear' | 'yearly'
  ): PriceSeries[] {
    if (isShare) {
      if (freq === 'halfYear') return d.stateSlaughterQuantityHalfYearShare || []
      if (freq === 'yearly') return d.stateSlaughterQuantityYearShare || []
      return d.stateSlaughterQuantityShare || []
    }
    if (freq === 'halfYear') return d.stateSlaughterQuantityHalfYear || []
    if (freq === 'yearly') return d.stateSlaughterQuantityYear || []
    return d.stateSlaughterQuantity || []
  }

  /**
   * 根据 mode 和 freq 获取 stateSlaughterWeight 系列的辅助函数。
   */
  function getWeightSeries(
    d: BrazilAggregatedData,
    isShare: boolean,
    freq: 'quarterly' | 'halfYear' | 'yearly'
  ): PriceSeries[] {
    if (isShare) {
      if (freq === 'halfYear') return d.stateSlaughterWeightHalfYearShare || []
      if (freq === 'yearly') return d.stateSlaughterWeightYearShare || []
      return d.stateSlaughterWeightShare || []
    }
    if (freq === 'halfYear') return d.stateSlaughterWeightHalfYear || []
    if (freq === 'yearly') return d.stateSlaughterWeightYear || []
    return d.stateSlaughterWeight || []
  }

  /**
   * 将多个 PriceSeries 的日期对齐到统一的时间轴。
   *
   * buildStackedLineChart 内部使用 series[0].data 的日期作为 X 轴，
   * 并按索引位置映射各 series 的值（而非按日期对齐）。
   * 当不同 series 的日期范围不一致时（切换数据源可能发生），
   * 会导致数据点错位、堆叠计算错误。
   *
   * 此函数确保所有 series 拥有相同日期集合（并集），缺失日期填 null。
   */
  function normalizeSeriesDates(seriesList: PriceSeries[]): PriceSeries[] {
    if (seriesList.length === 0) return []

    // 收集所有日期并集，保持排序
    const allDatesSet = new Set<string>()
    for (const s of seriesList) {
      for (const p of s.data) allDatesSet.add(p.date)
    }
    const allDates = Array.from(allDatesSet).sort()

    return seriesList.map((s) => {
      const valueMap = new Map(s.data.map((p) => [p.date, p.value]))
      return {
        ...s,
        data: allDates.map((date) => ({
          date,
          value: valueMap.get(date) ?? null
        })) as PricePoint[]
      }
    })
  }

  const stateChartOption = computed(() => {
    const d = data()
    if (!d) return null

    const isShare = slaughterMode.state === 'share'
    const freq = slaughterFrequency.state

    // ── 头模式 ──
    if (stateChartUnit.value === 'head') {
      const series = getQuantitySeries(d, isShare, freq)
      if (!series.length) return null
      const normalized = normalizeSeriesDates(series)
      if (isShare)
        return buildStackedLineChart(
          normalized,
          stateChartTitle.value,
          stateChartMeta.value,
          0,
          100
        )
      return buildStackedLineChart(normalized, stateChartTitle.value, stateChartMeta.value)
    }

    // ── 吨模式（kg → 吨，÷1000） ──
    if (stateChartUnit.value === 'ton') {
      const rawSeries = getWeightSeries(d, isShare, freq)
      if (!rawSeries.length) return null
      const series: PriceSeries[] = rawSeries.map((s) => ({
        ...s,
        unit: '吨',
        data: s.data.map((p) => ({ date: p.date, value: p.value / 1000 }))
      }))
      const normalized = normalizeSeriesDates(series)
      if (isShare)
        return buildStackedLineChart(
          normalized,
          stateChartTitle.value,
          stateChartMeta.value,
          0,
          100
        )
      return buildStackedLineChart(normalized, stateChartTitle.value, stateChartMeta.value)
    }

    // ── 吨/头模式 ──
    if (stateChartUnit.value === 'tonPerHead') {
      // 占比模式下吨/头无意义，返回空图表而非 null，
      // 避免 ChartTableCard 因 v-if 切换导致 ECharts 实例销毁重建
      if (isShare) {
        return {
          title: {
            text: stateChartTitle.value,
            subtext: '吨/头模式下不支持占比视图，请切换到绝对值模式',
            left: 'center',
            top: 'center',
            textStyle: { fontSize: 14, color: '#999' },
            subtextStyle: { fontSize: 12, color: '#bbb' }
          }
          // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
        } as any
      }

      const qtySeries = getQuantitySeries(d, false, freq)
      const wtSeries = getWeightSeries(d, false, freq)
      if (!qtySeries.length || !wtSeries.length) return null

      // 构建 weight 的 name → date → value 映射
      const weightMap = new Map<string, Map<string, number>>()
      for (const s of wtSeries) {
        const m = new Map<string, number>()
        for (const p of s.data) m.set(p.date, p.value)
        weightMap.set(s.name, m)
      }

      const series: PriceSeries[] = qtySeries.map((qtyS) => {
        const wtMap = weightMap.get(qtyS.name)
        if (!wtMap) {
          return { name: qtyS.name, data: [], unit: '吨/头' }
        }

        const data: PricePoint[] = []
        for (const p of qtyS.data) {
          const wt = wtMap.get(p.date)
          if (wt == null || p.value === 0) continue // 取交集，排除头数为0的异常数据
          // weight(kg) ÷ 1000 = 吨, quantity(头) 不变
          // 吨/头 = (kg ÷ 1000) / 头
          data.push({ date: p.date, value: wt / 1000 / p.value })
        }

        return { name: qtyS.name, data, unit: '吨/头' }
      })

      if (!series.some((s) => s.data.length > 0)) return null
      return buildMultiLineChart(series, stateChartTitle.value, stateChartMeta.value)
    }

    return null
  })

  // ── 图1c+1f：各州屠宰场数 ──
  const chart1UnitsTitle = computed(() => {
    const _freqLabel = FREQUENCY_LABELS[slaughterFrequency.units]
    const modeLabel = slaughterMode.units === 'share' ? '占比' : ''
    return `各州屠宰场数${modeLabel}`
  })

  const chart1UnitsMeta = computed(() => ({
    frequency: FREQUENCY_LABELS[slaughterFrequency.units],
    source: 'IBGE',
    unit: slaughterMode.units === 'share' ? '%' : '家'
  }))

  const chart1UnitsOption = computed(() => {
    const d = data()
    if (!d) return null
    const isShare = slaughterMode.units === 'share'
    const freq = slaughterFrequency.units

    let series: PriceSeries[] = []
    if (isShare) {
      if (freq === 'halfYear') series = d.stateSlaughterUnitsHalfYearShare || []
      else if (freq === 'yearly') series = d.stateSlaughterUnitsYearShare || []
      else series = d.stateSlaughterUnitsShare || []
    } else {
      if (freq === 'halfYear') series = d.stateSlaughterUnitsHalfYear || []
      else if (freq === 'yearly') series = d.stateSlaughterUnitsYear || []
      else series = d.stateSlaughterUnits || []
    }

    if (!series.length) return null
    const normalized = normalizeSeriesDates(series)
    const meta: ChartMeta = {
      frequency: FREQUENCY_LABELS[freq],
      source: 'IBGE',
      unit: isShare ? '%' : '家'
    }
    if (isShare) return buildStackedLineChart(normalized, chart1UnitsTitle.value, meta, 0, 100)
    return buildStackedLineChart(normalized, chart1UnitsTitle.value, meta)
  })

  // ── 各品类屠宰量（合并图6+7+8） ──
  const categoryUnit = ref<'ton' | 'head' | 'tonPerHead'>('ton')

  const categoryTitle = computed(() => '各品类屠宰量')

  const categoryMeta = computed((): ChartMeta => {
    switch (categoryUnit.value) {
      case 'ton':
        return {
          frequency: '日度',
          source: 'IPEA',
          unit: '吨',
          updateFrequency: '每日（交易日），滞后1天'
        }
      case 'head':
        return {
          frequency: '日度',
          source: 'IPEA',
          unit: '头',
          updateFrequency: '每日（交易日），滞后1天'
        }
      case 'tonPerHead':
        return {
          frequency: '日度',
          source: 'IPEA',
          unit: '吨/头',
          updateFrequency: '每日（交易日），滞后1天'
        }
      default:
        return {
          frequency: '日度',
          source: 'IPEA',
          unit: '吨',
          updateFrequency: '每日（交易日），滞后1天'
        }
    }
  })

  const categoryOption = computed(() => {
    const d = data()
    if (!d) return null

    // 吨模式：categoryWeight，千吨 → 吨（×1000）
    if (categoryUnit.value === 'ton') {
      if (!d.categoryWeight.length) return null
      const series: PriceSeries[] = d.categoryWeight.map((s) => ({
        ...s,
        unit: '吨',
        data: s.data.map((p) => ({ date: p.date, value: p.value * 1000 }))
      }))
      return buildMultiLineChart(series, categoryTitle.value, categoryMeta.value)
    }

    // 头模式：categoryQuantity，千头 → 头（×1000）
    if (categoryUnit.value === 'head') {
      if (!d.categoryQuantity.length) return null
      const series: PriceSeries[] = d.categoryQuantity.map((s) => ({
        ...s,
        unit: '头',
        data: s.data.map((p) => ({ date: p.date, value: p.value * 1000 }))
      }))
      return buildMultiLineChart(series, categoryTitle.value, categoryMeta.value)
    }

    // 吨/头模式：按日期取交集计算 categoryWeight / categoryQuantity
    if (categoryUnit.value === 'tonPerHead') {
      if (!d.categoryQuantity.length || !d.categoryWeight.length) return null

      // 构建 categoryWeight 的 name→date→value 映射
      const weightMap = new Map<string, Map<string, number>>()
      for (const s of d.categoryWeight) {
        const m = new Map<string, number>()
        for (const p of s.data) m.set(p.date, p.value)
        weightMap.set(s.name, m)
      }

      const series: PriceSeries[] = d.categoryQuantity.map((qtySeries) => {
        const wtMap = weightMap.get(qtySeries.name)
        if (!wtMap) {
          // 如果 weight 中没有对应品类，返回空 data
          return { name: qtySeries.name, data: [], unit: '吨/头' }
        }

        const data: PricePoint[] = []
        for (const p of qtySeries.data) {
          const wt = wtMap.get(p.date)
          if (wt == null) continue // 取交集：两边都有值的日期才计算
          // 千吨÷千头 = 吨/头（千抵消，值不变）
          data.push({ date: p.date, value: wt / p.value })
        }

        return { name: qtySeries.name, data, unit: '吨/头' }
      })

      if (!series.some((s) => s.data.length > 0)) return null
      return buildMultiLineChart(series, categoryTitle.value, categoryMeta.value)
    }

    return null
  })

  // ── 图5：全国屠宰总量 + 胴体总重量双轴折线图 ──
  const chart5NationalDualOption = computed(() => {
    const d = data()
    if (!d) return null

    const qtySeries = d.nationalSlaughterQuantity?.[0]
    const wtSeries = d.nationalSlaughterWeight?.[0]
    if (!qtySeries?.data?.length && !wtSeries?.data?.length) return null

    // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
    const qtyMap = new Map(qtySeries?.data?.map((p: any) => [p.date, p.value]) || [])
    // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
    const wtMap = new Map(wtSeries?.data?.map((p: any) => [p.date, p.value]) || [])

    const allDates = Array.from(new Set([...qtyMap.keys(), ...wtMap.keys()])).sort()
    const isMultiYear = allDates.length > 24

    const qtyData = allDates.map((dt) => qtyMap.get(dt) ?? null)
    const wtData = allDates.map((dt) => wtMap.get(dt) ?? null)

    return {
      tooltip: {
        trigger: 'axis',
        axisPointer: { type: 'cross' },
        // eslint-disable-next-line @typescript-eslint/no-explicit-any -- echarts formatter/option 宽松类型（图表配置边界）
        formatter: (params: any) => {
          if (!Array.isArray(params) || !params.length) return ''
          const date = formatTooltipDate(String(params[0].axisValue ?? ''), allDates)
          const lines = [`<strong>${date}</strong>`]
          for (const p of params) {
            if (p.value == null || isNaN(Number(p.value))) continue
            const v = Number(p.value)
            lines.push(
              `${p.marker} ${p.seriesName}: <strong>${v.toLocaleString('zh-CN', { maximumFractionDigits: 0 })}</strong>`
            )
          }
          return lines.join('<br/>')
        }
      },
      legend: {
        data: ['屠宰头数', '胴体总重量'],
        bottom: 0,
        type: 'scroll',
        textStyle: { fontSize: 11 }
      },
      xAxis: {
        type: 'category',
        data: allDates,
        axisLabel: {
          rotate: allDates.length > 30 ? 45 : 0,
          formatter: (value: string) => formatXAxisDate(value, allDates)
        }
      },
      yAxis: [
        {
          type: 'value',
          name: '头数',
          axisLabel: {
            formatter: (v: number) => v.toLocaleString('zh-CN', { maximumFractionDigits: 0 })
          }
        },
        {
          type: 'value',
          name: '重量 (千克)',
          axisLabel: {
            formatter: (v: number) => v.toLocaleString('zh-CN', { maximumFractionDigits: 0 })
          }
        }
      ],
      series: [
        {
          name: '屠宰头数',
          type: 'line',
          data: qtyData,
          smooth: true,
          connectNulls: true,
          symbol: 'none',
          lineStyle: { width: 2, color: '#5B8FF9' },
          itemStyle: { color: '#5B8FF9' },
          emphasis: { focus: 'series' }
        },
        {
          name: '胴体总重量',
          type: 'line',
          yAxisIndex: 1,
          data: wtData,
          smooth: true,
          connectNulls: true,
          symbol: 'none',
          lineStyle: { width: 2, color: '#F6903D' },
          itemStyle: { color: '#F6903D' },
          emphasis: { focus: 'series' }
        }
      ],
      grid: isMultiYear
        ? { top: 40, right: 80, bottom: 80, left: 60, containLabel: true }
        : { left: 60, right: 80, top: 40, bottom: 60, containLabel: true },
      ...(isMultiYear
        ? {
            dataZoom: [
              {
                type: 'slider',
                start: Math.max(0, Math.round(((allDates.length - 40) / allDates.length) * 100)),
                end: 100,
                bottom: 30,
                height: 16
              },
              {
                type: 'inside',
                start: Math.max(0, Math.round(((allDates.length - 40) / allDates.length) * 100)),
                end: 100
              }
            ]
          }
        : {})
    }
  })

  // ── 图6：全国胴体均重趋势 ──
  const chart6AvgWeightOption = computed(() => {
    const d = data()
    if (!d) return null

    const qtySeries = d.nationalSlaughterQuantity?.[0]
    const wtSeries = d.nationalSlaughterWeight?.[0]
    if (!qtySeries?.data?.length || !wtSeries?.data?.length) return null

    // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
    const qtyMap = new Map(qtySeries.data.map((p: any) => [p.date, p.value]))
    // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
    const wtMap = new Map(wtSeries.data.map((p: any) => [p.date, p.value]))

    const allDates = Array.from(new Set([...qtyMap.keys(), ...wtMap.keys()])).sort()
    const isMultiYear = allDates.length > 24

    const avgWtData = allDates.map((dt) => {
      const q = qtyMap.get(dt)
      const w = wtMap.get(dt)
      if (q == null || w == null || q === 0) return null
      return { date: dt, value: w / q }
    })

    return {
      tooltip: {
        trigger: 'axis',
        // eslint-disable-next-line @typescript-eslint/no-explicit-any -- echarts formatter/option 宽松类型（图表配置边界）
        formatter: (params: any) => {
          const p = Array.isArray(params) ? params[0] : params
          if (!p || p.value == null) return ''
          const v = Number(p.value)
          return `<strong>${formatTooltipDate(String(p.axisValue ?? ''), allDates)}</strong><br/>${p.marker} 胴体均重: <strong>${v.toFixed(1)} kg/头</strong>`
        }
      },
      legend: { data: ['胴体均重'], bottom: 0, textStyle: { fontSize: 11 } },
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
        name: '千克/头',
        scale: true,
        axisLabel: { formatter: (v: number) => v.toFixed(1) }
      },
      series: [
        {
          name: '胴体均重',
          type: 'line',
          data: avgWtData.map((item) => item?.value ?? null),
          smooth: true,
          connectNulls: true,
          symbol: 'none',
          lineStyle: { width: 2, color: '#9270CA' },
          itemStyle: { color: '#9270CA' },
          areaStyle: { opacity: 0.08, color: '#9270CA' },
          emphasis: { focus: 'series' }
        }
      ],
      grid: isMultiYear
        ? { top: 40, right: 20, bottom: 80, left: 60, containLabel: true }
        : { left: 60, right: 20, top: 40, bottom: 60, containLabel: true },
      ...(isMultiYear
        ? {
            dataZoom: [
              {
                type: 'slider',
                start: Math.max(0, Math.round(((allDates.length - 40) / allDates.length) * 100)),
                end: 100,
                bottom: 30,
                height: 16
              },
              {
                type: 'inside',
                start: Math.max(0, Math.round(((allDates.length - 40) / allDates.length) * 100)),
                end: 100
              }
            ]
          }
        : {})
    }
  })

  // ── 图9：犊牛 MS 体重 ──
  const cepeaBezerroPesoOption = computed(() => {
    const d = data()
    if (!d || !d.cepeaBezerroPeso.length) return null
    return buildAreaChart(d.cepeaBezerroPeso, '犊牛 MS 体重', undefined, {
      frequency: '日度',
      source: 'CEPEA',
      unit: 'kg'
    })
  })

  // ── 图10：牛生皮收购量（IBGE 1088，季度，用于鞣制）+ 申报企业数（右轴） ──
  const cattleHidesOption = computed(() => {
    const d = data()
    if (!d || !d.cattleHides?.length) return null
    const series = d.cattleHides[0]
    if (!series?.data?.length) return null

    // 右轴：申报企业数（Número de informantes）。量级与收购量差异极大（~70 vs ~850 万），
    // 必须双轴；无数据则只画收购量单线。
    const informants = d.cattleHidesInformants?.[0]
    const informantMap = new Map((informants?.data ?? []).map((p) => [p.date, p.value ?? null]))
    const hasInformants = informantMap.size > 0

    const allDates = Array.from(
      new Set([...series.data.map((p) => p.date), ...(informants?.data ?? []).map((p) => p.date)])
    ).sort()
    const isMultiYear = allDates.length > 24

    const hideMap = new Map(series.data.map((p) => [p.date, p.value ?? null]))
    const hideData = allDates.map((dt) => hideMap.get(dt) ?? null)
    const informantData = allDates.map((dt) => informantMap.get(dt) ?? null)

    return {
      tooltip: {
        trigger: 'axis',
        axisPointer: { type: 'cross' },

        // prettier-ignore
        formatter: (params: any) => { // eslint-disable-line @typescript-eslint/no-explicit-any
          if (!Array.isArray(params) || !params.length) return ''
          const date = formatTooltipDate(String(params[0].axisValue ?? ''), allDates)
          const lines = [`<strong>${date}</strong>`]
          for (const p of params) {
            if (p.value == null || isNaN(Number(p.value))) continue
            const v = Number(p.value)
            const unit = p.seriesName === '申报企业数' ? '家' : 'Unidades'
            lines.push(
              `${p.marker} ${p.seriesName}: <strong>${v.toLocaleString('zh-CN', { maximumFractionDigits: 0 })}</strong> ${unit}`
            )
          }
          return lines.join('<br/>')
        }
      },
      legend: {
        data: hasInformants ? ['牛生皮收购量', '申报企业数'] : ['牛生皮收购量'],
        bottom: 0,
        textStyle: { fontSize: 11 }
      },
      xAxis: {
        type: 'category',
        data: allDates,
        axisLabel: {
          rotate: allDates.length > 30 ? 45 : 0,
          formatter: (value: string) => formatXAxisDate(value, allDates)
        }
      },
      yAxis: [
        {
          type: 'value',
          name: 'Unidades',
          scale: true,
          axisLabel: {
            formatter: (v: number) => v.toLocaleString('zh-CN', { maximumFractionDigits: 0 })
          }
        },
        {
          type: 'value',
          name: '家',
          scale: true,
          axisLabel: {
            formatter: (v: number) => v.toLocaleString('zh-CN', { maximumFractionDigits: 0 })
          }
        }
      ],
      series: [
        {
          name: '牛生皮收购量',
          type: 'line',
          data: hideData,
          smooth: true,
          connectNulls: true,
          symbol: 'none',
          lineStyle: { width: 2, color: '#5B8FF9' },
          itemStyle: { color: '#5B8FF9' },
          areaStyle: { opacity: 0.08, color: '#5B8FF9' },
          emphasis: { focus: 'series' }
        },
        ...(hasInformants
          ? [
              {
                name: '申报企业数',
                type: 'line',
                yAxisIndex: 1,
                data: informantData,
                smooth: true,
                connectNulls: true,
                symbol: 'none',
                lineStyle: { width: 2, color: '#F6903D' },
                itemStyle: { color: '#F6903D' },
                emphasis: { focus: 'series' }
              }
            ]
          : [])
      ],
      grid: isMultiYear
        ? { top: 40, right: 60, bottom: 80, left: 70, containLabel: true }
        : { left: 70, right: 60, top: 40, bottom: 60, containLabel: true },
      ...(isMultiYear
        ? {
            dataZoom: [
              {
                type: 'slider',
                start: Math.max(0, Math.round(((allDates.length - 40) / allDates.length) * 100)),
                end: 100,
                bottom: 30,
                height: 16
              },
              {
                type: 'inside',
                start: Math.max(0, Math.round(((allDates.length - 40) / allDates.length) * 100)),
                end: 100
              }
            ]
          }
        : {})
    }
  })

  // ── 图表数量 ──
  const chartCount = computed(() => {
    let n = 0
    if (stateChartOption.value) n++
    if (chart1UnitsOption.value) n++
    if (categoryOption.value) n++
    if (cepeaBezerroPesoOption.value) n++
    if (cattleHidesOption.value) n++
    return n
  })

  return {
    slaughterMode,
    slaughterFrequency,
    stateChartUnit,
    stateChartTitle,
    stateChartMeta,
    stateChartOption,
    chart1UnitsTitle,
    chart1UnitsMeta,
    chart1UnitsOption,
    categoryUnit,
    categoryTitle,
    categoryMeta,
    categoryOption,
    chart5NationalDualOption,
    chart6AvgWeightOption,
    cepeaBezerroPesoOption,
    cattleHidesOption,
    chartCount
  }
}
