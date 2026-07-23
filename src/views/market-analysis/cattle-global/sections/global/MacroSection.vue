<!--
  MacroSection — 宏观经济 Section (Global Dashboard)
  
  渲染 cattle_global.db 的 3 张表:
    1. 世界银行大宗商品价格 (wb_pink_sheet) — 多折线图
    2. IMF 经济展望 GDP (imf_weo) — 柱状图
    3. FAS 牛肉贸易流 (fas_gats_beef_trade) — 表格
  
  oecd_meat_consumption 已由 OecdMeatConsumptionChart.vue 独立渲染。
  本组件自包含数据获取，不依赖父级传 data prop。
-->
<template>
  <div class="macro-section-content" style="display: contents">
    <!-- 加载态 -->
    <div v-if="loading" class="section-loading">
      <el-skeleton :rows="3" animated />
    </div>

    <!-- 错误态 -->
    <div v-else-if="error" class="section-error">
      <span class="error-text">宏观经济数据加载失败: {{ error }}</span>
    </div>

    <!-- 空态 -->
    <div v-else-if="!hasData" class="section-empty">
      <span class="empty-text">暂无宏观经济数据，请先触发数据采集</span>
    </div>

    <!-- 数据态：3 个子图 -->
    <template v-else>
      <!-- 1. 世界银行大宗商品价格 — 多折线图 -->
      <ChartTableCard
        v-if="commodityOption"
        title="世界银行 大宗商品价格"
        :meta="{ frequency: '月度', source: 'World Bank Pink Sheet', unit: '$/mt' }"
        :option="commodityOption"
        height="400px"
        :hide-interpretation="true"
      />

      <!-- 2. IMF GDP 对比 — 分组柱状图 -->
      <ChartTableCard
        v-if="imfGdpOption"
        title="IMF 主要牛业国 GDP 对比"
        :meta="{ frequency: '年度', source: 'IMF WEO', unit: '万亿美元' }"
        :option="imfGdpOption"
        height="400px"
        :hide-interpretation="true"
      />

      <!-- 3. FAS 牛肉贸易流 — 表格 -->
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
  import {
    extractWbPinkSheet,
    extractImfWeo,
    extractFasGatsBeefTrade
  } from '@/utils/cattle-global/macro-aggregator'
  import type {
    MacroCommoditySeries,
    MacroImfSeries,
    MacroFasGatsItem
  } from '@/types/cattle-global/macro'

  defineOptions({ name: 'MacroSection' })

  // ── 数据加载 ──

  const loading = ref(false)
  const error = ref<string | null>(null)
  const wbData = ref<MacroCommoditySeries[]>([])
  const imfData = ref<MacroImfSeries[]>([])
  const fasGatsData = ref<MacroFasGatsItem[]>([])

  const SOURCE = 'global'

  async function loadData() {
    loading.value = true
    error.value = null
    try {
      const [wbRes, imfRes, fasRes] = await Promise.all([
        getTableData(SOURCE, 'wb_pink_sheet', 1, 50000).catch(() => null),
        getTableData(SOURCE, 'imf_weo', 1, 50000).catch(() => null),
        getTableData(SOURCE, 'fas_gats_beef_trade', 1, 50000).catch(() => null)
      ])

      if (wbRes) {
        const records = rowsToRecords(wbRes.columns, wbRes.rows) as any[]
        wbData.value = extractWbPinkSheet(records)
      }

      if (imfRes) {
        const records = rowsToRecords(imfRes.columns, imfRes.rows) as any[]
        imfData.value = extractImfWeo(records)
      }

      if (fasRes) {
        const records = rowsToRecords(fasRes.columns, fasRes.rows) as any[]
        fasGatsData.value = extractFasGatsBeefTrade(records)
      }

      if (!wbData.value.length && !imfData.value.length && !fasGatsData.value.length) {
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
    () => wbData.value.length > 0 || imfData.value.length > 0 || fasGatsData.value.length > 0
  )

  // ── 图表 1: 世界银行大宗商品价格 — 多折线图 ──

  const commodityOption = computed<EChartsCoreOption | null>(() => {
    if (!wbData.value.length) return null

    // 合并所有 series 的日期轴
    const dateSet = new Set<string>()
    for (const s of wbData.value) {
      for (const d of s.data) dateSet.add(d.date)
    }
    const allDates = [...dateSet].sort()

    // 为每个 commodity 构建 series（取前 8 个主要品种）
    const topSeries = wbData.value.slice(0, 8)

    const series: any[] = topSeries.map((s) => {
      const dateValueMap = new Map(s.data.map((d) => [d.date, d.value]))
      return {
        name: s.name,
        type: 'line' as const,
        data: allDates.map((d) => dateValueMap.get(d) ?? null),
        smooth: true,
        symbol: 'none' as const,
        lineStyle: { width: 2 },
        connectNulls: false
      }
    })

    return {
      tooltip: {
        trigger: 'axis',
        backgroundColor: 'var(--default-box-color, #fff)',
        borderColor: 'var(--border-color, #e0e0e0)',
        textStyle: { color: 'var(--text-primary, #333)', fontSize: 12 }
      },
      legend: {
        top: 0,
        type: 'scroll',
        textStyle: { color: 'var(--text-secondary, #666)', fontSize: 11 }
      },
      grid: { left: 48, right: 24, top: 40, bottom: 24 },
      xAxis: {
        type: 'category',
        data: allDates,
        axisLabel: {
          fontSize: 10,
          color: 'var(--text-secondary, #666)',
          rotate: allDates.length > 30 ? 45 : 0
        },
        axisLine: { lineStyle: { color: 'var(--border-color, #e0e0e0)' } }
      },
      yAxis: {
        type: 'value',
        name: '$/mt',
        nameTextStyle: { fontSize: 11, color: 'var(--text-secondary, #666)' },
        axisLabel: { fontSize: 11, color: 'var(--text-secondary, #666)' },
        splitLine: { lineStyle: { color: 'var(--border-color-light, #f0f0f0)' } }
      },
      series
    } as EChartsCoreOption
  })

  // ── 图表 2: IMF GDP 对比 — 柱状图 ──

  // 目标牛业国
  const CATTLE_COUNTRIES = ['USA', 'BRA', 'ARG', 'AUS', 'CAN', 'MEX', 'GBR', 'JPN', 'KOR', 'ZAF', 'IND']

  const imfGdpOption = computed<EChartsCoreOption | null>(() => {
    if (!imfData.value.length) return null

    // 找 NGDPD (GDP) 指标
    const gdpSeries = imfData.value.find((s) => s.indicator_code === 'NGDPD')
    if (!gdpSeries) return null

    // 收集年份（取最新 5 年）
    const yearSet = new Set<number>()
    for (const c of gdpSeries.countries) {
      for (const d of c.data) yearSet.add(d.year)
    }
    const years = [...yearSet].sort().slice(-5)

    // 构建按国家的柱状图
    const countryMap = new Map<string, MacroImfSeries['countries'][number]>()
    for (const c of gdpSeries.countries) {
      if (CATTLE_COUNTRIES.includes(c.country_code)) {
        countryMap.set(c.country_code, c)
      }
    }

    // 国家名映射
    const NAME_MAP: Record<string, string> = {
      USA: '美国', BRA: '巴西', ARG: '阿根廷', AUS: '澳大利亚',
      CAN: '加拿大', MEX: '墨西哥', GBR: '英国', JPN: '日本',
      KOR: '韩国', ZAF: '南非', IND: '印度'
    }

    const countries = [...countryMap.keys()]
    const countryLabels = countries.map((c) => NAME_MAP[c] || c)

    const seriesData = years.map((year) => ({
      name: String(year),
      type: 'bar' as const,
      barMaxWidth: 30,
      data: countries.map((code) => {
        const cd = countryMap.get(code)
        const point = cd?.data.find((d) => d.year === year)
        return point ? point.value / 1000 : null // 十亿 → 万亿
      })
    }))

    return {
      tooltip: {
        trigger: 'axis',
        backgroundColor: 'var(--default-box-color, #fff)',
        borderColor: 'var(--border-color, #e0e0e0)',
        textStyle: { color: 'var(--text-primary, #333)', fontSize: 12 },
        valueFormatter: (val: any) => (typeof val === 'number' ? `$${val.toFixed(2)} T` : String(val))
      },
      legend: {
        top: 0,
        textStyle: { color: 'var(--text-secondary, #666)', fontSize: 11 }
      },
      grid: { left: 48, right: 24, top: 40, bottom: 24 },
      xAxis: {
        type: 'category',
        data: countryLabels,
        axisLabel: { fontSize: 11, color: 'var(--text-secondary, #666)' },
        axisLine: { lineStyle: { color: 'var(--border-color, #e0e0e0)' } }
      },
      yAxis: {
        type: 'value',
        name: '万亿美元',
        nameTextStyle: { fontSize: 11, color: 'var(--text-secondary, #666)' },
        axisLabel: { fontSize: 11, color: 'var(--text-secondary, #666)' },
        splitLine: { lineStyle: { color: 'var(--border-color-light, #f0f0f0)' } }
      },
      series: seriesData
    } as EChartsCoreOption
  })

  // ── 图表 3: FAS 牛肉贸易流 — 表格数据 ──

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
