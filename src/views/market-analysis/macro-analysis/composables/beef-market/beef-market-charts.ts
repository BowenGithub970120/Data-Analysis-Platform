/**
 * useBeefMarketAnalysis 拆分模块 — 各图表的 ECharts 配置计算属性
 *
 * 入参为数据层 composable 的返回值 + 展示日期区间读取器（巴西出口图按周期控制器裁剪）。
 */
import { computed } from 'vue'
import type { ComputedRef, Ref } from 'vue'
import type { EChartsCoreOption } from 'echarts'
import { CHART_COLORS, CHART_GROUPS } from './chart-groups'
import { createBaseOption, cssVar } from './chart-base'
import { alignSeries } from './series-utils'
import { buildBeefPorkComparison, buildImportedBeefPorkComparison } from './beef-pork-chart'
import type { MacroTimeSeries } from './types'

export interface BeefMarketChartsContext {
  dates: ComputedRef<string[]> | Ref<string[]>
  allData: Ref<Record<string, MacroTimeSeries>>
  importedBeef8pc: Ref<{ dates: string[]; values: (number | null)[] }>
  brazilExportData: Ref<{
    dates: string[]
    quantity: (number | null)[]
    price: (number | null)[]
    unit_quantity: string
    unit_price: string
  } | null>
  getDisplayDateStart: () => string
  getDisplayDateEnd: () => string
}

