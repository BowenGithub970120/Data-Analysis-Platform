<!--
  NassPastureSection — NASS 牧场状况 Section (Phase 1)

  展示美国24州牧场状况（Very Poor → Excellent 5级）。
  堆叠面积图 + 州选择器。

  数据源：后端 /api/v1/cattle-global/climate/nass-pasture
-->
<template>
  <ChainSection
    chain="nass"
    title="NASS 牧场状况"
    :count="1"
    :open="open"
    @update:open="(v: boolean) => $emit('update:open', v)"
  >
    <div class="nass-section-content">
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
        <span class="empty-text">暂无 NASS 牧场状况数据</span>
      </div>

      <!-- 数据态 -->
      <template v-else>
        <div class="state-selector">
          <span class="selector-label">选择州：</span>
          <el-select
            v-model="selectedState"
            placeholder="全部州"
            clearable
            size="small"
            style="width: 200px"
            @change="onStateChange"
          >
            <el-option label="全部州（堆叠）" value="" />
            <el-option
              v-for="state in availableStates"
              :key="state.code"
              :label="`${state.code} - ${state.name}`"
              :value="state.code"
            />
          </el-select>
        </div>
        <ChartTableCard
          v-if="chartOption"
          :title="selectedState ? `${selectedState} 牧场状况` : '全美24州牧场状况堆叠'"
          :meta="{ frequency: '周度', source: 'USDA NASS', unit: '%' }"
          :option="chartOption"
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
  import type { NassPasturePoint } from '@/types/cattle-global'
  import { makeTooltipFormatter, formatXAxisDate } from '@/utils/cattle-global/date-format'

  defineOptions({ name: 'NassPastureSection' })

  const props = defineProps<{
    data?: NassPasturePoint[] | null
    loading?: boolean
    error?: string | null
    open: boolean
  }>()

  defineEmits<{
    (e: 'update:open', value: boolean): void
  }>()

  const selectedState = ref<string>('')

  const hasData = computed(() => props.data && props.data.length > 0)

  const availableStates = computed(() => {
    if (!props.data) return []
    const stateSet = new Map<string, string>()
    for (const p of props.data) {
      if (!stateSet.has(p.state_code)) {
        stateSet.set(p.state_code, p.state_name)
      }
    }
    return Array.from(stateSet.entries()).map(([code, name]) => ({ code, name }))
  })

  // 条件等级排序
  const CONDITION_ORDER = ['Very Poor', 'Poor', 'Fair', 'Good', 'Excellent']
  const CONDITION_COLORS: Record<string, string> = {
    'Very Poor': '#d73027',
    Poor: '#fc8d59',
    Fair: '#fee08b',
    Good: '#91cf60',
    Excellent: '#1a9850'
  }

  const chartOption = computed<EChartsCoreOption | null>(() => {
    if (!props.data || props.data.length === 0) return null

    // 按州过滤
    const filtered = selectedState.value
      ? props.data.filter((p) => p.state_code === selectedState.value)
      : props.data

    if (filtered.length === 0) return null

    // 聚合：按 week_ending + condition_class 聚合 value（取均值）
    const weekMap = new Map<string, Map<string, number[]>>()
    for (const p of filtered) {
      const key = p.week_ending
      if (!weekMap.has(key)) weekMap.set(key, new Map())
      const condMap = weekMap.get(key)!
      if (!condMap.has(p.condition_class)) condMap.set(p.condition_class, [])
      condMap.get(p.condition_class)!.push(p.value)
    }

    // 排序周
    const weeks = Array.from(weekMap.keys()).sort()

    // 构建 series
    const series = CONDITION_ORDER.map((cond) => {
      const data = weeks.map((w) => {
        const vals = weekMap.get(w)?.get(cond)
        if (!vals || vals.length === 0) return 0
        return vals.reduce((a, b) => a + b, 0) / vals.length
      })
      return {
        name: cond,
        type: 'line',
        stack: 'total',
        areaStyle: {},
        data,
        smooth: true,
        symbol: 'none',
        lineStyle: { width: 1, color: CONDITION_COLORS[cond] || '#999' },
        itemStyle: { color: CONDITION_COLORS[cond] || '#999' }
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
        data: CONDITION_ORDER,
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
          rotate: weeks.length > 40 ? 45 : 0,
          interval: Math.max(1, Math.floor(weeks.length / 20)),
          formatter: (value: string) => formatXAxisDate(value, weeks)
        },
        axisLine: { lineStyle: { color: 'var(--border-color, #e0e0e0)' } }
      },
      yAxis: {
        type: 'value',
        name: '%',
        max: 100,
        nameTextStyle: { color: 'var(--text-secondary, #666)', fontSize: 11 },
        axisLabel: { color: 'var(--text-secondary, #666)', fontSize: 11 },
        splitLine: { lineStyle: { color: 'var(--border-color-light, #f0f0f0)' } }
      },
      series
    } as EChartsCoreOption
  })

  function onStateChange() {
    // 触发重新计算
  }
</script>

<style scoped lang="scss">
  .nass-section-content {
    display: flex;
    flex-direction: column;
    gap: 16px;
  }

  .state-selector {
    display: flex;
    gap: 8px;
    align-items: center;
    padding: 8px 0;

    .selector-label {
      font-size: 13px;
      color: var(--text-secondary, #666);
      white-space: nowrap;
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
