<template>
  <div class="cgv2-subtab">
    <!-- 空状态 -->
    <div v-if="!data && !loading" class="sub-tab-content__empty">
      <ElEmpty description="暂无数据" />
    </div>

    <!-- 加载中 -->
    <div v-else-if="loading" class="sub-tab-content__loading">
      <ElSkeleton :rows="4" animated />
    </div>

    <!-- 数据内容：全段垂直堆叠（与巴阿一致，无子 Tab） -->
    <template v-else-if="data">
      <div class="sub-tab-content__body">
        <!-- 关键指标 · 折线趋势（KPI → 折线图） -->
        <ChainSection
          v-if="keyMetricSeries.length > 0"
          chain="midstream"
          title="关键指标趋势"
          :count="keyMetricSeries.length"
          v-model:open="sectionOpen.keyMetric"
        >
          <CountryKeyMetricTrend
            :country-id="data.countryId"
            :series="keyMetricSeries"
            :loading="false"
          />
        </ChainSection>

        <!-- upstream 段（国际基准与贸易） -->
        <ChainSection v-if="hasUpstream(data)" chain="upstream" title="上游 · 国际基准与贸易" v-model:open="sectionOpen.upstream">
          <CountryUpstreamSection
            :country-id="data.countryId"
            :data="data"
            :sub-tab="'upstream'"
            :loading="false"
          />
        </ChainSection>

        <!-- midstream 段（屠宰/产量/存栏） -->
        <ChainSection chain="midstream" title="中游 · 屠宰 / 产量 / 存栏" v-model:open="sectionOpen.midstream">
          <CountryMidstreamSection
            :country-id="data.countryId"
            :data="data"
            :sub-tab="'midstream'"
            :loading="false"
          />
          <CountryInventoryExplorer
            v-if="hasInventoryExplorer(data)"
            :country-id="data.countryId"
            :data="data"
            :sub-tab="'midstream'"
            :loading="false"
          />
          <!-- URU 周度出肉率：更完整的 DressingExplorer（含头数+4th yield 双轴），不重复 -->
          <CountryDressingExplorer
            v-if="data.countryId === 'uruguay' && hasWeeklyDressing(data)"
            :country-id="data.countryId"
            :data="data"
            :sub-tab="'midstream'"
            :loading="false"
          />
        </ChainSection>

        <!-- downstream 段（价格与期货） -->
        <ChainSection v-if="hasDownstream(data)" chain="downstream" title="下游 · 价格与期货" v-model:open="sectionOpen.downstream">
          <CountryDownstreamSection
            :country-id="data.countryId"
            :data="data"
            :sub-tab="'downstream'"
            :loading="false"
          />
        </ChainSection>

        <!-- trade 段（出口快照） -->
        <ChainSection v-if="hasTrade(data)" chain="downstream" title="出口快照" v-model:open="sectionOpen.trade">
          <CountryTradeSection
            :country-id="data.countryId"
            :data="data"
            :sub-tab="'trade'"
            :loading="false"
            :top-n="20"
          />
        </ChainSection>
      </div>
    </template>
  </div>
</template>

