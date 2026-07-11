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

    <!-- 未配置 API key -->
    <div v-else-if="!data?.configured" class="bs-warn">
      <strong>{{ data?.note || 'USDA_FAS_API_KEY 未配置' }}</strong>
      <p class="bs-hint">
        请到
        <a href="https://api.fas.usda.gov/" target="_blank" rel="noreferrer">api.fas.usda.gov</a>
        申请 key 后,在 <code>backend/.env.local</code> 添加
        <code>USDA_FAS_API_KEY=your_key</code> 并重启服务。
      </p>
    </div>

    <!-- 已配置但无数据 -->
    <div v-else-if="hasNoData" class="bs-warn">
      <strong>{{ data.note || '暂无可用 PS&D 数据' }}</strong>
      <p class="bs-hint"> 该国家可能不在 USDA PS&D 数据库中,或数据尚未发布。 </p>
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
              <tr v-for="row in derivedRows" :key="row.year">
                <td class="bs-derived__year">{{ row.year }}</td>
                <td>{{ row.self_sufficiency }}</td>
                <td>{{ row.import_dependency }}</td>
                <td>{{ row.export_ratio }}</td>
                <td>{{ row.stock_to_consumption }}</td>
                <td :class="yoyClass(row.production_yoy)">{{ formatYoy(row.production_yoy) }}</td>
                <td :class="yoyClass(row.imports_yoy)">{{ formatYoy(row.imports_yoy) }}</td>
                <td :class="yoyClass(row.domestic_consumption_yoy)">{{
                  formatYoy(row.domestic_consumption_yoy)
                }}</td>
                <td :class="yoyClass(row.ending_stocks_yoy)">{{
                  formatYoy(row.ending_stocks_yoy)
                }}</td>
                <td>
                  <span v-if="row.valid" class="bs-derived__valid">✓</span>
                  <span
                    v-else
                    class="bs-derived__invalid"
                    :title="`supply_diff=${row.supply_diff} demand_diff=${row.demand_diff} stock_diff=${row.stock_diff}`"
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
   * 单国供需平衡表 deep dive 视图(2026-07-11 新增)
   *
   * 复用 beef_balance_sheet 双层框架,数据全部来自 USDA FAS PS&D:
   *   - 段 1 牛肉产量      (PS&D Production)
   *   - 段 2 贸易流向      (PS&D Imports + Exports)
   *   - 段 3 国内消费      (PS&D Domestic Consumption)
   *   - 段 4 期末库存      (PS&D Ending Stocks)
   *   - 派生指标           (自给率/进口依存/出口占比/库存消费比)
   *   - YoY 同比           (4 关键字段)
   *   - 恒等式校验         (总供给/总需求/期末库存)
   *
   * 中国不在本组件范围(走 ChinaBeefSection 4 段公式表)。
   */
  import { computed } from 'vue'
  import type { BeefBalanceRecord, CountryBalanceSheet } from '@/types/cattle-global'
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

  const hasNoData = computed(
    () => props.data && props.data.configured && props.data.years.length === 0
  )

  const years = computed(() => props.data?.years ?? [])

  function valByMetric(metric: keyof BeefBalanceRecord): (number | null)[] {
    if (!props.data) return []
    return years.value.map((y) => {
      const rec = props.data!.beef.find((r) => String(r.year) === y)
      if (!rec) return null
      const v = rec[metric]
      return typeof v === 'number' ? v : null
    })
  }

  /** 4 段图表 option */
  const segmentOptions = computed(() => ({
    production: buildMultiLineChart(
      [
        {
          name: '产量',
          data: years.value.map((y, i) => ({ date: y, value: valByMetric('production')[i] ?? 0 })),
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
          data: years.value.map((y, i) => ({ date: y, value: valByMetric('imports')[i] ?? 0 })),
          unit: '千吨 (CWE)',
          source: 'USDA FAS PS&D',
          frequency: '年度'
        },
        {
          name: '出口',
          data: years.value.map((y, i) => ({ date: y, value: valByMetric('exports')[i] ?? 0 })),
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
          data: years.value.map((y, i) => ({
            date: y,
            value: valByMetric('domestic_consumption')[i] ?? 0
          })),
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
          data: years.value.map((y, i) => ({
            date: y,
            value: valByMetric('ending_stocks')[i] ?? 0
          })),
          unit: '千吨 (CWE)',
          source: 'USDA FAS PS&D',
          frequency: '年度'
        },
        {
          name: '期初库存',
          data: years.value.map((y, i) => ({
            date: y,
            value: valByMetric('beginning_stocks')[i] ?? 0
          })),
          unit: '千吨 (CWE)',
          source: 'USDA FAS PS&D (滚动推算)',
          frequency: '年度'
        }
      ],
      '期初/期末库存 (Stocks)',
      { frequency: '年度', source: 'USDA FAS PS&D', unit: '千吨 (CWE)' }
    )
  }))

  /** 派生 + yoy + 校验合并表(每行 1 年) */
  const derivedRows = computed(() => {
    if (!props.data) return []
    return props.data.years.map((y) => {
      const ind = props.data!.indicators.find((r) => String(r.year) === y)
      const yoy = props.data!.yoy.find((r) => String(r.year) === y)
      const val = props.data!.validation.find((r) => String(r.year) === y)
      return {
        year: y,
        self_sufficiency: ind?.self_sufficiency ?? '—',
        import_dependency: ind?.import_dependency ?? '—',
        export_ratio: ind?.export_ratio ?? '—',
        stock_to_consumption: ind?.stock_to_consumption ?? '—',
        production_yoy: yoy?.production_yoy,
        imports_yoy: yoy?.imports_yoy,
        domestic_consumption_yoy: yoy?.domestic_consumption_yoy,
        ending_stocks_yoy: yoy?.ending_stocks_yoy,
        valid: val?.valid ?? false,
        supply_diff: val?.supply_diff,
        demand_diff: val?.demand_diff,
        stock_diff: val?.stock_diff
      }
    })
  })

  function formatYoy(v: number | null | undefined): string {
    if (v == null) return '—'
    const sign = v > 0 ? '+' : ''
    return `${sign}${v.toFixed(1)}`
  }

  function yoyClass(v: number | null | undefined): string {
    if (v == null) return 'bs-derived__yoy--na'
    if (v > 0.5) return 'bs-derived__yoy--up'
    if (v < -0.5) return 'bs-derived__yoy--down'
    return 'bs-derived__yoy--flat'
  }

  function onToggle() {
    emit('update:open', !props.open)
  }
