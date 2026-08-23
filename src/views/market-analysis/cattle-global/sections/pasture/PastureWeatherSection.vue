<!--
  PastureWeatherSection — 牧区天气（温度与热应激） Section

  展示全球8大牧区的月均温度（tempMean）、THI>72天数（thiDaysGt72）、
  月均湿度（humidityMean）、月降水总量（precipSum）。
  支持月度聚合/日度明细切换。
  折线图 + 牧区选择器，直接消费 PastureWeatherMonthlyPoint[] / PastureWeatherDailyPoint[]。
-->
<template>
  <ChainSection
    chain="drought"
    title="温度与热应激"
    :count="activeIndicators.length"
    :open="open"
    @update:open="(v: boolean) => $emit('update:open', v)"
  >
    <div class="pasture-weather-controls">
      <div class="control-group">
        <span class="control-label">粒度：</span>
        <el-radio-group v-model="granularity" size="small" @change="onGranularityChange">
          <el-radio-button label="monthly">月度聚合</el-radio-button>
          <el-radio-button label="daily">日度明细</el-radio-button>
        </el-radio-group>
      </div>
      <div class="control-group">
        <span class="control-label">指标：</span>
        <el-checkbox-group v-model="activeIndicators" size="small" @change="onFilterChange">
          <el-checkbox
            v-for="indicator in currentIndicatorOptions"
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
        :title="`${(currentIndicatorConfig as Record<string, { label: string; unit: string }>)[indicator]?.label || indicator} — ${regionLabel}`"
        badge="分析计算"
        :meta="{
          frequency: granularity === 'daily' ? '日度' : '月度',
          source: 'ERA5 / GFS',
          unit:
            (currentIndicatorConfig as Record<string, { label: string; unit: string }>)[indicator]
              ?.unit || '',
          updateFrequency:
            granularity === 'daily' ? '每日（次日UTC更新）' : '每月5-10号（滞后2-3个月）'
        }"
        :option="getIndicatorOption(indicator)!"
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
  import type { PastureWeatherMonthlyPoint, PastureWeatherDailyPoint } from '@/types/cattle-global'
  import { REGION_NAME_MAP } from '@/utils/cattle-global/constants'
  import { formatTooltipDate, formatXAxisDate } from '@/utils/cattle-global/date-format'

  defineOptions({ name: 'PastureWeatherSection' })

  const props = defineProps<{
    data?: PastureWeatherMonthlyPoint[] | null
    dailyData?: PastureWeatherDailyPoint[] | null
    open: boolean
  }>()

  defineEmits<{
    (e: 'update:open', value: boolean): void
  }>()

  // ── 粒度切换 ──
  type Granularity = 'monthly' | 'daily'
  const granularity = ref<Granularity>('monthly')

  // ── 月度指标 ──
  type MonthlyIndicatorKey = 'tempMean' | 'thiDaysGt72' | 'humidityMean' | 'precipSum'
  const MONTHLY_INDICATOR_OPTIONS = [
    { value: 'tempMean' as MonthlyIndicatorKey, label: '月均温度' },
    { value: 'thiDaysGt72' as MonthlyIndicatorKey, label: 'THI>72天数' },
    { value: 'humidityMean' as MonthlyIndicatorKey, label: '月均湿度' },
    { value: 'precipSum' as MonthlyIndicatorKey, label: '月降水总量' }
  ] as const

  const monthlyIndicatorConfig: Record<MonthlyIndicatorKey, { label: string; unit: string }> = {
    tempMean: { label: '月均温度', unit: '°C' },
    thiDaysGt72: { label: 'THI>72天数', unit: '天' },
    humidityMean: { label: '月均湿度', unit: '%' },
    precipSum: { label: '月降水总量', unit: 'mm' }
  }

  // ── 日度指标 ──
  type DailyIndicatorKey = 'tempMean' | 'precipSum' | 'humidityMean'
  const DAILY_INDICATOR_OPTIONS = [
    { value: 'tempMean' as DailyIndicatorKey, label: '日均温度' },
    { value: 'precipSum' as DailyIndicatorKey, label: '日降水总量' },
    { value: 'humidityMean' as DailyIndicatorKey, label: '日均湿度' }
  ] as const

  const dailyIndicatorConfig: Record<DailyIndicatorKey, { label: string; unit: string }> = {
    tempMean: { label: '日均温度', unit: '°C' },
    precipSum: { label: '日降水总量', unit: 'mm' },
    humidityMean: { label: '日均湿度', unit: '%' }
  }

  // ── 当前指标集（根据粒度动态切换）──
  const currentIndicatorOptions = computed(() =>
    granularity.value === 'monthly' ? MONTHLY_INDICATOR_OPTIONS : DAILY_INDICATOR_OPTIONS
  )

  const currentIndicatorConfig = computed(() =>
    granularity.value === 'monthly' ? monthlyIndicatorConfig : dailyIndicatorConfig
  )

  const activeMonthlyIndicators = ref<MonthlyIndicatorKey[]>([
    'tempMean',
    'thiDaysGt72',
    'humidityMean'
  ])
  const activeDailyIndicators = ref<DailyIndicatorKey[]>(['tempMean', 'precipSum', 'humidityMean'])

  const activeIndicators = computed<string[]>({
    get: () =>
      granularity.value === 'monthly' ? activeMonthlyIndicators.value : activeDailyIndicators.value,
    set: (v) => {
      if (granularity.value === 'monthly') {
        activeMonthlyIndicators.value = v as MonthlyIndicatorKey[]
      } else {
        activeDailyIndicators.value = v as DailyIndicatorKey[]
      }
    }
  })

  // 切换粒度时自动重置为默认指标集
  function onGranularityChange() {
    selectedRegions.value = []
  }

  const selectedRegions = ref<string[]>([])

  // ── 当前有效数据源 ──
  const currentData = computed(() =>
    granularity.value === 'monthly' ? props.data : props.dailyData
  )

  const availableRegions = computed(() => {
    const src = currentData.value
    if (!src) return []
    const set = new Set<string>()
    for (const p of src) {
      set.add(p.region)
    }
    return Array.from(set).sort()
  })

  const regionLabel = computed(() => {
    if (selectedRegions.value.length === 0) return '全部牧区均值'
    const labels = selectedRegions.value.map((r) => REGION_NAME_MAP[r] || r)
    if (selectedRegions.value.length <= 3) return labels.join(', ')
    return `${selectedRegions.value.length} 个牧区`
  })

  // 牧区配色：使用英文键名（与数据库一致），展示时通过 REGION_NAME_MAP 转中文
  const REGION_COLORS: Record<string, string> = {
    brazil_cerrado: '#10b981',
    argentina_pampas: '#f59e0b',
    australia_qld: '#ef4444',
    australia_nsw: '#dc2626',
    us_central: '#3b82f6',
    uruguay: '#8b5cf6',
    paraguay: '#ec4899',
    europe_france: '#06b6d4'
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

  function getIndicatorOption(indicator: string): EChartsCoreOption | null {
    const src = currentData.value
    if (!src || src.length === 0) return null

    const targetRegions =
      selectedRegions.value.length > 0 ? selectedRegions.value : availableRegions.value

    if (targetRegions.length === 0) return null

    // 为每个区域构建时间序列
    const regionDateMap = new Map<string, Map<string, number[]>>()
    for (const p of src) {
      if (!targetRegions.includes(p.region)) continue
      if (!regionDateMap.has(p.region)) regionDateMap.set(p.region, new Map())
      const dateMap = regionDateMap.get(p.region)!
      const date =
        'date' in p ? (p as PastureWeatherDailyPoint).date : (p as PastureWeatherMonthlyPoint).date
      if (!dateMap.has(date)) dateMap.set(date, [])
      dateMap.get(date)!.push((p as unknown as Record<string, unknown>)[indicator] as number)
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

    const config =
      currentIndicatorConfig.value[indicator as keyof typeof currentIndicatorConfig.value]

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
          let html = `<div style="font-weight:600;margin-bottom:4px">${formatTooltipDate(date, dates)}</div>`
          for (const item of params) {
            const val = typeof item.data === 'number' ? item.data.toFixed(2) : '--'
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
  .pasture-weather-controls {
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
