<script setup lang="ts">
  /**
   * CountryForecastSummary — 分国预测摘要
   *
   * 在总览Tab中展示9国独立预测结果表格。
   * 数据来自 store.countryModelDetailMap。
   *
   * v2: 新增校准后预测列 + 算法切换 radio（OLS/比例/MinT）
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
    'other_countries' // 智利、玻利维亚已归入其他国家
  ]

  // 当前选中的调和算法结果
  const currentReconciliation = computed(() => {
    if (!store.reconciliationResults) return null
    return store.reconciliationResults[store.reconciliationAlgorithm] ?? null
  })

  const tableData = computed(() => {
    const map = store.countryModelDetailMap
    const rawData = COUNTRY_ORDER.filter((key) => map[key]).map((key) => {
      const d = map[key]
      return {
        country: d.country_label,
        countryKey: key,
        model: d.model_name,
        forecast: d.forecast_value,
        mape: d.backtest_mape,
        status: d.status
      }
    })

    // 如果存在调和结果，按校准后预测值降序排列
    if (currentReconciliation.value && currentReconciliation.value.status === 'success') {
      const reconciled = currentReconciliation.value.reconciled_forecasts
      rawData.sort((a, b) => {
        const aVal = reconciled[a.countryKey] ?? 0
        const bVal = reconciled[b.countryKey] ?? 0
        return bVal - aVal
      })
    }

    return rawData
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
    const bu = store.bottomUpTotalForecast // Bottom-Up 各国加总
    const td = store.topDownTotalForecast // Top-Down 总量独立预测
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

  /** 当前算法中文标签 */
  const algorithmLabel = computed(() => {
    const map: Record<string, string> = {
      ols: 'OLS最优调和',
      proportional: '比例校准',
      mint: 'MinT最优调和'
    }
    return map[store.reconciliationAlgorithm] ?? store.reconciliationAlgorithm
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
        <el-tag
          v-if="Math.abs(comparison.pct) > 10"
          type="danger"
          size="small"
          effect="dark"
          class="ml-1"
        >
          ⚠️ 偏差较大
        </el-tag>
      </div>
    </div>

    <!-- 校准算法切换 -->
    <div v-if="store.reconciliationResults" class="reconciliation-toggle">
      <span class="toggle-label">校准算法：</span>
      <el-radio-group v-model="store.reconciliationAlgorithm" size="small">
        <el-radio-button value="ols">OLS最优调和</el-radio-button>
        <el-radio-button value="proportional">比例校准</el-radio-button>
        <el-radio-button value="mint">MinT最优调和</el-radio-button>
      </el-radio-group>
    </div>

    <el-table :data="tableData" size="small" stripe border>
      <el-table-column prop="country" label="国家" width="90" />
      <el-table-column prop="model" label="模型" min-width="100" />
      <el-table-column label="预测值" width="110" align="right">
        <template #default="{ row }">
          {{ formatTon(row.forecast) }}
        </template>
      </el-table-column>
      <!-- 校准后预测列 -->
      <el-table-column v-if="currentReconciliation" label="校准后预测" width="140" align="right">
        <template #default="{ row }">
          <span
            v-if="
              currentReconciliation.status === 'success' &&
              currentReconciliation.reconciled_forecasts[row.countryKey] != null
            "
          >
            {{ formatTon(currentReconciliation.reconciled_forecasts[row.countryKey]) }}
          </span>
          <span v-else class="text-gray-400">—</span>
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

    <!-- 汇总行：BU vs TD + 校准后总量 -->
    <div v-if="comparison" class="summary-rows mt-2 text-xs">
      <div class="summary-row">
        <span class="summary-label">Bottom-Up 聚合</span>
        <span class="summary-value">{{ formatTon(comparison.bu) }}</span>
      </div>
      <div class="summary-row">
        <span class="summary-label">总量独立预测 (Top-Down)</span>
        <span class="summary-value">{{ formatTon(comparison.td) }}</span>
      </div>
      <div class="summary-row">
        <span class="summary-label">差异</span>
        <span :class="['summary-value', diffColorClass]">
          {{ comparison.diff > 0 ? '+' : '' }}{{ formatTon(comparison.diff) }} ({{
            comparison.pct.toFixed(1)
          }}%)
        </span>
      </div>
      <!-- 校准后总量行 -->
      <div
        v-if="currentReconciliation && currentReconciliation.status === 'success'"
        class="summary-row summary-row--reconciled"
      >
        <span class="summary-label">校准后总量 ({{ algorithmLabel }})</span>
        <span class="summary-value font-bold">
          {{ formatTon(currentReconciliation.reconciled_total) }}
        </span>
      </div>
    </div>
  </div>
</template>

<style scoped>
  .country-forecast-summary {
    margin-top: 12px;
  }

  /* 校准算法切换 */
  .reconciliation-toggle {
    display: flex;
    gap: 8px;
    align-items: center;
    margin-bottom: 12px;
  }

  .toggle-label {
    font-size: 13px;
    color: var(--text-secondary);
  }

  /* 汇总行 */
  .summary-rows {
    display: flex;
    flex-direction: column;
    gap: 4px;
  }

  .summary-row {
    display: flex;
    align-items: center;
    justify-content: space-between;
    padding: 4px 8px;
    background: #f9fafb;
    border-radius: 4px;
  }

  .summary-row--reconciled {
    background: #eff6ff;
    border: 1px solid #bfdbfe;
  }

  .summary-label {
    font-weight: 500;
    color: #6b7280;
  }

  .summary-value {
    font-weight: 600;
    color: #111827;
  }

  /* MAPE 置信度分级徽章 */
  .mape-badge {
    display: inline-block;
    padding: 1px 6px;
    font-size: 12px;
    font-weight: 600;
    line-height: 1.5;
    border-radius: var(--radius-xs);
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
