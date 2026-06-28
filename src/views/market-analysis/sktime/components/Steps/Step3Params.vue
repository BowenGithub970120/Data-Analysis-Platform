<template>
  <div class="sktime-step-content">
    <!-- 当前模型信息 -->
    <div class="art-custom-card">
      <div class="sktime-card-header">
        <h3>⚙️ 参数配置</h3>
        <el-button size="small" @click="showDynamicForm = true">
          <el-icon><Edit /></el-icon>
          完整参数表单
        </el-button>
      </div>

      <div class="step3-model-info">
        <div class="model-badge">
          <div class="model-badge__dot" :style="{ background: currentModelColor }" />
          <span class="model-badge__name">{{ modelStore.currentModelLabel }}</span>
        </div>
        <div class="model-badge__key">{{ modelStore.selectedModel }}</div>
      </div>
    </div>

    <!-- 快速参数调整 -->
    <div class="art-custom-card">
      <div class="sktime-card-header">
        <h3>🎛️ 常用参数</h3>
      </div>

      <div class="step3-params-grid">
        <!-- 预测步长 -->
        <div class="param-item">
          <label class="param-item__label">预测步长 (horizon)</label>
          <el-input-number
            v-model="executionStore.horizon"
            :min="1"
            :max="52"
            size="default"
            controls-position="right"
          />
          <small>预测未来多少个周期的值</small>
        </div>

        <!-- 缺失值填充 -->
        <div class="param-item">
          <label class="param-item__label">缺失值填充</label>
          <el-select
            v-model="executionStore.preprocessFillMethod"
            size="default"
            style="width: 100%"
          >
            <el-option label="插值 (interpolate)" value="interpolate" />
            <el-option label="前向填充 (ffill)" value="ffill" />
            <el-option label="后向填充 (bfill)" value="bfill" />
            <el-option label="零填充 (zero)" value="zero" />
          </el-select>
          <small>如何处理时间序列中的缺失值</small>
        </div>

        <!-- 差分阶数 -->
        <div class="param-item">
          <label class="param-item__label">差分阶数 (difference)</label>
          <el-input-number
            v-model="executionStore.preprocessDifferenceOrder"
            :min="0"
            :max="3"
            size="default"
            controls-position="right"
          />
          <small>0=原始序列, 1=一阶差分, 2=二阶差分</small>
        </div>

        <!-- 自动调参 -->
        <div class="param-item">
          <label class="param-item__label">自动调参</label>
          <el-switch v-model="executionStore.autoTuneEnabled" />
          <small>自动搜索最优超参数组合</small>
        </div>

        <!-- 回测开关 -->
        <div class="param-item">
          <label class="param-item__label">回测验证</label>
          <el-switch v-model="executionStore.backtestConfig.enabled" />
          <small>使用历史窗口验证模型性能</small>
        </div>

        <!-- 置信区间 -->
        <div class="param-item">
          <label class="param-item__label">置信区间</label>
          <el-switch v-model="executionStore.showConfidenceInterval" />
          <small>图表中显示预测置信带</small>
        </div>
      </div>
    </div>

    <!-- 执行策略 -->
    <div class="art-custom-card">
      <div class="sktime-card-header">
        <h3>🚀 执行策略</h3>
      </div>

      <div class="step3-strategy-grid">
        <div class="strategy-card" :class="{ 'is-active': executionStore.autoTuneEnabled }">
          <div class="strategy-card__icon">🎯</div>
          <div>
            <strong>自动调参</strong>
            <p>系统自动搜索最优参数组合</p>
          </div>
          <el-switch v-model="executionStore.autoTuneEnabled" size="small" />
        </div>
        <div class="strategy-card">
          <div class="strategy-card__icon">📊</div>
          <div>
            <strong>多模型对比</strong>
            <p>同时对比 {{ executionStore.maxModelCount }} 个模型</p>
          </div>
          <el-input-number
            v-model="executionStore.maxModelCount"
            :min="1"
            :max="12"
            size="small"
            controls-position="right"
          />
        </div>
        <div class="strategy-card">
          <div class="strategy-card__icon">🏆</div>
          <div>
            <strong>自动应用最优</strong>
            <p>完成后自动切换到最优模型</p>
          </div>
          <el-switch v-model="executionStore.autoApplyBestModel" size="small" />
        </div>
      </div>
    </div>

    <!-- 步骤导航 -->
    <div class="step-nav">
      <el-button @click="emit('prev')">
        <el-icon><ArrowLeft /></el-icon>
        上一步
      </el-button>
      <el-button type="primary" @click="emit('next')">
        下一步：执行分析
        <el-icon><ArrowRight /></el-icon>
      </el-button>
    </div>
  </div>
