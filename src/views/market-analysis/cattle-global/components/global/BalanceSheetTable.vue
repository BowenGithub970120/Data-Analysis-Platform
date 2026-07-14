<template>
  <div class="bs-table-wrap">
    <table class="bs-table">
      <thead>
        <tr>
          <th class="bs-table__row-header">指标</th>
          <th
            v-for="year in years"
            :key="year"
            :class="{ 'bs-table__th--forecast': isForecastYear(year) }"
          >
            {{ year }}{{ isForecastYear(year) ? 'E' : '' }}
          </th>
          <th class="bs-table__sparkline-col">趋势</th>
        </tr>
      </thead>
      <tbody>
        <template v-for="(row, idx) in tableRows" :key="idx">
          <!-- 分隔行 -->
          <tr v-if="row.isSeparator" class="bs-table__separator">
            <td :colspan="years.length + 2">
              <hr />
            </td>
          </tr>
          <!-- 数据行（含 YoY 行） -->
          <tr
            v-else
            :class="{
              'bs-table__yoy': row.isYoy,
              'bs-table__validation': row.isValidation,
              'bs-table__row--section': row.isSectionHeader
            }"
          >
            <td
              class="bs-table__row-header"
              :class="{ 'bs-table__row-header--indent': row.indent }"
            >
              {{ row.label }}
            </td>
            <td
              v-for="year in years"
              :key="year"
              :class="{
                'bs-table__cell--forecast': isForecastYear(year),
                'bs-yoy--up': row.isYoy && isYoyUp(row.data[year]),
                'bs-yoy--down': row.isYoy && isYoyDown(row.data[year]),
                'bs-yoy--flat': row.isYoy && isYoyFlat(row.data[year]),
                'bs-validation--pass': row.isValidation && row.data[year] === '✓',
                'bs-validation--fail': row.isValidation && row.data[year] === '✗'
              }"
            >
              {{ formatCell(row.data[year], row.isPercent, row.isYoy) }}
            </td>
            <td class="bs-table__sparkline-col">
              <SparklineBar
                v-if="row.hasSparkline && !row.isYoy"
                :data="row.sparklineData ?? []"
                @click="
                  $emit('openSparklineModal', row.label, row.sparklineData ?? [], row.isPercent)
                "
              />
            </td>
          </tr>
        </template>
      </tbody>
    </table>
    <!-- 数据来源说明 -->
    <p class="bs-table__legend">
      数据来源: USDA FAS PS&D | 单位: {{ activeCommodity === 'beef' ? '千吨 (CWE)' : '千头' }} |
      预测年份带 E 标记 | 恒等式: production + beginning_stocks + imports = domestic_consumption +
      exports + ending_stocks
    </p>
  </div>
</template>

<script setup lang="ts">
  /**
   * BalanceSheetTable
   * =================
   * 供需平衡表大表组件：行=指标，列=年份（升序）。
   *
   * 从 BalanceSheetSection 中拆分出来，封装表格渲染、格式化、YoY 颜色等。
   * 数据由父组件通过 useBalanceSheetData composable 计算后传入。
   */
  import SparklineBar from './SparklineBar.vue'
  import type { TableRow, CommodityTab } from './useBalanceSheetData'
  import { formatCell, isYoyUp, isYoyDown, isYoyFlat } from './useBalanceSheetData'

  // ━━━ Props ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

  interface Props {
    /** 表格行数据 */
    tableRows: TableRow[]
    /** 年份列表（升序） */
    years: number[]
    /** 当前激活的商品 Tab */
    activeCommodity: CommodityTab
  }

  defineProps<Props>()

  // ━━━ Emits ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

  defineEmits<{
    openSparklineModal: [label: string, data: number[], isPercent: boolean]
  }>()

  // ━━━ 预测年判断 ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

  function isForecastYear(year: number): boolean {
    const currentYear = new Date().getFullYear()
    return year >= currentYear
  }
</script>

