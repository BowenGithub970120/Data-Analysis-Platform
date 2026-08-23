<!--
  PastureDroughtSection — 牧区干旱指数 Section

  展示全球8大牧区的干旱指数（droughtScore）、降水异常（precipAnomaly）、
  温度异常（tempAnomaly）三个指标。
  SPEI 指标支持切换 SPEI / PET（潜在蒸散）/ 水分平衡（waterBalance）。
  折线图 + 牧区选择器，直接消费 PastureDroughtPoint[] / PastureSpeiPoint[]。
-->
<template>
  <ChainSection
    chain="drought"
    title="水分与干旱"
    :count="activeIndicators.length"
    :open="open"
    @update:open="(v: boolean) => $emit('update:open', v)"
  >
    <div class="pasture-drought-controls">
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
      <!-- SPEI 指标特殊处理：支持切换 SPEI/PET/水分平衡 -->
      <template v-if="indicator === 'spei'">
        <div class="spei-sub-control">
          <span class="control-label">SPEI 子指标：</span>
          <el-radio-group v-model="speiSubMode" size="small" @change="onFilterChange">
            <el-radio-button label="spei">SPEI</el-radio-button>
            <el-radio-button label="pet">PET（潜在蒸散）</el-radio-button>
            <el-radio-button label="waterBalance">水分平衡</el-radio-button>
          </el-radio-group>
        </div>
        <ChartTableCard
          v-if="getIndicatorOption('spei')"
          :title="`${speiSubConfig.label} — ${regionLabel}`"
          badge="分析计算"
          :meta="{
            frequency: '月度',
            source: 'ERA5-Land / SPEIbase',
            unit: speiSubConfig.unit,
            updateFrequency: '每月10-15号（滞后1-2个月）'
          }"
          :option="getIndicatorOption('spei')!"
          height="380px"
        />
      </template>

      <!-- 非 SPEI 指标正常渲染 -->
      <ChartTableCard
        v-else-if="getIndicatorOption(indicator)"
        :title="`${indicatorConfig[indicator]?.label || indicator} — ${regionLabel}`"
        badge="分析计算"
        :meta="{
          frequency: '月度',
          source: 'ERA5-Land / Copernicus',
          unit: indicatorConfig[indicator]?.unit || '',
          updateFrequency: '每月10-15号（滞后1-2个月）'
        }"
        :option="getIndicatorOption(indicator)!"
        height="380px"
      />
    </template>

    <!-- SPEI 数据覆盖范围提示 -->
    <div
      v-if="activeIndicators.includes('spei') && speiData && speiData.length > 0"
      class="spei-info-banner"
    >
      <span class="info-icon">⚠️</span>
      <span
        >SPEI 数据仅覆盖 {{ SPEI_REGIONS.length }}/8 牧区（{{
          SPEI_REGIONS.map((r) => REGION_NAME_MAP[r] || r).join('、')
        }}），其他牧区暂无数据</span
      >
    </div>

    <div v-if="activeIndicators.length === 0" class="section-empty">
      <span class="empty-text">请至少选择一个指标</span>
    </div>

    <slot name="grace" />
    <slot name="pdsi" />
  </ChainSection>
</template>

