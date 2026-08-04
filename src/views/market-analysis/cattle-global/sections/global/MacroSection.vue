<!--
  MacroSection — 宏观经济 Section (Global Dashboard)
  
  渲染：
    - FAS 牛肉贸易流 (fas_gats_beef_trade) 表格
    - IMF WEO 宏观指标图 (GDP/GDP Growth/CPI/Population/Savings)
  
  本组件自包含数据获取，不依赖父级传 data prop。
-->
<template>
  <div class="macro-section-content" style="display: contents">
    <!-- 加载态 -->
    <div v-if="loading" class="section-loading">
      <el-skeleton :rows="3" animated />
    </div>

    <!-- 错误态/空态：不渲染任何 DOM -->

    <!-- 数据态 -->
    <template v-else>
      <!-- IMF WEO 宏观指标图表（GDP/CPI/人口等） -->
      <template v-if="imfWEOCharts.length > 0">
        <ChartTableCard
          v-for="chart in imfWEOCharts"
          :key="chart.key"
          :title="chart.title"
          :meta="{
            frequency: '年度',
            source: 'IMF WEO',
            unit: chart.unit,
            updateFrequency: '每年4月/10月（WEO 更新）'
          }"
          :option="chart.option"
          height="400px"
          :hide-interpretation="true"
        />
      </template>

      <!-- FAS 牛肉贸易流 — 表格 -->
      <div v-if="fasGatsRows.length > 0" class="macro-table-card glass-card">
        <div class="macro-table-header">
          <span class="macro-table-title">FAS 牛肉贸易流向</span>
          <span class="macro-table-meta">年度 · FAS GATS · USD</span>
        </div>
        <el-table :data="fasGatsRows" size="small" max-height="360" stripe>
          <el-table-column prop="year" label="年份" width="80" sortable />
          <el-table-column prop="reporter_name" label="出口国" width="120" />
          <el-table-column prop="partner_name" label="进口国" width="120" />
          <el-table-column prop="hs_desc" label="HS 描述" width="140" />
          <el-table-column prop="value_usd" label="金额 (USD)" width="140" sortable>
            <template #default="{ row }">
              {{ formatUsd(row.value_usd) }}
            </template>
          </el-table-column>
          <el-table-column prop="quantity_kg" label="数量 (kg)" width="140" sortable>
            <template #default="{ row }">
              {{ formatKg(row.quantity_kg) }}
            </template>
          </el-table-column>
        </el-table>
      </div>
    </template>
  </div>
</template>

