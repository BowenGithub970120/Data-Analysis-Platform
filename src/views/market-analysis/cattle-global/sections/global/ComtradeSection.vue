<!--
  ComtradeSection — 牛肉贸易流向 Section (T05)

  同一个 ChainSection 内并列展示两张贸易流向桑基图：
  1. UN COMTRADE 桑基图：comtrade_trade_by_partner（reporter → partner 贸易额）
  2. FAS GATS 桑基图：fas_gats_beef_trade（USDA FAS API；无 API Key 时回落 USDA ERS 公开 CSV）

  数据源：
  - UN COMTRADE：global-aggregator.ts → getTableData('comtrade', 'comtrade_trade_by_partner')
  - FAS GATS：global-aggregator.ts → getTableData('fas_gats', 'fas_gats_beef_trade')
  桑基图构建逻辑统一走 utils/cattle-global/sankey.ts（buildTradeSankeyOption）。
-->
<template>
  <ChainSection
    chain="trade-flow"
    title="牛肉贸易流向"
    :count="hasData ? 2 : fasHasData ? 1 : 0"
    :open="open"
    @update:open="(v: boolean) => emit('update:open', v)"
  >
    <div class="comtrade-section-content">
      <!-- ═══ UN COMTRADE 桑基图 ═══ -->
      <div class="comtrade-section-header">
        <div class="comtrade-section-header__year">
          <span class="comtrade-section-header__label">年度</span>
          <el-select
            v-model="selectedYear"
            size="small"
            style="width: 120px"
            @change="onYearChange"
          >
            <el-option :label="'全部年份'" :value="0" />
            <el-option v-for="y in availableYears" :key="y" :label="`${y} 年`" :value="y" />
          </el-select>
          <el-radio-group v-model="comtradeMetric" size="small">
            <el-radio-button value="usd">金额</el-radio-button>
            <el-radio-button value="kg">数量</el-radio-button>
          </el-radio-group>
        </div>
        <span class="comtrade-section-header__meta">
          {{ filteredCount }} 条贸易流 | 来源: 联合国商品贸易统计数据库 | 权重:
          {{ comtradeMetric === 'usd' ? '美元' : '千克' }}
        </span>
      </div>

      <ChartTableCard
        title="牛肉贸易流向"
        :meta="{
          frequency: '年度',
          source: 'UN COMTRADE',
          unit: comtradeMetric === 'usd' ? 'USD' : 'kg',
          updateFrequency: '每年（滞后1年，COMTRADE 年鉴）'
        }"
        :option="chartOption"
        :loading="loading"
        :error="error"
        height="700px"
        @retry="emit('retry')"
      />

      <!-- ═══ FAS GATS 桑基图 ═══ -->
      <template v-if="fasHasData || fasLoading || fasError">
        <div class="comtrade-section-header">
          <div class="comtrade-section-header__year">
            <span class="comtrade-section-header__label">年度</span>
            <el-select
              v-model="fasSelectedYear"
              size="small"
              style="width: 120px"
              @change="onFasYearChange"
            >
              <el-option :label="'全部年份'" :value="0" />
              <el-option v-for="y in fasAvailableYears" :key="y" :label="`${y} 年`" :value="y" />
            </el-select>
            <el-radio-group v-model="fasMetric" size="small">
              <el-radio-button value="usd">金额</el-radio-button>
              <el-radio-button value="kg">数量</el-radio-button>
            </el-radio-group>
          </div>
          <span class="comtrade-section-header__meta">
            {{ fasFilteredCount }} 条贸易流 | 来源: USDA ERS（美国牛肉进出口·普查局贸易派生） |
            权重:
            {{ fasMetric === 'usd' ? '美元' : '千克' }}
          </span>
        </div>

        <ChartTableCard
          title="牛肉贸易流向（FAS GATS 桑基图）"
          :meta="{
            frequency: '年度',
            source: 'USDA ERS（美国普查局贸易派生，无 API Key）',
            unit: fasMetric === 'usd' ? 'USD' : 'kg',
            updateFrequency: '年度（滞后1年）'
          }"
          :option="fasChartOption"
          :loading="fasLoading"
          :error="fasError"
          height="700px"
          @retry="emit('retry')"
        />
      </template>
    </div>
  </ChainSection>
</template>

