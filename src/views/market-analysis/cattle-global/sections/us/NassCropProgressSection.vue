<!--
  NassCropProgressSection — NASS 作物进度 Section (Phase 1)

  展示美国各州玉米/大豆的种植进度（Planted/Emerging/Silking/Doughing 等阶段）。
  折线图 + 作物选择器 + 阶段选择器。

  数据源：后端 /api/v1/cattle-global/climate/nass-crop
-->
<template>
  <ChainSection
    chain="nass"
    title="NASS 作物进度"
    :count="hasData ? 1 : 0"
    :open="open"
    @update:open="(v: boolean) => $emit('update:open', v)"
  >
    <div class="nass-crop-section-content">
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
        <span class="empty-text">暂无 NASS 作物进度数据</span>
      </div>

      <!-- 数据态 -->
      <template v-else>
        <div class="crop-controls">
          <div class="control-group">
            <span class="control-label">作物：</span>
            <el-select
              v-model="selectedCommodity"
              size="small"
              style="width: 160px"
              @change="onFilterChange"
            >
              <el-option
                v-for="commodity in availableCommodities"
                :key="commodity"
                :label="commodity"
                :value="commodity"
              />
            </el-select>
          </div>
          <div class="control-group">
            <span class="control-label">阶段：</span>
            <el-select
              v-model="selectedStage"
              size="small"
              style="width: 200px"
              @change="onFilterChange"
            >
              <el-option
                v-for="stage in availableStages"
                :key="stage"
                :label="stage"
                :value="stage"
              />
            </el-select>
          </div>
          <div class="control-group">
            <span class="control-label">年份：</span>
            <el-select
              v-model="selectedYear"
              size="small"
              style="width: 120px"
              clearable
              @change="onFilterChange"
            >
              <el-option
                v-for="year in availableYears"
                :key="year"
                :label="String(year)"
                :value="year"
              />
            </el-select>
          </div>
        </div>
        <ChartTableCard
          v-if="chartOption"
          :title="chartTitle"
          :meta="{ frequency: '周度', source: 'USDA NASS', unit: '%' }"
          :option="chartOption"
          height="420px"
        />
        <div v-else class="section-empty">
          <span class="empty-text">当前筛选条件下无数据</span>
        </div>
      </template>
    </div>
  </ChainSection>
</template>

