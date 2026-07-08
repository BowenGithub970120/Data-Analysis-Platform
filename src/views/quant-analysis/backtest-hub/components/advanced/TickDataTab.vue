<template>
  <div class="td-panel">
    <div class="td-panel__header">
      <h4><i class="ri-pulse-line"></i> Tick 数据聚合</h4>
      <p class="td-panel__desc">将 Tick 级别数据按频率聚合为 OHLCV K线</p>
    </div>

    <el-form :inline="true" class="td-panel__form">
      <el-form-item label="Tick 数">
        <el-input-number v-model="nTicks" :min="100" :max="100000" :step="1000" />
      </el-form-item>
      <el-form-item label="聚合频率">
        <el-select v-model="freq" style="width: 120px">
          <el-option label="1 分钟" value="1min" />
          <el-option label="5 分钟" value="5min" />
          <el-option label="15 分钟" value="15min" />
          <el-option label="1 小时" value="1H" />
          <el-option label="日线" value="1D" />
        </el-select>
      </el-form-item>
      <el-form-item label="随机种子">
        <el-input-number v-model="seed" :min="0" :max="999999" />
      </el-form-item>
      <el-form-item>
        <el-button type="primary" :loading="loading" @click="runAnalysis">
          <i class="ri-play-line"></i> 开始聚合
        </el-button>
      </el-form-item>
    </el-form>

    <div v-if="loading" class="td-panel__loading">
      <el-skeleton :rows="4" animated />
    </div>

    <div v-else-if="result" class="td-panel__result">
      <el-row :gutter="16">
        <el-col :span="6">
          <div class="metric-card">
            <div class="metric-card__label">Tick 数</div>
            <div class="metric-card__value">{{ result.n_ticks }}</div>
          </div>
        </el-col>
        <el-col :span="6">
          <div class="metric-card">
            <div class="metric-card__label">K线数</div>
            <div class="metric-card__value">{{ result.n_bars }}</div>
          </div>
        </el-col>
        <el-col :span="6">
          <div class="metric-card">
            <div class="metric-card__label">价格区间</div>
            <div class="metric-card__value">{{ result.price_range.toFixed(4) }}</div>
          </div>
        </el-col>
        <el-col :span="6">
          <div class="metric-card">
            <div class="metric-card__label">总成交量</div>
            <div class="metric-card__value">{{ result.total_volume.toFixed(0) }}</div>
          </div>
        </el-col>
      </el-row>

      <el-alert
        class="td-panel__hint"
        :title="`时间范围: ${result.first_timestamp} → ${result.last_timestamp}，频率 ${result.freq}`"
        type="info"
        :closable="false"
        show-icon
      />
    </div>

    <div v-else class="td-panel__placeholder">
      <el-empty description="设置参数后点击'开始聚合'按钮" />
    </div>
  </div>
</template>

<script setup lang="ts">
  /**
   * TickDataTab — Tick 数据聚合 Tab
   * 通过 API 调用 aggregate_ticks_to_ohlcv（后端用 mock ticks）
   */
  import { ref } from 'vue'
  import { ElMessage } from 'element-plus'
  import { aggregateTicks } from '@/api/quant/advanced'
  import type { TickDataResult } from '@/api/quant/advanced'

  const nTicks = ref(5000)
  const freq = ref('5min')
  const seed = ref(42)
  const loading = ref(false)
  const result = ref<TickDataResult | null>(null)

  const runAnalysis = async () => {
    loading.value = true
    try {
      const res = await aggregateTicks({
        n_ticks: nTicks.value,
        freq: freq.value,
        seed: seed.value
      })
      result.value = res
      ElMessage.success(`Tick 聚合完成：${res.n_bars} 根 K线`)
    } catch (e) {
      ElMessage.error(`Tick 聚合失败：${e instanceof Error ? e.message : '未知错误'}`)
    } finally {
      loading.value = false
    }
  }
</script>

<style lang="scss" scoped>
  .td-panel {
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
