/**
 * useArgentinaLiveCattleCharts 拆分模块 — MAG 流量 / 结构类图表
 *
 * 覆盖：MAG-1a 入场头数与总交易额双轴、MAG-1b INMAG×IGMAG 指数、
 *       MAG-2 六大品类均价、MAG-3 牛只流动堆积、MAG-4 省份入场饼图、
 *       MAG-6 按委托商入场分布（绝对值 / 占比）。
 */
import { getCssVar } from '@/utils/ui/colors'
import { computed } from 'vue'
import type { PriceSeries } from '@/types/cattle-global'
import type { ArgentinaDashboardData } from '@/utils/cattle-global/argentina-data'
import {
  MAG_CATEGORIA_LABELS,
  MAG_PROVINCIA_LABELS,
  resolveConsignatarioLabel
} from '@/utils/cattle-global/argentina-labels'
import {
  buildMultiLineChart,
  buildStackedLineChart,
  buildDualAxisLineChart
} from '@/utils/cattle-global/echarts-builder'
import { formatTooltipDate, formatXAxisDate } from '@/utils/cattle-global/date-format'
import type { ArgentinaChartControls } from './series-selection'

export function useArgentinaMagFlowCharts(
  data: () => ArgentinaDashboardData,
  controls: ArgentinaChartControls
) {
  // ── MAG-1a: 入场头数 + 总交易额 双轴折线图 ──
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

  // ── MAG-1b: INMAG × IGMAG 指数对比 ──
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

    const inmagData = allDates.map((date) => inmagMap.get(date) ?? null)
    const igmagData = allDates.map((date) => igmagMap.get(date) ?? null)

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
          lineStyle: { width: 2, color: getCssVar('--art-primary') || '#5b8def' },
          itemStyle: { color: getCssVar('--art-primary') || '#5b8def' },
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
          lineStyle: { width: 2, color: getCssVar('--art-error') || '#ef4444' },
          itemStyle: { color: getCssVar('--art-error') || '#ef4444' },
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
    const _caidosArr = md['caidos'] as number[] | undefined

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

    const isShare = controls.consignatarioMode.value === 'share'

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

  return {
    mag1aOption,
    mag1bOption,
    magCategoriaOption,
    magMovimientosOption,
    magProvinciaOption,
    magConsignatarioOption
  }
}
