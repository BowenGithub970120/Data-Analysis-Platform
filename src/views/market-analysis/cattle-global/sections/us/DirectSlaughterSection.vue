<!--
  DirectSlaughterSection — 直接屠宰牛交易数据 (B1)

  展示 USDA MARS Direct Slaughter 直销屠宰数据：
  - 图表1：按 cattle_type 分组的 avg_price_cwt 折线图
  - 图表2：按 cattle_type 分组的 avg_weight_lbs 体重趋势折线图
  - 图表3：按 cattle_type 分组的 head_count 交易量堆积面积图
-->
<template>
  <div class="direct-slaughter-section-content" style="display: contents">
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
      <span class="empty-text">暂无直销屠宰数据</span>
    </div>

    <!-- 数据态 -->
    <template v-else>
      <!-- 图表1: 按 cattle_type 分组的 avg_price_cwt 折线图 -->
      <ChartTableCard
        v-if="priceChartOption"
        title="直销屠宰价格（按类别）"
        :meta="{
          frequency: '日度',
          source: 'USDA AMS MARS',
          unit: '美元/百磅',
          updateFrequency: '每日，滞后0-1天'
        }"
        :option="priceChartOption"
        height="380px"
        :hide-interpretation="true"
      />

      <!-- 图表2: 按 cattle_type 分组的 avg_weight_lbs 体重趋势折线图 -->
      <ChartTableCard
        v-if="weightChartOption"
        title="直销屠宰体重趋势（按类别）"
        :meta="{
          frequency: '日度',
          source: 'USDA AMS MARS',
          unit: '磅',
          updateFrequency: '每日，滞后0-1天'
        }"
        :option="weightChartOption"
        height="380px"
        :hide-interpretation="true"
      />

      <!-- 图表3: 按 cattle_type 分组的 head_count 交易量堆积面积图 -->
      <ChartTableCard
        v-if="headCountChartOption"
        title="直销屠宰交易量（按类别）"
        :meta="{
          frequency: '日度',
          source: 'USDA AMS MARS',
          unit: '头',
          updateFrequency: '每日，滞后0-1天'
        }"
        :option="headCountChartOption"
        height="380px"
        :hide-interpretation="true"
      />
    </template>
  </div>
</template>

