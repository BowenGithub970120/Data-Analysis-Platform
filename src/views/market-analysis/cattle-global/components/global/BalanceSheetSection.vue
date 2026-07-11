<template>
  <ChainSection
    chain="balance-sheet"
    :title="title"
    :icon="countryIcon"
    :open="open"
    @update:open="onToggle"
  >
    <!-- 加载态 -->
    <div v-if="loading" class="bs-loading">
      <span class="cgv2-spinner" /> 正在加载 {{ data?.country?.name ?? '国家' }} 供需平衡表…
    </div>

    <!-- 已配置但无数据 -->
    <div v-else-if="hasNoData" class="bs-warn">
      <strong>DB 暂无该国 PS&D 数据</strong>
      <p class="bs-hint">
        请到
        <a href="/system/crawler-console" target="_blank" rel="noreferrer"
          >/system/crawler-console</a
        >
        菜单的 Cattle Global → USDA PS&D 卡片手动触发拉取。
      </p>
    </div>

    <!-- 4 段 deep dive:产量 / 贸易 / 消费 / 库存 + 派生 + yoy -->
    <template v-else>
      <!-- 段 1: 产量 (Production) -->
      <ChartTableCard
        title="段 1 · 牛肉产量 (Production)"
        :meta="{ frequency: '年度', source: 'USDA FAS PS&D', unit: '千吨 (CWE)' }"
        :option="segmentOptions.production"
        height="240px"
      />

      <!-- 段 2: 贸易流向 (Imports + Exports) -->
      <ChartTableCard
        title="段 2 · 贸易流向 (Imports & Exports)"
        :meta="{ frequency: '年度', source: 'USDA FAS PS&D', unit: '千吨 (CWE)' }"
        :option="segmentOptions.trade"
        height="240px"
      />

      <!-- 段 3: 国内消费 (Domestic Consumption) -->
      <ChartTableCard
        title="段 3 · 国内消费 (Domestic Consumption)"
        :meta="{ frequency: '年度', source: 'USDA FAS PS&D', unit: '千吨 (CWE)' }"
        :option="segmentOptions.consumption"
        height="240px"
      />

      <!-- 段 4: 期末库存 (Ending Stocks) -->
      <ChartTableCard
        title="段 4 · 期末库存 (Ending Stocks)"
        :meta="{ frequency: '年度', source: 'USDA FAS PS&D', unit: '千吨 (CWE)' }"
        :option="segmentOptions.stocks"
        height="240px"
      />

      <!-- 派生指标 + yoy 同比 + 恒等式校验 -->
      <div class="bs-derived">
        <h4 class="bs-derived__title">派生指标 + YoY 同比 + 恒等式校验</h4>
        <div class="bs-derived__table-wrap">
          <table class="bs-derived__table">
            <thead>
              <tr>
                <th>年份</th>
                <th>自给率(%)</th>
                <th>进口依存(%)</th>
                <th>出口占比(%)</th>
                <th>库存消费比(%)</th>
                <th>产量 yoy%</th>
                <th>进口 yoy%</th>
                <th>消费 yoy%</th>
                <th>期末库存 yoy%</th>
                <th>恒等式</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="row in derivedRows" :key="row.ind.year">
                <td class="bs-derived__year">{{ row.ind.year }}</td>
                <td>{{ row.ind.self_sufficiency.toFixed(1) }}</td>
                <td>{{ row.ind.import_dependency.toFixed(1) }}</td>
                <td>{{ row.ind.export_ratio.toFixed(1) }}</td>
                <td>{{ row.ind.stock_to_consumption.toFixed(1) }}</td>
                <td :class="yoyClass(row.yoy.production_yoy)">{{
                  formatYoy(row.yoy.production_yoy)
                }}</td>
                <td :class="yoyClass(row.yoy.imports_yoy)">{{ formatYoy(row.yoy.imports_yoy) }}</td>
                <td :class="yoyClass(row.yoy.domestic_consumption_yoy)">
                  {{ formatYoy(row.yoy.domestic_consumption_yoy) }}
                </td>
                <td :class="yoyClass(row.yoy.ending_stocks_yoy)">
                  {{ formatYoy(row.yoy.ending_stocks_yoy) }}
                </td>
                <td>
                  <span v-if="row.val.valid" class="bs-derived__valid">✓</span>
                  <span
                    v-else
                    class="bs-derived__invalid"
                    :title="`supply_diff=${row.val.supply_diff} demand_diff=${row.val.demand_diff} stock_diff=${row.val.stock_diff}`"
                    >✗</span
                  >
                </td>
              </tr>
            </tbody>
          </table>
        </div>
        <p class="bs-derived__legend">
          数据来源:USDA FAS PS&D(5 指标直接拉取,期初库存由上一年期末库存滚动推算)
        </p>
      </div>
    </template>
  </ChainSection>
