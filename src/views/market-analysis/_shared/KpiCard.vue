<template>
  <div
    class="mac-kpi"
    :class="[`mac-kpi--${trend}`, { 'mac-kpi--active': active }]"
    :style="{ minHeight: height }"
    @click="$emit('click')"
  >
    <div class="mac-kpi__label">
      {{ label }}
      <i v-if="hint" class="mac-kpi__hint" :title="hint">?</i>
    </div>
    <div class="mac-kpi__row">
      <span class="mac-kpi__value">{{ formatNum(value) }}</span>
      <span v-if="unit" class="mac-kpi__unit">{{ unit }}</span>
    </div>
    <div v-if="yoy !== null && yoy !== undefined" class="mac-kpi__yoy">
      <span :class="`mac-kpi__yoy--${trend}`">
        <i v-if="trend === 'up'" class="ri:arrow-up-line" />
        <i v-else-if="trend === 'down'" class="ri:arrow-down-line" />
        <i v-else>→</i>
        {{ formatPercent(yoy) }}
      </span>
      <span v-if="yoyLabel" class="mac-kpi__yoy-label">{{ yoyLabel }}</span>
    </div>
  </div>
</template>

<script setup lang="ts">
  /**
   * KpiCard — 统一 KPI 卡片（与 macro-analysis 视觉一致）
   *
   * 用法：
   *   <KpiCard
   *     label="全球年产量"
   *     :value="1234567"
   *     unit="吨"
   *     :yoy="0.12"
   *     yoy-label="同比"
   *     trend="up"
   *     :active="isSelected"
   *     @click="toggle"
   *   />
   */
  defineOptions({ name: 'KpiCard' })

  withDefaults(
    defineProps<{
      label: string
      value: number | string
      unit?: string
      yoy?: number | null
      yoyLabel?: string
      trend?: 'up' | 'down' | 'flat'
      active?: boolean
      hint?: string
      height?: string
    }>(),
    { unit: '', yoy: null, yoyLabel: '', trend: 'flat', active: false, hint: '', height: '90px' }
  )
  defineEmits<{ (e: 'click'): void }>()

  function formatNum(v: number | string): string {
    if (typeof v === 'string') return v
    if (v == null || isNaN(Number(v))) return '-'
    const n = Number(v)
    if (Math.abs(n) >= 1_000_000) return (n / 1_000_000).toFixed(2) + 'M'
    if (Math.abs(n) >= 10_000) return (n / 1_000).toFixed(1) + 'K'
    return n.toLocaleString('en-US', { maximumFractionDigits: 2 })
  }
  function formatPercent(v: number): string {
    if (v == null || isNaN(Number(v))) return '-'
    return (Number(v) * 100).toFixed(1) + '%'
  }
</script>

<style lang="scss">
  .mac-kpi {
    display: flex;
    flex-direction: column;
    gap: 4px;
    padding: 14px 18px;
    cursor: pointer;
    background: var(--default-box-color, #fff);
    border: 1px solid var(--default-border, #ebeef5);
    border-radius: var(--radius-md, 8px);
    transition:
      border-color 0.2s,
      box-shadow 0.2s;
  }
  .mac-kpi:hover {
    border-color: var(--art-primary, #5b8def);
    box-shadow: var(--shadow-sm);
  }
  .mac-kpi--active {
    border-color: var(--art-primary, #5b8def);
    background: var(--art-primary-10, rgba(91, 141, 239, 0.06));
  }
  .mac-kpi--up {
    border-left: 3px solid var(--art-success, #22c55e);
  }
  .mac-kpi--down {
    border-left: 3px solid var(--art-error, #ef4444);
  }
  .mac-kpi--flat {
    border-left: 3px solid var(--default-border, #ebeef5);
  }

  .mac-kpi__label {
    display: flex;
    align-items: center;
    gap: 4px;
    font-size: 12px;
    color: var(--text-muted, #909399);
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
  }
  .mac-kpi__hint {
    display: inline-flex;
    align-items: center;
    justify-content: center;
    width: 14px;
    height: 14px;
    font-size: 10px;
    font-style: normal;
    color: var(--text-muted, #909399);
    background: var(--bg-secondary, #f5f7fa);
    border-radius: 50%;
    cursor: help;
  }
  .mac-kpi__row {
    display: flex;
    align-items: baseline;
    gap: 4px;
  }
  .mac-kpi__value {
    font-size: 22px;
    font-weight: 700;
    color: var(--text-primary, #303133);
    font-variant-numeric: tabular-nums;
    line-height: 1.2;
  }
  .mac-kpi__unit {
    font-size: 12px;
    color: var(--text-muted, #909399);
  }
  .mac-kpi__yoy {
    display: flex;
    align-items: center;
    gap: 6px;
    font-size: 12px;
  }
  .mac-kpi__yoy--up {
    color: var(--art-success, #22c55e);
    font-weight: 500;
  }
  .mac-kpi__yoy--down {
    color: var(--art-error, #ef4444);
    font-weight: 500;
  }
  .mac-kpi__yoy--flat {
    color: var(--text-muted, #909399);
  }
  .mac-kpi__yoy-label {
    color: var(--text-muted, #909399);
    font-size: 11px;
  }
</style>
