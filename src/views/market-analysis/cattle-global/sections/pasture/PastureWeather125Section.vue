<!--
  PastureWeather125Section — 125km 网格天气 Section

  展示 Brazil Cerrado / Pantanal / New Zealand 的 125km 网格日度天气数据。
  支持指标选择（温度/降水/湿度/风速/THI）和区域筛选。
  折线图，多条线 = region × point 聚合后的区域均值。
-->
<template>
  <ChainSection
    chain="drought"
    title="125km 网格天气"
    :count="activeIndicators.length"
    :open="open"
    @update:open="(v: boolean) => $emit('update:open', v)"
  >
    <div class="weather125-controls">
      <div class="control-group">
        <span class="control-label">指标：</span>
        <el-checkbox-group v-model="activeIndicators" size="small">
          <el-checkbox
            v-for="ind in INDICATOR_OPTIONS"
            :key="ind.value"
            :label="ind.value"
            :value="ind.value"
          >
            {{ ind.label }}
          </el-checkbox>
        </el-checkbox-group>
      </div>
      <div class="control-group">
        <span class="control-label">区域：</span>
        <el-select
          v-model="selectedRegions"
          multiple
          collapse-tags
          collapse-tags-tooltip
          placeholder="全部区域"
          size="small"
          style="width: 300px"
        >
          <el-option
            v-for="region in availableRegions"
            :key="region"
            :label="region"
            :value="region"
          />
        </el-select>
      </div>
    </div>

    <template v-for="indicator in activeIndicators" :key="indicator">
      <ChartTableCard
        v-if="getChartOption(indicator)"
        :title="`${INDICATOR_LABEL[indicator]} — ${regionLabel}`"
        :meta="{
          frequency: '日度',
          source: 'Open-Meteo / ERA5',
          unit: INDICATOR_UNIT[indicator],
          updateFrequency: '每日（次日更新）'
        }"
        :option="getChartOption(indicator)!"
        height="380px"
      />
    </template>

    <div v-if="activeIndicators.length === 0" class="section-empty">
      <span class="empty-text">请至少选择一个指标</span>
    </div>
  </ChainSection>
</template>

