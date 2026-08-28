<!--
  PastureNdviSection — 牧区土壤湿度/气象指数 Section

  展示全球8大牧区的土壤湿度（soilMoisture）、蒸散（evapotranspiration）、
  温度（temp）三个指标。
  折线图 + 牧区选择器，直接消费 PastureNdviPoint[]。
-->
<template>
  <ChainSection
    chain="drought"
    title="土壤与蒸散"
    :count="activeIndicators.length"
    :open="open"
    @update:open="(v: boolean) => $emit('update:open', v)"
  >
    <div class="pasture-ndvi-controls">
      <div class="control-group">
        <span class="control-label">指标：</span>
        <el-checkbox-group v-model="activeIndicators" size="small" @change="onFilterChange">
          <el-checkbox
            v-for="indicator in INDICATOR_OPTIONS"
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
    </div>

    <!-- 为每个激活的指标渲染一张图 -->
    <template v-for="indicator in activeIndicators" :key="indicator">
      <ChartTableCard
        v-if="getIndicatorOption(indicator)"
        :title="`${indicatorConfig[indicator]?.label || indicator} — ${regionLabel}`"
        badge="原始数据"
        :meta="{
          frequency: '月度',
          source: 'NASA POWER (GWETPROF / EVLAND / T2M)',
          unit: indicatorConfig[indicator]?.unit || '',
          updateFrequency: '每月5-10号（滞后6-8个月）'
        }"
        :option="getIndicatorOption(indicator)!"
        height="380px"
      />
    </template>

    <div v-if="activeIndicators.length === 0" class="section-empty">
      <span class="empty-text">请至少选择一个指标</span>
    </div>

    <slot name="ndvi-gee" />
  </ChainSection>
</template>

<script setup lang="ts">
  import { ref, computed } from 'vue'
  import type { EChartsCoreOption } from 'echarts/core'
  import ChainSection from '../../components/charts/ChainSection.vue'
  import ChartTableCard from '@/views/market-analysis/_shared/ChartTableCard.vue'
  import type { PastureNdviPoint } from '@/types/cattle-global'
  import { REGION_NAME_MAP } from '@/utils/cattle-global/constants'
  import { formatXAxisDate, formatTooltipDate } from '@/utils/cattle-global/date-format'

  defineOptions({ name: 'PastureNdviSection' })

  const props = defineProps<{
    data?: PastureNdviPoint[] | null
    open: boolean
  }>()

  defineEmits<{
    (e: 'update:open', value: boolean): void
  }>()

  type IndicatorKey = 'soilMoisture' | 'evapotranspiration' | 'temp'

  const INDICATOR_OPTIONS = [
    { value: 'soilMoisture' as IndicatorKey, label: '土壤湿度' },
    { value: 'evapotranspiration' as IndicatorKey, label: '蒸散' },
    { value: 'temp' as IndicatorKey, label: '温度' }
  ] as const

  const indicatorConfig: Record<IndicatorKey, { label: string; unit: string }> = {
    soilMoisture: { label: '土壤湿度', unit: 'm³/m³' },
    evapotranspiration: { label: '蒸散', unit: 'mm/day' },
    temp: { label: '温度', unit: '°C' }
  }

  const activeIndicators = ref<IndicatorKey[]>(['soilMoisture', 'evapotranspiration', 'temp'])
  const selectedRegions = ref<string[]>([])

  const availableRegions = computed(() => {
    if (!props.data) return []
    const set = new Set<string>()
    for (const p of props.data) {
      set.add(p.region)
    }
    return Array.from(set).sort()
  })

  const regionLabel = computed(() => {
    if (selectedRegions.value.length === 0) return '全部牧区均值'
    const labels = selectedRegions.value.map((r) => REGION_NAME_MAP[r] || r)
    if (labels.length <= 3) return labels.join(', ')
    return `${labels.length} 个牧区`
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

  function getIndicatorOption(indicator: IndicatorKey): EChartsCoreOption | null {
    if (!props.data || props.data.length === 0) return null

    const targetRegions =
      selectedRegions.value.length > 0 ? selectedRegions.value : availableRegions.value

    if (targetRegions.length === 0) return null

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

    const config = indicatorConfig[indicator]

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

    return {
      tooltip: {
        trigger: 'axis',
        // eslint-disable-next-line @typescript-eslint/no-explicit-any -- echarts formatter/option 宽松类型（图表配置边界）
        formatter: (params: any) => {
          if (!Array.isArray(params) || params.length === 0) return ''
          const date = params[0].axisValue
          let html = `<div style="font-weight:600;margin-bottom:4px">${formatTooltipDate(String(date), dates)}</div>`
          for (const item of params) {
            const val = typeof item.data === 'number' ? item.data.toFixed(3) : '--'
            html += `<div style="margin-top:2px">${item.marker} ${item.seriesName}：${val} ${config.unit}</div>`
          }
          return html
        }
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
          rotate: dates.length > 40 ? 45 : 0,
          formatter: (value: string) => formatXAxisDate(value, dates)
        }
      },
      yAxis: {
        type: 'value',
        name: config.unit,
        axisLabel: {
          formatter: (v: number) => v.toLocaleString('zh-CN', { maximumFractionDigits: 2 })
        }
      },
      series
    } as EChartsCoreOption
  }

  function onFilterChange() {
    // 触发 computed 重新计算
  }
</script>

<style scoped lang="scss">
  .pasture-ndvi-controls {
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
