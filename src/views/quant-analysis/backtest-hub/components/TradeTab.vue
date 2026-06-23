<template>
  <div class="bh-tab-stack bh-tab-stack--trade">
    <div v-if="latestBacktestResult" class="bh-result-section glass-card">
      <div class="bh-result-section__header">
        <span class="bh-result-section__title"
          ><i class="ri-pie-chart-2-line"></i> 交易行为概览</span
        >
      </div>
      <TradeSignalChart
        v-if="visualizationSeries.klineData.length"
        :kline="tradeSignalKline"
        :trades="tradeSignalTrades"
      />
      <div class="bh-extension-grid bh-extension-grid--trade">
        <div v-for="card in tradeInsightCards" :key="card.label" class="bh-extension-card">
          <span>{{ card.label }}</span>
          <strong :class="card.tone">{{ card.value }}</strong>
          <p>{{ card.hint }}</p>
        </div>
      </div>
      <div class="bh-trade-chart-grid">
        <div class="glass-subcard bh-chart-card-inline">
          <div class="bh-chart-card__title">单笔盈亏分布</div>
          <div ref="tradePnlChartRef" class="bh-mini-chart"></div>
        </div>
        <div class="glass-subcard bh-chart-card-inline">
          <div class="bh-chart-card__title">持仓天数分布</div>
          <div ref="tradeHoldingChartRef" class="bh-mini-chart"></div>
        </div>
        <div class="glass-subcard bh-chart-card-inline">
          <div class="bh-chart-card__title">买卖方向占比</div>
          <div ref="tradeSideChartRef" class="bh-mini-chart"></div>
        </div>
        <div class="glass-subcard bh-chart-card-inline">
          <div class="bh-chart-card__title">月度交易次数</div>
          <div ref="tradeMonthlyChartRef" class="bh-mini-chart"></div>
        </div>
      </div>
    </div>

    <!-- 交易明细 -->
    <div v-if="latestBacktestResult" class="bh-result-section glass-card">
      <div class="bh-result-section__header">
        <span class="bh-result-section__title">
          <i class="ri-exchange-funds-line"></i>
          交易明细
        </span>
        <div class="bh-result-section__meta">
          <span class="bh-result-meta-tag">{{ tradeList.length }} 条</span>
        </div>
      </div>
      <div class="bh-result-section__body">
        <TradeTable :trades="tradeList" />
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
  import type { PropType } from 'vue'
  import TradeSignalChart from '@/components/quant-analysis/TradeSignalChart.vue'
  import TradeTable from '@/components/quant-analysis/TradeTable.vue'

  const props = defineProps({
    latestBacktestResult: {
      type: Object as PropType<any>,
      default: null
    },
    visualizationSeries: {
      type: Object as PropType<any>,
      required: true
    },
    tradeSignalKline: {
      type: Object as PropType<any>,
      required: true
    },
    tradeSignalTrades: {
      type: Array as PropType<any[]>,
      required: true
    },
    tradeInsightCards: {
      type: Array as PropType<any[]>,
      required: true
    },
    tradeList: {
      type: Array as PropType<any[]>,
      required: true
    },
    // chart refs - passed as Ref<HTMLElement | undefined> from parent
    // Note: type Object does not match Vue Ref (which is a function), so skip type check
    //       and rely on runtime guard (if (!ref.value) return) in each chart render fn
    tradePnlChartRef: {
      type: [Object] as PropType<any>,
      default: undefined
    },
    tradeHoldingChartRef: {
      type: [Object] as PropType<any>,
      default: undefined
    },
    tradeSideChartRef: {
      type: [Object] as PropType<any>,
      default: undefined
    },
    tradeMonthlyChartRef: {
      type: [Object] as PropType<any>,
      default: undefined
    }
  })
</script>
