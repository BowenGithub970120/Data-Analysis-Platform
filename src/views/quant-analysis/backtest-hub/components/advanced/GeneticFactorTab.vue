<template>
  <div class="gf-panel">
    <div class="gf-panel__header">
      <h4><i class="ri-dna-line"></i> 遗传因子挖掘</h4>
      <p class="gf-panel__desc">基于遗传编程自动搜索 IC 最优的因子表达式</p>
    </div>

    <el-form :inline="true" class="gf-panel__form">
      <el-form-item label="种群数">
        <el-input-number v-model="populationSize" :min="10" :max="200" :step="10" />
      </el-form-item>
      <el-form-item label="代数">
        <el-input-number v-model="nGenerations" :min="3" :max="50" :step="1" />
      </el-form-item>
      <el-form-item label="变异率">
        <el-input-number
          v-model="mutationRate"
          :min="0.05"
          :max="0.8"
          :step="0.05"
          :precision="2"
        />
      </el-form-item>
      <el-form-item label="交叉率">
        <el-input-number
          v-model="crossoverRate"
          :min="0.1"
          :max="0.95"
          :step="0.05"
          :precision="2"
        />
      </el-form-item>
      <el-form-item>
        <el-button type="primary" :loading="loading" @click="runAnalysis">
          <i class="ri-play-line"></i> 开始挖掘
        </el-button>
      </el-form-item>
    </el-form>

    <div v-if="loading" class="gf-panel__loading">
      <el-skeleton :rows="4" animated />
    </div>

    <div v-else-if="result" class="gf-panel__result">
      <el-row :gutter="16">
        <el-col :span="8">
          <div class="metric-card">
            <div class="metric-card__label">最佳适应度</div>
            <div class="metric-card__value">
              {{ result.best_individuals[0]?.fitness.toFixed(4) || '—' }}
            </div>
          </div>
        </el-col>
        <el-col :span="8">
          <div class="metric-card">
            <div class="metric-card__label">已评估数</div>
            <div class="metric-card__value">{{ result.n_total_evaluated }}</div>
          </div>
        </el-col>
        <el-col :span="8">
          <div class="metric-card">
            <div class="metric-card__label">完成代数</div>
            <div class="metric-card__value">{{ result.n_generations }}</div>
          </div>
        </el-col>
      </el-row>

      <el-alert
        class="gf-panel__hint"
        :title="`最优表达式: ${result.best_individuals[0]?.expression || '—'}`"
        type="success"
        :closable="false"
        show-icon
      />

      <el-table :data="result.best_individuals" stripe class="gf-panel__table">
        <el-table-column prop="generation" label="代数" width="80" />
        <el-table-column prop="expression" label="因子表达式" />
        <el-table-column label="适应度">
          <template #default="{ row }">
            {{ row.fitness.toFixed(4) }}
          </template>
        </el-table-column>
      </el-table>
    </div>

    <div v-else class="gf-panel__placeholder">
      <el-empty description="设置参数后点击'开始挖掘'按钮" />
    </div>
  </div>
</template>

<script setup lang="ts">
  /**
   * GeneticFactorTab — 遗传因子挖掘 Tab
   * 通过 API 调用 run_genetic_factor_mining（后端用 mock OHLCV）
   */
  import { ref } from 'vue'
  import { ElMessage } from 'element-plus'
  import { runGeneticFactor } from '@/api/quant/advanced'
  import type { GeneticFactorResult } from '@/api/quant/advanced'

  const populationSize = ref(30)
  const nGenerations = ref(10)
  const mutationRate = ref(0.3)
  const crossoverRate = ref(0.5)
  const loading = ref(false)
  const result = ref<GeneticFactorResult | null>(null)

  const runAnalysis = async () => {
    loading.value = true
    try {
      const res = await runGeneticFactor({
        population_size: populationSize.value,
        n_generations: nGenerations.value,
        mutation_rate: mutationRate.value,
        crossover_rate: crossoverRate.value,
        seed: 42
      })
      result.value = res
      ElMessage.success(`遗传因子挖掘完成：${res.n_generations} 代`)
    } catch (e) {
      ElMessage.error(`遗传因子挖掘失败：${e instanceof Error ? e.message : '未知错误'}`)
    } finally {
      loading.value = false
    }
  }
</script>

<style lang="scss" scoped>
  .gf-panel {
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

    &__loading,
    &__placeholder {
      padding: var(--space-xl) 0;
    }

    &__hint {
      margin: var(--space-md) 0;
    }

    &__table {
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
