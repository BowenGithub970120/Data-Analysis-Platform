<!--
  DailySummarySection — 每日分州交易汇总 (B2)

  展示 USDA MARS Daily Summary 每日汇总数据：
  - 图表1：按 region 分组的价格热力图（x=date, y=region, 颜色=avg price）
  - 图表2：按 category 分组的 head_count 堆积柱状图（metric='head_count'）
  - 图表3：按 category 分组的 avg_weight 趋势折线图（metric='avg_weight'）
-->
<template>
  <div class="daily-summary-section-content" style="display: contents">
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
      <span class="empty-text">暂无每日汇总数据</span>
    </div>

    <!-- 数据态 -->
    <template v-else>
      <!-- 图表1: 按 region 分组的价格热力图 -->
      <ChartTableCard
        v-if="heatmapOption"
        title="各州价格热力图"
        :meta="{
          frequency: '日度',
          source: 'USDA AMS MARS',
          unit: '美元/百磅',
          updateFrequency: '每日，滞后5-7天'
        }"
        :option="heatmapOption"
        height="420px"
        :hide-interpretation="true"
      />

      <!-- 图表2: 按 category 分组的 head_count 堆积柱状图 -->
      <ChartTableCard
        v-if="headCountBarOption"
        title="每日交易量（按类别堆积）"
        :meta="{
          frequency: '日度',
          source: 'USDA AMS MARS',
          unit: '头',
          updateFrequency: '每日，滞后5-7天'
        }"
        :option="headCountBarOption"
        height="380px"
        :hide-interpretation="true"
      />

      <!-- 图表3: 按 category 分组的 avg_weight 趋势折线图 -->
      <ChartTableCard
        v-if="weightTrendOption"
        title="平均体重趋势（按类别）"
        :meta="{
          frequency: '日度',
          source: 'USDA AMS MARS',
          unit: '磅',
          updateFrequency: '每日，滞后5-7天'
        }"
        :option="weightTrendOption"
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
  import { getDailySummary } from '@/api/market/mars-market'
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

  /** 美国州名缩写 → 中文映射 */
  const STATE_CN: Record<string, string> = {
    TX: '德克萨斯州',
    KS: '堪萨斯州',
    NE: '内布拉斯加州',
    IA: '艾奥瓦州',
    CO: '科罗拉多州',
    OK: '俄克拉何马州',
    SD: '南达科他州',
    MO: '密苏里州',
    MT: '蒙大拿州',
    CA: '加利福尼亚州',
    ND: '北达科他州',
    MN: '明尼苏达州',
    WI: '威斯康星州',
    WY: '怀俄明州',
    NM: '新墨西哥州',
    ID: '爱达荷州',
    OR: '俄勒冈州',
    WA: '华盛顿州',
    AR: '阿肯色州',
    KY: '肯塔基州',
    TN: '田纳西州',
    VA: '弗吉尼亚州',
    PA: '宾夕法尼亚州',
    NY: '纽约州',
    OH: '俄亥俄州',
    MI: '密歇根州',
    IL: '伊利诺伊州',
    IN: '印第安纳州',
    GA: '佐治亚州',
    FL: '佛罗里达州',
    AL: '亚拉巴马州',
    MS: '密西西比州',
    LA: '路易斯安那州',
    NC: '北卡罗来纳州',
    SC: '南卡罗来纳州',
    WV: '西弗吉尼亚州',
    MD: '马里兰州',
    DE: '特拉华州',
    NJ: '新泽西州',
    CT: '康涅狄格州',
    MA: '马萨诸塞州',
    VT: '佛蒙特州',
    NH: '新罕布什尔州',
    ME: '缅因州',
    RI: '罗得岛州',
    AZ: '亚利桑那州',
    UT: '犹他州',
    NV: '内华达州',
    AK: '阿拉斯加州',
    HI: '夏威夷州',
    DC: '哥伦比亚特区'
  }

  function translateState(state: string): string {
    return STATE_CN[state] || state
  }

  defineOptions({ name: 'DailySummarySection' })

  const cattleStore = useCattleGlobalStore()

  /** 图表内部使用的长表行结构（从后端 DailySummaryItem 宽表展开） */
  interface DailySummaryRow {
    date: string
    category: string
    metric: string
    value: number
    unit: string
    region: string
  }

  const loading = ref(true)
  const error = ref<string | null>(null)
  const rawData = ref<DailySummaryRow[]>([])

  const hasData = computed(() => rawData.value.length > 0)

  /** 获取每日汇总数据（后端宽表 → 前端长表） */
  async function fetchData(): Promise<void> {
    loading.value = true
    error.value = null
    try {
      const params: { start?: string; end?: string } = {}
      if (cattleStore.displayDateStart && cattleStore.displayDateEnd) {
        params.start = cattleStore.displayDateStart
        params.end = cattleStore.displayDateEnd
      }
      const res = await getDailySummary(params)
      if (res.success && res.data?.items) {
        const rows: DailySummaryRow[] = []
        for (const item of res.data.items) {
          const date = item.report_date
          const category = item.category || 'Unknown'
          const region = item.state || ''
          rows.push({
            date,
            category,
            metric: 'avg_price',
            value: Number(item.avg_price_dollars_per_cwt) || 0,
            unit: '美元/百磅',
            region
          })
          rows.push({
            date,
            category,
            metric: 'head_count',
            value: Number(item.head_count) || 0,
            unit: '头',
            region
          })
          rows.push({
            date,
            category,
            metric: 'avg_weight',
            value: Number(item.avg_weight_lbs) || 0,
            unit: '磅',
            region
          })
        }
        rawData.value = rows
      } else {
        rawData.value = []
      }
    } catch (e: unknown) {
      error.value = e instanceof Error ? e.message : '获取每日汇总数据失败'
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

  /** 按 metric 过滤并分组数据 */
  function filterByMetric(data: DailySummaryRow[], metric: string): DailySummaryRow[] {
    return data.filter((r) => r.metric === metric)
  }

  /**
   * 图表1: 按 region 分组的价格热力图
   * x轴 = date, y轴 = region, 颜色深浅 = avg value
   * 使用 metric='avg_price' 的数据
   */
  const heatmapOption = computed<EChartsCoreOption | null>(() => {
    const priceData = filterByMetric(rawData.value, 'avg_price')
    if (priceData.length === 0) return null

    // 按 (date, region) 聚合 value
    const regionSet = new Set<string>()
    const dateSet = new Set<string>()
    const cellMap = new Map<string, number>() // key: "date||region"

    for (const row of priceData) {
      const key = `${row.date}||${row.region}`
      const existing = cellMap.get(key)
      if (existing !== undefined) {
        cellMap.set(key, (existing + row.value) / 2)
      } else {
        cellMap.set(key, row.value)
      }
      dateSet.add(row.date)
      regionSet.add(row.region)
    }

    const dates = Array.from(dateSet).sort()
    const regions = Array.from(regionSet).sort()

    // 构建热力图数据: [dateIdx, regionIdx, value]
    const heatData: [number, number, number][] = []
    for (let di = 0; di < dates.length; di++) {
      for (let ri = 0; ri < regions.length; ri++) {
        const key = `${dates[di]}||${regions[ri]}`
        const val = cellMap.get(key)
        if (val !== undefined) {
          heatData.push([di, ri, val])
        }
      }
    }

    if (heatData.length === 0) return null

    const values = heatData.map((d) => d[2])
    const minVal = Math.min(...values)
    const maxVal = Math.max(...values)

    return {
      tooltip: {
        // eslint-disable-next-line @typescript-eslint/no-explicit-any -- echarts formatter/option 宽松类型（图表配置边界）
        formatter: (params: any) => {
          const p = Array.isArray(params) ? params[0] : params
          if (!p || p.data == null) return ''
          const di = p.data[0]
          const ri = p.data[1]
          const val = p.data[2]
          const dateLabel = formatTooltipDate(String(dates[di] || ''), dates)
          const regionLabel = translateState(regions[ri] || '')
          return `<div style="font-weight:bold;margin-bottom:4px">${dateLabel}</div>
                  <div>${regionLabel}: <strong>${Number(val).toFixed(2)} 美元</strong></div>`
        }
      },
      grid: { left: 100, right: 48, top: 40, bottom: 60, containLabel: true },
      xAxis: {
        type: 'category',
        data: dates,
        axisLabel: {
          rotate: dates.length > 30 ? 45 : 0,
          formatter: (value: string) => formatXAxisDate(value, dates)
        }
      },
      yAxis: {
        type: 'category',
        data: regions.map((r) => translateState(r))
      },
      visualMap: {
        min: minVal,
        max: maxVal,
        calculable: true,
        orient: 'horizontal',
        left: 'center',
        bottom: 4,
        textStyle: { fontSize: 11, color: 'var(--text-secondary, #7987a1)' },
        inRange: {
          color: ['#f0f5ff', '#5470c6', '#1a3a7a']
        }
      },
      series: [
        {
          name: '均价',
          type: 'heatmap',
          data: heatData,
          label: {
            show: heatData.length <= 200,
            fontSize: 9,
            // eslint-disable-next-line @typescript-eslint/no-explicit-any -- echarts formatter/option 宽松类型（图表配置边界）
            formatter: (params: any) => {
              const v = params.data?.[2]
              return v != null ? Number(v).toFixed(1) + '美元' : ''
            }
          },
          emphasis: {
            itemStyle: { shadowBlur: 10, shadowColor: 'rgba(0,0,0,0.3)' }
          }
        }
      ]
    } as EChartsCoreOption
  })

  /**
   * 图表2: 按 category 分组的 head_count 堆积柱状图
   */
  const headCountBarOption = computed<EChartsCoreOption | null>(() => {
    const headData = filterByMetric(rawData.value, 'head_count')
    if (headData.length === 0) return null

    // 按 date + category 分组求和
    const catSet = new Set<string>()
    const dateSet = new Set<string>()
    const cellMap = new Map<string, number>() // key: "date||category"

    for (const row of headData) {
      const cat = row.category || 'Unknown'
      const key = `${row.date}||${cat}`
      cellMap.set(key, (cellMap.get(key) || 0) + row.value)
      dateSet.add(row.date)
      catSet.add(cat)
    }

    const dates = Array.from(dateSet).sort()
    const categories = Array.from(catSet).sort()

    const series = categories.map((cat, idx) => {
      const data = dates.map((d) => cellMap.get(`${d}||${cat}`) ?? 0)
      return {
        name: translateCattleType(cat),
        type: 'bar' as const,
        data,
        stack: 'total',
        barMaxWidth: 24,
        itemStyle: { color: PALETTE[idx % PALETTE.length] },
        emphasis: { focus: 'series' as const }
      }
    })

    const isMultiYearBar = dates.length > 24

    return {
      tooltip: {
        trigger: 'axis',
        axisPointer: { type: 'shadow' },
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
      grid: isMultiYearBar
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
      ...(isMultiYearBar ? { dataZoom: createDataZoom(dates) } : {}),
      series
    } as EChartsCoreOption
  })

  /**
   * 图表3: 按 category 分组的 avg_weight 趋势折线图
   */
  const weightTrendOption = computed<EChartsCoreOption | null>(() => {
    const weightData = filterByMetric(rawData.value, 'avg_weight')
    if (weightData.length === 0) return null

    const catSet = new Set<string>()
    const dateSet = new Set<string>()
    const cellMap = new Map<string, number>() // key: "date||category"

    for (const row of weightData) {
      const cat = row.category || 'Unknown'
      const key = `${row.date}||${cat}`
      const existing = cellMap.get(key)
      if (existing !== undefined) {
        cellMap.set(key, (existing + row.value) / 2)
      } else {
        cellMap.set(key, row.value)
      }
      dateSet.add(row.date)
      catSet.add(cat)
    }

    const dates = Array.from(dateSet).sort()
    const categories = Array.from(catSet).sort()

    const series = categories.map((cat, idx) => {
      const data = dates.map((d) => cellMap.get(`${d}||${cat}`) ?? null)
      return {
        name: translateCattleType(cat),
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
</script>

<style scoped lang="scss">
  .daily-summary-section-content {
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
