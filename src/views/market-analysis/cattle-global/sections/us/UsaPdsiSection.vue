<!--
  UsaPdsiSection — 美国各州 PDSI 干旱指数 Section (S1-补充)

  展示美国主要畜牧州 PDSI（Palmer Drought Severity Index）多线折线图。
  - PDSI > 0: 湿润
  - PDSI < 0: 干旱
  - PDSI ≤ -2: 严重干旱
  - PDSI ≥ +2: 严重湿润

  支持两种显示模式（默认折线图，保持既有行为）：
    - 折线图：主要畜牧州多线 + 干旱/湿润参考线 + markArea
    - 热力图：州×月均值热力图（复用 utils/cattle-global/pdsi-heatmap.ts）

  数据源：后端 climate.db → country-aggregator extractUsaPdsi()
  不再自行包裹 ChainSection，由父 Composite 统一包裹。
-->
<template>
  <div class="pdsi-section-content" style="display: contents">
    <!-- 加载态 -->
    <div v-if="loading" class="section-loading">
      <el-skeleton :rows="4" animated />
    </div>

    <!-- 错误态 -->
    <div v-else-if="error" class="section-error">
      <span class="error-text">数据加载失败: {{ error }}</span>
    </div>

    <!-- 空态 -->
    <div v-else-if="!hasData" class="section-empty">
      <span class="empty-text">暂无美国 PDSI 干旱指数数据</span>
    </div>

    <!-- 数据态 -->
    <template v-else>
      <!-- 显示模式切换 -->
      <div class="section-controls">
        <div class="control-group">
          <span class="control-label">显示模式：</span>
          <el-radio-group v-model="viewMode" size="small">
            <el-radio-button value="heatmap">热力图</el-radio-button>
            <el-radio-button value="line">折线图</el-radio-button>
          </el-radio-group>
        </div>
      </div>

      <!-- 热力图模式：州×月均值矩阵 -->
      <ChartTableCard
        v-if="viewMode === 'heatmap' && heatmapOption"
        title="美国15州 PDSI 干旱指数热力图"
        :meta="CARD_META"
        :option="heatmapOption"
        height="500px"
        :hide-interpretation="true"
      />

      <!-- 折线图模式（默认，保留原有行为） -->
      <ChartTableCard
        v-else
        title="美国主要畜牧州 PDSI 干旱指数"
        :meta="CARD_META"
        :option="chartOption || {}"
        height="420px"
        :hide-interpretation="true"
      />
    </template>
  </div>
</template>

