<!--
  BrazilTradeSection — 巴西出口快照段
  原属 BrazilUpstream 的 A3/A4/A5 图表：出口金额/进口金额/净贸易差额
  + SECEX 运输方式/海关口岸/运费趋势堆积折线图
-->
<template>
  <ChainSection
    chain="export"
    title="S5 出口"
    :count="chartCount"
    :open="open"
    @update:open="(v: boolean) => $emit('update:open', v)"
  >
    <!-- 巴西牛肉相关品类进出口金额 堆积面积图（出口+进口合并，不区分流向） -->
    <ChartTableCard
      v-if="comtradeBeefCombinedOption"
      title="巴西牛肉相关品类进出口金额"
      :meta="{
        frequency: '年度',
        source: 'UN Comtrade',
        unit: 'USD',
        updateFrequency: '每日（交易日），滞后1天'
      }"
      :option="comtradeBeefCombinedOption"
      height="360px"
    />
    <el-alert
      v-else-if="comtradeBeefNote"
      type="warning"
      :closable="false"
      show-icon
      :title="'巴西牛肉相关品类进出口金额'"
      :description="comtradeBeefNote"
    />

    <!-- SECEX 月度出口额 vs 进口额 堆积面积图（合并出口+进口） -->
    <ChartTableCard
      v-if="secexStackedOption"
      title="巴西牛肉月度出口额 vs 进口额"
      :meta="{
        frequency: '月度',
        source: 'SECEX',
        unit: 'USD',
        updateFrequency: '每日（交易日），滞后1天'
      }"
      :option="secexStackedOption"
      height="360px"
    >
      <template #actions>
        <el-radio-group v-model="secexFlowFilter" size="small">
          <el-radio-button value="export">出口</el-radio-button>
          <el-radio-button value="import">进口</el-radio-button>
        </el-radio-group>
        <el-radio-group v-model="secexStackedHsLevel" size="small" style="margin-left: 8px">
          <el-radio-button value="hs6">HS6</el-radio-button>
          <el-radio-button value="hs8">HS8</el-radio-button>
        </el-radio-group>
      </template>
    </ChartTableCard>

    <!-- SECEX 月度进出口额（净额）合并多线图 -->
    <ChartTableCard
      v-if="secexNetExportOption"
      title="巴西牛肉月度进出口额（净额）"
      :meta="{
        frequency: '月度',
        source: 'SECEX',
        unit: 'USD',
        updateFrequency: '每日（交易日），滞后1天'
      }"
      :option="secexNetExportOption"
      :chart-events="secexChartEvents"
      height="360px"
    >
      <template #actions>
        <el-radio-group v-model="secexNetExportHsLevel" size="small">
          <el-radio-button value="hs6">HS6</el-radio-button>
          <el-radio-button value="hs8">HS8</el-radio-button>
        </el-radio-group>
      </template>
    </ChartTableCard>

    <!-- GAP1：SECEX 月度出口量(吨) 堆积面积图（合并出口+进口，HS6/HS8 切换） -->
    <ChartTableCard
      v-if="secexVolumeOption"
      title="巴西牛肉出口量(吨, 按HS编码)"
      :meta="{
        frequency: '月度',
        source: 'SECEX',
        unit: '吨',
        updateFrequency: '每日（交易日），滞后1天'
      }"
      :option="secexVolumeOption"
      height="360px"
    >
      <template #actions>
        <el-radio-group v-model="secexFlowFilter" size="small">
          <el-radio-button value="export">出口</el-radio-button>
          <el-radio-button value="import">进口</el-radio-button>
        </el-radio-group>
        <el-radio-group v-model="secexStackedHsLevel" size="small" style="margin-left: 8px">
          <el-radio-button value="hs6">HS6</el-radio-button>
          <el-radio-button value="hs8">HS8</el-radio-button>
        </el-radio-group>
      </template>
    </ChartTableCard>

    <!-- SECEX 运输方式分布（按贸易额）堆积折线图（支持进出口切换） -->
    <ChartTableCard
      v-if="secexTransportStackedOption"
      title="运输方式分布（按贸易额）"
      :meta="{
        frequency: '月度',
        source: 'SECEX',
        unit: 'USD',
        updateFrequency: '每日（交易日），滞后1天'
      }"
      :option="secexTransportStackedOption"
      height="360px"
    >
      <template #actions>
        <el-radio-group v-model="transportFlowFilter" size="small">
          <el-radio-button value="export">出口</el-radio-button>
          <el-radio-button value="import">进口</el-radio-button>
        </el-radio-group>
      </template>
    </ChartTableCard>

    <!-- SECEX 海关口岸排行 Top 10 堆积折线图 -->
    <ChartTableCard
      v-if="secexCustomsStackedOption"
      title="海关口岸排行 Top 10"
      :meta="{
        frequency: '月度',
        source: 'SECEX',
        unit: 'USD',
        updateFrequency: '每日（交易日），滞后1天'
      }"
      :option="secexCustomsStackedOption"
      height="380px"
    />

    <!-- SECEX 运费 & 保险费趋势 堆积折线图 -->
    <ChartTableCard
      v-if="secexFreightTrendOption"
      title="运费 & 保险费趋势"
      :meta="{
        frequency: '月度',
        source: 'SECEX',
        unit: 'USD',
        updateFrequency: '每日（交易日），滞后1天'
      }"
      :option="secexFreightTrendOption"
      height="380px"
    />
  </ChainSection>
