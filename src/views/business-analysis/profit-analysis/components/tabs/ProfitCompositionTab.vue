<!-- 总利润构成分析 Tab 组件 -->
<template>
  <div v-loading="loading" class="tab-content">
    <div class="chart-info profit-info">
      <div class="info-item">
        <span class="label">分析周期：</span>
        <span class="value">{{ costStartDate }} 至 {{ costEndDate }} ({{ costTotalDays }}天)</span>
      </div>
      <div class="info-item">
        <span class="label">结算日：</span>
        <span class="value">{{ calculationDateDisplay }}</span>
      </div>
      <div class="info-item">
        <span class="label">实际净利润：</span>
        <span class="value highlight" :class="actualProfitClass">¥{{ actualNetProfit }}</span>
      </div>
      <div v-if="businessMode === '代理'" class="info-item">
        <span class="label">服务费收益：</span>
        <span class="value highlight positive">¥{{ clientServiceFeeRevenue }}</span>
      </div>
      <div v-if="businessMode === '代理'" class="info-item">
        <span class="label">汇率优惠收益：</span>
        <span class="value">¥{{ exchangeRateBenefit }}</span>
      </div>
      <div v-if="businessMode === '代理'" class="info-item">
        <span class="label">其他费用收益：</span>
        <span class="value">¥{{ otherFeesRevenue }}</span>
      </div>
      <div v-if="businessMode === '代理'" class="info-item">
        <span class="label">仓储费用收益：</span>
        <span class="value">¥{{ warehouseFeesRevenue }}</span>
      </div>
      <div class="info-item">
        <span class="label">资金收益：</span>
        <span class="value highlight positive">¥{{ fundRevenue }}</span>
      </div>
    </div>

    <div v-if="loading" class="progress-info">
      <ElProgress
        :percentage="loadingTotal > 0 ? Math.round((loadingProgress / loadingTotal) * 100) : 0"
        :format="() => (loadingTotal > 0 ? `${loadingProgress}/${loadingTotal}` : '初始化...')"
        :status="loadingTotal > 0 && loadingProgress >= loadingTotal ? 'success' : ''"
      />
      <div class="progress-text">正在计算利润构成演变，请稍候...</div>
    </div>

    <div :ref="bindChartRef" class="chart-container"></div>

    <div class="profit-breakdown">
      <div class="breakdown-title">
        利润构成明细
        <span class="breakdown-subtitle">（结算日：{{ calculationDateDisplay }}）</span>
      </div>
      <div class="breakdown-grid">
        <div v-for="item in profitBreakdown" :key="item.name" class="breakdown-item">
          <div class="item-header">
            <span class="item-name" :style="{ color: item.color }">
              <i class="ri-checkbox-blank-circle-fill"></i>
              {{ item.name }}
            </span>
            <span class="item-amount" :class="{ 'negative-amount': parseFloat(item.amount) < 0 }"
              >¥{{ item.amount }}</span
            >
          </div>
          <div class="item-bar">
            <div
              class="bar-fill"
              :style="{
                width: Math.abs(parseFloat(item.percentage)) + '%',
                backgroundColor: item.color
              }"
            ></div>
          </div>
          <div class="item-footer">
            <span class="item-percentage">{{ item.percentage }}%</span>
            <span class="item-desc">{{ item.description }}</span>
          </div>
        </div>
      </div>
    </div>

    <div class="chart-description">
      <div class="desc-title">
        <i class="ri-information-line"></i>
        图表说明
      </div>
      <ul class="desc-list">
        <li
          ><strong>实际净利润</strong> = 净利润 +
          资金收益（代理模式包含服务费收益、汇率优惠收益、其他费用收益、仓储费用收益）</li
        >
        <li><strong>堆叠面积图</strong>展示各项收益随时间的累积变化，总高度代表实际净利润</li>
        <li><strong>资金收益</strong>随持有期增加而增加（收款资金占用收益）</li>
        <li><strong>代理模式</strong>的服务费收益也随时间累积（按资金占用计息）</li>
        <li
          ><strong>汇率优惠收益</strong
          >：不勾选"使用优惠汇率"时，按普通汇率向客户收费但实际享受优惠的差额</li
        >
        <li><strong>其他费用收益</strong>：向客户收取的其他费用 - (银行费用 + 清关费用)</li>
        <li><strong>仓储费用收益</strong>：向客户收取的仓储费 - 实际仓储成本</li>
      </ul>
    </div>
  </div>
</template>

<script setup lang="ts">
  import type { ProfitBreakdownItem } from '../../composables/sharedChartTypes'

  const chartRef = defineModel<HTMLElement | undefined>('chartRef')

  const _props = defineProps<{
    loading: boolean
    loadingProgress: number
    loadingTotal: number
    costStartDate: string
    costEndDate: string
    costTotalDays: number
    calculationDateDisplay: string
    businessMode: string
    clientServiceFeeRevenue: string
    exchangeRateBenefit: string
    otherFeesRevenue: string
    warehouseFeesRevenue: string
    actualNetProfit: string
    actualProfitClass: string
    fundRevenue: string
    profitBreakdown: ProfitBreakdownItem[]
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

    &.profit-info {
      background: linear-gradient(
        135deg,
        var(--el-color-success-light-9) 0%,
        var(--el-color-success-light-7) 100%
      );
      border: 1px solid var(--el-color-success-light-5);
    }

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

  .profit-breakdown {
    .breakdown-title {
      display: flex;
      gap: 8px;
      align-items: center;
      padding-left: 12px;
      margin-bottom: 16px;
      font-size: 16px;
      font-weight: 600;
      color: var(--el-text-color-primary);
      border-left: 4px solid var(--el-color-primary);

      .breakdown-subtitle {
        font-size: 14px;
        font-weight: 400;
        color: var(--el-text-color-secondary);
      }
    }

    .breakdown-grid {
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(300px, 1fr));
      gap: 16px;
    }

    .breakdown-item {
      padding: 16px;
      background: var(--el-fill-color-light);
      border-radius: 8px;
      transition: all 0.3s;

      &:hover {
        box-shadow: var(--shadow-md);
        transform: translateY(-2px);
      }

      .item-header {
        display: flex;
        align-items: center;
        justify-content: space-between;
        margin-bottom: 12px;

        .item-name {
          display: flex;
          gap: 6px;
          align-items: center;
          font-size: 14px;
          font-weight: 600;

          i {
            font-size: 12px;
          }
        }

        .item-amount {
          font-size: 16px;
          font-weight: 700;
          color: var(--el-text-color-primary);

          &.negative-amount {
            color: var(--el-color-danger);
          }
        }
      }

      .item-bar {
        height: 8px;
        margin-bottom: 8px;
        overflow: hidden;
        background: var(--el-fill-color);
        border-radius: 4px;

        .bar-fill {
          height: 100%;
          border-radius: 4px;
          transition: width 0.6s ease;
        }
      }

      .item-footer {
        display: flex;
        align-items: center;
        justify-content: space-between;
        font-size: 12px;

        .item-percentage {
          font-weight: 600;
          color: var(--el-text-color-primary);
        }

        .item-type {
          padding: 2px 8px;
          font-size: 11px;
          color: var(--el-color-info);
          background: var(--el-color-info-light-9);
          border-radius: 4px;
        }

        .item-desc {
          font-size: 11px;
          color: var(--el-text-color-secondary);
        }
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
