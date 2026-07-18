<!--
  KpiCards — 海运运价 KPI 卡片行

  展示 7 国→中国运价的 KPI 卡片（每个路线一个卡片），
  显示最新指数值、涨跌幅、日期、数据源标签。
  红涨绿跌。
-->
<template>
  <div class="shipping-kpi-cards">
    <div v-if="loading" class="shipping-kpi-cards__loading">
      <el-skeleton :rows="1" animated />
    </div>
    <div v-else-if="!sortedPrices.length" class="shipping-kpi-cards__empty"> 暂无运价数据 </div>
    <div v-else class="shipping-kpi-cards__grid">
      <div
        v-for="item in sortedPrices"
        :key="item.routeId"
        class="shipping-kpi-card"
        :class="{ 'shipping-kpi-card--selected': selectedRouteId === item.routeId }"
        @click="onSelect(item.routeId)"
      >
        <div class="shipping-kpi-card__header">
          <span class="shipping-kpi-card__route">{{ item.routeName }}</span>
          <el-tag size="small" type="info" effect="plain">{{ item.source }}</el-tag>
        </div>
        <div class="shipping-kpi-card__value-row">
          <span class="shipping-kpi-card__value">{{ formatValue(item.indexValue) }}</span>
          <span class="shipping-kpi-card__unit">{{ item.unit }}</span>
        </div>
        <div class="shipping-kpi-card__footer">
          <span :class="['shipping-kpi-card__change', changeClass(item.changePct)]">
            <i v-if="changeIcon(item.changePct)" :class="changeIcon(item.changePct)" />
            {{ formatChange(item.changePct) }}
          </span>
          <span class="shipping-kpi-card__date">{{ item.priceDate }}</span>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
  import { computed, ref } from 'vue'
  import type { LatestPrice } from '@/types/shipping'

  defineOptions({ name: 'ShippingKpiCards' })

  const props = defineProps<{
    latestPrices: LatestPrice[]
    loading?: boolean
  }>()

  const emit = defineEmits<{
    (e: 'select-route', routeId: number): void
  }>()

  const selectedRouteId = ref<number | null>(null)

  // 按 routeId 排序，保证顺序稳定
  const sortedPrices = computed(() => {
    return [...props.latestPrices].sort((a, b) => a.routeId - b.routeId)
  })

  function onSelect(routeId: number) {
    selectedRouteId.value = routeId
    emit('select-route', routeId)
  }

  function formatValue(v: number): string {
    if (v == null || isNaN(Number(v))) return '-'
    const n = Number(v)
    if (n >= 10000) return (n / 1000).toFixed(1) + 'K'
    return n.toLocaleString('en-US', { maximumFractionDigits: 2 })
  }

  function formatChange(pct: number | null): string {
    if (pct == null || isNaN(Number(pct))) return '-'
    return (Number(pct) * 100).toFixed(2) + '%'
  }

  function changeClass(pct: number | null): string {
    if (pct == null || isNaN(Number(pct))) return 'shipping-kpi-card__change--flat'
    return pct > 0
      ? 'shipping-kpi-card__change--up'
      : pct < 0
        ? 'shipping-kpi-card__change--down'
        : 'shipping-kpi-card__change--flat'
  }

  function changeIcon(pct: number | null): string | null {
    if (pct == null || isNaN(Number(pct))) return null
    return pct > 0 ? 'ri-arrow-up-line' : pct < 0 ? 'ri-arrow-down-line' : null
  }
</script>

<style scoped lang="scss">
  .shipping-kpi-cards {
    width: 100%;
  }

  .shipping-kpi-cards__loading,
  .shipping-kpi-cards__empty {
    padding: 16px;
    font-size: 13px;
    color: var(--text-muted, #909399);
    text-align: center;
  }

  .shipping-kpi-cards__grid {
    display: grid;
    grid-template-columns: repeat(auto-fill, minmax(220px, 1fr));
    gap: 12px;
  }

  .shipping-kpi-card {
    display: flex;
    flex-direction: column;
    gap: 6px;
    padding: 14px 16px;
    cursor: pointer;
    background: var(--default-box-color, #fff);
    border: 1px solid var(--default-border, #ebeef5);
    border-radius: var(--radius-md, 8px);
    transition:
      border-color 0.2s,
      box-shadow 0.2s;

    &:hover {
      border-color: var(--art-primary, #5b8def);
      box-shadow: var(--shadow-sm);
    }

    &--selected {
      background: var(--art-primary-10, rgb(91 141 239 / 6%));
      border-color: var(--art-primary, #5b8def);
    }
  }

  .shipping-kpi-card__header {
    display: flex;
    gap: 8px;
    align-items: center;
    justify-content: space-between;
  }

  .shipping-kpi-card__route {
    overflow: hidden;
    font-size: 13px;
    font-weight: 600;
    color: var(--text-primary, #303133);
    text-overflow: ellipsis;
    white-space: nowrap;
  }

  .shipping-kpi-card__value-row {
    display: flex;
    gap: 4px;
    align-items: baseline;
  }

  .shipping-kpi-card__value {
    font-size: 24px;
    font-weight: 700;
    font-variant-numeric: tabular-nums;
    line-height: 1.2;
    color: var(--text-primary, #303133);
  }

  .shipping-kpi-card__unit {
    font-size: 12px;
    color: var(--text-muted, #909399);
  }

  .shipping-kpi-card__footer {
    display: flex;
    gap: 8px;
    align-items: center;
    justify-content: space-between;
  }

  .shipping-kpi-card__change {
    display: inline-flex;
    gap: 2px;
    align-items: center;
    font-size: 13px;
    font-weight: 500;

    &--up {
      color: var(--art-error, #ef4444); // 红涨
    }

    &--down {
      color: var(--art-success, #22c55e); // 绿跌
    }

    &--flat {
      color: var(--text-muted, #909399);
    }
  }

  .shipping-kpi-card__date {
    font-size: 11px;
    color: var(--text-muted, #909399);
  }
</style>