</template>

<script setup lang="ts">
  import { computed, ref } from 'vue'
  import { Edit, ArrowLeft, ArrowRight } from '@element-plus/icons-vue'
  import {
    useMarketSktimeModelStore,
    useMarketSktimeExecutionStore
  } from '@/store/modules/market-sktime'

  const emit = defineEmits<{ prev: []; next: [] }>()

  const modelStore = useMarketSktimeModelStore()
  const executionStore = useMarketSktimeExecutionStore()
  const showDynamicForm = ref(false)

  const MODEL_COLORS = [
    'var(--art-primary)',
    'var(--art-warning)',
    '#43d9ad',
    'var(--art-error)',
    '#845ef7',
    '#20c997',
    'var(--art-error)',
    '#748ffc'
  ]

  const currentModelColor = computed(() => {
    const idx = (modelStore.selectedModel || '').length % MODEL_COLORS.length
    return MODEL_COLORS[idx]
  })
</script>

<style scoped lang="scss">
  @use '../Steps/shared' as *;

  .step3-model-info {
    display: flex;
    gap: 12px;
    align-items: center;
    margin-top: 4px;
  }

  .model-badge {
    display: flex;
    gap: 8px;
    align-items: center;

    &__dot {
      width: 10px;
      height: 10px;
      border-radius: 50%;
    }

    &__name {
      font-size: 14px;
      font-weight: 700;
      color: var(--el-text-color-primary);
    }

    &__key {
      padding: 2px 8px;
      font-size: 11px;
      color: var(--el-text-color-placeholder);
      background: var(--el-fill-color-light);
      border-radius: 6px;
    }
  }

  .step3-params-grid {
    display: grid;
    grid-template-columns: repeat(auto-fill, minmax(200px, 1fr));
    gap: 16px;
  }

  .param-item {
    display: flex;
    flex-direction: column;
    gap: 6px;

    &__label {
      font-size: 12px;
      font-weight: 600;
      color: var(--el-text-color-secondary);
    }

    small {
      font-size: 10px;
      line-height: 1.4;
      color: var(--el-text-color-placeholder);
    }
  }

  .step3-strategy-grid {
    display: flex;
    flex-direction: column;
    gap: 10px;
  }

  .strategy-card {
    display: flex;
    gap: 12px;
    align-items: center;
    padding: 12px 14px;
    background: var(--el-fill-color-lighter);
    border: 1px solid var(--el-border-color-light);
    border-radius: 12px;
    transition: all 0.15s;

    &.is-active {
      background: color-mix(in srgb, var(--el-color-primary) 4%, transparent);
      border-color: color-mix(in srgb, var(--el-color-primary) 30%, var(--el-border-color-light));
    }

    &__icon {
      flex-shrink: 0;
      font-size: 20px;
    }

    div {
      flex: 1;

      strong {
        font-size: 13px;
        font-weight: 600;
        color: var(--el-text-color-primary);
      }

      p {
        margin: 2px 0 0;
        font-size: 11px;
        color: var(--el-text-color-placeholder);
      }
    }
  }

  .step-nav {
    display: flex;
    align-items: center;
    justify-content: space-between;
  }
</style>
