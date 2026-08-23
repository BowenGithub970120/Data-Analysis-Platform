<template>
  <div class="mc-panel">
    <div v-if="!hasData">
      <QuantEmptyState
        type="no-data"
        title="请先完成一次回测"
        description="Monte Carlo 模拟需要真实回测收益序列做自助法重采样"
        icon="ri-dice-line"
      />
    </div>
    <template v-else>
      <div class="mc-panel__header">
        <h4><i class="ri-dice-line"></i> Monte Carlo 模拟</h4>
        <p class="mc-panel__desc">通过自助法重采样估算策略表现的概率分布</p>
      </div>

      <el-form :inline="true" class="mc-panel__form">
        <el-form-item label="模拟次数">
          <el-input-number v-model="nSimulations" :min="100" :max="50000" :step="500" />
        </el-form-item>
        <el-form-item label="随机种子">
          <el-input-number v-model="seed" :min="0" :max="999999" />
        </el-form-item>
        <el-form-item>
          <el-button type="primary" :loading="loading" @click="runAnalysis">
            <i class="ri-play-line"></i> 开始模拟
          </el-button>
        </el-form-item>
      </el-form>

      <div v-if="loading" class="mc-panel__loading">
        <el-skeleton :rows="4" animated />
      </div>

      <div v-else-if="result" class="mc-panel__result">
        <el-row :gutter="16">
          <el-col :span="6">
            <div class="metric-card">
              <div class="metric-card__label">VaR 95%</div>
              <div class="metric-card__value">{{ result.var_95.toFixed(4) }}</div>
            </div>
          </el-col>
          <el-col :span="6">
            <div class="metric-card">
              <div class="metric-card__label">CVaR 95%</div>
              <div class="metric-card__value">{{ result.cvar_95.toFixed(4) }}</div>
            </div>
          </el-col>
          <el-col :span="6">
            <div class="metric-card">
              <div class="metric-card__label">亏损概率</div>
              <div class="metric-card__value"
                >{{ (result.probability_of_loss * 100).toFixed(2) }}%</div
              >
            </div>
          </el-col>
          <el-col :span="6">
            <div class="metric-card">
              <div class="metric-card__label">中位终值</div>
              <div class="metric-card__value">
                {{ result.final_value_stats.median.toFixed(4) }}
              </div>
            </div>
          </el-col>
        </el-row>

        <el-alert
          class="mc-panel__hint"
          :title="'基于 ' + result.n_simulations + ' 次自助法模拟'"
          type="info"
          :closable="false"
          show-icon
        />
      </div>
    </template>
  </div>
</template>

<script setup lang="ts">
  /**
   * MonteCarloTab — 基于真实回测收益做自助法模拟
   * 通过 latestBacktestResult prop 接收真实数据，无数据时显示空态
   */
  import { ref, computed } from 'vue'
  import { ElMessage } from 'element-plus'
  import QuantEmptyState from '@/components/quant-analysis/QuantEmptyState.vue'
  import { runMonteCarlo } from '@/api/quant/advanced'
  import type { MonteCarloResult } from '@/api/quant/advanced'
  import type { BacktestResult } from '@/types/quant-analysis'

  const props = defineProps<{
    latestBacktestResult?: BacktestResult | null
  }>()

  const nSimulations = ref(1000)
  const seed = ref(42)
  const loading = ref(false)
  const result = ref<MonteCarloResult | null>(null)

  const hasData = computed(
    () =>
      Boolean(props.latestBacktestResult) && (props.latestBacktestResult?.returns.length ?? 0) > 10
  )

  const runAnalysis = async () => {
    if (!props.latestBacktestResult) {
      ElMessage.warning('请先完成一次回测')
      return
    }
    loading.value = true
    try {
      const res = await runMonteCarlo({
        n_simulations: nSimulations.value,
        seed: seed.value,
        returns: props.latestBacktestResult.returns
      })
      result.value = res
      ElMessage.success(`Monte Carlo 完成：${res.n_simulations} 次模拟`)
    } catch (e) {
      ElMessage.error(`Monte Carlo 失败：${e instanceof Error ? e.message : '未知错误'}`)
    } finally {
      loading.value = false
    }
  }
</script>

<style lang="scss" scoped>
  .mc-panel {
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

    &__hint {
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
