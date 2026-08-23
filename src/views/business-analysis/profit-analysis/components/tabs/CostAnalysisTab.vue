<!-- 成本分析 Tab 组件 -->
<template>
  <div class="tab-content">
    <div class="chart-legend">
      <div class="legend-item" data-type="total">
        <i class="ri-checkbox-blank-circle-fill"></i>
        <span>总成本：¥{{ totalCost }}（每吨 ¥{{ costPerTon }}，每公斤 ¥{{ costPerKg }}）</span>
      </div>
      <div
        v-for="item in displayBreakdown"
        :key="item.name"
        class="legend-item"
        :data-type="item.type"
      >
        <i class="ri-checkbox-blank-circle-fill" :style="{ color: item.color }"></i>
        <span>{{ item.name }}：¥{{ item.amount }}</span>
      </div>
    </div>

    <div class="chart-info">
      <div class="info-item">
        <span class="label">分析周期：</span>
        <span class="value">{{ costStartDate }} 至 {{ costEndDate }}（{{ costTotalDays }}天）</span>
      </div>
    </div>

    <div :ref="bindChartRef" class="chart-container"></div>

    <div class="cost-breakdown">
      <div class="breakdown-title">成本明细（每吨）</div>
      <div class="breakdown-grid">
        <div v-for="item in displayBreakdown" :key="item.name" class="breakdown-item">
          <div class="item-header">
            <span class="item-name" :style="{ color: item.color }">
              <i class="ri-checkbox-blank-circle-fill"></i>
              {{ item.name }}
            </span>
            <span class="item-value"
              >¥{{ (parseFloat(item.amount) / (costTotalDays || 1)).toFixed(2) }}/天</span
            >
          </div>
          <div class="item-bar">
            <div
              class="bar-fill"
              :style="{
                width: (parseFloat(item.amount) / parseFloat(totalCost || '1')) * 100 + '%',
                backgroundColor: item.color
              }"
            ></div>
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
        <li><strong>堆叠面积图</strong>展示各项成本随时间的累积变化，总成本 = ∑各项成本</li>
        <li><strong>切换视图</strong>：可在「总成本」「每吨成本」「占比」之间切换</li>
        <li><strong>切换单位</strong>：可在「吨」「公斤」之间切换</li>
        <li><strong>面积高度</strong>代表成本金额，可以直观对比各项成本的大小</li>
        <li><strong>成本趋势</strong>：随着持有天数增加，资金成本、仓储成本会持续累积</li>
      </ul>
    </div>
  </div>
</template>

<script setup lang="ts">
  import type { CostItem } from '../../composables/sharedChartTypes'

  const _chartMode = defineModel<'total' | 'perTon' | 'percentage'>('chartMode', {
    required: true
  })
  const _weightUnit = defineModel<'ton' | 'kg'>('weightUnit', {
    required: true
  })
  const chartRef = defineModel<HTMLElement | undefined>('chartRef')

  const _props = defineProps<{
    costStartDate: string
    costEndDate: string
    costTotalDays: number
    totalCost: string
    costPerTon: string
    costPerKg: string
    displayBreakdown: CostItem[]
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

  .chart-legend {
    display: flex;
    flex-wrap: wrap;
    gap: 16px;
    padding: 16px;
    margin-bottom: 20px;
    background: var(--el-fill-color-light);
    border-radius: 8px;

    .legend-item {
      display: flex;
      gap: 6px;
      align-items: center;
      font-size: 14px;
      color: var(--el-text-color-secondary);

      i {
        font-size: 12px;
        color: var(--el-color-primary);
      }

      &[data-type='total'] {
        font-weight: 600;
        color: var(--el-text-color-primary);
      }
    }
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
      }
    }
  }

  .chart-container {
    width: 100%;
    height: 400px;
    margin-bottom: 24px;
  }

  .cost-breakdown {
    margin-bottom: 24px;

    .breakdown-title {
      padding-left: 12px;
      margin-bottom: 16px;
      font-size: 16px;
      font-weight: 600;
      color: var(--el-text-color-primary);
      border-left: 4px solid var(--el-color-primary);
    }

    .breakdown-grid {
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(250px, 1fr));
      gap: 12px;
    }

    .breakdown-item {
      padding: 12px;
      background: var(--el-fill-color-light);
      border-radius: 8px;

      .item-header {
        display: flex;
        align-items: center;
        justify-content: space-between;
        margin-bottom: 8px;

        .item-name {
          display: flex;
          gap: 6px;
          align-items: center;
          font-size: 14px;
          font-weight: 500;

          i {
            font-size: 10px;
          }
        }

        .item-value {
          font-size: 14px;
          font-weight: 600;
          color: var(--el-text-color-primary);
        }
      }

      .item-bar {
        height: 6px;
        overflow: hidden;
        background: var(--el-fill-color);
        border-radius: var(--radius-xs);

        .bar-fill {
          height: 100%;
          border-radius: var(--radius-xs);
          transition: width 0.6s ease;
        }
      }
    }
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
</style>
