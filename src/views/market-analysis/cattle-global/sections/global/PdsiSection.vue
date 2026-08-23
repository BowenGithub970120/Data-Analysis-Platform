<!--
  PdsiSection — PDSI 干旱指数 Section (Phase 1)

  展示美国15州的 Palmer Drought Severity Index (PDSI) 干旱指数。
  热力图（state × month）或折线图 + 州选择器。

  数据源：后端 /api/v1/cattle-global/climate/pdsi
-->
<template>
  <ChainSection
    chain="climate-index"
    title="PDSI 干旱指数"
    :count="hasData ? 1 : 0"
    :open="open"
    @update:open="(v: boolean) => $emit('update:open', v)"
  >
    <div class="pdsi-section-content">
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
        <span class="empty-text">暂无 PDSI 干旱指数数据</span>
      </div>

      <!-- 数据态 -->
      <template v-else>
        <div class="pdsi-controls">
          <div class="control-group">
            <span class="control-label">显示模式：</span>
            <el-radio-group v-model="viewMode" size="small" @change="onViewModeChange">
              <el-radio-button value="heatmap">热力图</el-radio-button>
              <el-radio-button value="line">折线图</el-radio-button>
            </el-radio-group>
          </div>
          <div v-if="viewMode === 'line'" class="control-group">
            <span class="control-label">选择州：</span>
            <el-select
              v-model="selectedStates"
              multiple
              collapse-tags
              collapse-tags-tooltip
              placeholder="全部州"
              size="small"
              style="width: 320px"
              @change="onFilterChange"
            >
              <el-option
                v-for="state in availableStates"
                :key="state.code"
                :label="`${state.code} - ${state.name}`"
                :value="state.code"
              />
            </el-select>
          </div>
        </div>

        <!-- 热力图模式 -->
        <ChartTableCard
          v-if="viewMode === 'heatmap' && heatmapOption"
          title="美国15州 PDSI 干旱指数热力图"
          :meta="{
            frequency: '月度',
            source: 'NOAA / CPC',
            unit: 'PDSI 指数',
            updateFrequency: '每月3-5号（NCEI）'
          }"
          :option="heatmapOption"
          height="500px"
        />

        <!-- 折线图模式 -->
        <ChartTableCard
          v-if="viewMode === 'line' && lineOption"
          :title="lineChartTitle"
          :meta="{
            frequency: '月度',
            source: 'NOAA / CPC',
            unit: 'PDSI 指数',
            updateFrequency: '每月3-5号（NCEI）'
          }"
          :option="lineOption"
          height="420px"
        />
      </template>
    </div>
  </ChainSection>
</template>

