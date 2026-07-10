<template>
  <div class="brazil-dashboard">
    <!-- 加载中骨架屏 -->
    <div v-if="state.loading" class="brazil-dashboard__loading">
      <el-skeleton :rows="8" animated />
    </div>

    <!-- 加载出错 -->
    <div v-else-if="state.error" class="brazil-dashboard__error">
      <EmptyState
        type="error"
        :title="state.error"
        description="数据加载失败，请稍后重试"
        action-text="重试"
        @action="loadData"
      />
    </div>

    <!-- 数据为空 -->
    <div v-else-if="!state.data && !hasAnyChart" class="brazil-dashboard__empty">
      <EmptyState type="empty" title="暂无数据" description="巴西产业数据暂不可用" />
    </div>

    <!-- 数据内容 -->
    <template v-else-if="hasAnyChart">
      <!-- 上游区域 -->
      <BrazilUpstream
        v-if="state.data"
        :data="state.data"
        :open="chainOpen.upstream"
        @update:open="(v) => (chainOpen.upstream = v)"
      />

      <!-- 中游区域 -->
      <BrazilMidstream
        v-if="state.data"
        :data="state.data"
        :open="chainOpen.midstream"
        @update:open="(v) => (chainOpen.midstream = v)"
      />

      <!-- 下游区域 -->
      <BrazilDownstream
        v-if="state.data"
        ref="downstreamRef"
        :data="state.data"
        :open="chainOpen.downstream"
        @update:open="(v) => (chainOpen.downstream = v)"
      />
    </template>

    <!-- 所有区域均无数据 -->
    <div v-else class="brazil-dashboard__empty">
      <EmptyState type="empty" title="暂无数据" description="巴西产业数据暂不可用" />
    </div>
  </div>
</template>

<script setup lang="ts">
  /**
   * BrazilDashboard — 巴西专属产业仪表盘（v3.0 拆分版）
   *
   * 布局：
   *   上游（国际基准与贸易）：图A1 FAO USD价格 / 图A2 FAO PPI / 图A3 COMTRADE出口 / 图A4 COMTRADE进口 / 图A5 贸易差额
   *   中游（屠宰与生产）：图1 各州屠宰量 / 图2 分品类屠宰量+全国 / 图3 屠宰重量 / 图4 屠宰均重
   *   下游（价格与期货）：图6 CEPEA 活牛价格 / 图6b IPEA 牛肉批发价指数 / 图7 牛肉活牛价比 / 图8 B3期货K线
   *
   * 三态铁律：loading → 骨架屏 / error → EmptyState + 重试 / empty → EmptyState
   */
  defineOptions({ name: 'BrazilDashboard' })

  import { ref, reactive, computed, onMounted, watch } from 'vue'
  import type { BrazilAggregatedData, DataLoadState } from '@/types/cattle-global'
  import { aggregateBrazilData } from '@/utils/cattle-global/country-aggregator'

  // ── Props ──

  const props = defineProps<{
    /** 显示日期范围起始（YYYY-MM-DD），null 表示不限 */
    dateStart?: string | null
    /** 显示日期范围结束（YYYY-MM-DD），null 表示不限 */
    dateEnd?: string | null
  }>()
  import BrazilUpstream from './brazil/BrazilUpstream.vue'
  import BrazilMidstream from './brazil/BrazilMidstream.vue'
  import BrazilDownstream from './brazil/BrazilDownstream.vue'
  import EmptyState from '../../_shared/EmptyState.vue'

  // ── 响应式状态 ──

  const state = reactive<DataLoadState<BrazilAggregatedData>>({
    data: null,
    loading: false,
    error: null,
    emptyReason: null
  })

  // C1 (PR-2): 下游 ChainSection 默认折叠，避免初始 17 个 ChartTableCard 同时初始化
  const chainOpen = reactive({
    upstream: true,
    midstream: true,
    downstream: false
  })

  // ── 子组件 ref ──

  const downstreamRef = ref<InstanceType<typeof BrazilDownstream> | null>(null)

  // ── 数据加载 ──

  async function loadData(): Promise<void> {
    state.loading = true
    state.error = null
    state.emptyReason = null
    try {
      state.data = await aggregateBrazilData(props.dateStart, props.dateEnd)
      // 初始化 B3 默认选中月份（交易量最大的同月连续合约）
      if (state.data) {
        downstreamRef.value?.initB3DefaultMonth(state.data)
      }
    } catch (e: any) {
      state.error = e?.message || '数据加载失败'
      state.data = null
    } finally {
      state.loading = false
    }
  }

  // ── 是否有任意图表有数据 ──

  const hasAnyChart = computed(() => {
    const d = state.data
    if (!d) return false
    return (
      d.stateSlaughterQuantity.length > 0 ||
      d.stateSlaughterWeight.length > 0 ||
      d.stateSlaughterUnits.length > 0 ||
      d.stateSlaughterQuantityShare.length > 0 ||
      d.stateSlaughterWeightShare.length > 0 ||
      d.stateSlaughterUnitsShare.length > 0 ||
      d.categoryQuantity.length > 0 ||
      d.categoryWeight.length > 0 ||
      d.categoryAvgWeight.length > 0 ||
      d.cepeaIpeaDual.cepea.length > 0 ||
      d.cepeaIpeaDual.ipea.length > 0 ||
      d.cepeaMultiPriceBrl.length > 0 ||
      d.cepeaMultiPriceUsd.length > 0 ||
      d.cepeaBezerroPeso.length > 0 ||
      d.beefCattleRatio.length > 0 ||
      d.b3Futures.length > 0 ||
      d.b3ContractGroups.length > 0 ||
      d.faoPriceUsd.length > 0 ||
      d.faoPricePpi.length > 0 ||
      d.comtradeBeefExport.length > 0 ||
      d.comtradeBeefImport.length > 0 ||
      d.comtradeBeefNetTrade.length > 0
    )
  })

  // ── 挂载时加载 ──

  onMounted(() => {
    loadData()
  })

  // 监听日期范围变化，重新加载数据
  watch(
    () => [props.dateStart, props.dateEnd],
    () => {
      state.data = null
      loadData()
    }
  )
</script>

<style lang="scss" scoped>
  .brazil-dashboard {
    display: flex;
    flex-direction: column;
    gap: 16px;
    width: 100%;
  }

  .brazil-dashboard__loading {
    padding: 24px;
    background: var(--default-box-color, #fff);
    border-radius: var(--radius-lg, 12px);
  }

  .brazil-dashboard__error,
  .brazil-dashboard__empty {
    display: flex;
    align-items: center;
    justify-content: center;
    min-height: 400px;
    padding: 24px;
    background: var(--default-box-color, #fff);
    border-radius: var(--radius-lg, 12px);
  }

  @media (width <= 767.98px) {
    .brazil-dashboard {
      gap: 12px;
    }
  }
</style>