<script setup lang="ts">
  import { ref, computed } from 'vue'
  import type { EChartsCoreOption } from 'echarts/core'
  import ChainSection from '../../components/charts/ChainSection.vue'
  import ChartTableCard from '@/views/market-analysis/_shared/ChartTableCard.vue'
  import type { NassCropProgressPoint } from '@/types/cattle-global'
  import { makeTooltipFormatter, formatXAxisDate } from '@/utils/cattle-global/date-format'

  defineOptions({ name: 'NassCropProgressSection' })

  const props = defineProps<{
    data?: NassCropProgressPoint[] | null
    loading?: boolean
    error?: string | null
    open: boolean
  }>()

  defineEmits<{
    (e: 'update:open', value: boolean): void
  }>()

  const selectedCommodity = ref<string>('Corn')
  const selectedStage = ref<string>('Planted')
  const selectedYear = ref<number | ''>('')

  const hasData = computed(() => props.data && props.data.length > 0)

  const availableCommodities = computed(() => {
    if (!props.data) return ['Corn', 'Soybeans']
    const set = new Set<string>()
    for (const p of props.data) {
      set.add(p.commodity)
    }
    const arr = Array.from(set).sort()
    return arr.length > 0 ? arr : ['Corn', 'Soybeans']
  })

  const availableStages = computed(() => {
    if (!props.data)
      return ['Planted', 'Emerging', 'Silking', 'Doughing', 'Dented', 'Mature', 'Harvested']
    const commodityFiltered = props.data.filter((p) => p.commodity === selectedCommodity.value)
    const set = new Set<string>()
    for (const p of commodityFiltered) {
      set.add(p.stage)
    }
    // 常见作物阶段排序
    const STAGE_ORDER = [
      'Planted',
      'Emerging',
      'Silking',
      'Doughing',
      'Dented',
      'Mature',
      'Harvested',
      'Blooming',
      'Setting Pods',
      'Dropping Leaves'
    ]
    const arr = Array.from(set).sort((a, b) => {
      const ia = STAGE_ORDER.indexOf(a)
      const ib = STAGE_ORDER.indexOf(b)
      if (ia >= 0 && ib >= 0) return ia - ib
      if (ia >= 0) return -1
      if (ib >= 0) return 1
      return a.localeCompare(b)
    })
    return arr
  })

  const availableYears = computed(() => {
    if (!props.data) return []
    const set = new Set<number>()
    for (const p of props.data) {
      set.add(p.year)
    }
    return Array.from(set).sort((a, b) => b - a)
  })

  // 初始化默认值
  function initDefaults() {
    if (
      availableCommodities.value.length > 0 &&
      !availableCommodities.value.includes(selectedCommodity.value)
    ) {
      selectedCommodity.value = availableCommodities.value[0]
    }
    if (availableStages.value.length > 0 && !availableStages.value.includes(selectedStage.value)) {
      selectedStage.value = availableStages.value[0]
    }
    if (selectedYear.value && !availableYears.value.includes(selectedYear.value as number)) {
      selectedYear.value = ''
    }
  }
  // 数据就绪后初始化默认值
  if (hasData.value) {
    initDefaults()
  }

  // 阶段颜色映射
  const STAGE_COLORS: Record<string, string> = {
    Planted: '#10b981',
    Emerging: '#22c55e',
    Silking: '#f59e0b',
    Doughing: '#f97316',
    Dented: '#ef4444',
    Mature: '#8b5cf6',
    Harvested: '#3b82f6',
    Blooming: '#ec4899',
    'Setting Pods': '#14b8a6',
    'Dropping Leaves': '#6b7280'
  }

  const chartTitle = computed(() => {
    const parts = [selectedCommodity.value, selectedStage.value]
    if (selectedYear.value) parts.push(String(selectedYear.value))
    return parts.join(' · ')
  })

  const chartOption = computed<EChartsCoreOption | null>(() => {
    if (!props.data || props.data.length === 0) return null

    // 过滤数据
    let filtered = props.data.filter(
      (p) => p.commodity === selectedCommodity.value && p.stage === selectedStage.value
    )
    if (selectedYear.value) {
      filtered = filtered.filter((p) => p.year === selectedYear.value)
    }

    if (filtered.length === 0) return null

    // 按 state 分组，每个 state 一条线
    const stateMap = new Map<string, Map<string, number>>()
    for (const p of filtered) {
      const key = `${p.state_code} (${p.state_name})`
      if (!stateMap.has(key)) stateMap.set(key, new Map())
      stateMap.get(key)!.set(p.week_ending, p.value)
    }

    // 收集所有 week_ending 并排序
    const allWeeks = new Set<string>()
    for (const [, weekMap] of stateMap) {
      for (const w of weekMap.keys()) {
        allWeeks.add(w)
      }
    }
    const weeks = Array.from(allWeeks).sort()

    // 按数据量排序，Top 15 州 + 全国平均
    const stateEntries = Array.from(stateMap.entries())
      .sort((a, b) => b[1].size - a[1].size)
      .slice(0, 15)

    // 配色方案
    const palette = [
      '#3b82f6',
      '#ef4444',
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
      '#65a30d'
    ]

    const series = stateEntries.map(([stateName, weekMap], idx) => {
      const data = weeks.map((w) => weekMap.get(w) ?? null)
      return {
        name: stateName,
        type: 'line',
        data,
        smooth: false,
        symbol: 'none',
        lineStyle: { width: 2, color: palette[idx % palette.length] },
        connectNulls: false
      }
    })

    return {
      tooltip: {
        trigger: 'axis',
        backgroundColor: 'var(--default-box-color, #fff)',
        borderColor: 'var(--border-color, #e0e0e0)',
        textStyle: { color: 'var(--text-primary, #333)', fontSize: 12 },
        formatter: makeTooltipFormatter(weeks)
      },
      legend: {
        type: 'scroll',
        top: 0,
        textStyle: { color: 'var(--text-secondary, #666)', fontSize: 11 }
      },
      grid: {
        left: '3%',
        right: '4%',
        bottom: '3%',
        top: 40,
        containLabel: true
      },
      xAxis: {
        type: 'category',
        data: weeks,
        axisLabel: {
          color: 'var(--text-secondary, #666)',
          fontSize: 10,
          rotate: weeks.length > 30 ? 45 : 0,
          interval: Math.max(1, Math.floor(weeks.length / 20)),
          formatter: (value: string) => formatXAxisDate(value, weeks)
        },
        axisLine: { lineStyle: { color: 'var(--border-color, #e0e0e0)' } }
      },
      yAxis: {
        type: 'value',
        name: '%',
        min: 0,
        max: 100,
        nameTextStyle: { color: 'var(--text-secondary, #666)', fontSize: 11 },
        axisLabel: {
          color: 'var(--text-secondary, #666)',
          fontSize: 11,
          formatter: '{value}%'
        },
        splitLine: { lineStyle: { color: 'var(--border-color-light, #f0f0f0)' } }
      },
      series
    } as EChartsCoreOption
  })

  function onFilterChange() {
    // 触发 computed 重新计算
  }
</script>

<style scoped lang="scss">
  .nass-crop-section-content {
    display: flex;
    flex-direction: column;
    gap: 16px;
  }

  .crop-controls {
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