export function useBeefMarketCharts(ctx: BeefMarketChartsContext) {
  const { dates, allData, importedBeef8pc, brazilExportData } = ctx

  /** 图1：全球主要产牛国活牛价格指数对比 */
  const liveCattlePriceOption = computed<EChartsCoreOption>(() => {
    const group = CHART_GROUPS[0]
    const seriesData = group.factorNames.map((name) => ({
      name,
      data: alignSeries(dates.value, allData.value[name])
    }))
    return createBaseOption(group.title, dates.value, seriesData)
  })

  /** 图2：各国牛屠宰量分图（乌拉圭 + 阿根廷） */
  const slaughterSubOptions = computed<EChartsCoreOption[]>(() => {
    const group = CHART_GROUPS[1]
    if (!group.subGroups) return []

    return group.subGroups.map((sg) => {
      const seriesData = sg.factorNames.map((name) => ({
        name,
        data: alignSeries(dates.value, allData.value[name])
      }))
      return createBaseOption(sg.title, dates.value, seriesData, {
        title: {
          text: sg.title,
          left: 'center',
          top: 4,
          textStyle: {
            fontSize: 13,
            fontWeight: 600,
            color: cssVar('--el-text-color-primary', '#303133')
          }
        }
        // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
      } as any)
    })
  })

  /** 图3：全球主要国家牛肉总出口量 */
  const globalExportOption = computed<EChartsCoreOption>(() => {
    const group = CHART_GROUPS[2]
    const seriesData = group.factorNames.map((name) => ({
      name,
      data: alignSeries(dates.value, allData.value[name])
    }))
    return createBaseOption(group.title, dates.value, seriesData)
  })

  /** 图4：主要国家对华牛肉出口量 */
  const chinaExportOption = computed<EChartsCoreOption>(() => {
    const group = CHART_GROUPS[3]
    const seriesData = group.factorNames.map((name) => ({
      name,
      data: alignSeries(dates.value, allData.value[name])
    }))
    return createBaseOption(group.title, dates.value, seriesData)
  })

  /** 图5：主要国家对华牛肉出口均价对比 */
  const chinaExportPriceOption = computed<EChartsCoreOption>(() => {
    const group = CHART_GROUPS[4]
    const seriesData = group.factorNames.map((name) => ({
      name,
      data: alignSeries(dates.value, allData.value[name])
    }))
    return createBaseOption(group.title, dates.value, seriesData, {
      yAxis: {
        type: 'value',
        name: '美元/吨',
        axisLabel: {
          formatter: (val: number) => val?.toFixed(2) ?? val
        }
      }
      // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
    } as any)
  })

  /** 图6：牛肉批发价格走势（叠加进口八件套、价差折线、比值折线）
   *  左轴①（元/公斤）：牛肉批发价格
   *  左轴②（元/公斤，offset 55）：进口八件套中位数（独立轴）
   *  右轴①：批发/八件套比值 折线（锚定右轴，scale:true 不强制从 0 起）
   *  右轴②（offset 50）：批发-八件套价差 折线（独立轴，scale:true 不强制从 0 起）
   */
  const wholesalePriceOption = computed<EChartsCoreOption>(() => {
    const group = CHART_GROUPS[5]
    const wholesale = alignSeries(dates.value, allData.value['牛肉批发价格'])
    const imported = alignSeries(dates.value, {
      factorName: '进口牛肉八件套中位数',
      dates: importedBeef8pc.value.dates,
      values: importedBeef8pc.value.values,
      unit: '元/公斤',
      source: '必孚数据'
    } as MacroTimeSeries)

    // 价差（元/公斤）= 批发 − 八件套
    const diff = dates.value.map((_, i) => {
      const a = wholesale[i]
      const b = imported[i]
      if (a == null || b == null || isNaN(Number(a)) || isNaN(Number(b))) return null
      return Number(a) - Number(b)
    })
    // 比值 = 批发 ÷ 八件套
    const ratio = dates.value.map((_, i) => {
      const a = wholesale[i]
      const b = imported[i]
      if (a == null || b == null || isNaN(Number(a)) || isNaN(Number(b)) || Number(b) === 0)
        return null
      return Number(a) / Number(b)
    })

    const series = [
      {
        name: '牛肉批发价格',
        type: 'line',
        yAxisIndex: 0,
        data: wholesale,
        smooth: true,
        connectNulls: true,
        lineStyle: { color: CHART_COLORS[0], width: 1.5 },
        itemStyle: { color: CHART_COLORS[0] },
        symbol: 'none'
      },
      {
        name: '进口牛肉八件套中位数',
        type: 'line',
        yAxisIndex: 1,
        data: imported,
        smooth: true,
        connectNulls: true,
        lineStyle: { color: CHART_COLORS[1], width: 1.5 },
        itemStyle: { color: CHART_COLORS[1] },
        symbol: 'none'
      },
      {
        name: '批发-八件套价差',
        type: 'line',
        yAxisIndex: 3,
        data: diff,
        smooth: true,
        connectNulls: true,
        lineStyle: { color: 'rgba(230,162,60,0.9)', width: 1.5 },
        itemStyle: { color: 'rgba(230,162,60,0.9)' },
        symbol: 'none'
      },
      {
        name: '批发/八件套比值',
        type: 'line',
        yAxisIndex: 2,
        data: ratio,
        smooth: true,
        connectNulls: true,
        lineStyle: { color: '#909399', width: 1.5, type: 'dashed' },
        itemStyle: { color: '#909399' },
        symbol: 'none'
      }
    ]

    return createBaseOption(group.title, dates.value, [], {
      legend: {
        data: series.map((s) => s.name),
        bottom: 0,
        type: 'scroll',
        textStyle: { fontSize: 11 }
      },
      grid: {
        left: '5%',
        right: '3%',
        bottom: 60,
        top: 50,
        containLabel: true
      },
      tooltip: {
        trigger: 'axis',
        axisPointer: { type: 'cross' },
        formatter: (params: Record<string, unknown>) => {
          if (!Array.isArray(params) || !params.length) return ''
          const date = params[0].axisValue ?? ''
          const lines = [`<strong>${date}</strong>`]
          for (const p of params) {
            if (p.value == null || isNaN(Number(p.value))) continue
            const v = Number(p.value)
            const digits = p.seriesName === '批发/八件套比值' ? 3 : 2
            const unit = p.seriesName === '批发/八件套比值' ? '' : ' 元/公斤'
            lines.push(`${p.marker} ${p.seriesName}: <strong>${v.toFixed(digits)}${unit}</strong>`)
          }
          return lines.join('<br/>')
        }
      },
      yAxis: [
        {
          // 左轴①：牛肉批发价格
          type: 'value',
          name: '牛肉 元/公斤',
          position: 'left',
          scale: true,
          axisLabel: { formatter: (val: number) => val?.toFixed(0) ?? val }
        },
        {
          // 左轴②：八件套中位数（offset向右偏移）
          type: 'value',
          name: '八件套 元/公斤',
          position: 'left',
          offset: 55,
          scale: true,
          splitLine: { show: false },
          axisLabel: { formatter: (val: number) => val?.toFixed(0) ?? val }
        },
        {
          // 右轴①：比值
          type: 'value',
          name: '比值',
          position: 'right',
          scale: true,
          splitLine: { show: false },
          axisLabel: { formatter: (val: number) => val?.toFixed(1) ?? val }
        },
        {
          // 右轴②：价差（offset）
          type: 'value',
          name: '价差 元/公斤',
          position: 'right',
          offset: 50,
          scale: true,
          splitLine: { show: false },
          axisLabel: { formatter: (val: number) => val?.toFixed(0) ?? val }
        }
      ],
      series
      // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
    } as any)
  })

  /** 图7：海运市场指数对比 */
  const shippingIndexOption = computed<EChartsCoreOption>(() => {
    const group = CHART_GROUPS[6]
    const seriesData = group.factorNames.map((name) => ({
      name,
      data: alignSeries(dates.value, allData.value[name])
    }))
    return createBaseOption(group.title, dates.value, seriesData)
  })

  /** 图8：巴西牛肉出口 — 左轴出口数量(千吨)，右轴出口单价(美元/吨) */
  const brazilExportOption = computed<EChartsCoreOption>(() => {
    const raw = brazilExportData.value
    if (!raw || !raw.dates.length) {
      return {
        title: {
          text: '巴西牛肉出口',
          left: 'center',
          top: 4,
          textStyle: {
            fontSize: 14,
            fontWeight: 600,
            color: cssVar('--el-text-color-primary', '#303133')
          }
        },
        xAxis: { type: 'category', data: [] },
        yAxis: [{ type: 'value' }, { type: 'value' }],
        series: []
      } as EChartsCoreOption
    }

    // 按数据周期控制器裁剪
    const dateStart = ctx.getDisplayDateStart()
    const dateEnd = ctx.getDisplayDateEnd()
    const keptIndices: number[] = raw.dates
      .map((d, i) => ({ d, i }))
      .filter(({ d }) => (!dateStart || d >= dateStart) && (!dateEnd || d <= dateEnd))
      .map(({ i }) => i)
    if (!keptIndices.length) {
      return {
        title: {
          text: '巴西牛肉出口',
          left: 'center',
          top: 4,
          textStyle: {
            fontSize: 14,
            fontWeight: 600,
            color: cssVar('--el-text-color-primary', '#303133')
          }
        },
        xAxis: { type: 'category', data: [] },
        yAxis: [{ type: 'value' }, { type: 'value' }],
        series: []
      } as EChartsCoreOption
    }
    const chartDates = keptIndices.map((i) => raw.dates[i])
    const quantity = keptIndices.map((i) => raw.quantity[i])
    const price = keptIndices.map((i) => raw.price[i])

    const colorQuantity = '#1890ff'
    const colorPrice = '#fa8c16'

    return {
      title: {
        text: '巴西牛肉出口',
        subtext: '更新频率：月度',
        left: 'center',
        top: 4,
        textStyle: {
          fontSize: 14,
          fontWeight: 600,
          color: cssVar('--el-text-color-primary', '#303133')
        },
        subtextStyle: { fontSize: 11, color: cssVar('--el-text-color-secondary', '#909399') }
      },
      tooltip: {
        trigger: 'axis',
        axisPointer: { type: 'cross' },
        // eslint-disable-next-line @typescript-eslint/no-explicit-any -- echarts formatter/option 宽松类型（图表配置边界）
        formatter: (params: any[]) => {
          if (!Array.isArray(params) || !params.length) return ''
          const date = params[0].axisValue ?? ''
          const lines = [`<strong>${date}</strong>`]
          for (const p of params) {
            if (p.value == null || isNaN(Number(p.value))) continue
            const unit = p.seriesName === '出口数量' ? raw.unit_quantity : raw.unit_price
            lines.push(
              `${p.marker} ${p.seriesName}: <strong>${Number(p.value).toFixed(2)}</strong> ${unit}`
            )
          }
          return lines.join('<br/>')
        }
      },
      legend: {
        data: ['出口数量', '出口单价'],
        bottom: 0,
        type: 'scroll',
        textStyle: { fontSize: 11 }
      },
      grid: { left: '3%', right: '4%', bottom: 60, top: 50, containLabel: true },
      xAxis: {
        type: 'category',
        data: chartDates,
        boundaryGap: false,
        axisLabel: { fontSize: 11 }
      },
      yAxis: [
        {
          type: 'value',
          name: `出口数量(${raw.unit_quantity})`,
          position: 'left',
          axisLabel: { fontSize: 11, formatter: (val: number) => val?.toFixed(0) ?? val },
          axisLine: { lineStyle: { color: colorQuantity } }
        },
        {
          type: 'value',
          name: `出口单价(${raw.unit_price})`,
          position: 'right',
          axisLabel: { fontSize: 11, formatter: (val: number) => val?.toFixed(0) ?? val },
          axisLine: { lineStyle: { color: colorPrice } },
          splitLine: { show: false }
        }
      ],
      dataZoom: [
        { type: 'slider', start: 0, end: 100, bottom: 32, height: 16 },
        { type: 'inside', start: 0, end: 100 }
      ],
      series: [
        {
          name: '出口数量',
          type: 'line',
          data: quantity,
          smooth: true,
          connectNulls: true,
          yAxisIndex: 0,
          lineStyle: { color: colorQuantity, width: 1.5 },
          itemStyle: { color: colorQuantity },
          symbol: 'none'
        },
        {
          name: '出口单价',
          type: 'line',
          data: price,
          smooth: true,
          connectNulls: true,
          yAxisIndex: 1,
          lineStyle: { color: colorPrice, width: 1.5 },
          itemStyle: { color: colorPrice },
          symbol: 'none'
        }
      ]
    } as EChartsCoreOption
  })

  return {
    liveCattlePriceOption,
    slaughterSubOptions,
    globalExportOption,
    chinaExportOption,
    chinaExportPriceOption,
    wholesalePriceOption,
    shippingIndexOption,
    brazilExportOption,
    beefPorkComparisonOption: computed<EChartsCoreOption>(() =>
      buildBeefPorkComparison(dates.value, allData.value)
    ),
    /** 进口牛肉（八件套中位数）vs 猪肉 批发价格对比：与牛肉vs猪肉对比图同构，放在其左侧 */
    importedBeefPorkComparisonOption: computed<EChartsCoreOption>(() =>
      buildImportedBeefPorkComparison(dates.value, allData.value, importedBeef8pc.value)
    )
  }
}
