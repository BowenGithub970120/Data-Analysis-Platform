<template>
  <ChainSection
    chain="balance"
    :title="`${data?.country?.name ?? '国家'} — USDA PS&D 5 指标 deep dive`"
    :icon="countryIcon"
    :open="open"
    @update:open="onToggle"
  >
    <!-- 加载态 -->
    <div v-if="loading" class="country-balance__loading">
      <span class="cgv2-spinner" /> 正在加载 {{ data?.country?.name ?? '国家' }} PS&D 数据…
    </div>

    <!-- 未配置 API key -->
    <div v-else-if="!data?.configured" class="country-balance__warn">
      <strong>{{ data?.note || 'USDA_FAS_API_KEY 未配置' }}</strong>
      <p class="country-balance__hint">
        请到
        <a href="https://api.fas.usda.gov/" target="_blank" rel="noreferrer">api.fas.usda.gov</a>
        申请 key 后,在 <code>backend/.env.local</code> 添加
        <code>USDA_FAS_API_KEY=your_key</code> 并重启服务。
      </p>
    </div>

    <!-- 已配置但无数据 -->
    <div v-else-if="hasNoData" class="country-balance__warn">
      <strong>{{ data.note || '暂无可用 PS&D 数据' }}</strong>
      <p class="country-balance__hint"> 该国家可能不在 USDA PS&D 数据库中,或数据尚未发布。 </p>
    </div>

    <!-- 5 指标 KPI 卡片 + 4 段 deep dive -->
    <template v-else>
      <div class="country-balance__kpi-row">
        <div
          v-for="metric in metrics"
          :key="metric.code"
          class="country-balance__kpi"
          :style="{ borderLeftColor: metric.color }"
        >
          <div class="country-balance__kpi-name" :style="{ color: metric.color }">
            {{ metric.name }}
          </div>
          <div class="country-balance__kpi-value">
            {{ formatValue(latestValue(metric.code)) }}
          </div>
          <div class="country-balance__kpi-unit">{{ metric.unit }}</div>
        </div>
      </div>

      <ChartTableCard
        v-for="segment in segments"
        :key="segment.key"
        :title="`段 ${segment.num} · ${segment.title}`"
        :meta="{ frequency: '年度', source: 'USDA FAS PS&D', unit: segment.unit }"
        :option="segment.option"
        height="280px"
      />
    </template>
  </ChainSection>
</template>

