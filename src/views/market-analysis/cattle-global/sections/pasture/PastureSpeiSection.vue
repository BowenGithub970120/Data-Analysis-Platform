<!--
  PastureSpeiSection — 牧区 SPEI 标准化降水蒸散指数 Section

  展示全球8大牧区的 SPEI 指数时间序列，含 PET（潜在蒸散）和
  waterBalance（水分平衡）辅助指标。
  折线图 + 牧区选择器，直接消费 PastureSpeiPoint[]。
-->
<template>
  <ChainSection
    chain="drought"
    title="SPEI 标准化降水蒸散指数（牧区）"
    :count="1"
    :open="open"
    @update:open="(v: boolean) => $emit('update:open', v)"
  >
    <div class="pasture-spei-controls">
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
            :label="REGION_NAME_MAP[region] || region"
            :value="region"
          />
        </el-select>
      </div>
      <div class="control-group">
        <span class="control-label">指标：</span>
        <el-radio-group v-model="activeIndicator" size="small" @change="onFilterChange">
          <el-radio-button value="spei">SPEI</el-radio-button>
          <el-radio-button value="pet">PET</el-radio-button>
          <el-radio-button value="waterBalance">水分平衡</el-radio-button>
        </el-radio-group>
      </div>
    </div>
    <ChartTableCard
      v-if="chartOption"
      :title="chartTitle"
      :meta="{
        frequency: '月度',
        source: 'ERA5-Land / Copernicus',
        unit: indicatorUnit
      }"
      :option="chartOption"
      height="420px"
    />
    <div v-else class="section-empty">
      <span class="empty-text">当前筛选条件下无数据</span>
    </div>
  </ChainSection>
</template>

