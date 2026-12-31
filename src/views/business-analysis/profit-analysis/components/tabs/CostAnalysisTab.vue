<!-- 成本分析 Tab 组件 -->
<template>
  <div class="cost-analysis">
    <div class="analysis-verdict" :class="hasCost ? 'is-ok' : 'is-warn'">
      <i :class="hasCost ? 'ri-checkbox-circle-line' : 'ri-error-warning-line'"></i>
      <span>
        总成本 <b>¥{{ totalCost }}</b
        >，覆盖 {{ costTotalDays }} 天持有期；吨均成本 <b>¥{{ costPerTon }}</b
        >，公斤均成本 <b>¥{{ costPerKg }}</b>
      </span>
    </div>

    <div class="analysis-grid">
      <AnalysisCard title="成本走势" :sub="rangeLabel">
        <template #actions>
          <div class="unit-switch">
            <button
              v-for="option in unitOptions"
              :key="option.label"
              type="button"
              class="unit-switch__btn"
              :class="{ 'is-active': isOptionActive(option) }"
              @click="selectOption(option)"
            >
              {{ option.label }}
            </button>
          </div>
        </template>
        <div :ref="bindChartRef" class="analysis-chart"></div>
      </AnalysisCard>

      <AnalysisCard title="成本构成" :sub="modeHint">
        <div v-for="item in displayBreakdown" :key="item.name" class="analysis-row">
          <span class="analysis-row__name">
            <i :style="{ backgroundColor: item.color }"></i>
            {{ item.name }}
          </span>
          <span class="analysis-row__bar">
            <span
              class="analysis-row__fill"
              :style="{ width: `${item.percentage}%`, backgroundColor: item.color }"
            ></span>
          </span>
          <span class="analysis-row__value">{{ item.displayValue }}</span>
        </div>

        <div class="analysis-row analysis-row--total">
          <span class="analysis-row__name">总成本</span>
          <span class="analysis-row__bar"></span>
          <span class="analysis-row__value">¥{{ totalCost }}</span>
        </div>

        <div class="analysis-metric">
          <span class="analysis-metric__label">持有天数</span>
          <span class="analysis-metric__value">{{ costTotalDays }} 天</span>
        </div>
        <div class="analysis-metric">
          <span class="analysis-metric__label">吨均成本</span>
          <span class="analysis-metric__value">¥{{ costPerTon }}</span>
        </div>
        <div class="analysis-metric">
          <span class="analysis-metric__label">公斤均成本</span>
          <span class="analysis-metric__value">¥{{ costPerKg }}</span>
        </div>
        <div class="analysis-metric">
          <span class="analysis-metric__label">成本项数</span>
          <span class="analysis-metric__value">{{ displayBreakdown.length }} 项</span>
        </div>

        <p class="analysis-note">
          堆叠面积图按天累计，面积高度即成本金额；右上角可切换「天 / 吨 / 千克」视图。
        </p>
      </AnalysisCard>
    </div>
  </div>
</template>

<script setup lang="ts">
  import { computed } from 'vue'
  import type { CostItem } from '../../composables/sharedChartTypes'
  import AnalysisCard from '../analysis/AnalysisCard.vue'

  const chartMode = defineModel<'total' | 'perTon' | 'percentage'>('chartMode', {
    required: true
  })
  const weightUnit = defineModel<'ton' | 'kg'>('weightUnit', {
    required: true
  })
  const chartRef = defineModel<HTMLElement | undefined>('chartRef')

  const _props = defineProps<{
    costStartDate: string
    costEndDate: string
    costTotalDays: number
    totalCost: string
    costPerTon: string
    costPerKg: string
    displayBreakdown: CostItem[]
  }>()

  /** 视图单位：沿用原有 chartMode / weightUnit 两个双向绑定 */
  interface UnitOption {
    label: string
    mode: 'total' | 'perTon'
    unit: 'ton' | 'kg'
  }

  const unitOptions: UnitOption[] = [
    { label: '天', mode: 'total', unit: 'ton' },
    { label: '吨', mode: 'perTon', unit: 'ton' },
    { label: '千克', mode: 'perTon', unit: 'kg' }
  ]

  const isOptionActive = (option: UnitOption): boolean => {
    if (option.mode === 'total') return chartMode.value === 'total'
    return chartMode.value === 'perTon' && weightUnit.value === option.unit
  }

  const selectOption = (option: UnitOption): void => {
    chartMode.value = option.mode
    if (option.mode === 'perTon') {
      weightUnit.value = option.unit
    }
  }

  const hasCost = computed(() => Number.parseFloat(_props.totalCost || '0') > 0)

  const rangeLabel = computed(() => {
    const start = _props.costStartDate || '-'
    const end = _props.costEndDate || '-'
    return `${start} – ${end}`
  })

  const modeHint = computed(() => {
    if (chartMode.value === 'percentage') return '单位：%'
    if (chartMode.value === 'perTon') {
      return `单位：元/${weightUnit.value === 'kg' ? '公斤' : '吨'}`
    }
    return '单位：元'
  })

  /** 将 DOM 元素绑定到 chartRef（通过 defineModel 双向绑定） */
  // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
  const bindChartRef = (el: any): void => {
    if (el) {
      chartRef.value = el as HTMLElement
    }
  }
</script>

<style scoped lang="scss">
  @use '../../styles/analysis.scss' as *;

  // 单位切换：三档分段控件，收敛到图表卡右上角
  .unit-switch {
    display: inline-flex;
    gap: 2px;
    padding: 2px;
    background: color-mix(in oklch, var(--art-gray-400) 14%, transparent);
    border: 1px solid var(--default-border);
    border-radius: 6px;
  }

  .unit-switch__btn {
    height: 22px;
    padding: 0 10px;
    font-family: inherit;
    font-size: 11.5px;
    color: var(--art-gray-500);
    cursor: pointer;
    background: transparent;
    border: 0;
    border-radius: 4px;

    &.is-active {
      color: var(--art-gray-900);
      background: var(--default-box-color);
    }
  }
</style>
