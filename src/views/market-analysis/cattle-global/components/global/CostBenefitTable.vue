<template>
  <div class="cost-benefit-table">
    <!-- 加载态 -->
    <div v-if="loading" class="cb-loading">
      <span class="cgv2-spinner" /> 正在加载国内散养肉牛成本收益数据…
    </div>

    <!-- 错误态 -->
    <div v-else-if="error" class="cb-error">{{ error }}</div>

    <!-- 无数据态 -->
    <div v-else-if="!hasData" class="cb-empty">暂无成本收益数据</div>

    <!-- 数据表格 -->
    <div v-else class="cb-table-wrapper">
      <div class="cb-source-note">
        数据来源: 同花顺 iFinD | 散养肉牛成本收益 | {{ years[0] }}-{{ years[years.length - 1] }}
      </div>

      <!-- 分类 Tab -->
      <el-tabs v-model="activeTab" class="cb-tabs">
        <el-tab-pane v-for="cat in categoryList" :key="cat.key" :label="cat.name" :name="cat.key">
          <div class="cb-table-scroll">
            <table class="cb-table">
              <thead>
                <tr>
                  <th class="cb-indicator-col">指标</th>
                  <th v-for="year in years" :key="year" class="cb-year-col">
                    {{ year }}
                  </th>
                </tr>
              </thead>
              <tbody>
                <tr v-for="indicator in cat.indicators" :key="indicator.name">
                  <td class="cb-indicator-name">
                    {{ indicator.name }}
                    <span class="cb-indicator-unit">({{ indicator.unit }})</span>
                  </td>
                  <td v-for="year in years" :key="year" class="cb-value-cell">
                    {{ formatValue(getValue(cat.key, indicator.name, year)) }}
                  </td>
                </tr>
              </tbody>
            </table>
          </div>
        </el-tab-pane>
      </el-tabs>
    </div>
  </div>
</template>

<script setup lang="ts">
  /**
   * CostBenefitTable — 国内散养肉牛成本收益表格
   *
   * 显示 3 个分类（成本收益汇总 / 物质与服务费用 / 人工成本）的 Tab 切换，
   * 每个 Tab 内为行=指标、列=年份的大表。
   */
  import { computed, onMounted, ref } from 'vue'
  import { fetchCostBenefitData } from '@/api/market/cost-benefit'
  import type { CostBenefitResponse } from '@/api/market/cost-benefit'

  // ━━━ Props ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

  interface Props {
    /** 国家代码，仅在中国时显示 */
    countryCode?: string
  }

  const props = withDefaults(defineProps<Props>(), {
    countryCode: ''
  })

  // ━━━ 状态 ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

  const loading = ref(true)
  const error = ref<string | null>(null)
  const response = ref<CostBenefitResponse | null>(null)
  const activeTab = ref('costSummary')

  // ━━━ 数据加载 ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

  onMounted(async () => {
    const code = props.countryCode?.toLowerCase()
    if (code !== 'chn' && code !== 'china' && code !== 'ch' && code !== 'cn') {
      loading.value = false
      return
    }
    try {
      const resp = await fetchCostBenefitData()
      response.value = resp as unknown as CostBenefitResponse
    } catch (e: any) {
      error.value = e?.message ?? '加载成本收益数据失败'
    } finally {
      loading.value = false
    }
  })

  // ━━━ 计算属性 ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

  const hasData = computed(() => (response.value?.data?.length ?? 0) > 0)

  const years = computed<number[]>(() => response.value?.years ?? [])

  /** 分类列表（按配置顺序） */
  const categoryList = computed(() => {
    const cats = response.value?.categories
    if (!cats) return []
    // 按预定义顺序排列
    const order = ['costSummary', 'materialCost', 'laborCost']
    return order
      .filter((key) => key in cats)
      .map((key) => ({
        key,
        name: cats[key].name,
        indicators: cats[key].indicators
      }))
  })

  /** 快速查找: `${category}::${indicator}::${year}` → value */
  const dataMap = computed(() => {
    const map: Record<string, number | null> = {}
    for (const item of response.value?.data ?? []) {
      const key = `${item.category}::${item.indicator}::${item.year}`
      map[key] = item.value
    }
    return map
  })

  // ━━━ 方法 ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

  function getValue(category: string, indicator: string, year: number): number | null {
    const key = `${category}::${indicator}::${year}`
    const val = dataMap.value[key]
    return val !== undefined ? val : null
  }

  function formatValue(val: number | null): string {
    if (val === null || val === undefined) return '—'
    return val.toLocaleString('zh-CN', {
      minimumFractionDigits: 2,
      maximumFractionDigits: 2
    })
  }