<script setup lang="ts">
  import { ref, computed, onMounted } from 'vue'
  import type { EChartsCoreOption } from 'echarts/core'
  import ChartTableCard from '@/views/market-analysis/_shared/ChartTableCard.vue'
  import { getTableData } from '@/api/market/cattle-global'
  import { rowsToRecords } from '@/utils/cattle-global/helpers'
  import { extractFasGatsBeefTrade } from '@/utils/cattle-global/macro-aggregator'
  import type { MacroFasGatsItem } from '@/types/cattle-global/macro'
  import { PALETTE, ZOOM_GRID, createDataZoom } from '@/utils/cattle-global/echarts/common'

  defineOptions({ name: 'MacroSection' })

  // ── 数据加载 ──

  const loading = ref(false)
  const error = ref<string | null>(null)
  const fasGatsData = ref<MacroFasGatsItem[]>([])

  // IMF WEO 原始数据
  interface ImfWeoRow {
    year: number
    country_code: string
    country_name: string
    indicator_code: string
    indicator_name: string
    value: number | null
  }
  const imfWeoData = ref<ImfWeoRow[]>([])

  async function loadData() {
    loading.value = true
    error.value = null
    try {
      const [fasRes, imfRes] = await Promise.allSettled([
        getTableData('fas_gats', 'fas_gats_beef_trade', 1, 50000).catch(() => null),
        getTableData('cattle_global', 'imf_weo', 1, 50000).catch(() => null)
      ])

      if (fasRes.status === 'fulfilled' && fasRes.value) {
        const records = rowsToRecords(fasRes.value.columns, fasRes.value.rows) as any[]
        fasGatsData.value = extractFasGatsBeefTrade(records)
      }

      if (imfRes.status === 'fulfilled' && imfRes.value) {
        const records = rowsToRecords(imfRes.value.columns, imfRes.value.rows) as ImfWeoRow[]
        imfWeoData.value = records
      }

      if (!fasGatsData.value.length && !imfWeoData.value.length) {
        error.value = '暂无宏观经济数据'
      }
    } catch (e: any) {
      error.value = e?.message || String(e)
    } finally {
      loading.value = false
    }
  }

  onMounted(() => {
    loadData()
  })

  const hasData = computed(
    () => fasGatsData.value.length > 0 || imfWeoData.value.length > 0
  )

  // ── IMF WEO 图表生成 ──

  /** 牛肉产业核心国家，优先展示 */
  const WEO_PRIORITY_COUNTRIES = [
    'United States', 'Brazil', 'Argentina', 'Australia',
    'Canada', 'China', 'European Union', 'Japan', 'Korea',
    'Mexico', 'India', 'South Africa', 'New Zealand', 'Uruguay', 'Paraguay'
  ]

  /** 国家名 → 中文映射 */
  const WEO_COUNTRY_CN: Record<string, string> = {
    'United States': '美国',
    'Brazil': '巴西',
    'Argentina': '阿根廷',
    'Australia': '澳大利亚',
    'Canada': '加拿大',
    'China': '中国',
    'European Union': '欧盟',
    'Japan': '日本',
    'Korea': '韩国',
    'Mexico': '墨西哥',
    'India': '印度',
    'South Africa': '南非',
    'New Zealand': '新西兰',
    'Uruguay': '乌拉圭',
    'Paraguay': '巴拉圭'
  }

  /** IMF WEO 指标配置 */
  const WEO_INDICATOR_CONFIG: { code: string; title: string; unit: string }[] = [
    { code: 'NGDPD', title: 'IMF WEO: GDP（名义，十亿美元）', unit: '十亿美元' },
    { code: 'NGDP_RPCH', title: 'IMF WEO: 实际 GDP 增长率', unit: '%' },
    { code: 'PCPI', title: 'IMF WEO: CPI 通胀率', unit: '%' },
    { code: 'LP', title: 'IMF WEO: 人口', unit: '百万人' }
  ]

  interface ImfWeoChartItem {
    key: string
    title: string
    unit: string
    option: EChartsCoreOption
  }

  const imfWEOCharts = computed<ImfWeoChartItem[]>(() => {
    if (!imfWeoData.value.length) return []

    const charts: ImfWeoChartItem[] = []

    for (const indicator of WEO_INDICATOR_CONFIG) {
      const indicatorRows = imfWeoData.value.filter((r) => r.indicator_code === indicator.code)
      if (!indicatorRows.length) continue

      // 按国家分组
      const countryMap = new Map<string, Map<number, number | null>>()
      for (const row of indicatorRows) {
        if (!countryMap.has(row.country_name)) {
          countryMap.set(row.country_name, new Map())
        }
        countryMap.get(row.country_name)!.set(row.year, row.value)
      }

      // 获取所有年份
      const allYears = [...new Set(indicatorRows.map((r) => r.year))].sort((a, b) => a - b)

      // 多年度（去重年份 > 24）则启用时间缩放轴
      const isMultiYear = allYears.length > 24

      // 生成 series（优先核心国家）
      const countries = WEO_PRIORITY_COUNTRIES.filter((c) => countryMap.has(c))
      // 也包含非核心但数据中的国家
      for (const cn of countryMap.keys()) {
        if (!countries.includes(cn)) countries.push(cn)
      }

      const series = countries.map((country, idx) => {
        const yearMap = countryMap.get(country)!
        const cnLabel = WEO_COUNTRY_CN[country] || country
        return {
          name: cnLabel,
          type: 'line' as const,
          data: allYears.map((y) => yearMap.get(y) ?? null),
          smooth: true,
          symbol: 'none' as const,
          lineStyle: { width: 2, color: PALETTE[idx % PALETTE.length] },
          itemStyle: { color: PALETTE[idx % PALETTE.length] }
        }
      })

      charts.push({
        key: indicator.code,
        title: indicator.title,
        unit: indicator.unit,
        option: {
          tooltip: {
            trigger: 'axis',
            formatter: (params: any) => {
              const items = Array.isArray(params) ? params : [params]
              if (items.length === 0) return ''
              let html = `<div style="font-weight:bold;margin-bottom:4px">${items[0].axisValue}</div>`
              for (const p of items) {
                if (p.value == null) continue
                const formatted = indicator.unit === '%' || indicator.unit === '% of GDP'
                  ? `${Number(p.value).toFixed(2)}%`
                  : indicator.unit === '十亿美元'
                    ? `${Number(p.value).toFixed(1)}B`
                    : indicator.unit === '百万人'
                      ? `${Number(p.value).toFixed(1)}M`
                      : `${Number(p.value).toFixed(1)}`
                html += `<div style="margin:2px 0">${p.marker} ${p.seriesName}: <strong>${formatted}</strong></div>`
              }
              return html
            }
          },
          legend: {
            bottom: 0,
            type: 'scroll',
            textStyle: { fontSize: 11 }
          },
          grid: isMultiYear ? { ...ZOOM_GRID } : { left: 60, right: 20, top: 40, bottom: 80, containLabel: true },
          ...(isMultiYear ? { dataZoom: createDataZoom(allYears.map(String)) } : {}),
          xAxis: {
            type: 'category',
            data: allYears.map(String),
            axisLabel: { rotate: allYears.length > 15 ? 45 : 0 }
          },
          yAxis: {
            type: 'value',
            name: indicator.unit,
            axisLabel: {
              formatter: (val: number) => {
                if (Math.abs(val) >= 1000) return `${(val / 1000).toFixed(1)}千`
                return val.toFixed(val % 1 === 0 ? 0 : 1)
              }
            }
          },
          series
        } as EChartsCoreOption
      })
    }

    return charts
  })

  // ── FAS 牛肉贸易流 — 表格数据 ──

  const fasGatsRows = computed(() => {
    return fasGatsData.value.slice(0, 100)
  })

  function formatUsd(v: number): string {
    if (!v) return '-'
    if (v >= 1e9) return `$${(v / 1e9).toFixed(2)}B`
    if (v >= 1e6) return `$${(v / 1e6).toFixed(1)}M`
    return `$${v.toLocaleString()}`
  }

  function formatKg(v: number): string {
    if (!v) return '-'
    if (v >= 1e9) return `${(v / 1e9).toFixed(1)}Mt`
    if (v >= 1e6) return `${(v / 1e6).toFixed(1)}Kt`
    return `${(v / 1000).toFixed(1)}t`
  }
</script>

<style scoped lang="scss">
  .macro-section-content {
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

  // FAS 表格卡片
  .macro-table-card {
    padding: 16px;
    display: flex;
    flex-direction: column;
    gap: 12px;
  }

  .macro-table-header {
    display: flex;
    justify-content: space-between;
    align-items: center;
  }

  .macro-table-title {
    font-size: 14px;
    font-weight: 600;
    color: var(--text-primary, #323251);
  }

  .macro-table-meta {
    font-size: 12px;
    color: var(--text-muted, #999);
  }
</style>
