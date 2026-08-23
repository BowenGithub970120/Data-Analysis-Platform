<!-- 资金利润率分析 Tab 组件 -->
<template>
  <div v-loading="loading" class="tab-content">
    <div class="chart-info">
      <div class="info-item">
        <span class="label">分析周期：</span>
        <span class="value">{{ costStartDate }} 至 {{ costEndDate }} ({{ costTotalDays }}天)</span>
      </div>
      <div class="info-item">
        <span class="label">当前资金利润率：</span>
        <span class="value highlight" :class="currentRateClass">{{ currentRate }}%</span>
      </div>
    </div>

    <div v-if="loading" class="progress-info">
      <ElProgress
        :percentage="loadingTotal > 0 ? Math.round((loadingProgress / loadingTotal) * 100) : 0"
        :format="() => (loadingTotal > 0 ? `${loadingProgress}/${loadingTotal}` : '初始化...')"
        :status="loadingTotal > 0 && loadingProgress >= loadingTotal ? 'success' : ''"
      />
      <div class="progress-text">正在计算资金利润率演变，请稍候...</div>
    </div>

    <div :ref="bindChartRef" class="chart-container"></div>

    <div class="chart-description">
      <div class="desc-title">
        <i class="ri-information-line"></i>
        图表说明
      </div>
      <ul class="desc-list">
        <li>展示随着时间推移（持有期增加），资金利润率如何变化</li>
        <li>业务数据固定，只改变计算日期，模拟时间推移</li>
        <li>随着持有天数增加，资金成本累积，利润率会变化</li>
        <li>资金利润率采用复利年化收益率计算方式</li>
      </ul>
    </div>
  </div>
</template>

<script setup lang="ts">
  const chartRef = defineModel<HTMLElement | undefined>('chartRef')

  const _props = defineProps<{
    loading: boolean
    loadingProgress: number
    loadingTotal: number
    costStartDate: string
    costEndDate: string
    costTotalDays: number
    currentRate: string
    currentRateClass: string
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
