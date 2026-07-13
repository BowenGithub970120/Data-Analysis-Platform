<script setup lang="ts">
  /**
   * CountryForecastSummary — 分国预测摘要
   *
   * 在总览Tab中展示9国独立预测结果表格。
   * 数据来自 store.countryModelDetailMap。
   */
  import { computed } from 'vue'
  import { useMarketInsightStore } from '@/store/modules/market-insight/main'
  import { useInsightFormatters } from '../composables/useInsightFormatters'

  const store = useMarketInsightStore()
  const { formatTon, getMapeGrade } = useInsightFormatters()

  const hasData = computed(() => Object.keys(store.countryModelDetailMap).length > 0)

  // 9国展示顺序（与后端 BOTTOM_UP_COUNTRIES 对齐）
  const COUNTRY_ORDER = [
    'brazil',
    'argentina',
    'uruguay',
    'australia',
    'new_zealand',
    'usa',
    'chile',
    'bolivia',
    'other_countries'
  ]

  const tableData = computed(() => {
    const map = store.countryModelDetailMap
    return COUNTRY_ORDER.filter((key) => map[key]).map((key) => {
      const d = map[key]
      return {
        country: d.country_label,
        model: d.model_name,
        forecast: d.forecast_value,
        mape: d.backtest_mape,
        status: d.status
      }
    })
  })

  function mapeGradeClass(mape: number | null | undefined): string {
    const grade = getMapeGrade(mape)
    return grade ? `mape-badge mape-badge--${grade}` : ''
  }

  function statusType(status: string): 'success' | 'warning' | 'danger' {
    if (status === 'success') return 'success'
    if (status === 'failed') return 'danger'
    return 'warning'
  }

  // Bottom-Up 聚合 vs Top-Down 总量独立预测 对比
  const comparison = computed(() => {
    const bu = store.bottomUpTotalForecast        // Bottom-Up 各国加总
    const td = store.topDownTotalForecast          // Top-Down 总量独立预测
    if (bu == null || td == null) return null
    const diff = bu - td
    const pct = td !== 0 ? (diff / td) * 100 : 0
    return { bu, td, diff, pct }
  })

  /** 差异颜色分级：≤5% 绿，5-10% 黄，>10% 红 */
  const diffColorClass = computed(() => {
    if (!comparison.value) return ''
    const absPct = Math.abs(comparison.value.pct)
    if (absPct <= 5) return 'text-green-500'
    if (absPct <= 10) return 'text-yellow-500'
    return 'text-red-500 font-bold'
  })
</script>

<template>
  <div v-if="hasData" class="country-forecast-summary">
    <div class="flex items-center justify-between mb-3">
      <h4 class="text-sm font-semibold text-gray-700">分国预测摘要</h4>
      <div v-if="comparison" class="text-xs">
        Bottom-Up 聚合 {{ formatTon(comparison.bu) }} vs 总量独立预测 {{ formatTon(comparison.td) }}
        <span :class="diffColorClass">
          (差异 {{ comparison.diff > 0 ? '+' : '' }}{{ comparison.pct.toFixed(1) }}%)
        </span>
        <el-tag v-if="Math.abs(comparison.pct) > 10" type="danger" size="small" effect="dark" class="ml-1">
          ⚠️ 偏差较大
        </el-tag>
      </div>
    </div>

    <el-table :data="tableData" size="small" stripe border>
      <el-table-column prop="country" label="国家" width="90" />
      <el-table-column prop="model" label="模型" min-width="100" />
      <el-table-column label="预测值" width="110" align="right">
        <template #default="{ row }">
          {{ formatTon(row.forecast) }}
        </template>
      </el-table-column>
      <el-table-column label="MAPE" width="100" align="right">
        <template #default="{ row }">
          <span :class="mapeGradeClass(row.mape)">
            {{ row.mape != null ? row.mape.toFixed(2) + '%' : '—' }}
          </span>
        </template>
      </el-table-column>
      <el-table-column label="状态" width="70" align="center">
        <template #default="{ row }">
          <el-tag :type="statusType(row.status)" size="small" effect="plain">
            {{ row.status === 'success' ? '成功' : row.status === 'failed' ? '失败' : '未知' }}
          </el-tag>
        </template>
      </el-table-column>
    </el-table>
  </div>
</template>

<style scoped>
  .country-forecast-summary {
    margin-top: 12px;
  }

  /* MAPE 置信度分级徽章 */
  .mape-badge {
    display: inline-block;
    padding: 1px 6px;
    font-size: 12px;
    font-weight: 600;
    border-radius: var(--radius-xs);
    line-height: 1.5;
  }

  .mape-badge--excellent {
    color: #16a34a;
    background: #dcfce7;
  }

  .mape-badge--good {
    color: #2563eb;
    background: #dbeafe;
  }

  .mape-badge--fair {
    color: #ca8a04;
    background: #fef9c3;
  }

  .mape-badge--poor {
    color: #dc2626;
    background: #fee2e2;
  }
</style>
