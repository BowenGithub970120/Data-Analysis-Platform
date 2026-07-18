<!--
  KpiCards — 海运运价 KPI 卡片行

  展示核心航线最新运价 + 环比涨跌幅，点击可切换该航线在图表的显示。
  使用项目共享 KpiCard 组件，保持与 macro-analysis 视觉一致。

  布局：一行 4 列（大屏）/ 2 列（中屏）/ 1 列（小屏）
-->
<template>
  <div class="shipping-kpi-cards">
    <!-- 加载态：骨架屏 -->
    <template v-if="loading">
      <div v-for="i in 4" :key="i" class="shipping-kpi-skeleton">
        <el-skeleton animated>
          <template #template>
            <div class="skeleton-item">
              <el-skeleton-item variant="text" style="width: 60%; height: 14px" />
              <el-skeleton-item variant="text" style="width: 40%; height: 28px; margin-top: 8px" />
              <el-skeleton-item variant="text" style="width: 50%; height: 14px; margin-top: 4px" />
            </div>
          </template>
        </el-skeleton>
      </div>
    </template>

    <!-- 空态 -->
    <div v-else-if="!displayCards.length" class="shipping-kpi-empty">
      <span class="shipping-kpi-empty__text">暂无运价数据，请先触发数据采集</span>
    </div>

    <!-- KPI 卡片 -->
    <KpiCard
      v-for="card in displayCards"
      :key="card.routeId"
      :label="card.routeName"
      :value="card.indexValue"
      :unit="card.unit"
      :yoy="card.changePct"
      yoy-label="环比"
      :trend="getTrend(card.changePct)"
      :active="isSelected(card.routeId)"
      :hint="card.source"
      @click="$emit('selectRoute', card.routeId)"
    />
  </div>
</template>

<script setup lang="ts">
  /**
   * KpiCards — 海运运价 KPI 卡片行
   *
   * 从 latestPrices 中取前 4 条展示为核心 KPI，支持点击选中/取消选中。
   */
  import { computed } from 'vue'
  import KpiCard from '@/views/market-analysis/_shared/KpiCard.vue'
  import type { LatestPrice } from '@/types/shipping'

  defineOptions({ name: 'ShippingKpiCards' })

  const props = defineProps<{
    /** 最新运价列表 */
    latestPrices: LatestPrice[]
    /** 加载状态 */
    loading?: boolean
  }>()

  const emit = defineEmits<{
    (e: 'selectRoute', routeId: number): void
  }>()

  /** 展示的 KPI 卡片：取前 4 条 */
  const displayCards = computed<LatestPrice[]>(() => {
    return props.latestPrices.slice(0, 4)
  })

  /** 根据环比变化率判断涨跌趋势 */
  function getTrend(changePct: number | null): 'up' | 'down' | 'flat' {
    if (changePct == null) return 'flat'
    if (changePct > 0) return 'up'
    if (changePct < 0) return 'down'
    return 'flat'
  }

  /** 判断是否选中 */
  function isSelected(routeId: number): boolean {
    // 由父组件通过 CSS 类或样式控制，这里简单返回 false
    // 实际选中状态在 index.vue 中通过 selectedRouteIds 管理
    return false
  }
</script>

<style scoped lang="scss">
  .shipping-kpi-cards {
    display: grid;
    grid-template-columns: repeat(4, 1fr);
    gap: 12px;

    @media (width <= 1200px) {
      grid-template-columns: repeat(2, 1fr);
    }

    @media (width <= 640px) {
      grid-template-columns: 1fr;
    }
  }

  .shipping-kpi-skeleton {
    padding: 14px 18px;
    background: var(--default-box-color, #fff);
    border: 1px solid var(--default-border, #ebeef5);
    border-radius: var(--radius-md, 8px);
  }

  .skeleton-item {
    display: flex;
    flex-direction: column;
    gap: 4px;
  }

  .shipping-kpi-empty {
    display: flex;
    grid-column: 1 / -1;
    align-items: center;
    justify-content: center;
    min-height: 100px;
    padding: 24px;
    background: var(--default-box-color, #fff);
    border: 1px solid var(--default-border, #ebeef5);
    border-radius: var(--radius-md, 8px);
  }

  .shipping-kpi-empty__text {
    font-size: 13px;
    color: var(--text-muted, #909399);
  }
</style>
