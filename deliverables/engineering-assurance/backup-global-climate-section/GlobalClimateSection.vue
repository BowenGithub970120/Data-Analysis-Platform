<!--
  GlobalClimateSection — 全球气候指数综合 Section

  在全球供需平衡表 Tab 中展示 3 项气候指数（此前由 global-aggregator.ts 拉取但未渲染）：
    - PDSI（Palmer 干旱指数）— 美国18州月度热力图
    - SPEI（标准化降水蒸散指数）— 8大牧区折线图 + 严重度色阶
    - NDVI（牧区植被指数）— 8大牧区土壤湿度/蒸散/温度多指标

  数据来源：global-aggregator.ts → extended.pdsi / extended.spei / extended.ndvi
           → 后端 GET /climate/pdsi、/climate/spei、/climate/ndvi
-->
<template>
  <ChainSection
    chain="climate-index"
    title="全球气候指数"
    :count="activeTabCount"
    :open="open"
    @update:open="(v: boolean) => $emit('update:open', v)"
  >
    <div class="global-climate-section">
      <!-- 加载态 -->
      <div v-if="loading" class="section-loading">
        <el-skeleton :rows="6" animated />
      </div>

      <!-- 错误态 -->
      <div v-else-if="error" class="section-error">
        <span class="error-text">气候指数数据加载失败: {{ error }}</span>
      </div>

      <!-- 全空态 -->
      <div v-else-if="!hasAnyData" class="section-empty">
        <span class="empty-text">暂无气候指数数据</span>
      </div>

      <!-- 数据态：el-tabs 切换 3 个气候指数 -->
      <template v-else>
        <el-tabs v-model="activeTab" class="climate-tabs">
          <!-- ── PDSI Tab ── -->
          <el-tab-pane v-if="pdsiData && pdsiData.length > 0" label="PDSI 干旱指数" name="pdsi">
            <div class="tab-controls">
              <div class="control-group">
                <span class="control-label">显示模式：</span>
                <el-radio-group v-model="pdsiViewMode" size="small">
                  <el-radio-button value="heatmap">热力图</el-radio-button>
                  <el-radio-button value="line">折线图</el-radio-button>
                </el-radio-group>
              </div>
              <div v-if="pdsiViewMode === 'line'" class="control-group">
                <span class="control-label">选择州：</span>
                <el-select
                  v-model="pdsiSelectedStates"
                  multiple
                  collapse-tags
                  collapse-tags-tooltip
                  placeholder="全部州"
                  size="small"
                  style="width: 320px"
                >
                  <el-option
                    v-for="state in pdsiAvailableStates"
                    :key="state.code"
                    :label="`${state.code}`"
                    :value="state.code"
                  />
                </el-select>
              </div>
            </div>

            <ChartTableCard
              v-if="pdsiViewMode === 'heatmap' && pdsiHeatmapOption"
              title="美国18州 PDSI 干旱指数热力图"
              :meta="{
                frequency: '月度',
                source: 'NOAA / CPC',
                unit: 'PDSI 指数',
                updateFrequency: '每月3-5号（NCEI）'
              }"
              :option="pdsiHeatmapOption"
              height="500px"
            />
            <ChartTableCard
              v-if="pdsiViewMode === 'line' && pdsiLineOption"
              :title="pdsiLineTitle"
              :meta="{
                frequency: '月度',
                source: 'NOAA / CPC',
                unit: 'PDSI 指数',
                updateFrequency: '每月3-5号（NCEI）'
              }"
              :option="pdsiLineOption"
              height="420px"
            />
          </el-tab-pane>

          <!-- ── SPEI Tab ── -->
          <el-tab-pane v-if="speiData && speiData.length > 0" label="SPEI 降水蒸散指数" name="spei">
            <div class="tab-controls">
              <div class="control-group">
                <span class="control-label">牧区：</span>
                <el-select
                  v-model="speiSelectedRegions"
                  multiple
                  collapse-tags
                  collapse-tags-tooltip
                  placeholder="全部牧区"
                  size="small"
                  style="width: 360px"
                >
                  <el-option
                    v-for="region in speiAvailableRegions"
                    :key="region"
                    :label="region"
                    :value="region"
                  />
                </el-select>
              </div>
            </div>

            <ChartTableCard
              v-if="speiLineOption"
              :title="`SPEI 标准化降水蒸散指数 — ${speiRegionLabel}`"
              :meta="{
                frequency: '月度',
                source: 'SPEIbase / CSIC',
                unit: 'SPEI 指数',
                updateFrequency: '每月10-15号（滞后1-2个月）'
              }"
              :option="speiLineOption"
              height="420px"
            />

            <!-- SPEI 严重度图例 -->
            <div class="spei-legend">
              <span class="legend-title">严重度分级：</span>
              <span class="legend-item extreme-drought">≤ -2.0 极端干旱</span>
              <span class="legend-item severe-drought">-2.0 ~ -1.5 严重干旱</span>
              <span class="legend-item moderate-drought">-1.5 ~ -1.0 中度干旱</span>
              <span class="legend-item normal">-1.0 ~ 1.0 正常</span>
              <span class="legend-item moderate-wet">1.0 ~ 1.5 中度湿润</span>
              <span class="legend-item severe-wet">≥ 1.5 严重湿润</span>
            </div>
          </el-tab-pane>

          <!-- ── NDVI Tab ── -->
          <el-tab-pane v-if="ndviData && ndviData.length > 0" label="牧区植被指数" name="ndvi">
            <div class="tab-controls">
              <div class="control-group">
                <span class="control-label">指标：</span>
                <el-checkbox-group v-model="ndviActiveIndicators" size="small">
                  <el-checkbox
                    v-for="indicator in NDVI_INDICATOR_OPTIONS"
                    :key="indicator.value"
                    :label="indicator.value"
                    :value="indicator.value"
                  >
                    {{ indicator.label }}
                  </el-checkbox>
                </el-checkbox-group>
              </div>
              <div class="control-group">
                <span class="control-label">牧区：</span>
                <el-select
                  v-model="ndviSelectedRegions"
                  multiple
                  collapse-tags
                  collapse-tags-tooltip
                  placeholder="全部牧区"
                  size="small"
                  style="width: 360px"
                >
                  <el-option
                    v-for="region in ndviAvailableRegions"
                    :key="region"
                    :label="region"
                    :value="region"
                  />
                </el-select>
              </div>
            </div>

            <template v-for="indicator in ndviActiveIndicators" :key="indicator">
              <ChartTableCard
                v-if="getNdviOption(indicator)"
                :title="`${NDVI_INDICATOR_CONFIG[indicator]?.label || indicator} — ${ndviRegionLabel}`"
                :meta="{
                  frequency: '月度',
                  source: 'NASA POWER (GWETPROF / EVLAND / T2M)',
                  unit: NDVI_INDICATOR_CONFIG[indicator]?.unit || '',
                  updateFrequency: '每月5-10号（滞后6-8个月）'
                }"
                :option="getNdviOption(indicator)!"
                height="380px"
              />
            </template>

            <div v-if="ndviActiveIndicators.length === 0" class="section-empty">
              <span class="empty-text">请至少选择一个指标</span>
            </div>
          </el-tab-pane>
        </el-tabs>
      </template>
    </div>
  </ChainSection>