<script setup lang="ts">
  import { computed, onMounted, ref, watch } from 'vue'
  import type { EChartsCoreOption } from 'echarts/core'
  import ChartTableCard from '@/views/market-analysis/_shared/ChartTableCard.vue'
  import { useCattleGlobalStore } from '@/store/modules/cattle-global'
  import { getDirectSlaughter } from '@/api/market/mars-market'
  import { formatTooltipDate, formatXAxisDate } from '@/utils/cattle-global/date-format'
  import { PALETTE, ZOOM_GRID, createDataZoom } from '@/utils/cattle-global/echarts/common'

  /** 牛只类别英文 → 中文映射 */
  const CATTLE_TYPE_CN: Record<string, string> = {
    Steers: '阉牛',
    Heifers: '母犊牛',
    Cows: '母牛',
    Bulls: '公牛',
    'Total Cattle': '总计',
    Calves: '犊牛',
    'Beef Cows': '肉用母牛',
    'Dairy Cows': '奶用母牛',
    Unknown: '未知'
  }

  function translateCattleType(ct: string): string {
    return CATTLE_TYPE_CN[ct] || ct
  }

  defineOptions({ name: 'DirectSlaughterSection' })

  const cattleStore = useCattleGlobalStore()

  /** 图表内部使用的行结构（从后端 DirectSlaughterItem 映射而来） */
  interface DirectSlaughterRow {
    date: string
    cattle_type: string
    head_count: number
    avg_weight_lbs: number
    avg_price_cwt: number
    quality_grade: string
  }

  const loading = ref(true)
  const error = ref<string | null>(null)
  const rawData = ref<DirectSlaughterRow[]>([])

  const hasData = computed(() => rawData.value.length > 0)

  /** 获取直销屠宰数据 */
  async function fetchData(): Promise<void> {
    loading.value = true
    error.value = null
    try {
      const params: { start?: string; end?: string } = {}
      if (cattleStore.displayDateStart && cattleStore.displayDateEnd) {
        params.start = cattleStore.displayDateStart
        params.end = cattleStore.displayDateEnd
      }
      const res = await getDirectSlaughter(params)
      if (res.success && res.data?.items) {
        rawData.value = res.data.items.map((item) => ({
          date: item.report_date,
          cattle_type: item.category || 'Unknown',
          head_count: Number(item.head_count) || 0,
          avg_weight_lbs: Number(item.avg_weight_lbs) || 0,
          avg_price_cwt: Number(item.price_dollars_per_cwt) || 0,
          quality_grade: item.price_type || ''
        }))
      } else {
        rawData.value = []
      }
    } catch (e: unknown) {
      error.value = e instanceof Error ? e.message : '获取直销屠宰数据失败'
      rawData.value = []
    } finally {
      loading.value = false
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

  /** 按 cattle_type 分组，构建 date -> value 映射 */
  function groupByCattleType(
    data: DirectSlaughterRow[],
    valueKey: 'avg_price_cwt' | 'avg_weight_lbs' | 'head_count'
  ): { dates: string[]; types: string[]; typeMap: Map<string, Map<string, number>> } {
    const typeMap = new Map<string, Map<string, number>>()
    const dateSet = new Set<string>()

    for (const row of data) {
      const ct = row.cattle_type || 'Unknown'
      const date = row.date
      if (!typeMap.has(ct)) {
        typeMap.set(ct, new Map())
      }
      // 同日同类型取平均
      const dateMap = typeMap.get(ct)!
      const existing = dateMap.get(date)
      if (existing !== undefined) {
        dateMap.set(date, (existing + row[valueKey]) / 2)
      } else {
        dateMap.set(date, row[valueKey])
      }
      dateSet.add(date)
    }

    const dates = Array.from(dateSet).sort()
    const types = Array.from(typeMap.keys()).sort()
    return { dates, types, typeMap }
  }

  /** 图表1: 按 cattle_type 分组的 avg_price_cwt 折线图 */
  const priceChartOption = computed<EChartsCoreOption | null>(() => {
    if (!hasData.value) return null
    const { dates, types, typeMap } = groupByCattleType(rawData.value, 'avg_price_cwt')
    if (dates.length === 0) return null

    const series = types.map((ct, idx) => {
      const dateMap = typeMap.get(ct)!
      const data = dates.map((d) => dateMap.get(d) ?? null)
      return {
        name: translateCattleType(ct),
        type: 'line' as const,
        data,
        smooth: true,
        symbol: 'none' as const,
        lineStyle: { width: 2, color: PALETTE[idx % PALETTE.length] },
        itemStyle: { color: PALETTE[idx % PALETTE.length] }
      }
    })

    const isMultiYearPrice = dates.length > 24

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
            const marker = p.marker || ''
            const name = p.seriesName || ''
            const val = p.value != null ? `${Number(p.value).toFixed(2)}美元/百磅` : '-'
            html += `<div style="margin:2px 0">${marker} ${name}: <strong>${val}</strong></div>`
          }
          return html
        }
      },
      legend: {
        bottom: 0,
        type: 'scroll',
        textStyle: { fontSize: 11 }
      },
      grid: isMultiYearPrice
        ? { ...ZOOM_GRID }
        : { left: 60, right: 20, top: 40, bottom: 60, containLabel: true },
      xAxis: {
        type: 'category',
        data: dates,
        axisLabel: {
          rotate: dates.length > 30 ? 45 : 0,
          formatter: (value: string) => formatXAxisDate(value, dates)
        }
      },
      yAxis: {
        type: 'value',
        name: '美元/百磅',
        nameTextStyle: { fontSize: 11, color: '#888' }
      },
      ...(isMultiYearPrice ? { dataZoom: createDataZoom(dates) } : {}),
      series
    } as EChartsCoreOption
  })

  /** 图表2: 按 cattle_type 分组的 avg_weight_lbs 体重趋势折线图 */
  const weightChartOption = computed<EChartsCoreOption | null>(() => {
    if (!hasData.value) return null
    const { dates, types, typeMap } = groupByCattleType(rawData.value, 'avg_weight_lbs')
    if (dates.length === 0) return null

    const series = types.map((ct, idx) => {
      const dateMap = typeMap.get(ct)!
      const data = dates.map((d) => dateMap.get(d) ?? null)
      return {
        name: translateCattleType(ct),
        type: 'line' as const,
        data,
        smooth: true,
        symbol: 'none' as const,
        lineStyle: { width: 2, color: PALETTE[idx % PALETTE.length] },
        itemStyle: { color: PALETTE[idx % PALETTE.length] }
      }
    })

    const isMultiYearWeight = dates.length > 24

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
            const marker = p.marker || ''
            const name = p.seriesName || ''
            const val = p.value != null ? `${Number(p.value).toFixed(0)} 磅` : '-'
            html += `<div style="margin:2px 0">${marker} ${name}: <strong>${val}</strong></div>`
          }
          return html
        }
      },
      legend: {
        bottom: 0,
        type: 'scroll',
        textStyle: { fontSize: 11 }
      },
      grid: isMultiYearWeight
        ? { ...ZOOM_GRID }
        : { left: 60, right: 20, top: 40, bottom: 60, containLabel: true },
      xAxis: {
        type: 'category',
        data: dates,
        axisLabel: {
          rotate: dates.length > 30 ? 45 : 0,
          formatter: (value: string) => formatXAxisDate(value, dates)
        }
      },
      yAxis: {
        type: 'value',
        name: '磅',
        nameTextStyle: { fontSize: 11, color: '#888' }
      },
      ...(isMultiYearWeight ? { dataZoom: createDataZoom(dates) } : {}),
      series
    } as EChartsCoreOption
  })

  /** 图表3: 按 cattle_type 分组的 head_count 交易量堆积面积图 */
  const headCountChartOption = computed<EChartsCoreOption | null>(() => {
    if (!hasData.value) return null
    const { dates, types, typeMap } = groupByCattleType(rawData.value, 'head_count')
    if (dates.length === 0) return null

    const series = types.map((ct, idx) => {
      const dateMap = typeMap.get(ct)!
      const data = dates.map((d) => dateMap.get(d) ?? null)
      return {
        name: translateCattleType(ct),
        type: 'line' as const,
        data,
        smooth: true,
        symbol: 'none' as const,
        lineStyle: { width: 1.5, color: PALETTE[idx % PALETTE.length] },
        itemStyle: { color: PALETTE[idx % PALETTE.length] },
        stack: 'total',
        areaStyle: { color: PALETTE[idx % PALETTE.length] + '33' }
      }
    })

    const isMultiYearHead = dates.length > 24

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
            const marker = p.marker || ''
            const name = p.seriesName || ''
            const val = p.value != null ? Number(p.value).toLocaleString() + ' 头' : '-'
            html += `<div style="margin:2px 0">${marker} ${name}: <strong>${val}</strong></div>`
          }
          return html
        }
      },
      legend: {
        bottom: 0,
        type: 'scroll',
        textStyle: { fontSize: 11 }
      },
      grid: isMultiYearHead
        ? { ...ZOOM_GRID }
        : { left: 60, right: 20, top: 40, bottom: 60, containLabel: true },
      xAxis: {
        type: 'category',
        data: dates,
        axisLabel: {
          rotate: dates.length > 30 ? 45 : 0,
          formatter: (value: string) => formatXAxisDate(value, dates)
        }
      },
      yAxis: {
        type: 'value',
        name: '头',
        nameTextStyle: { fontSize: 11, color: '#888' },
        axisLabel: {
          formatter: (val: number) => {
            if (val >= 1e6) return (val / 1e6).toFixed(1) + '百万'
            if (val >= 1e3) return (val / 1e3).toFixed(1) + '千'
            return val.toString()
          }
        }
      },
      ...(isMultiYearHead ? { dataZoom: createDataZoom(dates) } : {}),
      series
    } as EChartsCoreOption
  })
</script>

<style scoped lang="scss">
  .direct-slaughter-section-content {
    display: flex;
    flex-direction: column;
    gap: 16px;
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
