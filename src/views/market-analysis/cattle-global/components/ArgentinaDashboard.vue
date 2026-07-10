<template>
  <div class="argentina-dashboard">
    <!-- 加载中骨架屏 -->
    <div v-if="state.loading" class="argentina-dashboard__loading">
      <el-skeleton :rows="8" animated />
    </div>

    <!-- 加载出错 -->
    <div v-else-if="state.error" class="argentina-dashboard__error">
      <EmptyState
        type="error"
        :title="state.error"
        description="数据加载失败，请稍后重试"
        action-text="重试"
        @action="loadData"
      />
    </div>

    <!-- 数据为空 -->
    <div v-else-if="!hasAnyChart" class="argentina-dashboard__empty">
      <EmptyState type="empty" title="暂无数据" description="阿根廷产业数据暂不可用" />
    </div>

    <!-- 数据内容 -->
    <template v-else>
      <ArgentinaUpstream
        :data="state.data!"
        :open="chainOpen.upstream"
        @update:open="(v: boolean) => (chainOpen.upstream = v)"
      />
      <ArgentinaMidstream
        :data="state.data!"
        :open="chainOpen.midstream"
        @update:open="(v: boolean) => (chainOpen.midstream = v)"
      />
      <ArgentinaDownstream
        :data="state.data!"
        :open="chainOpen.downstream"
        @update:open="(v: boolean) => (chainOpen.downstream = v)"
      />
    </template>
  </div>
</template>

<script setup lang="ts">
  /**
   * ArgentinaDashboard — 阿根廷专属产业仪表盘 (v2.0 拆分版)
   *
   * 布局：
   *   上游（国际基准与贸易）：A1 FAO USD价格 / A2 FAO PPI / A3 COMTRADE出口 / A4 COMTRADE进口 / A5 贸易差额
   *   中游（屠宰、生产与行业综合）：B1 屠宰+产量+胴体 / B2 性别年龄屠宰 / B3 胴体重 / B4 牛肉产量 / B5 母牛占比 / B6 消费量+人均 / B7 KPI / B8 月度价格指数
   *   下游（国内价格）：C1 Novillos ARS+USD / C2 屠钩价格 / C3 活体价格 / C4 零售部位 / C5 南共市对比 / C6 国际对比
   *
   * 三态铁律：loading → 骨架屏 / error → EmptyState + 重试 / empty → EmptyState
   *
   * v2.0: 拆分为 3 个子组件 + argentina-labels.ts + argentina-data.ts
   */
  defineOptions({ name: 'ArgentinaDashboard' })

  import { ref, reactive, computed, onMounted, watch } from 'vue'
  import type { DataLoadState } from '@/types/cattle-global'
  import {
    loadArgentinaDataViaAggregator,
    type ArgentinaDashboardData
  } from '@/utils/cattle-global/argentina-data'

  // ── Props ──

  const props = defineProps<{
    /** 显示日期范围起始（YYYY-MM-DD），null 表示不限 */
    dateStart?: string | null
    /** 显示日期范围结束（YYYY-MM-DD），null 表示不限 */
    dateEnd?: string | null
  }>()
  import EmptyState from '../../_shared/EmptyState.vue'
  import ArgentinaUpstream from './argentina/ArgentinaUpstream.vue'
  import ArgentinaMidstream from './argentina/ArgentinaMidstream.vue'
  import ArgentinaDownstream from './argentina/ArgentinaDownstream.vue'

  // ── 状态 ──

  const state = reactive<DataLoadState<ArgentinaDashboardData>>({
    data: null,
    loading: false,
    error: null,
    emptyReason: null
  })

  const chainOpen = reactive({
    upstream: true,
    midstream: true,
    downstream: false
  })

  // ── 数据加载 ──

  async function loadData(): Promise<void> {
    state.loading = true
    state.error = null
    try {
      state.data = await loadArgentinaDataViaAggregator(props.dateStart, props.dateEnd)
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
      d.faoPriceUsd.length > 0 ||
      d.faoPricePpi.length > 0 ||
      d.comtradeExport.length > 0 ||
      d.comtradeImport.length > 0 ||
      d.comtradeNetTrade.length > 0 ||
      Object.keys(d.industryIndicators).length > 1 ||
      Object.keys(d.slaughterData).length > 1 ||
      d.avgWeightData.length > 0 ||
      Object.keys(d.monthlySummaryData).length > 1 ||
      Object.keys(d.ipcvaGanchoData).length > 1 ||
      Object.keys(d.ipcvaPieData).length > 1 ||
      Object.keys(d.ipcvaConsumerData).length > 1 ||
      Object.keys(d.mercosurPriceData).length > 1 ||
      Object.keys(d.intlPriceData).length > 1
    )
  })

  // ── 挂载 ──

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
  .argentina-dashboard {
    display: flex;
    flex-direction: column;
    gap: 16px;
    width: 100%;
  }

  .argentina-dashboard__loading {
    padding: 24px;
    background: var(--default-box-color, #fff);
    border-radius: var(--radius-lg, 12px);
  }

  .argentina-dashboard__error,
  .argentina-dashboard__empty {
    display: flex;
    align-items: center;
    justify-content: center;
    min-height: 400px;
    padding: 24px;
    background: var(--default-box-color, #fff);
    border-radius: var(--radius-lg, 12px);
  }

  @media (width <= 767.98px) {
    .argentina-dashboard {
      gap: 12px;
    }
  }
</style>
