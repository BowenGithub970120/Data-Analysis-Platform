<template>
  <div class="wf-panel">
    <div v-if="!hasData">
      <QuantEmptyState
        type="no-data"
        title="请先完成一次回测"
        description="Walk-Forward 需要基于真实回测收益序列做滚动窗口验证"
        icon="ri-flow-chart"
      />
    </div>
    <template v-else>
      <div class="wf-panel__header">
        <h4><i class="ri-flow-chart"></i> Walk-Forward Analysis</h4>
        <p class="wf-panel__desc">滚动窗口验证：先在样本内训练，再在样本外验证</p>
      </div>

      <el-form :inline="true" class="wf-panel__form">
        <el-form-item label="训练窗口">
          <el-input-number v-model="trainSize" :min="50" :max="2000" :step="50" />
        </el-form-item>
        <el-form-item label="测试窗口">
          <el-input-number v-model="testSize" :min="20" :max="500" :step="20" />
        </el-form-item>
        <el-form-item label="滚动步长">
          <el-input-number v-model="stepSize" :min="1" :max="500" :step="20" />
        </el-form-item>
        <el-form-item>
          <el-button type="primary" :loading="loading" @click="runAnalysis">
            <i class="ri-play-line"></i> 开始分析
          </el-button>
        </el-form-item>
      </el-form>

      <div v-if="loading" class="wf-panel__loading">
        <el-skeleton :rows="4" animated />
      </div>

      <div v-else-if="result" class="wf-panel__result">
        <el-row :gutter="16">
          <el-col :span="6">
            <div class="metric-card">
              <div class="metric-card__label">窗口数</div>
              <div class="metric-card__value">{{ result.windows.length }}</div>
            </div>
          </el-col>
          <el-col :span="6">
            <div class="metric-card">
              <div class="metric-card__label">OOS 夏普</div>
              <div class="metric-card__value">{{
                result.aggregated_metrics.sharpe.toFixed(4)
              }}</div>
            </div>
          </el-col>
          <el-col :span="6">
            <div class="metric-card">
              <div class="metric-card__label">OOS 年化</div>
              <div class="metric-card__value">{{
                fmtPct(result.aggregated_metrics.annualized_return)
              }}</div>
            </div>
          </el-col>
          <el-col :span="6">
            <div class="metric-card">
              <div class="metric-card__label">OOS 最大回撤</div>
              <div class="metric-card__value">{{
                fmtPct(result.aggregated_metrics.max_drawdown)
              }}</div>
            </div>
          </el-col>
        </el-row>

        <EquityCurveChart
          v-if="equityPoints.length > 0"
          :points="equityPoints"
          title="OOS 拼接权益曲线"
          height="280px"
          class="wf-panel__chart"
        />

        <el-table :data="windowRows" stripe class="wf-panel__table">
          <el-table-column prop="window_id" label="窗口" width="80" />
          <el-table-column prop="train_period" label="训练区间" />
          <el-table-column prop="test_period" label="测试区间" />
          <el-table-column prop="best_params" label="最优参数" />
          <el-table-column label="OOS 夏普">
            <template #default="{ row }">
              {{ row.oos_metrics.sharpe.toFixed(4) }}
            </template>
          </el-table-column>
        </el-table>
      </div>
    </template>
  </div>
</template>

<script setup lang="ts">
  /** WalkForwardTab — 基于真实回测收益做 OOS 滚动验证 */
  import { ref, computed } from 'vue'
  import { ElMessage } from 'element-plus'
  import QuantEmptyState from '@/components/quant-analysis/QuantEmptyState.vue'
  import EquityCurveChart from './EquityCurveChart.vue'
  import { runWalkForward } from '@/api/quant/advanced'
  import type { WalkForwardResult } from '@/api/quant/advanced'
  import type { BacktestResult } from '@/types/quant-analysis'

  const props = defineProps<{ latestBacktestResult?: BacktestResult | null }>()

  const trainSize = ref(200)
  const testSize = ref(100)
  const stepSize = ref(100)
  const loading = ref(false)
  const result = ref<WalkForwardResult | null>(null)

  const hasData = computed(
    () =>
      Boolean(props.latestBacktestResult) && (props.latestBacktestResult?.returns.length ?? 0) > 10
  )
  const fmtPct = (v: number) => `${(v * 100).toFixed(2)}%`
  const windowRows = computed(() => (result.value ? result.value.summary().windows : []))
  const equityPoints = computed(() => {
    const r = result.value
    if (!r?.oos_equity_curve?.length) return []
    const ts = props.latestBacktestResult?.timestamps || []
    return r.oos_equity_curve.map((v, i) => ({ timestamp: ts[i] || `T+${i}`, value: v }))
  })

  const runAnalysis = async () => {
    if (!props.latestBacktestResult) {
      ElMessage.warning('请先完成一次回测')
      return
    }
    loading.value = true
    try {
      const res = await runWalkForward({
        train_size: trainSize.value,
        test_size: testSize.value,
        step_size: stepSize.value,
        returns: props.latestBacktestResult.returns,
        timestamps: props.latestBacktestResult.timestamps
      })
      result.value = res
      ElMessage.success(`Walk-Forward 完成：${res.windows.length} 个窗口`)
    } catch (e) {
      ElMessage.error(`Walk-Forward 失败：${e instanceof Error ? e.message : '未知错误'}`)
    } finally {
      loading.value = false
    }
  }
</script>

<style lang="scss" scoped>
  .wf-panel {
    padding: var(--space-md);

    &__header h4 {
      display: flex;
      align-items: center;
      gap: var(--space-xs);
      font-size: 16px;
      font-weight: 600;
    }

    &__desc {
      margin: var(--space-xs) 0 var(--space-md);
      color: var(--text-secondary);
      font-size: 13px;
    }

    &__form,
    &__chart,
    &__table {
      margin-top: var(--space-md);
    }

    &__loading {
      padding: var(--space-xl) 0;
    }
  }

  .metric-card {
    padding: var(--space-md);
    border-radius: var(--radius-md);
    background: var(--bg-card, var(--art-gray-100, #f5f7fa));
    border: 1px solid var(--art-border-color, var(--art-gray-200, #ebeef5));

    &__label {
      color: var(--text-secondary);
      font-size: 12px;
    }

    &__value {
      margin-top: var(--space-xs);
      color: var(--text-primary);
      font-size: 20px;
      font-weight: 600;
    }
  }
</style>
