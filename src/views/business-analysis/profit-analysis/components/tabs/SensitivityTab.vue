<!-- 敏感性分析 Tab 组件 -->
<template>
  <div v-loading="loading" class="tab-content">
    <div class="chart-info">
      <div class="info-item">
        <span class="label">分析周期：</span>
        <span class="value">{{ costStartDate }} 至 {{ costEndDate }} ({{ costTotalDays }}天)</span>
      </div>
    </div>

    <div class="sensitivity-config">
      <div class="config-title">分析配置</div>
      <div class="config-items">
        <div class="config-item">
          <span class="label">变化幅度：</span>
          <ElInputNumber
            v-model="sensitivityConfig.delta"
            :min="0.01"
            :max="0.5"
            :step="0.01"
            :precision="2"
            size="small"
            style="width: 120px"
          />
          <span class="unit">（{{ (sensitivityConfig.delta * 100).toFixed(0) }}%）</span>
        </div>
        <div class="config-item">
          <ElCheckbox v-model="sensitivityConfig.useCentralDifference"> 使用中心差分法 </ElCheckbox>
        </div>
        <div class="config-item">
          <span class="label">采样间隔：</span>
          <ElInputNumber
            v-model="sensitivityConfig.sampleInterval"
            :min="1"
            :max="30"
            size="small"
            style="width: 100px"
          />
          <span class="unit">天</span>
        </div>
        <div class="config-item">
          <span class="label">分析指标：</span>
          <ElRadioGroup v-model="sensitivityTarget" size="small">
            <ElRadioButton value="fundProfitRate">资金利润率</ElRadioButton>
            <ElRadioButton value="netProfit">净利润</ElRadioButton>
            <ElRadioButton value="profitRate">净利润率</ElRadioButton>
          </ElRadioGroup>
        </div>
        <div class="config-item">
          <span class="label">显示指标：</span>
          <ElRadioGroup v-model="displayMetric" size="small">
            <ElRadioButton value="elasticity">弹性系数</ElRadioButton>
            <ElRadioButton value="absoluteImpact">绝对影响</ElRadioButton>
          </ElRadioGroup>
        </div>
        <div class="config-item">
          <ElButton type="primary" size="small" @click="$emit('recalculate')"> 重新计算 </ElButton>
        </div>
      </div>
    </div>

    <div class="sensitivity-info">
      <div class="info-card">
        <div class="card-title">敏感性分析说明</div>
        <div class="card-content">
          <strong>分析指标</strong>：
          <br />
          • <strong>资金利润率</strong>：成本变化对资金利润率的影响（相对收益率）
          <br />
          • <strong>净利润</strong>：成本变化对净利润的影响（绝对收益额）
          <br />
          • <strong>净利润率</strong>：成本变化对净利润率的影响（收益占比）
          <br />
          <br />
          <strong>显示指标</strong>：
          <br />
          • <strong>弹性系数</strong>：成本变化1%时，目标指标变化的百分比（相对影响）
          <br />
          • <strong>绝对影响</strong>：成本变化{{
            (sensitivityConfig.delta * 100).toFixed(0)
          }}%时，目标指标变化的绝对值
          <br />
          <br />
          图表展示各成本项的敏感性如何随时间变化
        </div>
      </div>
    </div>

    <div v-if="loading" class="progress-info">
      <ElProgress
        :percentage="loadingTotal > 0 ? Math.round((loadingProgress / loadingTotal) * 100) : 0"
        :format="() => (loadingTotal > 0 ? `${loadingProgress}/${loadingTotal}` : '初始化...')"
        :status="loadingTotal > 0 && loadingProgress >= loadingTotal ? 'success' : ''"
      />
      <div class="progress-text"
        >正在计算成本敏感性，请稍候...（{{ loadingProgress }}/{{
          loadingTotal > 0 ? loadingTotal : '...'
        }}）</div
      >
    </div>

    <div :ref="bindChartRef" class="chart-container"></div>

    <div class="chart-description">
      <div class="desc-title">
        <i class="ri-information-line"></i>
        图表说明
      </div>
      <ul class="desc-list">
        <li>展示各成本项对不同指标的敏感性如何随时间变化</li>
        <li>可选择分析指标：资金利润率、净利润、利润率</li>
        <li>敏感性系数越高，说明该成本对目标指标的影响越大</li>
        <li>可以切换显示弹性系数或绝对影响两种指标</li>
        <li>使用中心差分法计算，数值更准确</li>
      </ul>
    </div>
  </div>
</template>