<script setup lang="ts">
  import { computed, ref, watch } from 'vue'
  import type { EChartsCoreOption } from 'echarts/core'
  import ChainSection from '../../components/charts/ChainSection.vue'
  import ChartTableCard from '@/views/market-analysis/_shared/ChartTableCard.vue'
  import type { ComtradeFlowPoint } from '@/types/cattle-global'
  import { buildTradeSankeyOption } from '@/utils/cattle-global/sankey'
  import type { SankeyWeightBy } from '@/utils/cattle-global/sankey'

  defineOptions({ name: 'ComtradeSection' })

  const props = defineProps<{
    data?: ComtradeFlowPoint[] | null
    loading?: boolean
    error?: string | null
    /** FAS GATS 贸易流向数据（全量） */
    fasData?: ComtradeFlowPoint[] | null
    fasLoading?: boolean
    fasError?: string | null
    open: boolean
  }>()

  const emit = defineEmits<{
    (e: 'update:open', value: boolean): void
    (e: 'retry'): void
  }>()

  // ━━━ UN COMTRADE 年份筛选 + 权重切换 ━━━
  const selectedYear = ref<number | null>(null)
  /** 连线权重：金额(USD) / 数量(kg) 切换 */
  const comtradeMetric = ref<SankeyWeightBy>('usd')

  const availableYears = computed<number[]>(() => {
    if (!props.data || props.data.length === 0) return []
    const years = new Set<number>()
    for (const p of props.data) {
      if (p.year) years.add(p.year)
    }
    return Array.from(years).sort((a, b) => b - a) // 最新年份在前
  })

  watch(
    availableYears,
    (years) => {
      // 默认显示全部年份；仅当已选年份在新数据集中不存在时回退到全部(0=全部哨兵)
      if (
        years.length > 0 &&
        selectedYear.value !== null &&
        selectedYear.value !== 0 &&
        !years.includes(selectedYear.value)
      ) {
        selectedYear.value = 0
      }
    },
    { immediate: true }
  )

  function onYearChange(_year: number) {
    // 年份变更后 chartOption 自动重算
  }

  const filteredData = computed<ComtradeFlowPoint[]>(() => {
    if (!props.data || props.data.length === 0) return []
    if (selectedYear.value === null || selectedYear.value === 0) return props.data
    return props.data.filter((p) => p.year === selectedYear.value)
  })

  const filteredCount = computed(() => filteredData.value.length)
  const hasData = computed(() => filteredData.value.length > 0)

  /** UN COMTRADE 桑基图 option（公共函数构建，支持金额/数量切换） */
  const chartOption = computed<EChartsCoreOption>(() =>
    buildTradeSankeyOption(filteredData.value, { weightBy: comtradeMetric.value, maxEdges: 100 })
  )

  // ━━━ FAS GATS 年份筛选 + 权重切换 ━━━
  const fasSelectedYear = ref<number | null>(null)
  /** 连线权重：金额(USD) / 数量(kg) 切换。
   *  默认 'kg'：当前 FAS 数据来自 USDA ERS 公开 CSV（仅含数量，无金额），用数量权重方可渲染。 */
  const fasMetric = ref<SankeyWeightBy>('kg')

  const fasAvailableYears = computed<number[]>(() => {
    if (!props.fasData || props.fasData.length === 0) return []
    const years = new Set<number>()
    for (const p of props.fasData) {
      if (p.year) years.add(p.year)
    }
    return Array.from(years).sort((a, b) => b - a)
  })

  watch(
    fasAvailableYears,
    (years) => {
      if (
        years.length > 0 &&
        fasSelectedYear.value !== null &&
        fasSelectedYear.value !== 0 &&
        !years.includes(fasSelectedYear.value)
      ) {
        fasSelectedYear.value = 0
      }
    },
    { immediate: true }
  )

  function onFasYearChange(_year: number) {
    // 年份变更后 fasChartOption 自动重算
  }

  const fasFilteredData = computed<ComtradeFlowPoint[]>(() => {
    if (!props.fasData || props.fasData.length === 0) return []
    if (fasSelectedYear.value === null || fasSelectedYear.value === 0) return props.fasData
    return props.fasData.filter((p) => p.year === fasSelectedYear.value)
  })

  const fasFilteredCount = computed(() => fasFilteredData.value.length)
  const fasHasData = computed(() => fasFilteredData.value.length > 0)

  /** FAS GATS 桑基图 option（公共函数构建，支持金额/数量切换） */
  const fasChartOption = computed<EChartsCoreOption>(() =>
    buildTradeSankeyOption(fasFilteredData.value, { weightBy: fasMetric.value, maxEdges: 100 })
  )
</script>

<style scoped lang="scss">
  .comtrade-section-content {
    display: flex;
    flex-direction: column;
    gap: 16px;
  }

  .comtrade-section-header {
    display: flex;
    gap: 16px;
    align-items: center;
    padding: 0 4px;

    &__year {
      display: flex;
      gap: 8px;
      align-items: center;
    }

    &__label {
      font-size: 13px;
      color: var(--text-secondary, #666);
      white-space: nowrap;
    }

    &__meta {
      font-size: 12px;
      color: var(--text-muted, #999);
    }
  }
</style>
