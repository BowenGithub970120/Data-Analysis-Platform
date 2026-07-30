<!--
  UsaPdsiSection — 美国各州 PDSI 干旱指数 Section (S1-补充)

  展示美国主要畜牧州 PDSI（Palmer Drought Severity Index）多线折线图。
  - PDSI > 0: 湿润
  - PDSI < 0: 干旱
  - PDSI ≤ -2: 严重干旱
  - PDSI ≥ +2: 严重湿润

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
      <ChartTableCard
        title="美国主要畜牧州 PDSI 干旱指数"
        :meta="{ frequency: '月度', source: 'NOAA / CPC', unit: 'PDSI 指数' }"
        :option="chartOption || {}"
        height="420px"
        :hide-interpretation="true"
      />
    </template>
  </div>
</template>

<script setup lang="ts">
  import { computed } from 'vue'
  import type { EChartsCoreOption } from 'echarts/core'
  import ChartTableCard from '@/views/market-analysis/_shared/ChartTableCard.vue'
  import { PALETTE, ZOOM_GRID, createDataZoom } from '@/utils/cattle-global/echarts/common'

  defineOptions({ name: 'UsaPdsiSection' })

  const props = defineProps<{
    data?: { date: string; state: string; value: number }[] | null
    loading?: boolean
    error?: string | null
    open: boolean
  }>()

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
        formatter: (params: any) => {
          if (!Array.isArray(params) || params.length === 0) return ''
          const rawDate = params[0].axisValue
          const parts = (rawDate || '').split('-')
          const dateLabel = parts.length >= 2 ? `${parts[0]}年${parts[1]}月` : rawDate
          let html = `<strong>${dateLabel}</strong><br/>`
          // 按 value 降序排列（湿润在上）
          const sorted = [...params].sort(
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
          formatter: (value: string) => {
            const parts = value.split('-')
            return parts.length === 2 ? `${parts[0]}-${parts[1]}` : value
          }
        }
      },
      yAxis: {
        type: 'value',
        name: 'PDSI',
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