<script setup lang="ts">
  import { ref, computed } from 'vue'
  import type { EChartsCoreOption } from 'echarts/core'
  import ChainSection from '../../components/charts/ChainSection.vue'
  import ChartTableCard from '@/views/market-analysis/_shared/ChartTableCard.vue'
  import type { PastureWeather125Point } from '@/types/cattle-global'
  import { formatXAxisDate, formatTooltipDate } from '@/utils/cattle-global/date-format'

  defineOptions({ name: 'PastureWeather125Section' })

  const props = defineProps<{
    data?: PastureWeather125Point[] | null
    open: boolean
  }>()

  defineEmits<{
    (e: 'update:open', value: boolean): void
  }>()

  // ── 指标配置 ──
  type IndicatorKey =
    | 'tempMean'
    | 'tempMax'
    | 'tempMin'
    | 'precipSum'
    | 'humidityMean'
    | 'windSpeed'
    | 'thi'

  const INDICATOR_OPTIONS = [
    { value: 'tempMean' as IndicatorKey, label: '日均温度' },
    { value: 'tempMax' as IndicatorKey, label: '日最高温度' },
    { value: 'tempMin' as IndicatorKey, label: '日最低温度' },
    { value: 'precipSum' as IndicatorKey, label: '日降水总量' },
    { value: 'humidityMean' as IndicatorKey, label: '日均湿度' },
    { value: 'windSpeed' as IndicatorKey, label: '日均风速' },
    { value: 'thi' as IndicatorKey, label: 'THI 热应激指数' }
  ] as const

  const INDICATOR_LABEL: Record<string, string> = {
    tempMean: '日均温度',
    tempMax: '日最高温度',
    tempMin: '日最低温度',
    precipSum: '日降水总量',
    humidityMean: '日均湿度',
    windSpeed: '日均风速',
    thi: 'THI 热应激指数'
  }

  const INDICATOR_UNIT: Record<string, string> = {
    tempMean: '°C',
    tempMax: '°C',
    tempMin: '°C',
    precipSum: 'mm',
    humidityMean: '%',
    windSpeed: 'm/s',
    thi: 'THI'
  }

  const activeIndicators = ref<IndicatorKey[]>(['tempMean', 'precipSum', 'thi'])
  const selectedRegions = ref<string[]>([])

  const availableRegions = computed(() => {
    if (!props.data) return []
    const set = new Set<string>()
    for (const p of props.data) set.add(p.region)
    return Array.from(set).sort()
  })

  const regionLabel = computed(() => {
    const sel = selectedRegions.value.length > 0 ? selectedRegions.value : availableRegions.value
    if (sel.length <= 3) return sel.join(', ')
    return `${sel.length} 个区域`
  })

  // 区域配色
  const REGION_COLORS: Record<string, string> = {
    brazil_cerrado: '#10b981',
    brazil_pantanal: '#f59e0b',
    new_zealand: '#3b82f6'
  }

  function getChartOption(indicator: string): EChartsCoreOption | null {
    const src = props.data
    if (!src || src.length === 0) return null

    const targetRegions =
      selectedRegions.value.length > 0 ? selectedRegions.value : availableRegions.value

    // 按 region 聚合（所有 point 取日均值）
    const regionDateMap = new Map<string, Map<string, number[]>>()
    for (const p of src) {
      if (!targetRegions.includes(p.region)) continue
      if (!regionDateMap.has(p.region)) regionDateMap.set(p.region, new Map())
      const dateMap = regionDateMap.get(p.region)!
      if (!dateMap.has(p.date)) dateMap.set(p.date, [])
      // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态表单/对象键访问（运行时 schema 未知）
      dateMap.get(p.date)!.push((p as any)[indicator] as number)
    }

    // 收集所有日期
    const allDates = new Set<string>()
    for (const [, dateMap] of regionDateMap) {
      for (const d of dateMap.keys()) allDates.add(d)
    }
    const dates = Array.from(allDates).sort()
    const isMultiYear = dates.length > 365

    const series = targetRegions.map((region, idx) => {
      const dateMap = regionDateMap.get(region)
      const data = dates.map((d) => {
        const vals = dateMap?.get(d)
        if (!vals || vals.length === 0) return null
        return vals.reduce((a, b) => a + b, 0) / vals.length
      })
      return {
        name: region,
        type: 'line',
        data,
        smooth: false,
        symbol: 'none',
        lineStyle: { width: 1.5, color: REGION_COLORS[region] || `hsl(${idx * 120}, 60%, 50%)` }
      }
    })

    const unit = INDICATOR_UNIT[indicator] || ''

    return {
      tooltip: {
        trigger: 'axis',
        // eslint-disable-next-line @typescript-eslint/no-explicit-any -- echarts formatter/option 宽松类型（图表配置边界）
        formatter: (params: any) => {
          if (!Array.isArray(params) || params.length === 0) return ''
          const date = params[0].axisValue
          let html = `<div style="font-weight:600;margin-bottom:4px">${formatTooltipDate(String(date), dates)}</div>`
          for (const item of params) {
            const val = typeof item.data === 'number' ? item.data.toFixed(2) : '--'
            html += `<div style="margin-top:2px">${item.marker} ${item.seriesName}：${val} ${unit}</div>`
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
          rotate: dates.length > 180 ? 45 : 0,
          formatter: (value: string) => formatXAxisDate(value, dates)
        }
      },
      yAxis: {
        type: 'value',
        name: unit,
        axisLabel: {
          formatter: (v: number) => v.toLocaleString('zh-CN', { maximumFractionDigits: 2 })
        }
      },
      series
    } as EChartsCoreOption
  }
</script>

<style scoped lang="scss">
  .weather125-controls {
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
