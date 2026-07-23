<!--
  GlobalTradeSection — 全球贸易 Section (D4)

  自取数据模式，展示 6 国贸易数据：
  - 一个下拉选择器切换 6 国（India/Japan/Korea/Mexico/Paraguay/South Africa）
  - 选定国家后展示：
    - 贸易额趋势折线图（按 partner_country 或 commodity 分组）
    - 贸易量表（el-table）
  - Y轴标注原币种（不换算USD）
-->
<template>
  <ChainSection
    chain="trade-flow"
    title="全球贸易数据"
    :count="chartCount"
    :open="open"
    @update:open="(v: boolean) => emit('update:open', v)"
  >
    <!-- 加载中 -->
    <template v-if="loading">
      <div class="gts-skeleton"><el-skeleton :rows="4" animated /></div>
      <div class="gts-skeleton"><el-skeleton :rows="4" animated /></div>
    </template>

    <!-- 加载出错 -->
    <div v-else-if="error" class="gts-error">
      <el-empty description="贸易数据加载失败">
        <el-button type="primary" @click="fetchData">重试</el-button>
      </el-empty>
    </div>

    <!-- 数据为空（可能是还没选国家，或选了国家但没数据） -->
    <div v-else-if="isEmpty" class="gts-empty">
      <el-empty :description="selectedTable ? '暂无贸易数据' : '请选择国家查看贸易数据'" />
    </div>

    <!-- 数据内容 -->
    <template v-else>
      <!-- 国家选择器 -->
      <div class="gts-selector">
        <span class="gts-selector__label">选择国家：</span>
        <el-select v-model="selectedTable" placeholder="请选择国家" @change="onCountryChange">
          <el-option
            v-for="opt in countryOptions"
            :key="opt.value"
            :label="opt.label"
            :value="opt.value"
          />
        </el-select>
      </div>

      <!-- 贸易额趋势折线图 -->
      <ChartTableCard
        v-if="tradeLineOption"
        :title="`${selectedCountryName} 贸易额趋势`"
        :meta="tradeMeta"
        :option="tradeLineOption"
        height="380px"
      />

      <!-- 贸易量表 -->
      <div v-if="tradeData.length > 0" class="gts-table-wrapper">
        <el-table :data="tradeData" stripe border size="small" max-height="400" style="width: 100%">
          <el-table-column prop="report_date" label="日期" width="120" sortable />
          <el-table-column prop="partner_country" label="贸易伙伴" min-width="140" />
          <el-table-column prop="commodity" label="商品" min-width="140" />
          <el-table-column prop="value" label="贸易额" min-width="120" sortable>
            <template #default="{ row }">
              {{ formatTradeValue(row) }}
            </template>
          </el-table-column>
          <el-table-column prop="quantity_kg" label="数量(kg)" min-width="120" sortable>
            <template #default="{ row }">
              {{ row.quantity_kg != null ? Number(row.quantity_kg).toLocaleString() : '-' }}
            </template>
          </el-table-column>
          <el-table-column prop="currency" label="币种" width="80" />
          <el-table-column prop="flow" label="流向" width="80" />
        </el-table>
      </div>
    </template>
  </ChainSection>
</template>

