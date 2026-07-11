<!--
  GlobalSupplyDemandSection — 全球 7 国供需平衡总表（骨架版）

  上方 1 个大型表格：年份(列) × 国家×指标(行)
  数据源：data.balance.data[countryCode][metricCode][year]
  当前为骨架版本：USDA PS&D 适配器待接入（user 待提供公式）。
-->
<template>
  <ChainSection
    chain="balance"
    title="全球 7 国供需平衡表"
    :open="open"
    @update:open="(v) => $emit('update:open', v)"
  >
    <div v-if="hasData" class="cgv2-global-balance-table">
      <table class="balance-table">
        <thead>
          <tr>
            <th>国家 / 指标</th>
            <th v-for="year in years" :key="year">{{ year }}</th>
          </tr>
        </thead>
        <tbody>
          <template v-for="country in countries" :key="country.code">
            <tr
              v-for="metric in metrics"
              :key="`${country.code}-${metric.code}`"
              class="balance-row"
            >
              <td class="balance-label">
                <span
                  class="country-tag"
                  :style="{ background: metric.color + '22', color: metric.color }"
                >
                  {{ country.name }} · {{ metric.name }}
                </span>
              </td>
              <td v-for="year in years" :key="year" class="balance-value">
                {{ formatValue(getCellValue(country.code, metric.code, year), metric.unit) }}
              </td>
            </tr>
          </template>
        </tbody>
      </table>
    </div>
    <EmptyState
      v-else
      title="USDA PS&D 平衡表待接入"
      description="USDA PSD Online API 适配器待实现。表格将在适配器完成后自动填充 7 国×多年×多指标数据。"
    />
  </ChainSection>
</template>

<script setup lang="ts">
  /**
   * GlobalSupplyDemandSection — 7 国供需平衡表（多年×多国×多指标）
   *
   * 设计目标：
   *   - 上方 1 个大表概览所有国家的 5 项核心指标
   *   - 每个单元格按 metric.unit 格式化
   *   - 骨架版本：USDA PS&D 适配器接入后此组件自动填充
   */
  defineOptions({ name: 'GlobalSupplyDemandSection' })

  import { computed } from 'vue'
  import ChainSection from '../charts/ChainSection.vue'
  import EmptyState from '@views/market-analysis/_shared/EmptyState.vue'

  const props = defineProps<{
    data: any
    open: boolean
  }>()

  defineEmits<{ 'update:open': [v: boolean] }>()

  const balance = computed(() => props.data?.balance)
  const years = computed<string[]>(() => balance.value?.years ?? [])
  const countries = computed(() => balance.value?.countries ?? [])
  const metrics = computed(() => balance.value?.metrics ?? [])

  /** 是否存在任何真实数据 */
  const hasData = computed(() => {
    const d = balance.value?.data
    if (!d) return false
    return Object.values(d).some((cm: any) =>
      Object.values(cm ?? {}).some((y: any) => Object.keys(y ?? {}).length > 0)
    )
  })

  function getCellValue(countryCode: string, metricCode: string, year: string): number | null {
    return balance.value?.data?.[countryCode]?.[metricCode]?.[year] ?? null
  }

  function formatValue(v: number | null, unit: string): string {
    if (v == null) return '—'
    return `${v.toLocaleString('en-US', { maximumFractionDigits: 1 })} ${unit}`
  }
</script>

<style scoped lang="scss">
  .cgv2-global-balance-table {
    overflow-x: auto;
  }

  .balance-table {
    width: 100%;
    font-size: 12px;
    border-collapse: collapse;
  }

  .balance-table th {
    padding: 8px;
    font-weight: 600;
    color: var(--regular-text);
    text-align: right;
    white-space: nowrap;
    background: var(--bg-secondary, #f5f7fa);
    border-bottom: 1px solid var(--default-border);
  }

  .balance-table th:first-child {
    text-align: left;
  }

  .balance-row {
    transition: background 0.15s;
  }

  .balance-row:hover {
    background: var(--bg-secondary, #f5f7fa);
  }

  .balance-label {
    padding: 6px 8px;
    text-align: left;
    border-bottom: 1px solid var(--default-border);
  }

  .balance-value {
    padding: 6px 8px;
    font-variant-numeric: tabular-nums;
    color: var(--primary-text);
    text-align: right;
    white-space: nowrap;
    border-bottom: 1px solid var(--default-border);
  }

  .country-tag {
    display: inline-block;
    padding: 2px 8px;
    font-size: 11px;
    font-weight: 500;
    border-radius: 4px;
  }
</style>
