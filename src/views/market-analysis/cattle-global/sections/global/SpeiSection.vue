<!--
  SpeiSection — SPEI 标准化降水蒸散指数 Section (Phase 1)

  展示全球8大牧区的 SPEI 干旱指数时间序列。
  折线图 + 区域选择器。

  数据源：后端 /api/v1/cattle-global/climate/spei
-->
<template>
  <ChainSection
    chain="climate-index"
    title="SPEI 标准化降水蒸散指数"
    :count="hasData ? 1 : 0"
    :open="open"
    @update:open="(v: boolean) => $emit('update:open', v)"
  >
    <div class="spei-section-content">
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
        <span class="empty-text">暂无 SPEI 数据</span>
      </div>

      <!-- 数据态 -->
      <template v-else>
        <div class="spei-controls">
          <div class="control-group">
            <span class="control-label">选择牧区：</span>
            <el-select
              v-model="selectedRegions"
              multiple
              collapse-tags
              collapse-tags-tooltip
              placeholder="全部牧区"
              size="small"
              style="width: 360px"
              @change="onFilterChange"
            >
              <el-option
                v-for="region in availableRegions"
                :key="region"
                :label="region"
                :value="region"
              />
            </el-select>
          </div>
          <div class="control-group">
            <span class="control-label">时间尺度：</span>
            <el-radio-group v-model="speiScale" size="small" @change="onFilterChange">
              <el-radio-button value="all">全部</el-radio-button>
              <el-radio-button value="1m">1月</el-radio-button>
              <el-radio-button value="3m">3月</el-radio-button>
              <el-radio-button value="6m">6月</el-radio-button>
              <el-radio-button value="12m">12月</el-radio-button>
            </el-radio-group>
          </div>
        </div>
        <ChartTableCard
          v-if="chartOption"
          :title="chartTitle"
          :meta="{ frequency: '月度', source: 'SPEI Global Drought Monitor', unit: 'SPEI 指数' }"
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
  import type { SpeiPoint } from '@/types/cattle-global'

  defineOptions({ name: 'SpeiSection' })

  const props = defineProps<{
    data?: SpeiPoint[] | null
    loading?: boolean
    error?: string | null
    open: boolean
  }>()

  defineEmits<{
    (e: 'update:open', value: boolean): void
  }>()

  const selectedRegions = ref<string[]>([])
  const speiScale = ref<'all' | '1m' | '3m' | '6m' | '12m'>('all')

  const hasData = computed(() => props.data && props.data.length > 0)

  const availableRegions = computed(() => {
    if (!props.data) return []
    const set = new Set<string>()
    for (const p of props.data) {
      set.add(p.region)
    }
    return Array.from(set).sort()
  })

  const chartTitle = computed(() => {
    if (selectedRegions.value.length === 0) return '8大牧区 SPEI 趋势对比'
    if (selectedRegions.value.length <= 3) {
      return `${selectedRegions.value.join(', ')} SPEI 趋势`
    }
    return `${selectedRegions.value.length} 个牧区 SPEI 趋势对比`
  })

  // 区域配色
  const REGION_COLORS: Record<string, string> = {
    '北美大平原': '#3b82f6',
    '北美中西部': '#6366f1',
    '巴西南部': '#10b981',
    '巴西中西部': '#059669',
    '阿根廷潘帕斯': '#f59e0b',
    '澳大利亚东部': '#ef4444',
    '澳大利亚南部': '#dc2626',
    '欧洲西部': '#8b5cf6'
  }

  const DEFAULT_PALETTE = [
    '#3b82f6', '#ef4444', '#10b981', '#f59e0b', '#8b5cf6',
    '#ec4899', '#06b6d4', '#f97316'
  ]

  const chartOption = computed<EChartsCoreOption | null>(() => {
    if (!props.data || props.data.length === 0) return null

    const targetRegions =
      selectedRegions.value.length > 0
        ? selectedRegions.value
        : availableRegions.value

    if (targetRegions.length === 0) return null

    // 为每个区域构建时间序列
    const regionDateMap = new Map<string, Map<string, number[]>>()
    for (const p of props.data) {
      if (!targetRegions.includes(p.region)) continue
      if (!regionDateMap.has(p.region)) regionDateMap.set(p.region, new Map())
      const dateMap = regionDateMap.get(p.region)!
      if (!dateMap.has(p.date)) dateMap.set(p.date, [])
      dateMap.get(p.date)!.push(p.spei)
    }

    // 收集所有日期并排序
    const allDates = new Set<string>()
    for (const [, dateMap] of regionDateMap) {
      for (const d of dateMap.keys()) {
        allDates.add(d)
      }
    }
    const dates = Array.from(allDates).sort()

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
            x: 0, y: 0, x2: 0, y2: 1,
            colorStops: [
              { offset: 0, color: color + '25' },
              { offset: 1, color: color + '03' }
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
        formatter: (params: any) => {
          if (!Array.isArray(params) || params.length === 0) return ''
          const date = params[0].axisValue
          let html = `<div style="font-weight:600;margin-bottom:4px">${date}</div>`
          for (const item of params) {
            const val = item.data
            const severity =
              val <= -2 ? '极端干旱' :
              val <= -1.5 ? '严重干旱' :
              val <= -1 ? '中度干旱' :
              val <= -0.5 ? '轻微干旱' :
              val >= 2 ? '极端湿润' :
              val >= 1.5 ? '严重湿润' :
              val >= 1 ? '中度湿润' :
              val >= 0.5 ? '轻微湿润' : '正常'
            html += `<div style="display:flex;align-items:center;gap:6px;margin-top:2px">
              <span style="display:inline-block;width:8px;height:8px;border-radius:50%;background:${item.color}"></span>
              <span>${item.seriesName}: ${val.toFixed(2)} (${severity})</span>
            </div>`
          }
          return html
        }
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
        data: dates,
        axisLabel: {
          color: 'var(--text-secondary, #666)',
          fontSize: 10,
          rotate: dates.length > 40 ? 45 : 0,
          interval: Math.max(1, Math.floor(dates.length / 20))
        },
        axisLine: { lineStyle: { color: 'var(--border-color, #e0e0e0)' } }
      },
      yAxis: {
        type: 'value',
        name: 'SPEI',
        nameTextStyle: { color: 'var(--text-secondary, #666)', fontSize: 11 },
        axisLabel: { color: 'var(--text-secondary, #666)', fontSize: 11 },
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
  .spei-section-content {
    display: flex;
    flex-direction: column;
    gap: 16px;
  }

  .spei-controls {
    display: flex;
    align-items: center;
    gap: 16px;
    flex-wrap: wrap;
    padding: 4px 0;

    .control-group {
      display: flex;
      align-items: center;
      gap: 6px;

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
    color: var(--el-color-danger, #f56c6c);
    font-size: 14px;
  }

  .empty-text {
    color: var(--text-muted, #999);
    font-size: 14px;
  }
</style>