<script setup lang="ts">
  import type { SensitivityConfig } from '../../utils/sensitivityAnalysis'

  const chartRef = defineModel<HTMLElement | undefined>('chartRef')
  const sensitivityTarget = defineModel<'fundProfitRate' | 'netProfit' | 'profitRate'>(
    'sensitivityTarget',
    { required: true }
  )
  const displayMetric = defineModel<'elasticity' | 'absoluteImpact'>('displayMetric', {
    required: true
  })

  const sensitivityConfig = defineModel<SensitivityConfig>('sensitivityConfig', { required: true })

  const _props = defineProps<{
    loading: boolean
    loadingProgress: number
    loadingTotal: number
    costStartDate: string
    costEndDate: string
    costTotalDays: number
  }>()

  defineEmits<{
    recalculate: []
  }>()

  /** 将 DOM 元素绑定到 chartRef（通过 defineModel 双向绑定） */
  // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
  const bindChartRef = (el: any): void => {
    if (el) {
      chartRef.value = el as HTMLElement
    }
  }
</script>

<style scoped lang="scss">
  .tab-content {
    min-height: 400px;
  }

  .chart-info {
    display: flex;
    flex-wrap: wrap;
    gap: 40px;
    padding: 16px;
    margin-bottom: 20px;
    background: var(--el-fill-color-light);
    border-radius: 8px;

    .info-item {
      display: flex;
      gap: 8px;
      align-items: center;

      .label {
        font-size: 14px;
        color: var(--el-text-color-secondary);
      }

      .value {
        font-size: 16px;
        font-weight: 600;
        color: var(--el-text-color-primary);

        &.highlight {
          font-size: 20px;

          &.positive {
            color: var(--el-color-success);
          }

          &.negative {
            color: var(--el-color-danger);
          }
        }
      }
    }
  }

  .sensitivity-config {
    padding: 16px;
    margin-bottom: 20px;
    background: var(--el-fill-color-light);
    border-radius: 8px;

    .config-title {
      margin-bottom: 12px;
      font-size: 15px;
      font-weight: 600;
      color: var(--el-text-color-primary);
    }

    .config-items {
      display: flex;
      flex-wrap: wrap;
      gap: 24px;
      align-items: center;

      .config-item {
        display: flex;
        gap: 8px;
        align-items: center;

        .label {
          font-size: 14px;
          color: var(--el-text-color-secondary);
        }

        .unit {
          font-size: 13px;
          color: var(--el-text-color-secondary);
        }
      }
    }
  }

  .sensitivity-info {
    margin-bottom: 20px;

    .info-card {
      padding: 16px;
      background: linear-gradient(135deg, #e0f7fa 0%, #e1bee7 100%);
      border-radius: 8px;

      .card-title {
        margin-bottom: 8px;
        font-size: 15px;
        font-weight: 600;
        color: var(--el-text-color-primary);
      }

      .card-content {
        font-size: 14px;
        line-height: 1.6;
        color: var(--el-text-color-secondary);
      }
    }
  }

  .chart-container {
    width: 100%;
    height: 400px;
    margin-bottom: 24px;
  }

  .chart-description {
    padding: 16px;
    background: var(--el-fill-color-light);
    border-left: 4px solid var(--el-color-primary);
    border-radius: 8px;

    .desc-title {
      display: flex;
      gap: 8px;
      align-items: center;
      margin-bottom: 12px;
      font-size: 15px;
      font-weight: 600;
      color: var(--el-text-color-primary);

      i {
        font-size: 18px;
        color: var(--el-color-primary);
      }
    }

    .desc-list {
      padding-left: 24px;
      margin: 0;
      font-size: 14px;
      line-height: 1.8;
      color: var(--el-text-color-secondary);

      li {
        margin-bottom: 4px;
      }
    }
  }

  .progress-info {
    padding: 16px 20px;
    margin: 12px 0 20px;
    background: var(--el-fill-color-light);
    border: 1px solid var(--el-border-color-light);
    border-radius: var(--radius-lg);

    .el-progress {
      margin-bottom: 10px;

      :deep(.el-progress-bar__outer) {
        background: var(--el-fill-color);
        border-radius: 8px;
      }

      :deep(.el-progress-bar__inner) {
        background: linear-gradient(
          90deg,
          var(--el-color-primary-light-3),
          var(--el-color-primary)
        );
        border-radius: 8px;
        transition: width 0.3s ease;
      }

      :deep(.el-progress__text) {
        min-width: 60px;
        font-size: 13px !important;
        font-weight: 600;
        color: var(--el-color-primary);
      }
    }

    .progress-text {
      display: flex;
      gap: 8px;
      align-items: center;
      font-size: 13px;
      color: var(--el-text-color-secondary);

      &::before {
        display: inline-block;
        flex-shrink: 0;
        width: 8px;
        height: 8px;
        content: '';
        background: var(--el-color-primary);
        border-radius: 50%;
        animation: pulse 1.2s ease-in-out infinite;
      }
    }
  }

  @keyframes pulse {
    0%,
    100% {
      opacity: 1;
      transform: scale(1);
    }

    50% {
      opacity: 0.4;
      transform: scale(0.7);
    }
  }
</style>