<script setup lang="ts">
  /**
   * CountryBalanceSection
   * ====================
   * 单国 4 段 deep dive 视图,数据来自 USDA FAS PS&D 5 指标。
   *
   * 4 段映射(与"中国 4 段公式表"统一结构,口径略不同):
   *   段 1 牛肉产量      → PS&D Production
   *   段 2 贸易流向      → PS&D Imports + Exports
   *   段 3 国内消费      → PS&D Domestic Consumption
   *   段 4 期末库存      → PS&D Ending Stocks
   *
   * 中国不在本组件范围(走 ChinaBeefSection 4 段公式表)。
   *
   * 数据契约: 由父级 GlobalDashboard 通过 aggregateGlobalData 聚合 7 国后传入 data prop。
   * 优雅降级: 无 USDA_FAS_API_KEY → 显示配置引导;有 key 但空数据 → 显示空态。
   */
  import { computed } from 'vue'
  import type { CountryBalanceData, GlobalMetricCode } from '@/types/cattle-global'
  import { buildMultiLineChart } from '@/utils/cattle-global/echarts-builder'
  import ChartTableCard from '../../../_shared/ChartTableCard.vue'
  import ChainSection from '../charts/ChainSection.vue'

  interface Props {
    /** 单国多年×5 指标数据(由 GlobalDashboard 聚合后传入) */
    data: CountryBalanceData | null
    /** 加载态(由父级统一控制) */
    loading: boolean
    /** 折叠态 */
    open: boolean
    /** 国家图标 emoji */
    countryIcon?: string
  }

  const props = withDefaults(defineProps<Props>(), {
    countryIcon: '🌍'
  })

  const emit = defineEmits<{
    'update:open': [v: boolean]
  }>()

  const metrics = computed(() => props.data?.metrics ?? [])

  const hasNoData = computed(
    () => props.data && props.data.configured && props.data.years.length === 0
  )

  const yearList = computed(() => props.data?.years ?? [])
  const dataByMetric = computed(() => props.data?.data ?? null)

  /** 4 段 deep dive,每段对应一个 ChartTableCard */
  const segments = computed(() => {
    if (!dataByMetric.value) return []
    const years = yearList.value
    const get = (code: GlobalMetricCode): (number | null)[] =>
      years.map((y) => dataByMetric.value![code]?.[Number(y)] ?? null)

    return [
      {
        key: 'production',
        num: 1,
        title: '牛肉产量',
        unit: '千吨 (CWE)',
        option: buildMultiLineChart(
          [
            {
              name: '产量',
              data: years.map((y) => ({
                date: y,
                value: get('production')[years.indexOf(y)] ?? 0
              })),
              unit: '千吨 (CWE)',
              source: 'USDA FAS PS&D',
              frequency: '年度'
            }
          ],
          '牛肉产量(Production)',
          { frequency: '年度', source: 'USDA FAS PS&D', unit: '千吨 (CWE)' }
        )
      },
      {
        key: 'trade',
        num: 2,
        title: '贸易流向',
        unit: '千吨 (CWE)',
        option: buildMultiLineChart(
          [
            {
              name: '进口',
              data: years.map((y) => ({
                date: y,
                value: get('imports')[years.indexOf(y)] ?? 0
              })),
              unit: '千吨 (CWE)',
              source: 'USDA FAS PS&D',
              frequency: '年度'
            },
            {
              name: '出口',
              data: years.map((y) => ({
                date: y,
                value: get('exports')[years.indexOf(y)] ?? 0
              })),
              unit: '千吨 (CWE)',
              source: 'USDA FAS PS&D',
              frequency: '年度'
            }
          ],
          '进出口(Imports & Exports)',
          { frequency: '年度', source: 'USDA FAS PS&D', unit: '千吨 (CWE)' }
        )
      },
      {
        key: 'consumption',
        num: 3,
        title: '国内消费',
        unit: '千吨 (CWE)',
        option: buildMultiLineChart(
          [
            {
              name: '国内消费',
              data: years.map((y) => ({
                date: y,
                value: get('domesticConsumption')[years.indexOf(y)] ?? 0
              })),
              unit: '千吨 (CWE)',
              source: 'USDA FAS PS&D',
              frequency: '年度'
            }
          ],
          '国内消费(Domestic Consumption)',
          { frequency: '年度', source: 'USDA FAS PS&D', unit: '千吨 (CWE)' }
        )
      },
      {
        key: 'stocks',
        num: 4,
        title: '期末库存',
        unit: '千吨 (CWE)',
        option: buildMultiLineChart(
          [
            {
              name: '期末库存',
              data: years.map((y) => ({
                date: y,
                value: get('endingStocks')[years.indexOf(y)] ?? 0
              })),
              unit: '千吨 (CWE)',
              source: 'USDA FAS PS&D',
              frequency: '年度'
            }
          ],
          '期末库存(Ending Stocks)',
          { frequency: '年度', source: 'USDA FAS PS&D', unit: '千吨 (CWE)' }
        )
      }
    ]
  })

  function latestValue(metricCode: GlobalMetricCode): number | null {
    if (!props.data) return null
    const series = props.data.data[metricCode] ?? {}
    const years = Object.keys(series)
      .map(Number)
      .filter((y) => Number.isFinite(y) && series[y] != null)
      .sort((a, b) => b - a)
    if (years.length === 0) return null
    return series[years[0]] ?? null
  }

  function formatValue(v: number | null): string {
    if (v == null) return '—'
    if (Math.abs(v) >= 1000) {
      return `${(v / 1000).toFixed(2)} M`
    }
    return v.toFixed(1)
  }

  function onToggle() {
    emit('update:open', !props.open)
  }
</script>

<style scoped lang="scss">
  .country-balance {
    &__loading,
    &__warn {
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

    &__hint {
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

    &__kpi-row {
      display: grid;
      grid-template-columns: repeat(5, 1fr);
      gap: 12px;
      padding: 16px 24px;
    }

    &__kpi {
      background: #f8fafc;
      border-left: 3px solid #5b8def;
      border-radius: 4px;
      padding: 12px 16px;
      display: flex;
      flex-direction: column;
      gap: 4px;
    }

    &__kpi-name {
      font-size: 12px;
      font-weight: 600;
    }

    &__kpi-value {
      font-size: 22px;
      font-weight: 700;
      color: #1e293b;
      font-family: 'JetBrains Mono', monospace;
    }

    &__kpi-unit {
      font-size: 10px;
      color: #94a3b8;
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
