<template>
  <div class="dash-stat-card" :class="[`dash-stat-card--${tone}`]">
    <div class="dash-stat-card__header">
      <i :class="icon" class="dash-stat-card__icon"></i>
      <span class="dash-stat-card__label">{{ label }}</span>
    </div>
    <div class="dash-stat-card__body">
      <span class="dash-stat-card__value">{{ value }}</span>
      <span v-if="sub" class="dash-stat-card__sub">{{ sub }}</span>
    </div>
    <div
      v-if="trend !== undefined"
      class="dash-stat-card__trend"
      :class="{ 'is-up': trend > 0, 'is-down': trend < 0 }"
    >
      <i :class="trend > 0 ? 'ri-arrow-up-line' : 'ri-arrow-down-line'"></i>
      {{ Math.abs(trend).toFixed(1) }}%
    </div>
  </div>
</template>

<script setup lang="ts">
  defineProps<{
    icon: string
    label: string
    value: string | number
    sub?: string
    tone?: 'default' | 'success' | 'warning' | 'danger'
    trend?: number
  }>()
</script>

<style lang="scss" scoped>
  .dash-stat-card {
    display: flex;
    flex-direction: column;
    gap: 4px;
    padding: 16px;
    background: var(--el-bg-color);
    border: 1px solid var(--el-border-color-lighter);
    border-radius: var(--radius-lg);
    transition: box-shadow 0.2s;

    &:hover {
      box-shadow: var(--shadow-sm);
    }

    &--success {
      border-left: 3px solid var(--art-success);
    }
    &--warning {
      border-left: 3px solid var(--art-warning, #f59e0b);
    }
    &--danger {
      border-left: 3px solid var(--art-error);
    }

    &__header {
      display: flex;
      gap: 6px;
      align-items: center;
    }

    &__icon {
      font-size: 16px;
      color: var(--text-secondary);
    }

    &__label {
      font-size: 12px;
      color: var(--text-secondary);
    }

    &__body {
      display: flex;
      gap: 8px;
      align-items: baseline;
    }

    &__value {
      font-size: 24px;
      font-weight: 700;
      color: var(--text-primary);
      font-variant-numeric: tabular-nums;
    }

    &__sub {
      font-size: 12px;
      color: var(--text-muted);
    }

    &__trend {
      font-size: 12px;
      color: var(--text-muted);

      &.is-up {
        color: var(--art-error);
      }
      &.is-down {
        color: var(--art-success);
      }
    }
  }
</style>