</template>

<script setup lang="ts">
  /**
   * BalanceSheetSection
   * ==================
   * 单国供需平衡表 deep dive 视图(2026-07-11 重构)
   *
   * 4 段 + 派生 + YoY + 校验 全部从 raw 数据实时计算:
   *   - 段 1 牛肉产量      (PS&D Production)
   *   - 段 2 贸易流向      (PS&D Imports + Exports)
   *   - 段 3 国内消费      (PS&D Domestic Consumption)
   *   - 段 4 期末库存      (PS&D Ending Stocks)
   *   - 派生指标           (自给率/进口依存/出口占比/库存消费比) — 前端实时算
   *   - YoY 同比           (8 关键字段) — 前端实时算
   *   - 恒等式校验         (总供给/总需求/期末库存) — 前端实时算
   *
   * 后端只存原始数据(SQLite 独立库 global_psd.db)。
   * 派生计算工具: balance-sheet-calculator.ts
   *
   * 中国不在本组件范围(走 ChinaBeefSection 4 段公式表)。
   */
  import { computed } from 'vue'
  import type { BeefBalanceRecord, CountryBalanceSheet } from '@/types/cattle-global'
  import {
    calcIndicators,
    calcYoy,
    validateBalance,
    yoyColor
  } from '@/utils/cattle-global/balance-sheet-calculator'
  import { buildMultiLineChart } from '@/utils/cattle-global/echarts-builder'
  import ChartTableCard from '../../../_shared/ChartTableCard.vue'
  import ChainSection from '../charts/ChainSection.vue'

  interface Props {
    data: CountryBalanceSheet | null
    loading: boolean
    open: boolean
    countryIcon?: string
    title: string
  }

  const props = withDefaults(defineProps<Props>(), {
    countryIcon: '🌍'
  })

  const emit = defineEmits<{
    'update:open': [v: boolean]
  }>()

  /** DB 无数据(beef 为空) */
  const hasNoData = computed(() => props.data != null && props.data.beef.length === 0)

  /** 按年升序(后端返回的 beef 已是升序,这里保险起见排一次) */
  const sortedBeef = computed<BeefBalanceRecord[]>(() => {
    if (!props.data) return []
    return [...props.data.beef].sort((a, b) => a.year - b.year)
  })

  /** 升序年份 */
  const years = computed(() => sortedBeef.value.map((r) => r.year))

  function valByMetric(metric: keyof BeefBalanceRecord): (number | null)[] {
    return sortedBeef.value.map((rec) => {
      const v = rec[metric]
      return typeof v === 'number' ? v : null
    })
  }

  /** 把年份数字 → 字符串(适配 PricePoint.date: string 类型) */
  function yearPoint(y: number, v: number | null): { date: string; value: number } {
    return { date: String(y), value: v ?? 0 }
  }

  /** 4 段图表 option */
  const segmentOptions = computed(() => ({
    production: buildMultiLineChart(
      [
        {
          name: '产量',
          data: years.value.map((y, i) => yearPoint(y, valByMetric('production')[i])),
          unit: '千吨 (CWE)',
          source: 'USDA FAS PS&D',
          frequency: '年度'
        }
      ],
      '牛肉产量 (Production)',
      { frequency: '年度', source: 'USDA FAS PS&D', unit: '千吨 (CWE)' }
    ),
    trade: buildMultiLineChart(
      [
        {
          name: '进口',
          data: years.value.map((y, i) => yearPoint(y, valByMetric('imports')[i])),
          unit: '千吨 (CWE)',
          source: 'USDA FAS PS&D',
          frequency: '年度'
        },
        {
          name: '出口',
          data: years.value.map((y, i) => yearPoint(y, valByMetric('exports')[i])),
          unit: '千吨 (CWE)',
          source: 'USDA FAS PS&D',
          frequency: '年度'
        }
      ],
      '进出口 (Imports & Exports)',
      { frequency: '年度', source: 'USDA FAS PS&D', unit: '千吨 (CWE)' }
    ),
    consumption: buildMultiLineChart(
      [
        {
          name: '国内消费',
          data: years.value.map((y, i) => yearPoint(y, valByMetric('domestic_consumption')[i])),
          unit: '千吨 (CWE)',
          source: 'USDA FAS PS&D',
          frequency: '年度'
        }
      ],
      '国内消费 (Domestic Consumption)',
      { frequency: '年度', source: 'USDA FAS PS&D', unit: '千吨 (CWE)' }
    ),
    stocks: buildMultiLineChart(
      [
        {
          name: '期末库存',
          data: years.value.map((y, i) => yearPoint(y, valByMetric('ending_stocks')[i])),
          unit: '千吨 (CWE)',
          source: 'USDA FAS PS&D',
          frequency: '年度'
        },
        {
          name: '期初库存',
          data: years.value.map((y, i) => yearPoint(y, valByMetric('beginning_stocks')[i])),
          unit: '千吨 (CWE)',
          source: 'USDA FAS PS&D (滚动推算)',
          frequency: '年度'
        }
      ],
      '期初/期末库存 (Stocks)',
      { frequency: '年度', source: 'USDA FAS PS&D', unit: '千吨 (CWE)' }
    )
  }))

  /** 派生指标(升序) */
  const indicators = computed(() => calcIndicators(sortedBeef.value))

  /** YoY 同比(升序) */
  const yoyList = computed(() => calcYoy(sortedBeef.value))

  /** 恒等式校验(升序) */
  const validationList = computed(() => {
    if (!props.data) return []
    return validateBalance(props.data.country.code, sortedBeef.value)
  })

  /** 派生 + yoy + 校验合并表(每行 1 年,按年降序展示) */
  const derivedRows = computed(() => {
    const zipped = indicators.value.map((ind, i) => ({
      ind,
      yoy: yoyList.value[i],
      val: validationList.value[i]
    }))
    return zipped.reverse()
  })

  function formatYoy(v: number | null | undefined): string {
    if (v == null) return '—'
    const sign = v > 0 ? '+' : ''
    return `${sign}${v.toFixed(1)}`
  }

  function yoyClass(v: number | null | undefined): string {
    if (v == null) return 'bs-derived__yoy--na'
    const color = yoyColor(v)
    return `bs-derived__yoy--${color}`
  }

  function onToggle() {
    emit('update:open', !props.open)
  }
