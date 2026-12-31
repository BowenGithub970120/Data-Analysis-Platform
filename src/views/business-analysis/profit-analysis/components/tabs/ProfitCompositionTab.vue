<!-- 总利润构成分析 Tab 组件 -->
<template>
  <div v-loading="loading" class="profit-composition">
    <div class="analysis-verdict" :class="isNegative ? 'is-warn' : 'is-ok'">
      <i :class="isNegative ? 'ri-error-warning-line' : 'ri-checkbox-circle-line'"></i>
      <span>
        实际净利润 <b>¥{{ actualNetProfit }}</b
        >，其中资金收益 <b>¥{{ fundRevenue }}</b
        >；结算日
        {{ calculationDateDisplay }}
      </span>
    </div>

    <div v-if="loading" class="progress-info">
      <ElProgress
        :percentage="loadingTotal > 0 ? Math.round((loadingProgress / loadingTotal) * 100) : 0"
        :format="() => (loadingTotal > 0 ? `${loadingProgress}/${loadingTotal}` : '初始化...')"
        :status="loadingTotal > 0 && loadingProgress >= loadingTotal ? 'success' : ''"
      />
      <div class="progress-text">正在计算利润构成演变，请稍候...</div>
    </div>

    <div class="analysis-grid">
      <AnalysisCard title="利润构成走势" :sub="rangeLabel">
        <div :ref="bindChartRef" class="analysis-chart"></div>
      </AnalysisCard>

      <AnalysisCard title="构成明细" :sub="`结算日 ${calculationDateDisplay}`">
        <div v-for="item in profitBreakdown" :key="item.name" class="analysis-row">
          <span class="analysis-row__name">
            <i :style="{ backgroundColor: item.color }"></i>
            {{ item.name }}
          </span>
          <span class="analysis-row__bar">
            <span
              class="analysis-row__fill"
              :style="{
                width: `${Math.abs(parseFloat(item.percentage))}%`,
                backgroundColor: item.color
              }"
            ></span>
          </span>
          <span class="analysis-row__value" :class="{ 'is-negative': parseFloat(item.amount) < 0 }">
            ¥{{ item.amount }}
          </span>
        </div>

        <div class="analysis-row analysis-row--total">
          <span class="analysis-row__name">实际净利润</span>
          <span class="analysis-row__bar"></span>
          <span class="analysis-row__value">¥{{ actualNetProfit }}</span>
        </div>

        <div class="analysis-metric">
          <span class="analysis-metric__label">实际净利润</span>
          <span class="analysis-metric__value" :class="profitTone">¥{{ actualNetProfit }}</span>
        </div>
        <div class="analysis-metric">
          <span class="analysis-metric__label">资金收益</span>
          <span class="analysis-metric__value">¥{{ fundRevenue }}</span>
        </div>
        <div v-if="businessMode === '代理'" class="analysis-metric">
          <span class="analysis-metric__label">服务费收益</span>
          <span class="analysis-metric__value">¥{{ clientServiceFeeRevenue }}</span>
        </div>
        <div v-if="businessMode === '代理'" class="analysis-metric">
          <span class="analysis-metric__label">汇率优惠收益</span>
          <span class="analysis-metric__value">¥{{ exchangeRateBenefit }}</span>
        </div>
        <div v-if="businessMode === '代理'" class="analysis-metric">
          <span class="analysis-metric__label">其他费用收益</span>
          <span class="analysis-metric__value">¥{{ otherFeesRevenue }}</span>
        </div>
        <div v-if="businessMode === '代理'" class="analysis-metric">
          <span class="analysis-metric__label">仓储费用收益</span>
          <span class="analysis-metric__value">¥{{ warehouseFeesRevenue }}</span>
        </div>
        <div class="analysis-metric">
          <span class="analysis-metric__label">分析周期</span>
          <span class="analysis-metric__value">{{ rangeLabel }}</span>
        </div>
        <div class="analysis-metric">
          <span class="analysis-metric__label">持有天数</span>
          <span class="analysis-metric__value">{{ costTotalDays }} 天</span>
        </div>

        <p class="analysis-note">
          实际净利润 = 净利润 + 资金收益；代理模式另含服务费、汇率优惠、其他费用与仓储费用收益。
        </p>
      </AnalysisCard>
    </div>
  </div>
</template>

<script setup lang="ts">
  import { computed } from 'vue'
  import type { ProfitBreakdownItem } from '../../composables/sharedChartTypes'
  import AnalysisCard from '../analysis/AnalysisCard.vue'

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

  const isNegative = computed(() => _props.actualProfitClass === 'negative')

  /** 指标色：沿用 existing actualProfitClass 的正负判定，不新增计算 */
  const profitTone = computed(() => {
    if (_props.actualProfitClass === 'positive') return 'is-up'
    if (_props.actualProfitClass === 'negative') return 'is-down'
    return ''
  })

  const rangeLabel = computed(() => {
    const start = _props.costStartDate || '-'
    const end = _props.costEndDate || '-'
    return `${start} – ${end}`
  })

  /** 将 DOM 元素绑定到 chartRef（通过 defineModel 双向绑定） */
  // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
  const bindChartRef = (el: any): void => {
    if (el) {
      chartRef.value = el as HTMLElement
    }
  }
</script>

<style scoped lang="scss">
  @use '../../styles/analysis.scss' as *;

  // 负值金额：仅本 Tab 需要的语义色
  .analysis-row__value.is-negative {
    color: var(--state-error);
  }

  // 计算进度：细进度条 + 一行说明，避免遮挡图表
  .progress-info {
    padding: 12px 14px;
    margin-bottom: 14px;
    background: var(--default-box-color);
    border: 1px solid var(--default-border);
    border-radius: 8px;

    :deep(.el-progress__text) {
      min-width: 56px;
      font-size: 12px !important;
      font-variant-numeric: tabular-nums;
      color: var(--art-gray-600);
    }

    :deep(.el-progress-bar__inner) {
      background: var(--art-primary);
    }
  }

  .progress-text {
    margin-top: 8px;
    font-size: 11.5px;
    color: var(--art-gray-500);
  }
</style>
