<template>
  <div v-if="loading" class="tsp-loading">
    <i class="ri-loader-4-line spin"></i><span>正在计算绩效归因...</span>
  </div>
  <div v-else-if="error" class="tsp-msg-hint">
    <i class="ri-information-line"></i> {{ error }}
  </div>
  <template v-else-if="data">
    <div v-if="data.message" class="tsp-msg-hint">
      <i class="ri-information-line"></i> {{ data.message }}
    </div>
    <template v-else>
      <!-- 汇总 KPI -->
      <div v-if="data.summary" class="tsp-risk-kpi-grid">
        <div class="tsp-risk-kpi">
          <div class="tsp-risk-kpi__label">组合总收益</div>
          <div class="tsp-risk-kpi__value" :class="data.summary.total_return >= 0 ? 'up' : 'down'">
            {{ (data.summary.total_return * 100).toFixed(2) }}%
          </div>
        </div>
        <div class="tsp-risk-kpi">
          <div class="tsp-risk-kpi__label">基准总收益</div>
          <div class="tsp-risk-kpi__value">
            {{ (data.summary.benchmark_total_return * 100).toFixed(2) }}%
          </div>
        </div>
        <div class="tsp-risk-kpi">
          <div class="tsp-risk-kpi__label">Alpha</div>
          <div class="tsp-risk-kpi__value" :class="data.summary.alpha >= 0 ? 'up' : 'down'">
            {{ (data.summary.alpha * 100).toFixed(2) }}%
          </div>
        </div>
        <div class="tsp-risk-kpi">
          <div class="tsp-risk-kpi__label">Beta</div>
          <div class="tsp-risk-kpi__value">{{ data.summary.beta?.toFixed(3) }}</div>
        </div>
        <div class="tsp-risk-kpi">
          <div class="tsp-risk-kpi__label">信息比率</div>
          <div class="tsp-risk-kpi__value">{{ data.summary.information_ratio?.toFixed(3) }}</div>
        </div>
        <div class="tsp-risk-kpi">
          <div class="tsp-risk-kpi__label">换手摩擦</div>
          <div class="tsp-risk-kpi__value down">
            {{ (data.summary.turnover_drag * 100).toFixed(2) }}%
          </div>
        </div>
      </div>
      <!-- 瀑布图 -->
      <div class="tsp-chart-row">
        <TearSheetChartBlock title="收益归因瀑布图" :option="data.waterfall_chart" full />
      </div>
    </template>
  </template>
</template>

<script setup lang="ts">
  import type { AttributionAnalysisResult } from '@/api/quant/performance'
  import TearSheetChartBlock from './TearSheetChartBlock.vue'

  defineOptions({ name: 'TearSheetAttributionTab' })

  defineProps<{
    loading: boolean
    error: string
    data: AttributionAnalysisResult | null
  }>()
</script>

<style scoped lang="scss">
  .tsp-loading {
    display: flex;
    flex: 1;
    gap: 10px;
    align-items: center;
    justify-content: center;
    font-size: 14px;
    color: var(--el-text-color-secondary);
  }

  .tsp-msg-hint {
    display: flex;
    gap: 8px;
    align-items: center;
    justify-content: center;
    padding: 20px;
    font-size: 13px;
    color: var(--el-text-color-secondary);
    text-align: center;
  }

  .tsp-risk-kpi-grid {
    display: grid;
    grid-template-columns: repeat(6, minmax(0, 1fr));
    gap: 8px;
  }

  .tsp-risk-kpi {
    padding: 10px 12px;
    background: var(--el-bg-color-page);
    border: 1px solid var(--el-border-color-lighter);
    border-radius: 8px;
  }

  .tsp-risk-kpi__label {
    margin-bottom: 4px;
    font-size: 11px;
    color: var(--el-text-color-secondary);
  }

  .tsp-risk-kpi__value {
    font-size: 16px;
    font-weight: 700;
  }

  .tsp-chart-row {
    display: flex;
    gap: 12px;
  }

  .up {
    color: var(--art-success);
  }

  .down {
    color: var(--art-error);
  }

  .spin {
    animation: spin 1s linear infinite;
  }

  @keyframes spin {
    to {
      transform: rotate(360deg);
    }
  }

  @media (width <= 900px) {
    .tsp-risk-kpi-grid {
      grid-template-columns: repeat(2, minmax(0, 1fr));
    }

    .tsp-chart-row {
      flex-direction: column;
    }
  }
</style>