</script>

<style scoped lang="scss">
  .bs-loading,
  .bs-warn {
    padding: 24px 32px;
    font-size: 13px;
    color: #94a3b8;
    text-align: center;

    strong {
      display: block;
      margin-bottom: 8px;
      font-size: 14px;
      color: #f59e0b;
    }
  }

  .bs-hint {
    max-width: 560px;
    margin: 8px auto 0;
    line-height: 1.6;
    color: #64748b;

    a {
      color: #5b8def;
      text-decoration: underline;
    }

    code {
      padding: 1px 6px;
      font-family: 'JetBrains Mono', monospace;
      font-size: 12px;
      color: #1e293b;
      background: #f1f5f9;
      border-radius: 4px;
    }
  }

  .bs-derived {
    padding: 16px 24px 24px;

    &__title {
      margin: 0 0 12px;
      font-size: 13px;
      font-weight: 600;
      color: #1e293b;
    }

    &__table-wrap {
      overflow-x: auto;
    }

    &__table {
      width: 100%;
      font-family: 'JetBrains Mono', monospace;
      font-size: 12px;
      border-collapse: collapse;

      th,
      td {
        padding: 8px 10px;
        text-align: right;
        border-bottom: 1px solid #e2e8f0;
      }

      th {
        font-weight: 600;
        color: #475569;
        text-align: right;
        background: #f8fafc;
      }

      th:first-child,
      td:first-child {
        text-align: center;
      }

      th:last-child,
      td:last-child {
        text-align: center;
      }
    }

    &__year {
      font-weight: 600;
      color: #1e293b;
    }

    &__yoy--up {
      color: #16a34a;
    }

    &__yoy--down {
      color: #dc2626;
    }

    &__yoy--flat {
      color: #64748b;
    }

    &__yoy--na {
      color: #cbd5e1;
    }

    &__valid {
      font-weight: 700;
      color: #16a34a;
    }

    &__invalid {
      font-weight: 700;
      color: #dc2626;
      cursor: help;
    }

    &__legend {
      margin: 8px 0 0;
      font-size: 11px;
      line-height: 1.5;
      color: #94a3b8;
    }
  }

  .cgv2-spinner {
    display: inline-block;
    width: 14px;
    height: 14px;
    margin-right: 8px;
    vertical-align: middle;
    border: 2px solid #e2e8f0;
    border-top-color: #5b8def;
    border-radius: 50%;
    animation: cgv2-spin 0.8s linear infinite;
  }

  @keyframes cgv2-spin {
    to {
      transform: rotate(360deg);
    }
  }
</style>