<script setup lang="ts">
  defineOptions({ name: 'GlobalTradeSection' })

  import { ref, computed, onMounted } from 'vue'
  import type { EChartsCoreOption } from 'echarts/core'
  import ChainSection from '../../components/charts/ChainSection.vue'
  import ChartTableCard from '@/views/market-analysis/_shared/ChartTableCard.vue'
  import type { CountryTradeRecord } from '@/types/cattle-global'
  import { getCountryTrade } from '@/api/market/cattle-global'
  import { formatTooltipDate, formatXAxisDate } from '@/utils/cattle-global/date-format'

  const props = defineProps<{
    open: boolean
    countryId?: string
  }>()

  const emit = defineEmits<{
    'update:open': [v: boolean]
  }>()

  // ── 国家选项 ──

  const countryOptions = [
    { label: '🇮🇳 印度 (India)', value: 'india_exports' },
    { label: '🇯🇵 日本 (Japan)', value: 'japan_imports' },
    { label: '🇰🇷 韩国 (Korea)', value: 'korea_imports' },
    { label: '🇲🇽 墨西哥 (Mexico)', value: 'mexico_exports' },
    { label: '🇵🇾 巴拉圭 (Paraguay)', value: 'paraguay_exports' },
    { label: '🇿🇦 南非 (South Africa)', value: 'south_africa_exports' }
  ]

  const selectedTable = ref('')
  const loading = ref(false)
  const error = ref<string | null>(null)
  const tradeData = ref<CountryTradeRecord[]>([])

  const selectedCountryName = computed(() => {
    const opt = countryOptions.find((o) => o.value === selectedTable.value)
    return opt?.label ?? selectedTable.value
  })

  const isEmpty = computed(() => {
    if (loading.value || error.value) return false
    if (!selectedTable.value) return true
    return tradeData.value.length === 0
  })

  // ── 数据获取 ──

  async function fetchData(): Promise<void> {
    if (!selectedTable.value) return

    loading.value = true
    error.value = null
    tradeData.value = []

    try {
      const res = await getCountryTrade(selectedTable.value, { limit: 10000 })
      tradeData.value = (res.data ?? []) as unknown as CountryTradeRecord[]
    } catch (e: any) {
      error.value = e?.message ?? '贸易数据加载失败'
    } finally {
      loading.value = false
    }
  }

  function onCountryChange(): void {
    fetchData()
  }

  // ── 格式化 ──

  function formatTradeValue(row: CountryTradeRecord): string {
    const currency = row.currency || ''
    const value = row.value != null ? Number(row.value) : 0
    if (Math.abs(value) >= 1e9) return `${currency} ${(value / 1e9).toFixed(2)}B`
    if (Math.abs(value) >= 1e6) return `${currency} ${(value / 1e6).toFixed(2)}M`
    if (Math.abs(value) >= 1e3) return `${currency} ${(value / 1e3).toFixed(1)}K`
    return `${currency} ${value.toFixed(2)}`
  }

  // ── 图表 1：贸易额趋势折线图 ──

  const tradeMeta = computed(() => ({
    frequency: '月度',
    source: selectedCountryName.value,
    unit: '原币种'
  }))

  const tradeLineOption = computed<EChartsCoreOption | null>(() => {
    if (tradeData.value.length === 0) return null

    // 按 partner_country 或 commodity 分组
    const groupKey = tradeData.value.some((r) => r.partner_country)
      ? 'partner_country'
      : 'commodity'

    const groupMap = new Map<string, Map<string, number>>()
    const allDatesSet = new Set<string>()

    for (const row of tradeData.value) {
      const key = (row as any)[groupKey] || 'Unknown'
      const date = row.report_date || ''
      if (!date) continue
      allDatesSet.add(date)
      if (!groupMap.has(key)) groupMap.set(key, new Map())
      groupMap.get(key)!.set(date, (groupMap.get(key)!.get(date) ?? 0) + (row.value ?? 0))
    }

    const allDates = Array.from(allDatesSet).sort()
    const colors = [
      '#5470c6',
      '#91cc75',
      '#fac858',
      '#ee6666',
      '#73c0de',
      '#3ba272',
      '#fc8452',
      '#9a60b4',
      '#ea7ccc',
      '#c1232b'
    ]

    const series = Array.from(groupMap.entries()).map(([name, dateMap], idx) => ({
      name,
      type: 'line' as const,
      data: allDates.map((d) => dateMap.get(d) ?? null),
      smooth: true,
      symbol: 'none',
      connectNulls: true,
      lineStyle: { width: 2, color: colors[idx % colors.length] }
    }))

    const firstRow = tradeData.value[0]
    const currencyLabel = firstRow?.currency || ''

    return {
      tooltip: {
        trigger: 'axis',
        backgroundColor: 'var(--default-box-color, #fff)',
        borderColor: 'var(--art-gray-300, #e6eaeb)',
        textStyle: { color: 'var(--text-primary, #323251)' },
        formatter: (params: any) => {
          const items = Array.isArray(params) ? params : [params]
          if (items.length === 0) return ''
          let html = `<div style="font-weight:bold;margin-bottom:4px">${formatTooltipDate(items[0].axisValue)}</div>`
          for (const p of items) {
            if (p.value == null) continue
            html += `<div style="margin:2px 0">${p.marker} ${p.seriesName}: <strong>${currencyLabel} ${Number(p.value).toLocaleString()}</strong></div>`
          }
          return html
        }
      },
      legend: {
        bottom: 34,
        type: 'plain',
        icon: 'circle',
        itemWidth: 8,
        itemHeight: 8,
        itemGap: 14,
        textStyle: { fontSize: 11, color: 'var(--text-secondary, #7987a1)' }
      },
      grid: { left: 60, right: 24, top: 48, bottom: 68 },
      xAxis: {
        type: 'category',
        data: allDates,
        axisLabel: {
          fontSize: 11,
          color: 'var(--text-secondary, #7987a1)',
          rotate: allDates.length > 30 ? 45 : 0,
          formatter: (v: string) => formatXAxisDate(v, allDates)
        },
        axisLine: { lineStyle: { color: 'var(--art-gray-300, #e6eaeb)' } },
        splitLine: { show: false }
      },
      yAxis: {
        type: 'value',
        name: currencyLabel ? `贸易额 (${currencyLabel})` : '贸易额',
        nameTextStyle: { fontSize: 11, color: 'var(--text-secondary, #7987a1)' },
        axisLabel: {
          fontSize: 11,
          color: 'var(--text-secondary, #7987a1)',
          formatter: (v: number) => {
            if (Math.abs(v) >= 1e9) return `${(v / 1e9).toFixed(1)}B`
            if (Math.abs(v) >= 1e6) return `${(v / 1e6).toFixed(1)}M`
            if (Math.abs(v) >= 1e3) return `${(v / 1e3).toFixed(1)}K`
            return `${v}`
          }
        },
        axisLine: { lineStyle: { color: 'var(--art-gray-300, #e6eaeb)' } },
        splitLine: { show: false }
      },
      dataZoom: [
        { type: 'slider', start: 0, end: 100, bottom: 4, height: 16 },
        { type: 'inside', start: 0, end: 100 }
      ],
      series
    } as EChartsCoreOption
  })

  const chartCount = computed(() => {
    let n = 0
    if (tradeLineOption.value) n++
    if (tradeData.value.length > 0) n++
    return n
  })

  // ── 生命周期 ──

  onMounted(() => {
    // 默认不自动加载，等用户选择国家
  })
</script>

<style scoped lang="scss">
  .gts-selector {
    display: flex;
    gap: 12px;
    align-items: center;
    padding: 12px 16px;
    background: var(--default-box-color);
    border-radius: 8px;

    &__label {
      font-size: 14px;
      color: var(--text-primary, #323251);
      white-space: nowrap;
    }
  }

  .gts-skeleton {
    padding: 16px;
    background: var(--default-box-color);
    border-radius: 8px;
  }

  .gts-error,
  .gts-empty {
    display: flex;
    grid-column: 1 / -1;
    align-items: center;
    justify-content: center;
    min-height: 300px;
    padding: 24px;
  }

  .gts-table-wrapper {
    padding: 12px;
    overflow-x: auto;
    background: var(--default-box-color);
    border-radius: 8px;
  }
</style>
