<!--
  USDAWeeklyMeatProductionChart — USDA 周度肉类产量图 (SJ_LS712)

  展示 beef_million_lbs / pork_million_lbs / red_meat_total 周度趋势。
  数据来源：cattle_usa.db / usda_weekly_meat_production 表
  自包含数据获取，不依赖父级传 data prop。
  不自行包裹 ChainSection，由父 Composite 统一包裹。
-->
<template>
  <div style="display: contents">
    <!-- 加载态 -->
    <div v-if="selfLoading" class="section-loading">
      <el-skeleton :rows="4" animated />
    </div>

    <!-- 错误态 -->
    <div v-else-if="selfError" class="section-error">
      <span class="error-text">数据加载失败: {{ selfError }}</span>
    </div>

    <!-- 空态 -->
    <div v-else-if="!hasData" class="section-empty">
      <span class="empty-text">暂无 USDA 周度肉类产量数据</span>
    </div>

    <!-- 数据态 -->
    <ChartTableCard
      v-else
      title="USDA 周度肉类产量（SJ_LS712）"
      :meta="{
        frequency: '周度',
        source: 'USDA AMS Market News (SJ_LS712)',
        unit: '百万磅',
        updateFrequency: '每周五'
      }"
      :option="chartOption"
      height="380px"
      :hide-interpretation="true"
    />
  </div>
</template>

<script setup lang="ts">
  import { ref, computed, onMounted, watch } from 'vue'
  import type { EChartsCoreOption } from 'echarts/core'
  import ChartTableCard from '@/views/market-analysis/_shared/ChartTableCard.vue'
  import { useCattleGlobalStore } from '@/store/modules/cattle-global'
  import { ZOOM_GRID, createDataZoom } from '@/utils/cattle-global/echarts/common'
  import { formatTooltipDate, formatXAxisDate } from '@/utils/cattle-global/date-format'
  import { getTableData } from '@/api/market/cattle-global'
  import { rowsToRecords } from '@/utils/cattle-global/helpers'

  defineOptions({ name: 'USDAWeeklyMeatProductionChart' })

  const cattleStore = useCattleGlobalStore()

  const _props = defineProps<{
    open: boolean
  }>()

  interface WeeklyMeatProdPoint {
    week_ending: string
    beef_million_lbs: number | null
    pork_million_lbs: number | null
    red_meat_total_million_lbs: number | null
    cattle_slaughter_head: number | null
  }

  // ── 自包含数据获取 ──
  const selfLoading = ref(false)
  const selfError = ref<string | null>(null)
  const rows = ref<WeeklyMeatProdPoint[]>([])

  async function fetchData(): Promise<void> {
    selfLoading.value = true
    selfError.value = null
    try {
      const dateRange: { start: string; end: string } | undefined =
        cattleStore.displayDateStart && cattleStore.displayDateEnd
          ? { start: cattleStore.displayDateStart, end: cattleStore.displayDateEnd }
          : undefined
      // 单页拉全（周度数据量不大，~500 周 = ~10 年）
      const result = await getTableData(
        'usa',
        'usda_weekly_meat_production',
        1,
        50000,
        undefined,
        dateRange
      )
      const records = rowsToRecords(result.columns, result.rows) as unknown as WeeklyMeatProdPoint[]
      rows.value = records
      // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
    } catch (e: any) {
      selfError.value = e?.message || String(e)
    } finally {
      selfLoading.value = false
    }
  }

  onMounted(() => {
    fetchData()
  })

  // 数据周期切换 → 重新拉取
  watch(
    () => [cattleStore.displayDateStart, cattleStore.displayDateEnd],
    () => {
      fetchData()
    }
  )

  const hasData = computed(() => rows.value.length > 0)

  function formatMillionLbs(v: number): string {
    return `${v.toFixed(1)} 百万磅`
  }

  const chartOption = computed<EChartsCoreOption>(() => {
    const data = rows.value
    if (!data.length) return {} as EChartsCoreOption

    const sorted = [...data].sort((a, b) => a.week_ending.localeCompare(b.week_ending))
    const dates = sorted.map((d) => d.week_ending)
    const isMultiYear = dates.length > 52

    const SERIES_CONFIG = [
      { key: 'beef_million_lbs' as const, name: '牛肉', color: '#e34d59' },
      { key: 'pork_million_lbs' as const, name: '猪肉', color: '#f1a34c' },
      {
        key: 'red_meat_total_million_lbs' as const,
        name: '红肉合计',
        color: '#5470c6',
        lineWidth: 3
      }
    ]

    const series = SERIES_CONFIG.map((cfg) => ({
      name: cfg.name,
      type: 'line' as const,
      data: sorted.map((d) => (d[cfg.key] != null ? d[cfg.key] : null)),
      smooth: true,
      symbol: 'none' as const,
      lineStyle: { width: cfg.lineWidth ?? 2, color: cfg.color },
      itemStyle: { color: cfg.color }
    }))

    return {
      tooltip: {
        trigger: 'axis',
        // eslint-disable-next-line @typescript-eslint/no-explicit-any -- echarts formatter/option 宽松类型（图表配置边界）
        formatter: (params: any) => {
          const items = Array.isArray(params) ? params : [params]
          if (items.length === 0) return ''
          const dateLabel = formatTooltipDate(items[0].axisValue, dates)
          let html = `<div style="font-weight:bold;margin-bottom:4px">${dateLabel}</div>`
          for (const p of items) {
            if (p.value == null) continue
            html += `<div style="margin:2px 0">${p.marker} ${p.seriesName}: <strong>${formatMillionLbs(p.value)}</strong></div>`
          }
          return html
        }
      },
      legend: {
        bottom: 0,
        textStyle: { fontSize: 11 }
      },
      grid: isMultiYear
        ? ZOOM_GRID
        : { left: 60, right: 20, top: 40, bottom: 60, containLabel: true },
      xAxis: {
        type: 'category',
        data: dates,
        axisLabel: {
          rotate: dates.length > 52 ? 45 : 0,
          formatter: (value: string) => formatXAxisDate(value, dates)
        }
      },
      yAxis: {
        type: 'value',
        name: '百万磅',
        axisLabel: {
          formatter: (val: number) => val.toFixed(0)
        }
      },
      dataZoom: isMultiYear ? createDataZoom(dates) : undefined,
      series
    } as EChartsCoreOption
  })
</script>

<style scoped lang="scss">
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