<script setup lang="ts">
  import { ref, computed } from 'vue'
  import type { EChartsCoreOption } from 'echarts/core'
  import ChainSection from '../../components/charts/ChainSection.vue'
  import ChartTableCard from '@/views/market-analysis/_shared/ChartTableCard.vue'
  import type { PdsiPoint } from '@/types/cattle-global'
  import { formatXAxisDate, makeTooltipFormatter } from '@/utils/cattle-global/date-format'
  import { ZOOM_GRID, createDataZoom } from '@/utils/cattle-global/echarts/common'

  defineOptions({ name: 'PdsiSection' })

  const props = defineProps<{
    data?: PdsiPoint[] | null
    loading?: boolean
    error?: string | null
    open: boolean
  }>()

  defineEmits<{
    (e: 'update:open', value: boolean): void
  }>()

  const viewMode = ref<'heatmap' | 'line'>('heatmap')
  const selectedStates = ref<string[]>([])

  const hasData = computed(() => props.data && props.data.length > 0)

  const availableStates = computed(() => {
    if (!props.data) return []
    const stateSet = new Map<string, string>()
    for (const p of props.data) {
      if (!stateSet.has(p.state)) {
        stateSet.set(p.state, p.state)
      }
    }
    return Array.from(stateSet.entries())
      .map(([code, name]) => ({ code, name }))
      .sort((a, b) => a.code.localeCompare(b.code))
  })

  // ── 热力图配置 ──
  const heatmapOption = computed<EChartsCoreOption | null>(() => {
    if (!props.data || props.data.length === 0) return null

    // 获取唯一 states（按字母排序）和 months
    const states = Array.from(new Set(props.data.map((p) => p.state))).sort()
    const months = Array.from({ length: 12 }, (_, i) => i + 1)

    // 构建 state×month 矩阵：取所有年份该月均值
    const matrix: number[][] = []
    for (const state of states) {
      const row: number[] = []
      for (const month of months) {
        const vals = props.data
          .filter((p) => p.state === state && p.month === month)
          .map((p) => p.pdsi)
        if (vals.length === 0) {
          row.push(0)
        } else {
          row.push(vals.reduce((a, b) => a + b, 0) / vals.length)
        }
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
        backgroundColor: 'var(--default-box-color, #fff)',
        borderColor: 'var(--border-color, #e0e0e0)',
        textStyle: { color: 'var(--text-primary, #333)', fontSize: 12 },
        // eslint-disable-next-line @typescript-eslint/no-explicit-any -- echarts formatter/option 宽松类型（图表配置边界）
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
      grid: {
        left: 80,
        right: 20,
        top: 10,
        bottom: 40
      },
      xAxis: {
        type: 'category',
        data: monthLabels,
        axisLabel: {
          color: 'var(--text-secondary, #666)',
          fontSize: 11
        },
        splitArea: { show: true }
      },
      yAxis: {
        type: 'category',
        data: states,
        axisLabel: {
          color: 'var(--text-secondary, #666)',
          fontSize: 11
        },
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
        textStyle: { color: 'var(--text-secondary, #666)', fontSize: 11 }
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
          emphasis: {
            itemStyle: { shadowBlur: 10, shadowColor: 'rgba(0, 0, 0, 0.5)' }
          }
        }
      ]
    } as EChartsCoreOption
  })

  // ── 折线图配置 ──
  const lineChartTitle = computed(() => {
    if (selectedStates.value.length === 0) return '选择州查看 PDSI 趋势'
    if (selectedStates.value.length <= 3) {
      return `${selectedStates.value.join(', ')} PDSI 趋势`
    }
    return `${selectedStates.value.length} 个州 PDSI 趋势对比`
  })

  const lineOption = computed<EChartsCoreOption | null>(() => {
    if (!props.data || props.data.length === 0) return null

    const targetStates =
      selectedStates.value.length > 0
        ? selectedStates.value
        : availableStates.value.slice(0, 5).map((s) => s.code)

    if (targetStates.length === 0) return null

    // 为每个州构建月度时间序列
    const stateDateMap = new Map<string, Map<string, number[]>>()
    for (const p of props.data) {
      if (!targetStates.includes(p.state)) continue
      const key = p.state
      if (!stateDateMap.has(key)) stateDateMap.set(key, new Map())
      const dateMap = stateDateMap.get(key)!
      if (!dateMap.has(p.date)) dateMap.set(p.date, [])
      dateMap.get(p.date)!.push(p.pdsi)
    }

    // 收集所有日期并排序
    const allDates = new Set<string>()
    for (const [, dateMap] of stateDateMap) {
      for (const d of dateMap.keys()) {
        allDates.add(d)
      }
    }
    const dates = Array.from(allDates).sort()

    // 多年度（去重日期 > 24）则启用时间缩放轴
    const isMultiYear = dates.length > 24

    // 配色
    const palette = [
      '#ef4444',
      '#3b82f6',
      '#10b981',
      '#f59e0b',
      '#8b5cf6',
      '#ec4899',
      '#06b6d4',
      '#f97316',
      '#84cc16',
      '#14b8a6',
      '#6366f1',
      '#d946ef',
      '#0ea5e9',
      '#e11d48',
      '#65a30d',
      '#a855f7',
      '#f43f5e',
      '#22d3ee'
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
        lineStyle: { width: 2, color: palette[idx % palette.length] },
        areaStyle: {
          color: {
            type: 'linear',
            x: 0,
            y: 0,
            x2: 0,
            y2: 1,
            colorStops: [
              { offset: 0, color: palette[idx % palette.length] + '30' },
              { offset: 1, color: palette[idx % palette.length] + '05' }
            ]
          }
        }
      }
    })

    return {
      tooltip: {
        trigger: 'axis',
        backgroundColor: 'var(--default-box-color, #fff)',
        borderColor: 'var(--border-color, #e0e0e0)',
        textStyle: { color: 'var(--text-primary, #333)', fontSize: 12 },
        formatter: makeTooltipFormatter(dates)
      },
      legend: {
        type: 'scroll',
        top: 0,
        textStyle: { color: 'var(--text-secondary, #666)', fontSize: 11 }
      },
      grid: isMultiYear
        ? { ...ZOOM_GRID }
        : { left: '3%', right: '4%', bottom: '3%', top: 40, containLabel: true },
      ...(isMultiYear ? { dataZoom: createDataZoom(dates) } : {}),
      xAxis: {
        type: 'category',
        data: dates,
        axisLabel: {
          color: 'var(--text-secondary, #666)',
          fontSize: 10,
          rotate: dates.length > 40 ? 45 : 0,
          interval: Math.max(1, Math.floor(dates.length / 20)),
          formatter: (value: string) => formatXAxisDate(value, dates)
        },
        axisLine: { lineStyle: { color: 'var(--border-color, #e0e0e0)' } }
      },
      yAxis: {
        type: 'value',
        name: 'PDSI 指数',
        nameTextStyle: { color: 'var(--text-secondary, #666)', fontSize: 11 },
        axisLabel: { color: 'var(--text-secondary, #666)', fontSize: 11 },
        splitLine: { lineStyle: { color: 'var(--border-color-light, #f0f0f0)' } },
        // 添加参考线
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

  function onViewModeChange() {
    // 切换模式时重置州选择
    selectedStates.value = []
  }

  function onFilterChange() {
    // 触发 computed 重新计算
  }
</script>

<style scoped lang="scss">
  .pdsi-section-content {
    display: flex;
    flex-direction: column;
    gap: 16px;
  }

  .pdsi-controls {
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
