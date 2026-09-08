<template>
  <div class="usda-market-price-table">
    <!-- 加载态 -->
    <div v-if="loading" class="bs-loading">
      <span class="cgv2-spinner" /> 正在加载 USDA 市场价格…
    </div>

    <!-- 错误态 -->
    <div v-else-if="error" class="bs-error">{{ error }}</div>

    <!-- 无数据态 -->
    <div v-else-if="!hasData" class="bs-empty">暂无 USDA 市场价格数据</div>

    <!-- 大表 -->
    <div v-else class="usda-table-wrapper">
      <div class="usda-source-note">数据来源: USDA AMS LMPRS | 单位: 元/kg</div>
      <div class="usda-table-scroll">
        <table>
          <thead>
            <tr>
              <th class="usda-indicator-col">指标</th>
              <th v-for="year in years" :key="year" class="usda-year-col">
                {{ year }}
              </th>
            </tr>
          </thead>
          <tbody>
            <template v-for="section in sections" :key="section.name">
              <!-- Section Header -->
              <tr class="usda-section-header">
                <td :colspan="years.length + 1">{{ section.name }}</td>
              </tr>
              <!-- Section Rows -->
              <tr v-for="indicator in section.indicators" :key="indicator">
                <td class="usda-indicator-name">{{
                  USDA_INDICATOR_LABELS[indicator] || indicator
                }}</td>
                <td v-for="year in years" :key="year" class="usda-price-cell">
                  {{ formatPrice(getPrice(indicator, year)) }}
                </td>
              </tr>
            </template>
          </tbody>
        </table>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
  import { computed, onMounted, ref } from 'vue'
  import { fetchUSDAMarketPrices, fetchUSDAMarketYears } from '@/api/market/usda-market-price'
  import type { USDAMarketPriceItem } from '@/api/market/usda-market-price'

  // ━━━ Props ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

  interface Props {
    countryId: string
  }

  const props = defineProps<Props>()

  // ━━━ 状态 ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

  const loading = ref(true)
  const error = ref<string | null>(null)
  const years = ref<number[]>([])
  const prices = ref<USDAMarketPriceItem[]>([])

  // ━━━ 数据加载 ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

  onMounted(async () => {
    // 国家码统一为 ISO 大写（'US'），与全局常量契约一致
    if (props.countryId !== 'US') {
      loading.value = false
      return
    }
    try {
      const yearsResp = await fetchUSDAMarketYears()
      // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
      const yearList: number[] = (yearsResp as any).data ?? yearsResp ?? []
      years.value = yearList.sort((a, b) => a - b)

      if (yearList.length > 0) {
        const startYear = yearList[0]
        const endYear = yearList[yearList.length - 1]
        const pricesResp = await fetchUSDAMarketPrices(startYear, endYear)
        const data: USDAMarketPriceItem[] =
          // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
          (pricesResp as any).data?.prices ?? (pricesResp as any).prices ?? []
        prices.value = data
      }
      // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
    } catch (e: any) {
      error.value = e?.message ?? '加载 USDA 市场价格失败'
    } finally {
      loading.value = false
    }
  })

  // ━━━ USDA 指标中英文映射 ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

  const USDA_INDICATOR_LABELS: Record<string, string> = {
    'Slaughter Steers': '屠宰阉牛',
    'Slaughter Heifers': '屠宰母牛',
    'Slaughter Cows': '屠宰奶牛',
    'Choice Cutout': 'Choice 级分割肉',
    'Select Cutout': 'Select 级分割肉',
    'Comprehensive Cutout': '综合分割肉',
    Chuck: '肩肉',
    Round: '后腿肉',
    Loin: '腰肉',
    Rib: '肋排'
  }

  // ━━━ 计算属性 ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

  const hasData = computed(() => prices.value.length > 0)

  const sections = computed(() => [
    {
      name: '活牛价格',
      indicators: ['Slaughter Steers', 'Slaughter Heifers', 'Slaughter Cows']
    },
    {
      name: '箱装牛肉',
      indicators: ['Choice Cutout', 'Select Cutout', 'Comprehensive Cutout']
    },
    {
      name: '分割部位',
      indicators: ['Chuck', 'Round', 'Loin', 'Rib']
    }
  ])

  // 按年份聚合价格（取年均值）
  const priceMap = computed(() => {
    const map: Record<string, Record<number, number>> = {}
    // 按 report_type + year 聚合
    const groups: Record<string, Record<number, { sum: number; count: number }>> = {}
    for (const p of prices.value) {
      const year = new Date(p.report_begin_date).getFullYear()
      if (!groups[p.report_type]) groups[p.report_type] = {}
      if (!groups[p.report_type][year]) groups[p.report_type][year] = { sum: 0, count: 0 }
      groups[p.report_type][year].sum += p.price_yuan_per_kg
      groups[p.report_type][year].count += 1
    }
    for (const [rtype, yearData] of Object.entries(groups)) {
      map[rtype] = {}
      for (const [yr, agg] of Object.entries(yearData)) {
        map[rtype][Number(yr)] = agg.sum / agg.count
      }
    }
    return map
  })

  // ━━━ 方法 ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

  function getPrice(indicator: string, year: number): number | null {
    return priceMap.value[indicator]?.[year] ?? null
  }

  function formatPrice(val: number | null): string {
    if (val === null || val === undefined) return '—'
    return val.toFixed(2)
  }
</script>

<style scoped>
  .usda-market-price-table {
    width: 100%;
  }

  .usda-table-wrapper {
    width: 100%;
  }

  .usda-source-note {
    padding-left: 4px;
    margin-bottom: 8px;
    font-size: 12px;
    color: var(--text-muted);
  }

  .usda-table-scroll {
    width: 100%;
    overflow-x: auto;
  }

  .usda-table-scroll table {
    width: 100%;
    font-size: 13px;
    white-space: nowrap;
    border-collapse: collapse;
  }

  .usda-table-scroll th,
  .usda-table-scroll td {
    padding: 6px 10px;
    text-align: right;
    border-bottom: 1px solid var(--border-color);
  }

  .usda-table-scroll th {
    position: sticky;
    top: 0;
    z-index: 1;
    font-weight: 600;
    color: var(--text-secondary);
    background: var(--bg-secondary);
  }

  .usda-indicator-col {
    position: sticky;
    left: 0;
    z-index: 2;
    min-width: 160px;
    text-align: left !important;
    background: var(--bg-secondary);
  }

  .usda-year-col {
    min-width: 80px;
  }

  .usda-section-header td {
    padding: 8px 10px;
    font-size: 14px;
    font-weight: 700;
    color: var(--text-primary);
    text-align: center !important;
    background: var(--bg-tertiary);
  }

  .usda-indicator-name {
    position: sticky;
    left: 0;
    z-index: 1;
    padding-left: 12px;
    font-weight: 500;
    text-align: left !important;
    background: var(--bg-primary);
  }

  .usda-price-cell {
    font-variant-numeric: tabular-nums;
  }

  /* 复用 BalanceSheetSection 的状态样式 */
  .bs-loading {
    display: flex;
    gap: 8px;
    align-items: center;
    padding: 24px;
    font-size: 14px;
    color: var(--text-muted);
  }

  .bs-error {
    padding: 24px;
    font-size: 14px;
    color: var(--art-error);
  }

  .bs-empty {
    padding: 24px;
    font-size: 14px;
    color: var(--text-muted);
  }
</style>