</template>

<script setup lang="ts">
  import { ref, computed } from 'vue'
  import type { EChartsCoreOption } from 'echarts/core'
  import ChainSection from '../../components/charts/ChainSection.vue'
  import ChartTableCard from '@/views/market-analysis/_shared/ChartTableCard.vue'
  import type { PdsiPoint, SpeiPoint, NdviPoint } from '@/types/cattle-global'
  import {
    formatXAxisDate,
    formatTooltipDate,
    makeTooltipFormatter
  } from '@/utils/cattle-global/date-format'
  import { ZOOM_GRID, createDataZoom } from '@/utils/cattle-global/echarts/common'

  defineOptions({ name: 'GlobalClimateSection' })

  const props = defineProps<{
    pdsiData?: PdsiPoint[] | null
    speiData?: SpeiPoint[] | null
    ndviData?: NdviPoint[] | null
    loading?: boolean
    error?: string | null
    open: boolean
  }>()

  defineEmits<{
    (e: 'update:open', value: boolean): void
  }>()

  // ── Tab 状态 ──
  const activeTab = ref<'pdsi' | 'spei' | 'ndvi'>('pdsi')

  const hasPdsi = computed(() => !!props.pdsiData && props.pdsiData.length > 0)
  const hasSpei = computed(() => !!props.speiData && props.speiData.length > 0)
  const hasNdvi = computed(() => !!props.ndviData && props.ndviData.length > 0)
  const hasAnyData = computed(() => hasPdsi.value || hasSpei.value || hasNdvi.value)

  const activeTabCount = computed(() => {
    let n = 0
    if (hasPdsi.value) n++
    if (hasSpei.value) n++
    if (hasNdvi.value) n++
    return n
  })

  // 切换到第一个有数据的 tab
  if (!hasPdsi.value && hasSpei.value) activeTab.value = 'spei'
  else if (!hasPdsi.value && !hasSpei.value && hasNdvi.value) activeTab.value = 'ndvi'

  // ════════════════════════════════════════════════════════════════════════
  // PDSI 图表配置
  // ════════════════════════════════════════════════════════════════════════

  const pdsiViewMode = ref<'heatmap' | 'line'>('heatmap')
  const pdsiSelectedStates = ref<string[]>([])

  const pdsiAvailableStates = computed(() => {
    if (!props.pdsiData) return []
    const stateSet = new Map<string, string>()
    for (const p of props.pdsiData) {
      if (!stateSet.has(p.state)) stateSet.set(p.state, p.state)
    }
    return Array.from(stateSet.entries())
      .map(([code, name]) => ({ code, name }))
      .sort((a, b) => a.code.localeCompare(b.code))
  })

  const pdsiHeatmapOption = computed<EChartsCoreOption | null>(() => {
    if (!props.pdsiData || props.pdsiData.length === 0) return null

    const states = Array.from(new Set(props.pdsiData.map((p) => p.state))).sort()
    const months = Array.from({ length: 12 }, (_, i) => i + 1)

    const matrix: number[][] = []
    for (const state of states) {
      const row: number[] = []
      for (const month of months) {
        const vals = props
          .pdsiData!.filter((p) => p.state === state && p.month === month)
          .map((p) => p.pdsi)
        row.push(vals.length === 0 ? 0 : vals.reduce((a, b) => a + b, 0) / vals.length)
      }
      matrix.push(row)
    }

    const monthLabels = [
      '1月',
      '2月',
      '3月',
      '4月',
      '5月',
      '6月',
      '7月',
      '8月',
      '9月',
      '10月',
      '11月',
      '12月'
    ]

    return {
      tooltip: {
        position: 'top',
        formatter: (params: any) => {
          const data = params.data
          if (!data || data.length < 3) return ''
          const stateIdx = data[0]
          const monthIdx = data[1]
          const value = data[2]
          const stateName = states[stateIdx]
          const monthName = monthLabels[monthIdx]
          const severity =
            value <= -4
              ? '极端干旱'
              : value <= -3
                ? '严重干旱'
                : value <= -2
                  ? '中度干旱'
                  : value <= -1
                    ? '轻微干旱'
                    : value >= 4
                      ? '极端湿润'
                      : value >= 3
                        ? '严重湿润'
                        : value >= 2
                          ? '中度湿润'
                          : value >= 1
                            ? '轻微湿润'
                            : '正常'
          return `${stateName} · ${monthName}<br/>PDSI: ${value.toFixed(2)} (${severity})`
        }
      },
      grid: { left: 80, right: 20, top: 10, bottom: 40 },
      xAxis: {
        type: 'category',
        data: monthLabels,
        axisLabel: { fontSize: 11 },
        splitArea: { show: true }
      },
      yAxis: {
        type: 'category',
        data: states,
        axisLabel: { fontSize: 11 },
        splitArea: { show: true }
      },
      visualMap: {
        min: -6,
        max: 6,
        calculable: true,
        orient: 'horizontal',
        left: 'center',
        bottom: 0,
        inRange: {
          color: [
            '#8b0000',
            '#d73027',
            '#fc8d59',
            '#fee08b',
            '#ffffbf',
            '#d9ef8b',
            '#91cf60',
            '#1a9850',
            '#006837'
          ]
        },
        text: ['湿润', '干旱'],
        textStyle: { fontSize: 11 }
      },
      series: [
        {
          type: 'heatmap',
          data: (() => {
            const result: number[][] = []
            for (let si = 0; si < states.length; si++) {
              for (let mi = 0; mi < months.length; mi++) {
                result.push([mi, si, matrix[si][mi]])
              }
            }
            return result
          })(),
          label: { show: false },
          emphasis: { itemStyle: { shadowBlur: 10, shadowColor: 'rgba(0, 0, 0, 0.5)' } }
        }
      ]
    } as EChartsCoreOption
  })

  const pdsiLineTitle = computed(() => {
    if (pdsiSelectedStates.value.length === 0) return '选择州查看 PDSI 趋势'
    if (pdsiSelectedStates.value.length <= 3)
      return `${pdsiSelectedStates.value.join(', ')} PDSI 趋势`
    return `${pdsiSelectedStates.value.length} 个州 PDSI 趋势对比`
  })

  const pdsiLineOption = computed<EChartsCoreOption | null>(() => {
    if (!props.pdsiData || props.pdsiData.length === 0) return null

    const targetStates =
      pdsiSelectedStates.value.length > 0
        ? pdsiSelectedStates.value
        : pdsiAvailableStates.value.slice(0, 5).map((s) => s.code)

    if (targetStates.length === 0) return null

    const stateDateMap = new Map<string, Map<string, number[]>>()
    for (const p of props.pdsiData) {
      if (!targetStates.includes(p.state)) continue
      if (!stateDateMap.has(p.state)) stateDateMap.set(p.state, new Map())
      const dateMap = stateDateMap.get(p.state)!
      if (!dateMap.has(p.date)) dateMap.set(p.date, [])
      dateMap.get(p.date)!.push(p.pdsi)
    }

    const allDates = new Set<string>()
    for (const [, dateMap] of stateDateMap) {
      for (const d of dateMap.keys()) allDates.add(d)
    }
    const dates = Array.from(allDates).sort()

    // 多年度（去重日期 > 24）则启用时间缩放轴
    const isMultiYear = dates.length > 24

    const palette = [
      '#ef4444',
      '#3b82f6',
      '#10b981',
      '#f59e0b',
      '#8b5cf6',
      '#ec4899',
      '#06b6d4',
      '#f97316'
    ]

    const series = targetStates.map((state, idx) => {
      const dateMap = stateDateMap.get(state)
      const data = dates.map((d) => {
        const vals = dateMap?.get(d)
        if (!vals || vals.length === 0) return null
        return vals.reduce((a, b) => a + b, 0) / vals.length
      })
      return {
        name: state,
        type: 'line',
        data,
        smooth: true,
        symbol: 'none',
        lineStyle: { width: 2, color: palette[idx % palette.length] }
      }
    })

    return {
      tooltip: { trigger: 'axis', formatter: makeTooltipFormatter(dates) },
      legend: { type: 'scroll', top: 0, textStyle: { fontSize: 11 } },
      grid: isMultiYear
        ? { ...ZOOM_GRID }
        : { left: '3%', right: '4%', bottom: '3%', top: 40, containLabel: true },
      ...(isMultiYear ? { dataZoom: createDataZoom(dates) } : {}),
      xAxis: {
        type: 'category',
        data: dates,
        axisLabel: {
          fontSize: 10,
          rotate: dates.length > 40 ? 45 : 0,
          interval: Math.max(1, Math.floor(dates.length / 20)),
          formatter: (value: string) => formatXAxisDate(value, dates)
        }
      },
      yAxis: {
        type: 'value',
        name: 'PDSI 指数',
        nameTextStyle: { fontSize: 11 },
        axisLabel: { fontSize: 11 },
        markLine: {
          silent: true,
          symbol: 'none',
          lineStyle: { type: 'dashed', color: '#999', width: 1 },
          data: [
            { yAxis: 0, label: { formatter: '正常', fontSize: 10 } },
            { yAxis: -2, label: { formatter: '中度干旱', fontSize: 10 } },
            { yAxis: -4, label: { formatter: '极端干旱', fontSize: 10 } }
          ]
        }
      },
      series
    } as EChartsCoreOption
  })

  // ════════════════════════════════════════════════════════════════════════
  // SPEI 图表配置
  // ════════════════════════════════════════════════════════════════════════

  const speiSelectedRegions = ref<string[]>([])

  const speiAvailableRegions = computed(() => {
    if (!props.speiData) return []
    const set = new Set<string>()
    for (const p of props.speiData) set.add(p.region)
    return Array.from(set).sort()
  })

  const speiRegionLabel = computed(() => {
    if (speiSelectedRegions.value.length === 0) return '全部牧区'
    if (speiSelectedRegions.value.length <= 3) return speiSelectedRegions.value.join(', ')
    return `${speiSelectedRegions.value.length} 个牧区`
  })

  const speiLineOption = computed<EChartsCoreOption | null>(() => {
    if (!props.speiData || props.speiData.length === 0) return null

    const targetRegions =
      speiSelectedRegions.value.length > 0 ? speiSelectedRegions.value : speiAvailableRegions.value

    if (targetRegions.length === 0) return null

    // 为每个区域构建时间序列
    const regionDateMap = new Map<string, Map<string, number>>()
    for (const p of props.speiData) {
      if (!targetRegions.includes(p.region)) continue
      if (!regionDateMap.has(p.region)) regionDateMap.set(p.region, new Map())
      regionDateMap.get(p.region)!.set(p.date, p.spei)
    }

    const allDates = new Set<string>()
    for (const [, dateMap] of regionDateMap) {
      for (const d of dateMap.keys()) allDates.add(d)
    }
    const dates = Array.from(allDates).sort()

    // 多年度（去重日期 > 24）则启用时间缩放轴
    const isMultiYear = dates.length > 24

    const REGION_COLORS: Record<string, string> = {
      北美大平原: '#3b82f6',
      北美中西部: '#6366f1',
      巴西南部: '#10b981',
      巴西中西部: '#059669',
      阿根廷潘帕斯: '#f59e0b',
      澳大利亚东部: '#ef4444',
      澳大利亚南部: '#dc2626',
      欧洲西部: '#8b5cf6'
    }
    const DEFAULT_PALETTE = [
      '#3b82f6',
      '#ef4444',
      '#10b981',
      '#f59e0b',
      '#8b5cf6',
      '#ec4899',
      '#06b6d4',
      '#f97316'
    ]

    const series = targetRegions.map((region, idx) => {
      const dateMap = regionDateMap.get(region)
      const data = dates.map((d) => dateMap?.get(d) ?? null)
      const color = REGION_COLORS[region] || DEFAULT_PALETTE[idx % DEFAULT_PALETTE.length]
      return {
        name: region,
        type: 'line',
        data,
        smooth: true,
        symbol: 'none',
        lineStyle: { width: 2, color },
        areaStyle: {
          color: {
            type: 'linear',
            x: 0,
            y: 0,
            x2: 0,
            y2: 1,
            colorStops: [
              { offset: 0, color: color + '20' },
              { offset: 1, color: color + '03' }
            ]
          }
        }
      }
    })

    return {
      tooltip: {
        trigger: 'axis',
        formatter: (params: any) => {
          const items = Array.isArray(params) ? params : [params]
          if (items.length === 0) return ''
          const dateLabel = formatTooltipDate(String(items[0].axisValue), dates)
          let html = `<div style="font-weight:600;margin-bottom:4px">${dateLabel}</div>`
          for (const item of items) {
            const val = typeof item.data === 'number' ? item.data.toFixed(2) : '--'
            const severity =
              typeof item.data === 'number'
                ? item.data <= -2.0
                  ? '极端干旱'
                  : item.data <= -1.5
                    ? '严重干旱'
                    : item.data <= -1.0
                      ? '中度干旱'
                      : item.data <= -0.5
                        ? '轻微干旱'
                        : item.data <= 0.5
                          ? '正常'
                          : item.data <= 1.0
                            ? '轻微湿润'
                            : item.data <= 1.5
                              ? '中度湿润'
                              : '严重湿润'
                : ''
            html += `<div style="margin-top:2px">${item.marker} ${item.seriesName}：${val} (${severity})</div>`
          }
          return html
        }
      },
      legend: { type: 'scroll', top: 0, textStyle: { fontSize: 11 } },
      grid: isMultiYear
        ? { ...ZOOM_GRID }
        : { left: '3%', right: '4%', bottom: '3%', top: 40, containLabel: true },
      ...(isMultiYear ? { dataZoom: createDataZoom(dates) } : {}),
      xAxis: {
        type: 'category',
        data: dates,
        axisLabel: {
          fontSize: 10,
          rotate: dates.length > 40 ? 45 : 0,
          interval: Math.max(1, Math.floor(dates.length / 20)),
          formatter: (value: string) => formatXAxisDate(value, dates)
        }
      },
      yAxis: {
        type: 'value',
        name: 'SPEI 指数',
        nameTextStyle: { fontSize: 11 },
        axisLabel: { fontSize: 11 },
        markLine: {
          silent: true,
          symbol: 'none',
          lineStyle: { type: 'dashed', color: '#999', width: 1 },
          data: [
            { yAxis: 0, label: { formatter: '正常', fontSize: 10 } },
            { yAxis: -1.5, label: { formatter: '严重干旱', fontSize: 10 } },
            { yAxis: 1.5, label: { formatter: '严重湿润', fontSize: 10 } }
          ]
        }
      },
      series
    } as EChartsCoreOption
  })

  // ════════════════════════════════════════════════════════════════════════
  // NDVI 图表配置
  // ════════════════════════════════════════════════════════════════════════

  type NdviIndicatorKey = 'gwetprof' | 'evland' | 't2m'

  const NDVI_INDICATOR_OPTIONS = [
    { value: 'gwetprof', label: '土壤湿度 (GWETPROF)' },
    { value: 'evland', label: '蒸散 (EVLAND)' },
    { value: 't2m', label: '温度 (T2M)' }
  ] as const

  const NDVI_INDICATOR_CONFIG: Record<
    NdviIndicatorKey,
    { label: string; unit: string; color: string }
  > = {
    gwetprof: { label: '土壤湿度', unit: 'm³/m³', color: '#3b82f6' },
    evland: { label: '蒸散', unit: 'mm/day', color: '#10b981' },
    t2m: { label: '2m 温度', unit: '°C', color: '#ef4444' }
  }

  const ndviActiveIndicators = ref<NdviIndicatorKey[]>(['gwetprof', 'evland', 't2m'])
  const ndviSelectedRegions = ref<string[]>([])

  const ndviAvailableRegions = computed(() => {
    if (!props.ndviData) return []
    const set = new Set<string>()
    for (const p of props.ndviData) set.add(p.region)
    return Array.from(set).sort()
  })

  const ndviRegionLabel = computed(() => {
    if (ndviSelectedRegions.value.length === 0) return '全部牧区均值'
    if (ndviSelectedRegions.value.length <= 3) return ndviSelectedRegions.value.join(', ')
    return `${ndviSelectedRegions.value.length} 个牧区`
  })

  function getNdviOption(indicator: NdviIndicatorKey): EChartsCoreOption | null {
    if (!props.ndviData || props.ndviData.length === 0) return null

    const targetRegions =
      ndviSelectedRegions.value.length > 0 ? ndviSelectedRegions.value : ndviAvailableRegions.value

    if (targetRegions.length === 0) return null

    const regionDateMap = new Map<string, Map<string, number[]>>()
    for (const p of props.ndviData) {
      if (!targetRegions.includes(p.region)) continue
      if (!regionDateMap.has(p.region)) regionDateMap.set(p.region, new Map())
      const dateMap = regionDateMap.get(p.region)!
      if (!dateMap.has(p.date)) dateMap.set(p.date, [])
      dateMap.get(p.date)!.push(p[indicator] as number)
    }

    const allDates = new Set<string>()
    for (const [, dateMap] of regionDateMap) {
      for (const d of dateMap.keys()) allDates.add(d)
    }
    const dates = Array.from(allDates).sort()

    // 多年度（去重日期 > 24）则启用时间缩放轴
    const isMultiYear = dates.length > 24

    const config = NDVI_INDICATOR_CONFIG[indicator]

    const REGION_COLORS: Record<string, string> = {
      北美大平原: '#3b82f6',
      北美中西部: '#6366f1',
      巴西南部: '#10b981',
      巴西中西部: '#059669',
      阿根廷潘帕斯: '#f59e0b',
      澳大利亚东部: '#ef4444',
      澳大利亚南部: '#dc2626',
      欧洲西部: '#8b5cf6'
    }
    const DEFAULT_PALETTE = [
      '#3b82f6',
      '#ef4444',
      '#10b981',
      '#f59e0b',
      '#8b5cf6',
      '#ec4899',
      '#06b6d4',
      '#f97316'
    ]

    const series = targetRegions.map((region, idx) => {
      const dateMap = regionDateMap.get(region)
      const data = dates.map((d) => {
        const vals = dateMap?.get(d)
        if (!vals || vals.length === 0) return null
        return vals.reduce((a, b) => a + b, 0) / vals.length
      })
      const color = REGION_COLORS[region] || DEFAULT_PALETTE[idx % DEFAULT_PALETTE.length]
      return {
        name: region,
        type: 'line',
        data,
        smooth: true,
        symbol: 'none',
        lineStyle: { width: 2, color },
        areaStyle: {
          color: {
            type: 'linear',
            x: 0,
            y: 0,
            x2: 0,
            y2: 1,
            colorStops: [
              { offset: 0, color: color + '20' },
              { offset: 1, color: color + '03' }
            ]
          }
        }
      }
    })

    return {
      tooltip: {
        trigger: 'axis',
        formatter: (params: any) => {
          const items = Array.isArray(params) ? params : [params]
          if (items.length === 0) return ''
          const dateLabel = formatTooltipDate(String(items[0].axisValue), dates)
          let html = `<div style="font-weight:600;margin-bottom:4px">${dateLabel}</div>`
          for (const item of items) {
            const val =
              typeof item.data === 'number' ? item.data.toFixed(3) + ' ' + config.unit : '--'
            html += `<div style="margin-top:2px">${item.marker} ${item.seriesName}：${val}</div>`
          }
          return html
        }
      },
      legend: { type: 'scroll', top: 0, textStyle: { fontSize: 11 } },
      grid: isMultiYear
        ? { ...ZOOM_GRID }
        : { left: '3%', right: '4%', bottom: '3%', top: 40, containLabel: true },
      ...(isMultiYear ? { dataZoom: createDataZoom(dates) } : {}),
      xAxis: {
        type: 'category',
        data: dates,
        axisLabel: {
          fontSize: 10,
          rotate: dates.length > 40 ? 45 : 0,
          interval: Math.max(1, Math.floor(dates.length / 20)),
          formatter: (value: string) => formatXAxisDate(value, dates)
        }
      },
      yAxis: {
        type: 'value',
        name: config.unit,
        nameTextStyle: { fontSize: 11 },
        axisLabel: { fontSize: 11 }
      },
      series
    } as EChartsCoreOption
  }