<script setup lang="ts">
  import { ref, computed } from 'vue'
  import type { EChartsCoreOption } from 'echarts/core'
  import ChainSection from '../../components/charts/ChainSection.vue'
  import ChartTableCard from '@/views/market-analysis/_shared/ChartTableCard.vue'
  import type { PastureDroughtPoint, PastureSpeiPoint } from '@/types/cattle-global'
  import { REGION_NAME_MAP } from '@/utils/cattle-global/constants'
  import { formatXAxisDate, formatTooltipDate } from '@/utils/cattle-global/date-format'

  defineOptions({ name: 'PastureDroughtSection' })

  const props = defineProps<{
    data?: PastureDroughtPoint[] | null
    speiData?: PastureSpeiPoint[] | null
    open: boolean
  }>()

  defineEmits<{
    (e: 'update:open', value: boolean): void
  }>()

  type IndicatorKey = 'droughtScore' | 'precipAnomaly' | 'tempAnomaly' | 'spei'

  const INDICATOR_OPTIONS = [
    { value: 'droughtScore' as IndicatorKey, label: '干旱指数' },
    { value: 'precipAnomaly' as IndicatorKey, label: '降水异常' },
    { value: 'tempAnomaly' as IndicatorKey, label: '温度异常' },
    { value: 'spei' as IndicatorKey, label: 'SPEI (4牧区)' }
  ] as const

  const indicatorConfig: Record<IndicatorKey, { label: string; unit: string }> = {
    droughtScore: { label: '干旱指数', unit: '指数' },
    precipAnomaly: { label: '降水异常', unit: 'mm' },
    tempAnomaly: { label: '温度异常', unit: '°C' },
    spei: { label: 'SPEI', unit: '指数' }
  }

  // ── SPEI 子模式切换 ──
  type SpeiSubMode = 'spei' | 'pet' | 'waterBalance'
  const speiSubMode = ref<SpeiSubMode>('spei')

  const SPEI_SUB_CONFIG: Record<SpeiSubMode, { label: string; unit: string }> = {
    spei: { label: 'SPEI（标准化降水蒸散指数）', unit: '指数' },
    pet: { label: 'PET（潜在蒸散）', unit: 'mm' },
    waterBalance: { label: '水分平衡', unit: 'mm' }
  }

  const speiSubConfig = computed(() => SPEI_SUB_CONFIG[speiSubMode.value])

  const activeIndicators = ref<IndicatorKey[]>(['droughtScore', 'precipAnomaly', 'tempAnomaly'])
  const selectedRegions = ref<string[]>([])

  // SPEI 仅覆盖的 3 个牧区（英文键，与数据库一致）
  const SPEI_REGIONS = ['brazil_cerrado', 'argentina_pampas', 'australia_qld']

  const availableRegions = computed(() => {
    const sourceData = activeIndicators.value.includes('spei') ? props.speiData : props.data
    if (!sourceData) return []
    const set = new Set<string>()
    for (const p of sourceData) {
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
    // SPEI 使用独立数据源
    const sourceData = indicator === 'spei' ? props.speiData : props.data
    if (!sourceData || sourceData.length === 0) return null

    const targetRegions =
      selectedRegions.value.length > 0 ? selectedRegions.value : availableRegions.value

    if (targetRegions.length === 0) return null

    // 为每个区域构建时间序列
    const regionDateMap = new Map<string, Map<string, number[]>>()
    for (const p of sourceData) {
      if (!targetRegions.includes(p.region)) continue
      if (!regionDateMap.has(p.region)) regionDateMap.set(p.region, new Map())
      const dateMap = regionDateMap.get(p.region)!
      if (!dateMap.has(p.date)) dateMap.set(p.date, [])
      let val: number
      if (indicator === 'spei') {
        val = (p as PastureSpeiPoint)[speiSubMode.value]
      } else {
        val = (p as PastureDroughtPoint)[indicator as keyof PastureDroughtPoint] as number
      }
      dateMap.get(p.date)!.push(val)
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

    const config = indicator === 'spei' ? speiSubConfig.value : indicatorConfig[indicator]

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
            let suffix = ''
            if (
              indicator === 'spei' &&
              speiSubMode.value === 'spei' &&
              typeof item.data === 'number'
            ) {
              const severity = getSpeiSeverity(item.data)
              suffix = ` (${severity})`
            }
            html += `<div style="margin-top:2px">${item.marker} ${item.seriesName}：${val} ${config.unit}${suffix}</div>`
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

  function getSpeiSeverity(spei: number): string {
    if (spei <= -2.0) return '极端干旱'
    if (spei <= -1.5) return '严重干旱'
    if (spei <= -1.0) return '中度干旱'
    if (spei <= -0.5) return '轻微干旱'
    if (spei <= 0.5) return '正常'
    if (spei <= 1.0) return '轻微湿润'
    if (spei <= 1.5) return '中度湿润'
    if (spei <= 2.0) return '严重湿润'
    return '极端湿润'
  }

  function onFilterChange() {
    // 触发 computed 重新计算
  }
</script>

<style scoped lang="scss">
  .pasture-drought-controls {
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

  .spei-sub-control {
    display: flex;
    grid-column: 1 / -1;
    gap: 6px;
    align-items: center;
    padding: 4px 0;

    .control-label {
      font-size: 13px;
      color: var(--text-secondary, #666);
      white-space: nowrap;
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

  .spei-info-banner {
    display: flex;
    grid-column: 1 / -1;
    gap: 6px;
    align-items: center;
    padding: 8px 12px;
    font-size: 13px;
    line-height: 1.4;
    color: var(--text-warning, #92400e);
    background: var(--bg-warning-soft, #fffbeb);
    border: 1px solid var(--border-warning, #fcd34d);
    border-radius: 6px;

    .info-icon {
      flex-shrink: 0;
      font-size: 14px;
    }
  }
</style>
