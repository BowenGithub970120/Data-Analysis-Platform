<!--
  NdviSection — 牧区土壤湿度 / 旱情 Section

  展示全球8大牧区的土壤湿度/旱情指标（土壤湿度 GWETPROF / 蒸散 EVLAND / 温度 T2M）。
  3 指标切换 + 区域选择器。

  数据源：后端 /api/v1/cattle-global/climate/soil-moisture（NASA POWER 真实土壤湿度，非 NDVI 植被指数）
-->
<template>
  <ChainSection
    chain="climate-index"
    title="牧区土壤湿度 / 旱情"
    :count="hasData ? activeIndicators.length : 0"
    :open="open"
    @update:open="(v: boolean) => $emit('update:open', v)"
  >
    <div class="ndvi-section-content">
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
        <span class="empty-text">暂无牧区土壤湿度数据</span>
      </div>

      <!-- 数据态 -->
      <template v-else>
        <div class="ndvi-controls">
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
                :label="region"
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
      </template>
    </div>
  </ChainSection>
</template>

<script setup lang="ts">
  import { getCssVar } from '@/utils/ui/colors'

  import { ref, computed } from 'vue'
  import type { EChartsCoreOption } from 'echarts/core'
  import ChainSection from '../../components/charts/ChainSection.vue'
  import ChartTableCard from '@/views/market-analysis/_shared/ChartTableCard.vue'
  import type { NdviPoint } from '@/types/cattle-global'
  import { formatXAxisDate, formatTooltipDate } from '@/utils/cattle-global/date-format'
  import { ZOOM_GRID, createDataZoom } from '@/utils/cattle-global/echarts/common'

  defineOptions({ name: 'NdviSection' })

  const props = defineProps<{
    data?: NdviPoint[] | null
    loading?: boolean
    error?: string | null
    open: boolean
  }>()

  defineEmits<{
    (e: 'update:open', value: boolean): void
  }>()

  const INDICATOR_OPTIONS = [
    { value: 'gwetprof', label: '土壤湿度 (GWETPROF)' },
    { value: 'evland', label: '蒸散 (EVLAND)' },
    { value: 't2m', label: '温度 (T2M)' }
  ] as const

  type IndicatorKey = 'gwetprof' | 'evland' | 't2m'

  const indicatorConfig: Record<IndicatorKey, { label: string; unit: string; color: string }> = {
    gwetprof: { label: '土壤湿度', unit: 'm³/m³', color: getCssVar('--art-info') || '#3b82f6' },
    evland: { label: '蒸散', unit: 'mm/day', color: getCssVar('--chart-2') || '#10b981' },
    t2m: { label: '2m 温度', unit: '°C', color: getCssVar('--art-error') || '#ef4444' }
  }

  const activeIndicators = ref<IndicatorKey[]>(['gwetprof', 'evland', 't2m'])
  const selectedRegions = ref<string[]>([])

  const hasData = computed(() => props.data && props.data.length > 0)

  const availableRegions = computed(() => {
    if (!props.data) return []
    const set = new Set<string>()
    for (const p of props.data) {
      set.add(p.region)
    }
    return Array.from(set).sort()
  })

  const regionLabel = computed(() => {
    if (selectedRegions.value.length === 0) return '8大牧区均值'
    if (selectedRegions.value.length <= 3) return selectedRegions.value.join(', ')
    return `${selectedRegions.value.length} 个牧区`
  })

  // 区域配色
  const REGION_COLORS: Record<string, string> = {
    北美大平原: '#3b82f6',
    北美中西部: '#6366f1',
    巴西南部: '#10b981',
    巴西中西部: '#059669',
    阿根廷潘帕斯: '#f59e0b',
    澳大利亚东部: '#ef4444',
    澳大利亚南部: '#dc2626',
    欧洲西部: '#8b5cf6'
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

    // 多年度（去重日期 > 24）则启用时间缩放轴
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
        name: region,
        type: 'line',
        data,
        smooth: true,
        symbol: 'none',
        lineStyle: { width: 2, color },
        areaStyle: {
          color: {
            type: 'linear',
            x: 0,
            y: 0,
            x2: 0,
            y2: 1,
            colorStops: [
              { offset: 0, color: color + '20' },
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
        // eslint-disable-next-line @typescript-eslint/no-explicit-any -- echarts formatter/option 宽松类型（图表配置边界）
        formatter: (params: any) => {
          const items = Array.isArray(params) ? params : [params]
          if (items.length === 0) return ''
          const dateLabel = formatTooltipDate(String(items[0].axisValue), dates)
          let html = `<div style="font-weight:600;margin-bottom:4px">${dateLabel}</div>`
          for (const item of items) {
            const val =
              typeof item.data === 'number' ? item.data.toFixed(3) + ' ' + config.unit : '--'
            html += `<div style="margin-top:2px">${item.marker} ${item.seriesName}：${val}</div>`
          }
          return html
        }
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
        name: config.unit,
        nameTextStyle: { color: 'var(--text-secondary, #666)', fontSize: 11 },
        axisLabel: { color: 'var(--text-secondary, #666)', fontSize: 11 },
        splitLine: { lineStyle: { color: 'var(--border-color-light, #f0f0f0)' } }
      },
      series
    } as EChartsCoreOption
  }

  function onFilterChange() {
    // 触发 computed 重新计算
  }
</script>

<style scoped lang="scss">
  .ndvi-section-content {
    display: flex;
    flex-direction: column;
    gap: 16px;
  }

  .ndvi-controls {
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
