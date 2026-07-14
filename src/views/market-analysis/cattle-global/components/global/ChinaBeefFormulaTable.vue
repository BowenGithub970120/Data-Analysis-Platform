<!--
  ChinaBeefFormulaTable — 中国牛肉供需平衡表 4 段公式数据表

  Props:
    - years: 展示年份列表
    - rows: ChinaTableRow 数组
    - isForecastYear: 年份是否为预测年份的函数

  Emits:
    - sparklineClick(label, data, isPercent): 点击 Sparkline 时触发
-->
<template>
  <div class="china-beef-formula-table__scroll">
    <table class="china-beef-formula-table">
      <thead>
        <tr>
          <th>指标</th>
          <th v-for="year in years" :key="year">
            {{ year }}{{ isForecastYear(year) ? 'E' : '' }}
          </th>
          <th class="china-beef-formula-table__sparkline-col">趋势</th>
        </tr>
      </thead>
      <tbody>
        <tr v-for="(row, idx) in rows" :key="`${row.label}-${idx}`">
          <td class="china-beef-formula-table__label">
            <span
              class="indicator-dot"
              :class="row.isCalculated ? 'calculated' : 'input'"
            ></span>
            <span
              :title="row.isCalculated ? row.formula : ''"
              :class="{ 'sub-metric': row.isPercent }"
            >{{ row.label }}</span
            >
          </td>
          <td
            v-for="year in years"
            :key="year"
            :class="{ 'percent-cell': row.isPercent }"
          >
            {{ formatValue(row.data?.[year], row.isPercent) }}
          </td>
          <td class="china-beef-formula-table__sparkline-col">
            <SparklineBar
              :data="getRowSparkline(row)"
              @click="$emit('sparklineClick', row.label, getRowSparkline(row), row.isPercent)"
            />
          </td>
        </tr>
      </tbody>
    </table>
  </div>
</template>

<script setup lang="ts">
  /**
   * ChinaBeefFormulaTable — 4 段公式表子组件
   *
   * 职责单一：渲染可横向滚动的公式数据表，每行带指标名称、年份数值和迷你图。
   * 不管理任何业务状态，所有数据通过 props 传入。
   */
  defineOptions({ name: 'ChinaBeefFormulaTable' })

  import SparklineBar from './SparklineBar.vue'
  import type { ChinaTableRow } from '@/types/cattle-global'
  import { formatValue } from './useChinaBeefData'

  const props = defineProps<{
    years: string[]
    rows: ChinaTableRow[]
    isForecastYear: (year: string) => boolean
  }>()

  defineEmits<{
    sparklineClick: [label: string, data: number[], isPercent: boolean]
  }>()

  /** 获取单行的迷你图数据（按 props.years 顺序取值） */
  function getRowSparkline(row: ChinaTableRow): number[] {
    const data = row?.data ?? {}
    return props.years.map((y) => {
      const v = data[y]
      return typeof v === 'number' ? v : 0
    })
  }
</script>

<style scoped lang="scss">
  .china-beef-formula-table__scroll {
    overflow-x: auto;
  }

  .china-beef-formula-table {
    width: 100%;
    font-size: 12px;
    border-collapse: collapse;
  }

  .china-beef-formula-table th,
  .china-beef-formula-table td {
    padding: 6px 10px;
    border-bottom: 1px solid var(--default-border);
  }

  .china-beef-formula-table th {
    font-weight: 600;
    color: var(--regular-text);
    text-align: right;
    white-space: nowrap;
    background: var(--bg-secondary, #f5f7fa);
  }

  .china-beef-formula-table th:first-child {
    min-width: 280px;
    text-align: left;
  }

  .china-beef-formula-table__sparkline-col {
    width: 88px;
    min-width: 88px;
    text-align: center;
    vertical-align: middle;
  }

  .china-beef-formula-table td {
    font-variant-numeric: tabular-nums;
    text-align: right;
    white-space: nowrap;
  }

  .china-beef-formula-table__label {
    display: flex;
    flex-direction: column;
    gap: 2px;
    text-align: left !important;
  }

  .sub-metric {
    padding-left: 2em;
  }

  .indicator-dot {
    display: inline-block;
    width: 6px;
    height: 6px;
    margin-right: 4px;
    vertical-align: middle;
    border-radius: 50%;

    &.calculated {
      background: var(--art-primary, #5b8def);
    }

    &.input {
      background: var(--text-muted, #999);
    }
  }

  .formula-cell {
    display: none;
    margin: 2px 0 0 14px;
    font-family: ui-monospace, SFMono-Regular, monospace;
    font-size: 10px;
    color: var(--text-muted);
  }

  .percent-cell {
    color: var(--art-warning, #f59e0b);
  }
</style>
