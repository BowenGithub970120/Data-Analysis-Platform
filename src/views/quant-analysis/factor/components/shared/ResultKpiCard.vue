<template>
  <div class="fa-kpi-card glass-card" :class="[bgClass]">
    <div v-if="icon" class="fa-kpi-card__icon"><i :class="icon" /></div>
    <div class="fa-kpi-card__label">{{ label }}</div>
    <div class="fa-kpi-card__value" :class="valueClass">
      <slot>{{ value }}</slot>
    </div>
    <div v-if="hint" class="fa-kpi-card__hint" :class="hintClass">{{ hint }}</div>
  </div>
</template>

<script setup lang="ts">
  defineProps<{
    icon?: string
    label: string
    value?: string
    hint?: string
    bgClass?: string
    hintClass?: string
    valueClass?: string
  }>()
</script>

<style lang="scss" scoped>
  .fa-kpi-card {
    border-radius: 10px;
    padding: 14px 16px;
    display: flex;
    flex-direction: column;
    gap: 4px;
    min-width: 0;
  }

  .fa-kpi-card__icon {
    font-size: 16px;
    color: var(--art-gray-400);
    margin-bottom: 2px;
  }

  .fa-kpi-card__label {
    font-size: 12px;
    color: var(--art-gray-500);
    font-weight: 500;
  }

  .fa-kpi-card__value {
    font-size: 20px;
    font-weight: 700;
    color: var(--art-gray-800);
    line-height: 1.2;
    word-break: break-all;
  }

  .fa-kpi-card__hint {
    font-size: 11px;
    color: var(--art-gray-400);
    margin-top: 2px;
  }
</style>
