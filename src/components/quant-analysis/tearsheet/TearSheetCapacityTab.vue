<template>
  <div v-if="loading" class="tsp-loading">
    <i class="ri-loader-4-line spin"></i><span>正在分析策略容量...</span>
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
          <div class="tsp-risk-kpi__label">容量评级</div>
          <div class="tsp-risk-kpi__value">{{ data.summary.capacity_band }}</div>
        </div>
        <div class="tsp-risk-kpi">
          <div class="tsp-risk-kpi__label">容量评分</div>
          <div
            class="tsp-risk-kpi__value"
            :class="data.summary.capacity_score >= 60 ? 'up' : 'down'"
          >
            {{ data.summary.capacity_score?.toFixed(1) }}
          </div>
        </div>
        <div class="tsp-risk-kpi">
          <div class="tsp-risk-kpi__label">日均成交额</div>
          <div class="tsp-risk-kpi__value">
            ¥{{ (data.summary.avg_daily_dollars / 10000).toFixed(2) }}万
          </div>
        </div>
        <div class="tsp-risk-kpi">
          <div class="tsp-risk-kpi__label">P95 参与率</div>
          <div class="tsp-risk-kpi__value"
            >{{ (data.summary.p95_participation * 100).toFixed(2) }}%</div
          >
        </div>
        <div class="tsp-risk-kpi">
          <div class="tsp-risk-kpi__label">估算容量上限</div>
          <div class="tsp-risk-kpi__value">
            ¥{{ (data.summary.estimated_capacity_dollars / 10000).toFixed(0) }}万
          </div>
        </div>
      </div>
      <!-- 图表 -->
      <div class="tsp-chart-row tsp-chart-row--2col">
        <TearSheetChartBlock title="市场参与率分布" :option="data.participation_chart" short />
        <TearSheetChartBlock title="容量压力测试" :option="data.stress_capacity_chart" short />
      </div>
    </template>
  </template>
</template>

<script setup lang="ts">
  import type { CapacityAnalysisResult } from '@/api/quant/performance'
  import TearSheetChartBlock from './TearSheetChartBlock.vue'

  defineOptions({ name: 'TearSheetCapacityTab' })

  defineProps<{
    loading: boolean
    error: string
    data: CapacityAnalysisResult | null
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

    &--2col {
      :deep(.tsp-chart-block) {
        flex: 1;
        min-width: 0;
      }
    }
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