<script setup lang="ts">
  /**
   * SubTabContent - 6 国 tab 链段渲染层（与巴阿风格一致）
   *
   * 全段垂直堆叠（无子 Tab 切换）：
   *   - keyMetric   → CountryKeyMetricTrend（核心 KPI 直接以折线图展示，替代旧 KpiCards）
   *   - upstream    → CountryUpstreamSection
   *   - midstream   → CountryMidstreamSection + CountryInventoryExplorer + CountryDressingExplorer
   *   - downstream  → CountryDownstreamSection
   *   - trade       → CountryTradeSection
   *
   * 折叠/展开由 ChainSection 标题栏点击控制（与巴阿一致）。
   */
  defineOptions({ name: 'SubTabContent' })

  import { computed, reactive } from 'vue'
  import type { CountryAggregatedData, SubTabName } from '@/types/cattle-global'
  import type { PriceSeries } from '@/types/cattle-global'
  import ChainSection from './ChainSection.vue'
  import CountryKeyMetricTrend from '../sections/CountryKeyMetricTrend.vue'
  import CountryUpstreamSection from '../sections/CountryUpstreamSection.vue'
  import CountryMidstreamSection from '../sections/CountryMidstreamSection.vue'
  import CountryInventoryExplorer from '../sections/CountryInventoryExplorer.vue'
  import CountryDressingExplorer from '../sections/CountryDressingExplorer.vue'
  import CountryDownstreamSection from '../sections/CountryDownstreamSection.vue'
  import CountryTradeSection from '../sections/CountryTradeSection.vue'

  // 兼容历史调用方（CountryDashboard 不再传 subTab，但保留 props 不破坏外部 API）
  const props = defineProps<{
    /** 国家聚合数据 */
    data: CountryAggregatedData | null
    /** 历史兼容：保留 subTab 入参，但不再用于条件分支（CP3 改为全段堆叠） */
    subTab?: SubTabName
    /** 是否加载中 */
    loading: boolean
    /** 显示日期范围起始（YYYY-MM-DD），null 表示不限 */
    dateStart?: string | null
    /** 显示日期范围结束（YYYY-MM-DD），null 表示不限 */
    dateEnd?: string | null
  }>()

  // ── 各链段折叠状态（默认全部展开） ──
  const sectionOpen = reactive({
    keyMetric: true,
    upstream: true,
    midstream: true,
    downstream: true,
    trade: true
  })

  // ── 关键指标折线图：把每个 KPI 的 sparkline 拉出来，按 series 聚合 ──
  const keyMetricSeries = computed<PriceSeries[]>(() => {
    if (!props.data) return []
    const series: PriceSeries[] = []
    for (const k of props.data.overview.kpis) {
      if (k.sparkline && k.sparkline.length >= 2) {
        series.push({
          name: k.label,
          data: k.sparkline,
          unit: k.unit,
          source: k.source || 'INAC'
        } as PriceSeries)
      }
    }
    return series
  })

  // ── 存栏探索器：仅在有任意库存数据时显示（URU 等无库存国家不渲染） ──
  function hasInventoryExplorer(d: CountryAggregatedData): boolean {
    return (
      d.overview.inventory.length > 0 ||
      (d.midstream.inventoryByCategory?.length ?? 0) > 0 ||
      (d.midstream.inventoryByCountry?.length ?? 0) > 0
    )
  }

  // ── 周度出肉率（DressingExplorer）：URU 走 dcp3_bdd 主表，永远有数据 ──
  function hasWeeklyDressing(d: CountryAggregatedData): boolean {
    return (d.weeklyDressing?.length ?? 0) > 0
  }

  // ── upstream 段可见性：3 个子项任一有数据才显示 ──
  // 加拿大 / EU 等没有本地价格或 comtrade 国家会触发 EmptyState —— 整段不显示
  function hasUpstream(d: CountryAggregatedData): boolean {
    return (
      d.overview.priceTrend.length > 0 ||
      d.trade.mixed.length > 0 ||
      d.trade.netTrade.length > 0
    )
  }

  // ── downstream 段：关键指标 + 价格多线 + 热力图 任一有数据才显示 ──
  function hasDownstream(d: CountryAggregatedData): boolean {
    return (
      (d.overview.kpis?.filter((k) => (k as any).sparkline?.length >= 2).length ?? 0) > 0 ||
      d.price.multiLine.length > 0 ||
      d.price.calendarHeatmap.length > 0
    )
  }

  // ── trade 段：3 个子项任一有数据才显示 ──
  function hasTrade(d: CountryAggregatedData): boolean {
    return (
      d.trade.mixed.length > 0 ||
      d.trade.partners.length > 0 ||
      d.trade.netTrade.length > 0
    )
  }
</script>

<style scoped lang="scss">
  .sub-tab-content {
    display: flex;
    flex-direction: column;
    gap: 16px;
  }

  .sub-tab-content__body {
    display: flex;
    flex-direction: column;
    gap: 16px;
  }

  .sub-tab-content__kpi-row {
    margin-bottom: 4px;
  }

  .sub-tab-content__empty,
  .sub-tab-content__loading {
    display: flex;
    align-items: center;
    justify-content: center;
    min-height: 300px;
  }
</style>
