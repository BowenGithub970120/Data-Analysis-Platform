<template>
  <div class="kpi-cards">
    <div
      v-for="(item, idx) in items"
      :key="idx"
      class="kpi-cards__item"
      :class="{
        'kpi-cards__item--up': item.trend === 'up',
        'kpi-cards__item--down': item.trend === 'down',
        'kpi-cards__item--flat': item.trend === 'flat'
      }"
    >
      <span class="kpi-cards__label">{{ item.label }}</span>
      <div class="kpi-cards__value-row">
        <span class="kpi-cards__value">{{ formatNum(item.value) }}</span>
        <span v-if="item.unit" class="kpi-cards__unit">{{ item.unit }}</span>
      </div>
      <div v-if="item.yoy !== null" class="kpi-cards__change">
        <span
          class="kpi-cards__change-value"
          :class="{
            'text-success': item.trend === 'up',
            'text-danger': item.trend === 'down',
            'text-muted': item.trend === 'flat'
          }"
        >
          <i
            v-if="item.trend === 'up'"
            class="ri:arrow-up-line"
            style="margin-right: 2px"
          />
          <i
            v-else-if="item.trend === 'down'"
            class="ri:arrow-down-line"
            style="margin-right: 2px"
          />
          <span v-else style="margin-right: 2px">→</span>
          {{ formatPercent(item.yoy) }}
        </span>
        <span v-if="item.yoyLabel" class="kpi-cards__change-label">{{ item.yoyLabel }}</span>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
  /**
   * KpiCards - KPI 指标卡片组
   *
   * 横向排列的 KPI 卡片，每张显示标签、数值、变化率、单位。
   * 响应式网格：小屏 2 列，大屏 4-5 列。
   */
  defineOptions({ name: 'KpiCards' })

  import type { KpiItem } from '@/types/cattle-global'
  import { formatNum, formatPercent } from '@/utils/cattle-global/formatters'

  defineProps<{
    /** KPI 数据项数组 */
    items: KpiItem[]
  }>()
</script>

<style scoped lang="scss">
  .kpi-cards {
    display: grid;
    grid-template-columns: repeat(2, 1fr);
    gap: 12px;

    @media (min-width: 768px) {
      grid-template-columns: repeat(4, 1fr);
    }

    @media (min-width: 1200px) {
      grid-template-columns: repeat(5, 1fr);
    }
  }

  .kpi-cards__item {
    display: flex;
    flex-direction: column;
    gap: 4px;
    padding: 14px 16px;
    background: var(--default-box-color);
    border: 1px solid var(--default-border);
    border-radius: 8px;
    transition: border-color 0.2s;

    &--up {
      border-left: 3px solid var(--art-success);
    }

    &--down {
      border-left: 3px solid var(--art-error);
    }

    &--flat {
      border-left: 3px solid var(--default-border);
    }
  }

  .kpi-cards__label {
    font-size: 12px;
    color: var(--text-muted);
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
  }

  .kpi-cards__value-row {
    display: flex;
    align-items: baseline;
    gap: 4px;
  }

  .kpi-cards__value {
    font-size: 22px;
    font-weight: 700;
    color: var(--text-primary);
    line-height: 1.2;
  }

  .kpi-cards__unit {
    font-size: 12px;
    color: var(--text-muted);
  }

  .kpi-cards__change {
    display: flex;
    align-items: center;
    gap: 6px;
  }

  .kpi-cards__change-value {
    font-size: 12px;
    font-weight: 500;

    &.text-success {
      color: var(--art-success);
    }

    &.text-danger {
      color: var(--art-error);
    }

    &.text-muted {
      color: var(--text-muted);
    }
  }

  .kpi-cards__change-label {
    font-size: 11px;
    color: var(--text-muted);
  }
</style>