<style scoped lang="scss">
  // ━━━ 大表容器 ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

  .bs-table-wrap {
    padding: 16px;
    overflow-x: auto;
  }

  .bs-table {
    width: 100%;
    font-size: 12px;
    font-variant-numeric: tabular-nums;
    border-collapse: collapse;

    th,
    td {
      padding: 6px 10px;
      border-bottom: 1px solid var(--default-border, #e2e8ee);
    }

    th {
      position: sticky;
      top: 0;
      z-index: 1;
      font-weight: 600;
      color: var(--regular-text, var(--text-primary));
      text-align: right;
      white-space: nowrap;
      background: var(--bg-secondary, #f5f7fa);
    }

    td {
      text-align: right;
      white-space: nowrap;
    }
  }

  // ━━━ 行表头 ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

  .bs-table__row-header {
    position: sticky;
    left: 0;
    z-index: 1;
    min-width: 120px;
    font-weight: 600;
    color: var(--regular-text, var(--text-primary));
    text-align: left !important;
    background: var(--default-box-color, #fff);

    &--indent {
      padding-left: 22px;
      font-size: 11px;
      font-weight: 400;
      color: var(--text-secondary, #64748b);
    }
  }

  // ━━━ 预测年 ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

  .bs-table__th--forecast {
    font-style: italic;
    color: var(--text-muted, #64748b);
  }

  .bs-table__cell--forecast {
    font-style: italic;
    color: var(--text-muted, #64748b);
  }

  // ━━━ 分隔行 ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

  .bs-table__separator {
    td {
      padding: 0;
      border-bottom: 2px solid var(--default-border, #e2e8ee);

      hr {
        margin: 0;
        border: none;
      }
    }
  }

  // ━━━ 校验行 ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

  .bs-table__validation {
    td {
      font-size: 11px;
      color: var(--text-muted, #94a3b8);
    }
  }

  .bs-validation--pass {
    font-weight: 700;
    color: #16a34a !important;
  }

  .bs-validation--fail {
    font-weight: 700;
    color: #dc2626 !important;
  }

  // ━━━ 迷你图列 ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

  .bs-table__sparkline-col {
    width: 80px;
    text-align: center !important;
  }

  // ━━━ YoY 行 ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

  .bs-table__yoy {
    td {
      font-size: 11px;
      color: var(--text-secondary, #64748b);
    }

    .bs-table__row-header {
      padding-left: 2em;
    }
  }

  .bs-yoy--up {
    color: #16a34a !important;
  }

  .bs-yoy--down {
    color: #dc2626 !important;
  }

  .bs-yoy--flat {
    color: var(--text-muted, #64748b) !important;
  }

  // ━━━ 图例 ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

  .bs-table__legend {
    margin: 8px 0 0;
    font-size: 11px;
    line-height: 1.5;
    color: var(--text-muted, #94a3b8);
  }

  // ━━━ 暗色模式适配 ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

  .dark {
    .bs-table {
      th {
        color: var(--regular-text, var(--text-primary));
        background: var(--bg-secondary, #1e293b);
        border-bottom-color: var(--default-border, #334155);
      }

      td {
        border-bottom-color: var(--default-border, #334155);
      }
    }

    .bs-table__row-header {
      color: var(--regular-text, var(--text-primary));
      background: var(--default-box-color, #0f172a);

      &--indent {
        color: var(--text-secondary, #94a3b8);
      }
    }

    .bs-table__separator td {
      border-bottom-color: var(--default-border, #475569);
    }

    .bs-table__th--forecast,
    .bs-table__cell--forecast {
      color: var(--text-muted, #64748b);
    }

    .bs-yoy--flat {
      color: var(--text-muted, #94a3b8) !important;
    }
  }

  // ━━━ 响应式 ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

  @media (width <= 767.98px) {
    .bs-table-wrap {
      padding: 8px;
    }

    .bs-table {
      font-size: 11px;

      th,
      td {
        padding: 4px 6px;
      }
    }

    .bs-table__row-header {
      min-width: 90px;
    }

    .bs-table__sparkline-col {
      width: 60px;
    }

    .bs-table__legend {
      font-size: 10px;
    }
  }
</style>