<script setup lang="ts">
  import { ref, computed } from 'vue'
  import type { EChartsCoreOption } from 'echarts/core'
  import ChainSection from '../../components/charts/ChainSection.vue'
  import ChartTableCard from '@/views/market-analysis/_shared/ChartTableCard.vue'
  import type { PastureSpeiPoint } from '@/types/cattle-global'
  import { REGION_NAME_MAP } from '@/utils/cattle-global/constants'

  defineOptions({ name: 'PastureSpeiSection' })

  const props = defineProps<{
    data?: PastureSpeiPoint[] | null
    open: boolean
  }>()

  defineEmits<{
    (e: 'update:open', value: boolean): void
  }>()

  type IndicatorKey = 'spei' | 'pet' | 'waterBalance'

  const selectedRegions = ref<string[]>([])
  const activeIndicator = ref<IndicatorKey>('spei')

  const indicatorLabels: Record<IndicatorKey, string> = {
    spei: 'SPEI 指数',
    pet: '潜在蒸散 (PET)',
    waterBalance: '水分平衡'
  }

  const indicatorUnits: Record<IndicatorKey, string> = {
    spei: 'SPEI 指数',
    pet: 'mm',
    waterBalance: 'mm'
  }

  const indicatorUnit = computed(() => indicatorUnits[activeIndicator.value])

  const availableRegions = computed(() => {
    if (!props.data) return []
    const set = new Set<string>()
    for (const p of props.data) {
      set.add(p.region)
    }
    return Array.from(set).sort()
  })

  const chartTitle = computed(() => {
    const prefix = indicatorLabels[activeIndicator.value]
    if (selectedRegions.value.length === 0) return `${prefix} — 全部牧区趋势对比`
    const labels = selectedRegions.value.map((r) => REGION_NAME_MAP[r] || r)
    if (labels.length <= 3) {
      return `${prefix} — ${labels.join(', ')} 趋势`
    }
    return `${prefix} — ${labels.length} 个牧区趋势对比`
  })

  // 牧区配色：使用英文键名（与数据库一致），展示时通过 REGION_NAME_MAP 转中文
  const REGION_COLORS: Record<string, string> = {
    us_central: '#3b82f6',
    brazil_cerrado: '#10b981',
    argentina_pampas: '#f59e0b',
    australia_qld: '#ef4444',
    australia_nsw: '#8b5cf6',
    europe_france: '#ec4899',
    uruguay: '#06b6d4',
    paraguay: '#84cc16'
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

  const chartOption = computed<EChartsCoreOption | null>(() => {
    if (!props.data || props.data.length === 0) return null

    const targetRegions =
      selectedRegions.value.length > 0 ? selectedRegions.value : availableRegions.value

    if (targetRegions.length === 0) return null

    const indicator = activeIndicator.value

    // 为每个区域构建时间序列
    const regionDateMap = new Map<string, Map<string, number[]>>()
    for (const p of props.data) {
      if (!targetRegions.includes(p.region)) continue
      if (!regionDateMap.has(p.region)) regionDateMap.set(p.region, new Map())
      const dateMap = regionDateMap.get(p.region)!
      if (!dateMap.has(p.date)) dateMap.set(p.date, [])
      dateMap.get(p.date)!.push(p[indicator] as number)
    }

    // 收集所有日期并排序
    const allDates = new Set<string>()
    for (const [, dateMap] of regionDateMap) {
      for (const d of dateMap.keys()) {
        allDates.add(d)
      }
    }
    const dates = Array.from(allDates).sort()
    const isMultiYear = dates.length > 24

    const series = targetRegions.map((region, idx) => {
      const dateMap = regionDateMap.get(region)
      const data = dates.map((d) => {
        const vals = dateMap?.get(d)
        if (!vals || vals.length === 0) return null
        return vals.reduce((a, b) => a + b, 0) / vals.length
      })
      const color = REGION_COLORS[region] || DEFAULT_PALETTE[idx % DEFAULT_PALETTE.length]
      return {
        name: REGION_NAME_MAP[region] || region,
        type: 'line',
        data,
        smooth: true,
        symbol: 'none',
        lineStyle: { width: 1.5, color }
      }
    })

    // SPEI 模式下 tooltip 显示干旱等级
    const isSpei = indicator === 'spei'

    const speiFormatter = (params: any) => {
      if (!Array.isArray(params) || params.length === 0) return ''
      const date = params[0].axisValue
      let html = `<div style="font-weight:600;margin-bottom:4px">${date}</div>`
      for (const item of params) {
        const val = item.data
        const severity =
          val <= -2
            ? '极端干旱'
            : val <= -1.5
              ? '严重干旱'
              : val <= -1
                ? '中度干旱'
                : val <= -0.5
                  ? '轻微干旱'
                  : val >= 2
                    ? '极端湿润'
                    : val >= 1.5
                      ? '严重湿润'
                      : val >= 1
                        ? '中度湿润'
                        : val >= 0.5
                          ? '轻微湿润'
                          : '正常'
        html += `<div style="display:flex;align-items:center;gap:6px;margin-top:2px">
          <span style="display:inline-block;width:8px;height:8px;border-radius:50%;background:${item.color}"></span>
          <span>${item.seriesName}：${val.toFixed(2)}（${severity}）</span>
        </div>`
      }
      return html
    }

    const defaultFormatter = (params: any) => {
      if (!Array.isArray(params) || params.length === 0) return ''
      const date = params[0].axisValue
      let html = `<div style="font-weight:600;margin-bottom:4px">${date}</div>`
      for (const item of params) {
        const val = typeof item.data === 'number' ? item.data.toFixed(2) : '--'
        html += `<div style="margin-top:2px">${item.marker} ${item.seriesName}：${val} ${indicatorUnit.value}</div>`
      }
      return html
    }

    return {
      tooltip: {
        trigger: 'axis',
        formatter: isSpei ? speiFormatter : defaultFormatter
      },
      legend: {
        type: 'scroll',
        bottom: 0,
        textStyle: { fontSize: 11 }
      },
      grid: isMultiYear
        ? { left: '3%', right: '4%', bottom: 80, top: 40, containLabel: true }
        : { left: '3%', right: '4%', bottom: '3%', top: 40, containLabel: true },
      ...(isMultiYear
        ? {
            dataZoom: [{ type: 'slider', bottom: 30, height: 16 }, { type: 'inside' }]
          }
        : {}),
      xAxis: {
        type: 'category',
        data: dates,
        axisLabel: {
          rotate: dates.length > 40 ? 45 : 0
        }
      },
      yAxis: {
        type: 'value',
        name: indicatorUnit.value,
        axisLabel: {
          formatter: (v: number) => v.toLocaleString('zh-CN', { maximumFractionDigits: 2 })
        }
      },
      series
    } as EChartsCoreOption
  })

  function onFilterChange() {
    // 触发 computed 重新计算
  }
</script>

<style scoped lang="scss">
  .pasture-spei-controls {
    display: flex;
    flex-wrap: wrap;
    grid-column: 1 / -1;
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

  .section-empty {
    display: flex;
    grid-column: 1 / -1;
    align-items: center;
    justify-content: center;
    min-height: 200px;
    padding: 24px;
  }

  .empty-text {
    font-size: 14px;
    color: var(--text-muted, #999);
  }
</style>
