<script setup lang="ts">
  /**
   * CountryForecastSummary — 分国预测摘要
   *
   * 在总览Tab中展示9国独立预测结果表格。
   * 数据来自 store.countryModelDetailMap。
   */
  import { computed } from 'vue'
  import { useMarketInsightStore } from '@/store/modules/market-insight/main'

  const store = useMarketInsightStore()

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

  function formatNumber(val: number | null | undefined): string {
    if (val == null || isNaN(val)) return '—'
    return val.toLocaleString('zh-CN', { maximumFractionDigits: 0 })
  }

  function formatMape(val: number | null | undefined): string {
    if (val == null || isNaN(val)) return '—'
    return val.toFixed(2) + '%'
  }

  function statusType(status: string): 'success' | 'warning' | 'danger' {
    if (status === 'success') return 'success'
    if (status === 'failed') return 'danger'
    return 'warning'
  }

  // 加总预测 vs 合计层预测 对比
  const comparison = computed(() => {
    const bu = store.bottomUpTotalForecast
    const total = store.summary?.total_forecast
    if (bu == null || total == null) return null
    const diff = bu - total
    const pct = total !== 0 ? (diff / total) * 100 : 0
    return { bu, total, diff, pct }
  })
</script>

<template>
  <div v-if="hasData" class="country-forecast-summary">
    <div class="flex items-center justify-between mb-3">
      <h4 class="text-sm font-semibold text-gray-700">分国预测摘要</h4>
      <div v-if="comparison" class="text-xs text-gray-400">
        加总 {{ formatNumber(comparison.bu) }} vs 合计层 {{ formatNumber(comparison.total) }}
        <span :class="comparison.diff > 0 ? 'text-red-500' : 'text-green-500'">
          ({{ comparison.pct > 0 ? '+' : '' }}{{ comparison.pct.toFixed(1) }}%)
        </span>
      </div>
    </div>

    <el-table :data="tableData" size="small" stripe border>
      <el-table-column prop="country" label="国家" width="90" />
      <el-table-column prop="model" label="模型" min-width="100" />
      <el-table-column label="预测值" width="110" align="right">
        <template #default="{ row }">
          {{ formatNumber(row.forecast) }}
        </template>
      </el-table-column>
      <el-table-column label="MAPE" width="80" align="right">
        <template #default="{ row }">
          {{ formatMape(row.mape) }}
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
</style>
