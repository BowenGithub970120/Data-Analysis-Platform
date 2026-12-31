<template>
  <div class="bh-tab-stack bh-tab-stack--overview">
    <!-- 失败明细（失败态可见） -->
    <div v-if="latestTaskFailureList.length" class="bh-task-failure-list glass-subcard">
      <div class="bh-result-section__header bh-result-section__header--inner">
        <span class="bh-result-section__title">
          <i class="ri-error-warning-line"></i>
          失败明细
        </span>
        <div class="bh-result-section__meta">
          <span class="bh-result-meta-tag">{{ latestTaskFailureList.length }} 条</span>
        </div>
      </div>
      <ul class="bh-task-failure-items">
        <li v-for="(item, index) in latestTaskFailureList" :key="`${index}-${item}`">{{ item }}</li>
      </ul>
      <p v-if="latestFailureHint" class="bh-task-failure-hint">{{ latestFailureHint }}</p>
    </div>

    <!-- 详细结果：只展示与证据带不重复的增量指标 -->
    <div v-if="latestBacktestResult" class="bh-result-section glass-card">
      <div class="bh-result-section__header">
        <span class="bh-result-section__title">
          <i class="ri-line-chart-line"></i>
          详细结果
        </span>
        <div class="bh-result-section__meta">
          <span class="bh-result-meta-tag">{{ latestBacktestResult.strategyName }}</span>
          <span class="bh-result-meta-tag">{{ latestBacktestResult.stockCode }}</span>
          <span class="bh-result-meta-tag bh-result-meta-tag--date">
            {{ latestBacktestResult.startDate }} ~ {{ latestBacktestResult.endDate }}
          </span>
        </div>
      </div>

      <div v-if="lastRunSummary" class="bh-run-meta" aria-label="本次运行元信息">
        <span class="bh-run-meta__item"
          >本次模式 <strong>{{ lastRunSummary.mode }}</strong></span
        >
        <span class="bh-run-meta__item"
          >标的数量 <strong>{{ lastRunSummary.count }}</strong></span
        >
        <span class="bh-run-meta__item">
          平均收益
          <strong :class="lastRunSummary.avgReturn >= 0 ? 'up' : 'down'">
            {{ formatPercent(lastRunSummary.avgReturn) }}
          </strong>
        </span>
        <span class="bh-run-meta__item">
          正收益标的占比 <strong>{{ lastRunSummary.winRate.toFixed(1) }}%</strong>
        </span>
        <span class="bh-run-meta__item"
          >最优标的 <strong>{{ lastRunSummary.bestSymbol }}</strong></span
        >
        <span class="bh-run-meta__item"
          >最差标的 <strong>{{ lastRunSummary.worstSymbol }}</strong></span
        >
      </div>

      <div class="bh-kpi-grid bh-kpi-grid--incremental">
        <div class="bh-kpi-card">
          <div class="bh-kpi-card__label"><i class="ri-scales-3-line"></i>超额收益</div>
          <div
            class="bh-kpi-card__value"
            :class="Number(latestBacktestResult.relativeReturn || 0) >= 0 ? 'up' : 'down'"
          >
            {{ formatPercent(Number(latestBacktestResult.relativeReturn || 0)) }}
          </div>
        </div>
        <div class="bh-kpi-card">
          <div class="bh-kpi-card__label"><i class="ri-line-chart-line"></i>年化收益</div>
          <div
            class="bh-kpi-card__value"
            :class="latestBacktestResult.annualReturn >= 0 ? 'up' : 'down'"
          >
            {{ formatPercent(latestBacktestResult.annualReturn) }}
          </div>
        </div>
        <div class="bh-kpi-card">
          <div class="bh-kpi-card__label"><i class="ri-focus-3-line"></i>盈亏比</div>
          <div class="bh-kpi-card__value">{{
            formatRatio(latestBacktestResult.profitLossRatio)
          }}</div>
        </div>
      </div>
    </div>

    <!-- 回测可视化 -->
    <div v-if="latestBacktestResult" class="bh-result-section glass-card">
      <div class="bh-result-section__header">
        <span class="bh-result-section__title">
          <i class="ri-candle-line"></i>
          回测可视化
        </span>
        <div class="bh-result-section__meta">
          <span class="bh-result-meta-tag">主题联动</span>
          <span class="bh-result-meta-tag">策略信号 / 净值/ 资金</span>
        </div>
      </div>

      <div class="bh-viz-grid">
        <div class="glass-subcard bh-chart-card-inline bh-chart-card-inline--large">
          <div class="bh-chart-card__title">标的 K 线与交易信号</div>
          <template v-if="visualizationSeries.klineData.length">
            <TradeSignalChart :kline="tradeSignalKline" :trades="tradeSignalTrades" />
          </template>
          <div v-else class="bh-chart-empty-inline">暂无可展示的 K 线交易信号数据</div>
        </div>

        <div class="glass-subcard bh-chart-card-inline bh-chart-card-inline--large">
          <div class="bh-chart-card__title">策略净值与基准对比</div>
          <div v-if="latestBacktestResult?.benchmarkSymbol" class="bh-chart-card__meta-inline">
            基准：{{ latestBacktestResult.benchmarkSymbol }} · 超额收益
            {{ formatPercent(Number(latestBacktestResult.relativeReturn || 0)) }}
          </div>
          <ArtLineChart
            :data="equityCompareChartData"
            :x-axis-data="visualizationSeries.timestamps"
            height="360px"
            :show-legend="true"
            legend-position="top"
            :show-area-color="false"
            symbol="none"
          />
        </div>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
  import type { PropType } from 'vue'
  import { formatPercent, formatRatio } from '@/utils/format'
  import TradeSignalChart from '@/components/quant-analysis/TradeSignalChart.vue'
  import ArtLineChart from '@/components/core/charts/art-line-chart/index.vue'

  defineProps({
    latestBacktestResult: {
      // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 泛型 any（动态响应/引用，运行时结构未知）
      type: Object as PropType<any>,
      default: null
    },
    lastRunSummary: {
      // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 泛型 any（动态响应/引用，运行时结构未知）
      type: Object as PropType<any>,
      default: null
    },
    latestTaskFailureList: {
      type: Array as PropType<string[]>,
      required: true
    },
    latestFailureHint: {
      type: String,
      default: ''
    },
    visualizationSeries: {
      // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 泛型 any（动态响应/引用，运行时结构未知）
      type: Object as PropType<any>,
      required: true
    },
    equityCompareChartData: {
      // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
      type: Array as PropType<any[]>,
      required: true
    },
    tradeSignalKline: {
      // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 泛型 any（动态响应/引用，运行时结构未知）
      type: Object as PropType<any>,
      required: true
    },
    tradeSignalTrades: {
      // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
      type: Array as PropType<any[]>,
      required: true
    }
  })
</script>