<script setup lang="ts">
  import { ref, computed } from 'vue'
  import type { EChartsCoreOption } from 'echarts/core'
  import ChartTableCard from '@/views/market-analysis/_shared/ChartTableCard.vue'
  import { PALETTE, ZOOM_GRID, createDataZoom } from '@/utils/cattle-global/echarts/common'
  import { formatTooltipDate, formatXAxisDate } from '@/utils/cattle-global/date-format'
  import { buildPdsiHeatmapOption, type PdsiHeatmapPoint } from '@/utils/cattle-global/pdsi-heatmap'

  defineOptions({ name: 'UsaPdsiSection' })

  const props = defineProps<{
    data?: { date: string; state: string; value: number }[] | null
    loading?: boolean
    error?: string | null
    open: boolean
  }>()

  /** 显示模式：折线图（默认）| 热力图 */
  const viewMode = ref<'heatmap' | 'line'>('line')

  /** 卡片 meta（两种模式共用，保持既有数据来源口径） */
  const CARD_META = {
    frequency: '月度',
    source: 'NOAA / CPC',
    unit: 'PDSI 指数',
    updateFrequency: '每月3-5号（NCEI）'
  }

  const hasData = computed(() => {
    return props.data && props.data.length > 0
  })

  /** 主要畜牧州列表（按畜牧重要性排序） */
  const MAJOR_STATES = [
    'TX',
    'KS',
    'NE',
    'IA',
    'CO',
    'OK',
    'SD',
    'MO',
    'MT',
    'CA',
    'ND',
    'MN',
    'WI',
    'WY',
    'NM'
  ]

  /** 美国州名缩写 → 中文映射 */
  const STATE_CN: Record<string, string> = {
    TX: '德克萨斯州',
    KS: '堪萨斯州',
    NE: '内布拉斯加州',
    IA: '艾奥瓦州',
    CO: '科罗拉多州',
    OK: '俄克拉何马州',
    SD: '南达科他州',
    MO: '密苏里州',
    MT: '蒙大拿州',
    CA: '加利福尼亚州',
    ND: '北达科他州',
    MN: '明尼苏达州',
    WI: '威斯康星州',
    WY: '怀俄明州',
    NM: '新墨西哥州'
  }

  function translateState(state: string): string {
    return STATE_CN[state] || state
  }

  /**
   * 热力图 option：将 {date:'yyyy-mm', state, value}[] 映射为
   * PdsiHeatmapPoint[]（month=date 的月份），再交给公共
   * buildPdsiHeatmapOption 构建州×月均值矩阵。
   */
  const heatmapOption = computed<EChartsCoreOption | null>(() => {
    if (!props.data || props.data.length === 0) return null
    const points: PdsiHeatmapPoint[] = props.data.map((p) => ({
      state: p.state,
      month: Number(p.date.split('-')[1]),
      value: p.value
    }))
    return buildPdsiHeatmapOption(points)
  })

  /** 美国各州 PDSI 多线折线图 */
  const chartOption = computed<EChartsCoreOption | null>(() => {
    if (!props.data || props.data.length === 0) return null

    // 按州分组，每个州按日期排序
    const byState = new Map<string, { date: string; value: number }[]>()
    for (const point of props.data) {
      if (!byState.has(point.state)) {
        byState.set(point.state, [])
      }
      byState.get(point.state)!.push(point)
    }

    // 只保留主要畜牧州，且按 MAJOR_STATES 顺序排列
    const activeStates = MAJOR_STATES.filter((s) => byState.has(s) && byState.get(s)!.length > 0)
    if (activeStates.length === 0) return null

    // 收集所有唯一日期（用于 xAxis），取所有州日期的并集
    const allDatesSet = new Set<string>()
    for (const state of activeStates) {
      for (const p of byState.get(state)!) {
        allDatesSet.add(p.date)
      }
    }
    const dates = [...allDatesSet].sort((a, b) => a.localeCompare(b))

    // 构建 series：每个州一条线
    const series = activeStates.map((state, idx) => {
      const points = byState.get(state)!
      // 构建 date → value 查找表
      const dateMap = new Map<string, number>()
      for (const p of points) {
        dateMap.set(p.date, p.value)
      }
      // 按 dates 顺序填充，缺失值填 null
      const data = dates.map((d) => dateMap.get(d) ?? null)

      // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
      const seriesItem: any = {
        name: translateState(state),
        type: 'line',
        data,
        smooth: true,
        symbol: 'none',
        lineStyle: { width: 1.5, color: PALETTE[idx % PALETTE.length] },
        itemStyle: { color: PALETTE[idx % PALETTE.length] },
        emphasis: {
          focus: 'series'
        }
      }

      // 仅在第一个 series 上添加 markLine（干旱/湿润参考线）
      if (idx === 0) {
        seriesItem.markLine = {
          silent: true,
          symbol: 'none',
          data: [
            {
              yAxis: 0,
              lineStyle: { color: '#333', type: 'solid', width: 1.5 },
              label: { show: true, formatter: '正常 (0)', fontSize: 11, color: '#333' }
            },
            {
              yAxis: -2,
              lineStyle: { color: '#e60000', type: 'dashed', width: 1 },
              label: {
                show: true,
                formatter: '严重干旱 (-2)',
                fontSize: 10,
                color: '#e60000'
              }
            },
            {
              yAxis: 2,
              lineStyle: { color: '#4daf4a', type: 'dashed', width: 1 },
              label: {
                show: true,
                formatter: '严重湿润 (+2)',
                fontSize: 10,
                color: '#4daf4a'
              }
            }
          ]
        }

        // 添加 markArea 标注干旱/湿润区域
        seriesItem.markArea = {
          silent: true,
          data: [
            [
              { yAxis: -2, itemStyle: { color: 'rgba(230, 0, 0, 0.03)' } },
              { yAxis: -8, itemStyle: { color: 'rgba(230, 0, 0, 0.03)' } }
            ],
            [
              { yAxis: 2, itemStyle: { color: 'rgba(77, 175, 74, 0.03)' } },
              { yAxis: 8, itemStyle: { color: 'rgba(77, 175, 74, 0.03)' } }
            ]
          ]
        }
      }

      return seriesItem
    })

    const isMultiYear = dates.length > 36

    return {
      tooltip: {
        trigger: 'axis',
        // eslint-disable-next-line @typescript-eslint/no-explicit-any -- echarts formatter/option 宽松类型（图表配置边界）
        formatter: (params: any) => {
          if (!Array.isArray(params) || params.length === 0) return ''
          const rawDate = params[0].axisValue
          const dateLabel = formatTooltipDate(rawDate, dates)
          let html = `<strong>${dateLabel}</strong><br/>`
          // 按 value 降序排列（湿润在上）
          const sorted = [...params].sort(
            // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
            (a: any, b: any) => (b.value ?? -Infinity) - (a.value ?? -Infinity)
          )
          for (const item of sorted) {
            const val = item.value != null ? item.value.toFixed(2) : '--'
            html += `<span style="display:inline-block;width:10px;height:10px;border-radius:50%;background:${item.color};margin-right:6px;"></span>`
            html += `${item.seriesName}: ${val}<br/>`
          }
          return html
        }
      },
      legend: {
        bottom: 0,
        type: 'scroll',
        textStyle: { fontSize: 11 }
      },
      grid: isMultiYear
        ? { ...ZOOM_GRID }
        : { left: 60, right: 20, top: 40, bottom: 60, containLabel: true },
      xAxis: {
        type: 'category',
        data: dates,
        boundaryGap: false,
        axisLabel: {
          rotate: dates.length > 40 ? 45 : 0,
          interval: Math.max(1, Math.floor(dates.length / 20)),
          formatter: (value: string) => formatXAxisDate(value, dates)
        }
      },
      yAxis: {
        type: 'value',
        name: 'PDSI 指数',
        nameTextStyle: { fontSize: 11, color: '#888' },
        axisLabel: {
          formatter: '{value}'
        },
        // PDSI 典型范围 -8 ~ +8
        min: 'dataMin',
        max: 'dataMax'
      },
      ...(isMultiYear ? { dataZoom: createDataZoom(dates) } : {}),
      series
    } as EChartsCoreOption
  })
</script>

<style scoped lang="scss">
  .pdsi-section-content {
    display: flex;
    flex-direction: column;
    gap: 16px;
  }

  .section-controls {
    display: flex;
    flex-wrap: wrap;
    gap: 16px;
    align-items: center;
    padding: 4px 0;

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
