<template>
  <div class="bh-tab-stack bh-tab-stack--overview">
    <!-- 批量结果汇总 -->
    <div v-if="batchResultList.length > 1" class="bh-result-section glass-card">
      <div class="bh-result-section__header">
        <span class="bh-result-section__title">
          <i class="ri-table-line"></i>
          批量结果汇总
        </span>
        <div class="bh-result-section__meta">
          <span class="bh-result-meta-tag">{{ batchHeadline.bestSymbol }}</span>
          <span class="bh-result-meta-tag">均值{{ formatPercent(batchHeadline.avgReturn) }}</span>
          <el-button size="small" @click="emit('handleShowCompare', batchResultList)">
            <i class="ri-git-compare-line"></i>
            图表对比
          </el-button>
        </div>
      </div>

      <div class="bh-batch-overview-grid">
        <div class="bh-kpi-card bh-kpi-card--primary">
          <div class="bh-kpi-card__label">批量样本数</div>
          <div class="bh-kpi-card__value">{{ batchHeadline.count }}</div>
        </div>
        <div class="bh-kpi-card">
          <div class="bh-kpi-card__label">平均收益</div>
          <div class="bh-kpi-card__value" :class="batchHeadline.avgReturn >= 0 ? 'up' : 'down'">
            {{ formatPercent(batchHeadline.avgReturn) }}
          </div>
        </div>
        <div class="bh-kpi-card">
          <div class="bh-kpi-card__label">中位收益</div>
          <div class="bh-kpi-card__value" :class="batchHeadline.medianReturn >= 0 ? 'up' : 'down'">
            {{ formatPercent(batchHeadline.medianReturn) }}
          </div>
        </div>
        <div class="bh-kpi-card">
          <div class="bh-kpi-card__label">平均回撤</div>
          <div class="bh-kpi-card__value down">{{ formatPercent(batchHeadline.avgDrawdown) }}</div>
        </div>
        <div class="bh-kpi-card">
          <div class="bh-kpi-card__label">平均夏普</div>
          <div class="bh-kpi-card__value">{{ batchHeadline.avgSharpe.toFixed(2) }}</div>
        </div>
        <div class="bh-kpi-card">
          <div class="bh-kpi-card__label">正收益占比</div>
          <div class="bh-kpi-card__value">{{ batchHeadline.positiveRate.toFixed(1) }}%</div>
        </div>
      </div>

      <el-table :data="batchResultList" size="small" stripe>
        <el-table-column prop="stockCode" label="标的" width="120" />
        <el-table-column prop="strategyName" label="策略" min-width="160" />
        <el-table-column prop="totalReturn" label="总收益率" width="110">
          <template #default="{ row }">
            <span :class="row.totalReturn >= 0 ? 'up' : 'down'">
              {{ formatPercent(row.totalReturn) }}
            </span>
          </template>
        </el-table-column>
        <el-table-column prop="annualReturn" label="年化" width="110">
          <template #default="{ row }">
            <span :class="row.annualReturn >= 0 ? 'up' : 'down'">
              {{ formatPercent(row.annualReturn) }}
            </span>
          </template>
        </el-table-column>
        <el-table-column prop="maxDrawdown" label="最大回撤" width="120">
          <template #default="{ row }">
            <span class="down">{{ formatPercent(row.maxDrawdown) }}</span>
          </template>
        </el-table-column>
        <el-table-column prop="sharpeRatio" label="夏普比率" width="110" />
        <el-table-column label="查看详情" width="100">
          <template #default="{ row }">
            <el-button size="small" text type="primary" @click="emit('focusResult', row as any)"
              >查看</el-button
            >
          </template>
        </el-table-column>
      </el-table>
    </div>

    <!-- 失败明细 -->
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

    <!-- 实盘准入引导（P1-1 新增） -->
    <div v-if="latestBacktestResult && isEligibleForLive" class="bh-result-section glass-card">
      <el-alert
        title="策略已达到实盘准入条件"
        type="success"
        :description="`夏普 ${latestBacktestResult.sharpeRatio.toFixed(2)} | 最大回撤 ${(latestBacktestResult.maxDrawdown * 100).toFixed(1)}% | 胜率 ${(latestBacktestResult.winRate * 100).toFixed(0)}%`"
        show-icon
        :closable="false"
      >
        <template #action>
          <el-button type="primary" size="small" @click="pushToLiveCandidates">
            <i class="ri-rocket-line"></i> 推送到实盘候选
          </el-button>
        </template>
      </el-alert>
    </div>

    <!-- 详细结果 KPI -->
    <div v-if="latestBacktestResult" class="bh-result-section glass-card">
      <div class="bh-result-section__header">
        <span class="bh-result-section__title">
          <i class="ri-line-chart-line"></i>
          详细结果
        </span>
        <div class="bh-result-section__meta">
          <span v-if="lastRunSummary" class="bh-result-meta-tag">{{ lastRunSummary.mode }}</span>
          <span class="bh-result-meta-tag">{{ latestBacktestResult.strategyName }}</span>
          <span class="bh-result-meta-tag">{{ latestBacktestResult.stockCode }}</span>
          <span class="bh-result-meta-tag bh-result-meta-tag--date">
            {{ latestBacktestResult.startDate }} ~ {{ latestBacktestResult.endDate }}
          </span>
        </div>
      </div>

      <div v-if="lastRunSummary" class="bh-kpi-grid bh-kpi-grid--compact bh-kpi-grid--summary">
        <div class="bh-kpi-card bh-kpi-card--primary">
          <div class="bh-kpi-card__label">本次模式</div>
          <div class="bh-kpi-card__value small">{{ lastRunSummary.mode }}</div>
        </div>
        <div class="bh-kpi-card">
          <div class="bh-kpi-card__label">标的数量</div>
          <div class="bh-kpi-card__value">{{ lastRunSummary.count }}</div>
        </div>
        <div class="bh-kpi-card">
          <div class="bh-kpi-card__label">平均收益</div>
          <div class="bh-kpi-card__value" :class="lastRunSummary.avgReturn >= 0 ? 'up' : 'down'">
            {{ formatPercent(lastRunSummary.avgReturn) }}
          </div>
        </div>
        <div class="bh-kpi-card">
          <div class="bh-kpi-card__label">本次胜率</div>
          <div class="bh-kpi-card__value">{{ lastRunSummary.winRate.toFixed(1) }}%</div>
        </div>
        <div class="bh-kpi-card">
          <div class="bh-kpi-card__label">最优标的</div>
          <div class="bh-kpi-card__value small">{{ lastRunSummary.bestSymbol }}</div>
        </div>
        <div class="bh-kpi-card">
          <div class="bh-kpi-card__label">最差标的</div>
          <div class="bh-kpi-card__value small">{{ lastRunSummary.worstSymbol }}</div>
        </div>
      </div>

      <div class="bh-kpi-grid">
        <div class="bh-kpi-card bh-kpi-card--primary">
          <div class="bh-kpi-card__label"><i class="ri-money-cny-circle-line"></i>总收益率</div>
          <div
            class="bh-kpi-card__value"
            :class="latestBacktestResult.totalReturn >= 0 ? 'up' : 'down'"
          >
            {{ formatPercent(latestBacktestResult.totalReturn) }}
          </div>
        </div>
        <div class="bh-kpi-card bh-kpi-card--primary">
          <div class="bh-kpi-card__label"><i class="ri-trending-up-line"></i>年化收益</div>
          <div
            class="bh-kpi-card__value"
            :class="latestBacktestResult.annualReturn >= 0 ? 'up' : 'down'"
          >
            {{ formatPercent(latestBacktestResult.annualReturn) }}
          </div>
        </div>
        <div class="bh-kpi-card">
          <div class="bh-kpi-card__label"><i class="ri-arrow-down-circle-line"></i>最大回撤 </div>
          <div class="bh-kpi-card__value down">{{
            formatPercent(latestBacktestResult.maxDrawdown)
          }}</div>
        </div>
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
          <div class="bh-kpi-card__label"><i class="ri-bar-chart-2-line"></i>夏普比率</div>
          <div
            class="bh-kpi-card__value"
            :class="
              latestBacktestResult.sharpeRatio >= 1
                ? 'up'
                : latestBacktestResult.sharpeRatio >= 0
                  ? ''
                  : 'down'
            "
          >
            {{ latestBacktestResult.sharpeRatio.toFixed(2) }}
          </div>
        </div>
        <div class="bh-kpi-card">
          <div class="bh-kpi-card__label"><i class="ri-focus-3-line"></i>胜率</div>
          <div class="bh-kpi-card__value"
            >{{ (latestBacktestResult.winRate * 100).toFixed(1) }}%</div
          >
        </div>
        <div class="bh-kpi-card">
          <div class="bh-kpi-card__label"><i class="ri-line-chart-line"></i>卡玛比率</div>
          <div class="bh-kpi-card__value">{{ latestBacktestResult.calmarRatio.toFixed(2) }}</div>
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

        <div class="glass-subcard bh-chart-card-inline bh-chart-card-inline--large">
          <div class="bh-chart-card__title">账户资金变动</div>
          <ArtLineChart
            :data="capitalTrendChartData"
            :x-axis-data="visualizationSeries.timestamps"
            height="300px"
            :show-legend="true"
            legend-position="top"
            symbol="none"
          />
        </div>

        <div class="glass-subcard bh-chart-card-inline bh-chart-card-inline--large">
          <div class="bh-chart-card__title">持仓盈亏走势</div>
          <ArtLineChart
            :data="positionPnlChartData"
            :x-axis-data="visualizationSeries.timestamps"
            height="300px"
            :show-legend="true"
            legend-position="top"
            symbol="none"
          />
        </div>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
  import { computed } from 'vue'
  import { ElMessage } from '@/utils/element'
  import { canAccessTrading, QUANT_TRADING_DENIED_MSG } from '@/views/quant-analysis/quant-common'
  import { useRouter } from 'vue-router'
  import type { PropType } from 'vue'
  import type { BacktestResult } from '@/types/quant-analysis'
  import TradeSignalChart from '@/components/quant-analysis/TradeSignalChart.vue'
  import ArtLineChart from '@/components/core/charts/art-line-chart/index.vue'

  const props = defineProps({
    batchResultList: {
      // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
      type: Array as PropType<any[]>,
      required: true
    },
    batchHeadline: {
      // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 泛型 any（动态响应/引用，运行时结构未知）
      type: Object as PropType<any>,
      required: true
    },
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
    latestFailureReason: {
      type: String,
      default: ''
    },
    hasEvalData: {
      type: Boolean,
      required: true
    },
    formatPercent: {
      type: Function as PropType<(v: number) => string>,
      required: true
    },
    // chart data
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
    capitalTrendChartData: {
      // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
      type: Array as PropType<any[]>,
      required: true
    },
    positionPnlChartData: {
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

  const emit = defineEmits<{
    focusResult: [result: BacktestResult]
    handleShowCompare: [results: BacktestResult[]]
  }>()

  // ── 实盘准入检查（P1-1 新增）──
  const router = useRouter()

  const isEligibleForLive = computed(() => {
    const r = props.latestBacktestResult
    if (!r) return false
    return r.sharpeRatio > 1.0 && r.maxDrawdown < 0.2 && r.winRate > 0.4
  })

  function pushToLiveCandidates() {
    const r = props.latestBacktestResult
    if (!r) return
    if (!canAccessTrading()) {
      ElMessage.warning(QUANT_TRADING_DENIED_MSG)
      return
    }
    // 存储候选信息到 localStorage，live-trading 页面可读取
    const candidate = {
      strategyId: r.strategyType || r.strategyName,
      strategyName: r.strategyName,
      sharpeRatio: r.sharpeRatio,
      maxDrawdown: r.maxDrawdown,
      winRate: r.winRate,
      timestamp: Date.now()
    }
    localStorage.setItem('quant-live-candidate', JSON.stringify(candidate))
    ElMessage.success('已推送到实盘候选，请在实盘交易页面查看')
    router.push({
      path: '/quant-analysis/trading',
      query: { tab: 'live', candidate: '1' }
    })
  }
</script>