</script>

<style scoped>
  .cost-benefit-table {
    width: 100%;
  }

  /* ━━━ 加载 / 错误 / 空态 ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━ */

  .cb-loading,
  .cb-error,
  .cb-empty {
    display: flex;
    gap: 8px;
    align-items: center;
    padding: 24px;
    font-size: 14px;
    color: var(--text-muted);
  }

  .cb-error {
    color: var(--art-error, #dc2626);
  }

  /* ━━━ 来源说明 ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━ */

  .cb-source-note {
    padding: 0 4px 8px;
    font-size: 12px;
    color: var(--text-muted);
  }

  /* ━━━ Tabs ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━ */

  .cb-tabs {
    --el-tabs-header-height: 36px;
  }

  /* ━━━ 表格容器 ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━ */

  .cb-table-wrapper {
    width: 100%;
  }

  .cb-table-scroll {
    width: 100%;
    overflow-x: auto;
  }

  .cb-table {
    width: 100%;
    font-size: 13px;
    font-variant-numeric: tabular-nums;
    white-space: nowrap;
    border-collapse: collapse;
  }

  .cb-table th,
  .cb-table td {
    padding: 6px 10px;
    text-align: right;
    border-bottom: 1px solid var(--border-color, #e2e8f0);
  }

  .cb-table th {
    position: sticky;
    top: 0;
    z-index: 1;
    font-weight: 600;
    color: var(--text-secondary, #64748b);
    background: var(--bg-secondary, #f5f7fa);
  }

  .cb-indicator-col {
    position: sticky;
    left: 0;
    z-index: 2;
    min-width: 180px;
    text-align: left !important;
    background: var(--bg-secondary, #f5f7fa);
  }

  .cb-year-col {
    min-width: 90px;
  }

  .cb-indicator-name {
    position: sticky;
    left: 0;
    z-index: 1;
    padding-left: 12px;
    font-weight: 500;
    text-align: left !important;
    background: var(--bg-primary, #fff);
  }

  .cb-indicator-unit {
    margin-left: 4px;
    font-size: 11px;
    font-weight: 400;
    color: var(--text-muted, #94a3b8);
  }

  .cb-value-cell {
    font-variant-numeric: tabular-nums;
  }

  /* ━━━ Spinner ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━ */

  .cgv2-spinner {
    display: inline-block;
    width: 14px;
    height: 14px;
    margin-right: 8px;
    vertical-align: middle;
    border: 2px solid var(--default-border, #e2e8f0);
    border-top-color: var(--art-primary, #5b8def);
    border-radius: 50%;
    animation: cgv2-spin 0.8s linear infinite;
  }

  @keyframes cgv2-spin {
    to {
      transform: rotate(360deg);
    }
  }

  /* ━━━ 暗色模式 ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━ */

  .dark {
    .cb-table th {
      color: var(--text-secondary, #94a3b8);
      background: var(--bg-secondary, #1e293b);
      border-bottom-color: var(--border-color, #334155);
    }

    .cb-table td {
      border-bottom-color: var(--border-color, #334155);
    }

    .cb-indicator-col {
      background: var(--bg-secondary, #1e293b);
    }

    .cb-indicator-name {
      background: var(--bg-primary, #0f172a);
    }
  }
</style>
