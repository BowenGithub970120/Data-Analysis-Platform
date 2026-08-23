<template>
  <div class="vb-panel">
    <QuantEmptyState
      v-if="!hasData"
      type="no-data"
      title="请先完成一次回测"
      description="向量化回测基于真实收益/权益序列重新计算轻量指标"
      icon="ri-flashlight-line"
    />
    <template v-else>
      <div class="vb-panel__header">
        <h4><i class="ri-flashlight-line"></i> 向量化回测</h4>
        <p class="vb-panel__desc">基于 NumPy 的轻量向量化回测，覆盖仓位/成本/止损场景</p>
      </div>

      <el-form :inline="true" class="vb-panel__form">
        <el-form-item label="初始资金">
          <el-input-number v-model="initialCapital" :min="1000" :max="10000000" :step="10000" />
        </el-form-item>
        <el-form-item label="佣金费率">
          <el-input-number
            v-model="commissionRate"
            :min="0"
            :max="0.01"
            :step="0.0001"
            :precision="4"
          />
        </el-form-item>
        <el-form-item label="滑点费率">
          <el-input-number
            v-model="slippageRate"
            :min="0"
            :max="0.01"
            :step="0.0001"
            :precision="4"
          />
        </el-form-item>
        <el-form-item>
          <el-button type="primary" :loading="loading" @click="runAnalysis">
            <i class="ri-play-line"></i> 开始回测
          </el-button>
        </el-form-item>
      </el-form>

      <div v-if="loading" class="vb-panel__loading">
        <el-skeleton :rows="4" animated />
      </div>

      <div v-else-if="result" class="vb-panel__result">
        <el-row :gutter="16">
          <el-col :span="6">
            <div class="metric-card">
              <div class="metric-card__label">总收益</div>
              <div class="metric-card__value">{{ formatPct(result.metrics.total_return) }}</div>
            </div>
          </el-col>
          <el-col :span="6">
            <div class="metric-card">
              <div class="metric-card__label">夏普比率</div>
              <div class="metric-card__value">{{ result.metrics.sharpe.toFixed(4) }}</div>
            </div>
          </el-col>
          <el-col :span="6">
            <div class="metric-card">
              <div class="metric-card__label">最大回撤</div>
              <div class="metric-card__value">{{ formatPct(result.metrics.max_drawdown) }}</div>
            </div>
          </el-col>
          <el-col :span="6">
            <div class="metric-card">
              <div class="metric-card__label">交易次数</div>
              <div class="metric-card__value">{{ result.metrics.n_trades }}</div>
            </div>
          </el-col>
        </el-row>

        <EquityCurveChart
          v-if="equityPoints.length > 0"
          :points="equityPoints"
          title="向量化权益曲线"
          height="280px"
          class="vb-panel__chart"
        />
      </div>
    </template>
  </div>
</template>

<script setup lang="ts">
  /**
   * VectorBacktestTab — 基于真实回测收益做轻量向量化重算
   */
  import { ref, computed } from 'vue'
  import { ElMessage } from 'element-plus'
  import QuantEmptyState from '@/components/quant-analysis/QuantEmptyState.vue'
  import EquityCurveChart from './EquityCurveChart.vue'
  import { vectorBacktest } from '@/api/quant/advanced'
  import type { VectorBTResult } from '@/api/quant/advanced'
  import type { BacktestResult } from '@/types/quant-analysis'

  const props = defineProps<{ latestBacktestResult?: BacktestResult | null }>()

  const initialCapital = ref(100000)
  const commissionRate = ref(0.0003)
  const slippageRate = ref(0.001)
  const loading = ref(false)
  const result = ref<VectorBTResult | null>(null)

  const hasData = computed(
    () =>
      Boolean(props.latestBacktestResult) && (props.latestBacktestResult?.returns.length ?? 0) > 10
  )

  const formatPct = (v: number) => `${(v * 100).toFixed(2)}%`

  const equityPoints = computed(() => {
    if (!result.value || !result.value.equity_curve.length) return []
    const timestamps = props.latestBacktestResult?.timestamps || []
    const len = result.value.equity_curve.length
    return result.value.equity_curve.map((v, i) => ({
      timestamp: timestamps[timestamps.length - len + i] || `T+${i}`,
      value: v
    }))
  })

  const runAnalysis = async () => {
    if (!props.latestBacktestResult) {
      ElMessage.warning('请先完成一次回测')
      return
    }
    loading.value = true
    try {
      const res = await vectorBacktest({
        initial_capital: initialCapital.value,
        commission_rate: commissionRate.value,
        slippage_rate: slippageRate.value,
        returns: props.latestBacktestResult.returns,
        timestamps: props.latestBacktestResult.timestamps
      })
      result.value = res
      ElMessage.success(`向量化回测完成：${res.metrics.n_trades} 笔交易`)
    } catch (e) {
      ElMessage.error(`向量化回测失败：${e instanceof Error ? e.message : '未知错误'}`)
    } finally {
      loading.value = false
    }
  }
</script>

<style lang="scss" scoped>
  .vb-panel {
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

    &__form {
      margin-bottom: var(--space-md);
    }

    &__loading {
      padding: var(--space-xl) 0;
    }

    &__chart {
      margin-top: var(--space-md);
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