</template>

<script setup lang="ts">
  defineOptions({ name: 'BrazilTradeSection' })

  import { computed, ref } from 'vue'
  import { nextTick } from 'vue'
  import type { EChartsCoreOption } from 'echarts/core'
  import type { BrazilAggregatedData, PriceSeries } from '@/types/cattle-global'
  import ChainSection from '../charts/ChainSection.vue'
  import ChartTableCard from '../../../_shared/ChartTableCard.vue'
  import { buildStackedLineChart } from '@/utils/cattle-global/echarts-builder'
  import { PALETTE } from '@/utils/cattle-global/echarts/common'
  import { formatXAxisDate, formatTooltipDate } from '@/utils/cattle-global/date-format'

  const props = defineProps<{
    data: BrazilAggregatedData
    open: boolean
  }>()

  defineEmits<{
    'update:open': [v: boolean]
  }>()

  // ═══════════════════════════════════════════════════
  // 图3：Comtrade 品类进出口金额合并堆积面积图（出口+进口合并，不区分流向）
  // ═══════════════════════════════════════════════════
  const comtradeBeefCombinedOption = computed(() => {
    const d = props.data
    if (!d) return null
    const series = d.comtradeBeefCategory || []
    if (!series.length) return null
    return buildStackedLineChart(series, '', {
      frequency: '年度',
      source: 'UN Comtrade',
      unit: 'USD'
    })
  })

  // 空态提示：Comtrade 品类数据缺失时显示（数据层回归，需重跑爬虫）
  const comtradeBeefNote = computed(() => {
    const d = props.data
    return d?.comtradeDataNote ?? null
  })

  // ═══════════════════════════════════════════════════
  // 图1：SECEX 出口+进口合并堆积面积图 + 按钮切换
  //   图类型与品类图（comtradeBeefCombined）一致：buildStackedLineChart
  //   默认展示出口，支持切换进口，去掉"-出口"/"-进口"后缀
  // ═══════════════════════════════════════════════════
  const secexFlowFilter = ref<'export' | 'import'>('export')
  const secexStackedHsLevel = ref<'hs6' | 'hs8'>('hs6')

  const secexStackedOption = computed(() => {
    const d = props.data
    if (!d) return null
    const hs8Source = d.secexCombinedHs8
    const hs6Source = d.secexCombined
    const source: PriceSeries[] =
      secexStackedHsLevel.value === 'hs8' && hs8Source?.length ? hs8Source : hs6Source
    if (!source?.length) return null

    // 按 flow 过滤，去掉 -出口/-进口 后缀
    const filter = secexFlowFilter.value
    const filtered: PriceSeries[] = []
    for (const s of source) {
      if (filter === 'export' && s.name.endsWith('-出口')) {
        filtered.push({ ...s, name: s.name.slice(0, -3) })
      } else if (filter === 'import' && s.name.endsWith('-进口')) {
        filtered.push({ ...s, name: s.name.slice(0, -3) })
      }
    }
    if (!filtered.length) return null

    return buildStackedLineChart(filtered, '', {
      frequency: '月度',
      source: 'SECEX',
      unit: 'USD'
    })
  })

  // ═══════════════════════════════════════════════════
  // GAP1：SECEX 出口量(吨) 堆积面积图（复用出口/进口 + HS6/HS8 控件）
  //   逻辑与 secexStackedOption 一致，仅数据源换成 secexVolumeByHs/Hs8，
  //   单位改为吨，去掉"-出口"/"-进口"后缀。
  // ═══════════════════════════════════════════════════
  const secexVolumeOption = computed(() => {
    const d = props.data
    if (!d) return null
    const hs8Source = d.secexVolumeByHs8
    const hs6Source = d.secexVolumeByHs
    const source: PriceSeries[] =
      secexStackedHsLevel.value === 'hs8' && hs8Source?.length ? hs8Source : hs6Source
    if (!source?.length) return null

    const filter = secexFlowFilter.value
    const filtered: PriceSeries[] = []
    for (const s of source) {
      if (filter === 'export' && s.name.endsWith('-出口')) {
        filtered.push({ ...s, name: s.name.slice(0, -3) })
      } else if (filter === 'import' && s.name.endsWith('-进口')) {
        filtered.push({ ...s, name: s.name.slice(0, -3) })
      }
    }
    if (!filtered.length) return null

    return buildStackedLineChart(filtered, '', {
      frequency: '月度',
      source: 'SECEX',
      unit: '吨'
    })
  })

  /**
   * SECEX 图例联动（仅图2：净出口图）：
   *   图例名是 baseName（如"活牛"），series name 是 "活牛-出口"/"活牛-进口"。
   *   点击图例 baseName 时，按 _secexGroup 同时切换出口+进口线的显隐。
   *
   *   使用 computed 确保每个图表有独立的事件处理器实例，
   *   避免共享对象引用导致的跨图干扰。
   */
  const secexChartEvents = computed(() => ({
    // eslint-disable-next-line @typescript-eslint/no-explicit-any -- echarts formatter/option 宽松类型（图表配置边界）
    legendselectchanged: (params: any, chartInstance: any) => {
      if (!chartInstance) return
      const { name, selected } = params
      if (name == null || selected == null) return

      const isVisible = selected[name] === true
      const currentOption = chartInstance.getOption()
      const seriesArr = currentOption?.series ?? []

      // 防御：检查 chartInstance 是否包含 _secexGroup 元数据，
      // 如果不包含（说明不是净出口图），直接跳过
      // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
      const hasSecexGroup = seriesArr.some((s: any) => s._secexGroup != null)
      if (!hasSecexGroup) return

      // 遍历所有 series，找到 _secexGroup === name 的项联动显隐
      for (const s of seriesArr) {
        if (s._secexGroup === name) {
          if (isVisible) {
            chartInstance.dispatchAction({ type: 'legendSelect', name: s.name })
          } else {
            chartInstance.dispatchAction({ type: 'legendUnSelect', name: s.name })
          }
        }
      }
    }
  }))

  // ═══════════════════════════════════════════════════
  // 图2：SECEX 净出口图
  //   图例只显示编码名（如"活牛"），不显示-出口/-进口
  //   tooltip 按编码分组显示：出口值、进口值、净额（出口-进口）
  //   图例联动：点击编码名同时控制出口+进口两条线
  // ═══════════════════════════════════════════════════
  const secexNetExportHsLevel = ref<'hs6' | 'hs8'>('hs6')

  const secexNetExportOption = computed(() => {
    const d = props.data
    if (!d) return null
    const hs8Source = d.secexCombinedHs8
    const hs6Source = d.secexCombined

    // 确定数据源：如果用户选了 HS8 但数据为空，自动降级到 HS6
    let source: PriceSeries[]
    if (secexNetExportHsLevel.value === 'hs8') {
      if (hs8Source?.length) {
        source = hs8Source
      } else {
        // HS8 无数据：自动 fallback 到 HS6，同时异步重置 ref 保持 UI 一致
        source = hs6Source
        nextTick(() => {
          secexNetExportHsLevel.value = 'hs6'
        })
      }
    } else {
      source = hs6Source
    }
    if (!source?.length) return null

    // 收集所有日期
    const allDatesRaw = Array.from(new Set(source.flatMap((s) => s.data.map((p) => p.date)))).sort()

    // 按编码名分组：同编码的出口+进口一对
    const groupMap = new Map<string, { exp?: PriceSeries; imp?: PriceSeries }>()
    for (const s of source) {
      const isExport = s.name.endsWith('-出口')
      const isImport = s.name.endsWith('-进口')
      const baseName = isExport ? s.name.slice(0, -3) : isImport ? s.name.slice(0, -3) : s.name
      if (!groupMap.has(baseName)) groupMap.set(baseName, {})
      const entry = groupMap.get(baseName)!
      if (isExport) entry.exp = s
      else if (isImport) entry.imp = s
    }

    // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
    const chartSeries: any[] = []
    const legendNames: string[] = [] // 图例只放编码名
    let colorIdx = 0
    for (const [baseName, { exp, imp }] of groupMap) {
      if (!exp || !imp) continue // 必须同时有出口和进口
      const color = PALETTE[colorIdx % PALETTE.length]
      legendNames.push(baseName)

      // 占位 series：让图例有颜色标记（name=baseName 匹配 legend.data）
      // silent: true 让它不参与 tooltip，避免干扰
      chartSeries.push({
        name: baseName,
        type: 'line',
        data: [],
        silent: true,
        lineStyle: { color },
        itemStyle: { color }
      })

      // 出口线 — 不显示在图例中
      const expValueMap = new Map(exp.data.map((p) => [p.date, p.value]))
      chartSeries.push({
        name: `${baseName}-出口`,
        type: 'line',
        data: allDatesRaw.map((d) => expValueMap.get(d) ?? null),
        smooth: true,
        connectNulls: true,
        symbol: 'none',
        lineStyle: { width: 1.5, color, type: 'solid' as const },
        itemStyle: { color },
        emphasis: { focus: 'none' },
        _secexGroup: baseName,
        _secexFlow: 'export',
        legendHoverLink: false,
        showInLegend: false
      })

      // 进口线 — 不显示在图例中
      const impValueMap = new Map(imp.data.map((p) => [p.date, p.value]))
      chartSeries.push({
        name: `${baseName}-进口`,
        type: 'line',
        data: allDatesRaw.map((d) => impValueMap.get(d) ?? null),
        smooth: true,
        connectNulls: true,
        symbol: 'none',
        lineStyle: { width: 1.5, color, type: 'dashed' as const },
        itemStyle: { color },
        emphasis: { focus: 'none' },
        _secexGroup: baseName,
        _secexFlow: 'import',
        legendHoverLink: false,
        showInLegend: false
      })
      colorIdx++
    }

    const isMultiYear = allDatesRaw.length > 24

    return {
      tooltip: {
        trigger: 'axis',
        axisPointer: { type: 'cross' },
        // eslint-disable-next-line @typescript-eslint/no-explicit-any -- echarts formatter/option 宽松类型（图表配置边界）
        formatter: (params: any) => {
          if (!Array.isArray(params) || !params.length) return ''
          const rawDate = formatTooltipDate(String(params[0].axisValue ?? ''), allDatesRaw)
          const lines = [`<strong>${rawDate}</strong>`]

          // 按 seriesName 去后缀后分组：从 "活牛-出口"/"活牛-进口" 提取 "活牛"
          // 不再依赖 _secexGroup/_secexFlow 自定义属性（ECharts tooltip params 可能不保留）
          const groups = new Map<string, { exp?: number; imp?: number; color?: string }>()
          for (const p of params) {
            const sn = p.seriesName || ''
            // 跳过占位 series（没有 -出口/-进口 后缀）
            if (!sn.endsWith('-出口') && !sn.endsWith('-进口')) continue
            const val = Number(p.value)
            if (val == null || isNaN(val)) continue

            const isExport = sn.endsWith('-出口')
            const groupName = isExport ? sn.slice(0, -3) : sn.slice(0, -3)

            if (!groups.has(groupName)) groups.set(groupName, {})
            const entry = groups.get(groupName)!
            if (isExport) {
              entry.exp = val
              entry.color = p.color
            } else {
              entry.imp = val
              entry.color = p.color
            }
          }

          if (groups.size === 0) {
            return `<strong>${rawDate}</strong><br/>无数据`
          }

          for (const [groupName, { exp, imp, color }] of groups) {
            const ev = exp != null ? exp.toLocaleString() : '-'
            const iv = imp != null ? imp.toLocaleString() : '-'
            const netVal = exp != null && imp != null ? (exp - imp).toLocaleString() : '-'
            const marker = color
              ? `<span style="display:inline-block;width:10px;height:10px;border-radius:2px;background:${color};margin-right:4px;vertical-align:middle"></span>`
              : ''
            lines.push(`${marker} <strong>${groupName}</strong>`)
            lines.push(`&nbsp;&nbsp;出口: <strong>${ev}</strong>`)
            lines.push(`&nbsp;&nbsp;进口: <strong>${iv}</strong>`)
            lines.push(`&nbsp;&nbsp;出口-进口: <strong>${netVal}</strong>`)
          }
          return lines.join('<br/>')
        }
      },
      legend: {
        bottom: 0,
        type: 'scroll',
        textStyle: { fontSize: 11 },
        // 图例只显示编码名
        data: legendNames
      },
      xAxis: {
        type: 'category',
        data: allDatesRaw,
        axisLabel: {
          rotate: allDatesRaw.length > 30 ? 45 : 0,
          formatter: (value: string) => formatXAxisDate(value, allDatesRaw)
        }
      },
      yAxis: { type: 'value', scale: true },
      series: chartSeries,
      grid: isMultiYear
        ? { left: 60, right: 20, top: 40, bottom: 60, containLabel: true }
        : { right: 20, top: 40, bottom: 60, containLabel: true },
      ...(isMultiYear
        ? { dataZoom: [{ type: 'slider', start: 0, end: 100, bottom: 20 }, { type: 'inside' }] }
        : {})
    } as EChartsCoreOption
  })

  // ═══ SECEX 运输方式堆积折线图（支持进出口切换） ═══
  const transportFlowFilter = ref<'export' | 'import'>('export')

  const secexTransportStackedOption = computed(() => {
    const d = props.data
    if (!d || !d.secexTransportByFlow?.length) return null
    // 按进出口过滤
    const suffix = transportFlowFilter.value === 'export' ? '-出口' : '-进口'
    const filtered = d.secexTransportByFlow
      .filter((s) => s.name.endsWith(suffix))
      .map((s) => ({ ...s, name: s.name.replace(suffix, '') }))
    if (!filtered.length) return null
    return buildStackedLineChart(filtered, '', {
      frequency: '月度',
      source: 'SECEX',
      unit: 'USD'
    })
  })

  // ═══ SECEX 海关口岸堆积折线图 ═══
  const secexCustomsStackedOption = computed(() => {
    const d = props.data
    if (!d || !d.secexCustomsTop?.length) return null
    return buildStackedLineChart(d.secexCustomsTop, '', {
      frequency: '月度',
      source: 'SECEX',
      unit: 'USD'
    })
  })

  // ═══ SECEX 运费 & 保险费趋势 — 普通折线图 + 双Y轴 ═══
  const secexFreightTrendOption = computed(() => {
    const d = props.data
    if (!d || !d.secexFreightTrend?.length) return null

    const series = d.secexFreightTrend // [{name:'运费(Freight)', data:[...]}, {name:'保险费(Insurance)', data:[...]}]
    const allDatesRaw = Array.from(new Set(series.flatMap((s) => s.data.map((p) => p.date)))).sort()
    const isMultiYear = allDatesRaw.length > 24

    const chartSeries = series.map((s, i) => {
      const valueMap = new Map(s.data.map((p) => [p.date, p.value]))
      return {
        name: s.name,
        type: 'line' as const,
        data: allDatesRaw.map((date) => valueMap.get(date) ?? null),
        smooth: true,
        connectNulls: true,
        symbol: 'none',
        yAxisIndex: i, // 运费用左轴(0)，保险费用右轴(1)
        lineStyle: { width: 2, color: PALETTE[i] },
        itemStyle: { color: PALETTE[i] }
      }
    })

    return {
      tooltip: {
        trigger: 'axis',
        axisPointer: { type: 'cross' },
        // eslint-disable-next-line @typescript-eslint/no-explicit-any -- echarts formatter/option 宽松类型（图表配置边界）
        formatter: (params: any) => {
          if (!Array.isArray(params) || !params.length) return ''
          const rawDate = formatTooltipDate(String(params[0].axisValue ?? ''), allDatesRaw)
          const lines = [`<strong>${rawDate}</strong>`]
          for (const p of params) {
            if (p.value == null || isNaN(Number(p.value))) continue
            lines.push(
              `${p.marker} ${p.seriesName}: <strong>${Number(p.value).toLocaleString()}</strong>`
            )
          }
          return lines.join('<br/>')
        }
      },
      legend: {
        data: series.map((s) => s.name),
        bottom: 0,
        type: 'scroll',
        textStyle: { fontSize: 11 }
      },
      xAxis: {
        type: 'category',
        data: allDatesRaw,
        axisLabel: {
          rotate: allDatesRaw.length > 30 ? 45 : 0,
          formatter: (value: string) => formatXAxisDate(value, allDatesRaw)
        }
      },
      yAxis: [
        {
          type: 'value',
          scale: true,
          name: '运费',
          nameTextStyle: { fontSize: 11, color: PALETTE[0] },
          axisLabel: {
            formatter: (v: number) => {
              if (v >= 1e6) return (v / 1e6).toFixed(1) + '百万'
              if (v >= 1e3) return (v / 1e3).toFixed(0) + '千'
              return String(v)
            }
          }
        },
        {
          type: 'value',
          scale: true,
          name: '保险费',
          nameTextStyle: { fontSize: 11, color: PALETTE[1] },
          axisLabel: {
            formatter: (v: number) => {
              if (v >= 1e6) return (v / 1e6).toFixed(1) + '百万'
              if (v >= 1e3) return (v / 1e3).toFixed(0) + '千'
              return String(v)
            }
          }
        }
      ],
      series: chartSeries,
      grid: {
        left: 80,
        right: 80,
        top: 40,
        bottom: 90,
        containLabel: true
      },
      ...(isMultiYear
        ? { dataZoom: [{ type: 'slider', start: 0, end: 100, bottom: 28 }, { type: 'inside' }] }
        : {})
    } as EChartsCoreOption
  })

  const chartCount = computed(() => {
    let n = 0
    if (comtradeBeefCombinedOption.value) n++
    if (secexStackedOption.value) n++
    if (secexVolumeOption.value) n++
    if (secexNetExportOption.value) n++
    if (secexTransportStackedOption.value) n++
    if (secexCustomsStackedOption.value) n++
    if (secexFreightTrendOption.value) n++
    return n
  })
</script>