</script>

<style scoped lang="scss">
  .bs-loading,
  .bs-warn {
    padding: 24px 32px;
    text-align: center;
    color: #94a3b8;
    font-size: 13px;

    strong {
      display: block;
      color: #f59e0b;
      margin-bottom: 8px;
      font-size: 14px;
    }
  }

  .bs-hint {
    margin: 8px auto 0;
    max-width: 560px;
    line-height: 1.6;
    color: #64748b;

    a {
      color: #5b8def;
      text-decoration: underline;
    }

    code {
      background: #f1f5f9;
      padding: 1px 6px;
      border-radius: 4px;
      font-family: 'JetBrains Mono', monospace;
      font-size: 12px;
      color: #1e293b;
    }
  }

  .bs-derived {
    padding: 16px 24px 24px;

    &__title {
      font-size: 13px;
      font-weight: 600;
      color: #1e293b;
      margin: 0 0 12px 0;
    }

    &__table-wrap {
      overflow-x: auto;
    }

    &__table {
      width: 100%;
      border-collapse: collapse;
      font-size: 12px;
      font-family: 'JetBrains Mono', monospace;

      th,
      td {
        padding: 8px 10px;
        text-align: right;
        border-bottom: 1px solid #e2e8f0;
      }

      th {
        background: #f8fafc;
        font-weight: 600;
        color: #475569;
        text-align: right;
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
      color: #16a34a;
      font-weight: 700;
    }

    &__invalid {
      color: #dc2626;
      font-weight: 700;
      cursor: help;
    }

    &__legend {
      margin: 8px 0 0;
      font-size: 11px;
      color: #94a3b8;
      line-height: 1.5;
    }
  }

  .cgv2-spinner {
    display: inline-block;
    width: 14px;
    height: 14px;
    border: 2px solid #e2e8f0;
    border-top-color: #5b8def;
    border-radius: 50%;
    animation: cgv2-spin 0.8s linear infinite;
    vertical-align: middle;
    margin-right: 8px;
  }

  @keyframes cgv2-spin {
    to {
      transform: rotate(360deg);
    }
  }
</style>