</script>

<style scoped lang="scss">
  .global-climate-section {
    display: flex;
    flex-direction: column;
    gap: 16px;
  }

  .climate-tabs {
    :deep(.el-tabs__header) {
      margin-bottom: 16px;
    }
    :deep(.el-tabs__item) {
      font-size: 14px;
      font-weight: 500;
    }
  }

  .tab-controls {
    display: flex;
    flex-wrap: wrap;
    gap: 16px;
    align-items: center;
    padding: 4px 0 12px;

    .control-group {
      display: flex;
      gap: 6px;
      align-items: center;

      .control-label {
        font-size: 13px;
        color: var(--text-secondary, #666);
        white-space: nowrap;
      }
    }
  }

  .spei-legend {
    display: flex;
    flex-wrap: wrap;
    gap: 10px;
    align-items: center;
    padding: 10px 14px;
    margin-top: 8px;
    background: var(--el-fill-color-light, #f5f7fa);
    border-radius: 8px;
    font-size: 12px;

    .legend-title {
      font-weight: 600;
      color: var(--text-secondary, #666);
    }

    .legend-item {
      display: inline-flex;
      align-items: center;
      gap: 4px;
      color: var(--text-secondary, #666);

      &::before {
        content: '';
        display: inline-block;
        width: 10px;
        height: 10px;
        border-radius: 2px;
        margin-right: 4px;
      }

      &.extreme-drought::before {
        background: #7f1d1d;
      }
      &.severe-drought::before {
        background: #dc2626;
      }
      &.moderate-drought::before {
        background: #f87171;
      }
      &.normal::before {
        background: #10b981;
      }
      &.moderate-wet::before {
        background: #3b82f6;
      }
      &.severe-wet::before {
        background: #1e3a5f;
      }
    }
  }

  .section-loading,
  .section-error,
  .section-empty {
    display: flex;
    align-items: center;
    justify-content: center;
    min-height: 200px;
    padding: 24px;
  }

  .error-text {
    font-size: 14px;
    color: var(--el-color-danger, #f56c6c);
  }

  .empty-text {
    font-size: 14px;
    color: var(--text-muted, #999);
  }
</style>
