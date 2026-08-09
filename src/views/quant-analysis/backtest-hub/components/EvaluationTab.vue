<template>
  <div class="bh-tab-stack bh-tab-stack--evaluation">
    <EvalMetricsPanel embedded />

    <!-- 月度收益热力 -->
    <div v-if="latestBacktestResult" class="bh-result-section glass-card">
      <div class="bh-result-section__header">
        <span class="bh-result-section__title"
          ><i class="ri-calendar-event-line"></i> 月度收益热力</span
        >
        <div class="bh-result-section__meta">
          <span class="bh-result-meta-tag">{{ monthlyReturnRows.length }} 个年月</span>
        </div>
      </div>
      <ReturnHeatmap :rows="monthlyHeatmapRows as any" />
      <el-table :data="monthlyReturnRows" size="small" stripe>
        <el-table-column prop="year" label="年份" width="90" />
        <el-table-column
          v-for="month in monthColumns"
          :key="month.key"
          :label="month.label"
          min-width="88"
        >
          <template #default="{ row }">
            <span :class="getMonthlyCellClass(row[month.key])">{{
              formatPercentCell(row[month.key])
            }}</span>
          </template>
        </el-table-column>
        <el-table-column prop="annual" label="全年" min-width="96">
          <template #default="{ row }">
            <span :class="getMonthlyCellClass(row.annual)">{{
              formatPercentCell(row.annual)
            }}</span>
          </template>
        </el-table-column>
      </el-table>
    </div>

    <!-- 年度绩效拆解 -->
    <div v-if="yearlySummaryRows.length" class="bh-result-section glass-card">
      <div class="bh-result-section__header">
        <span class="bh-result-section__title"
          ><i class="ri-bar-chart-box-line"></i> 年度绩效拆解</span
        >
      </div>
      <el-table :data="yearlySummaryRows" size="small" stripe>
        <el-table-column prop="year" label="年份" width="90" />
        <el-table-column prop="return" label="年度收益" min-width="120">
          <template #default="{ row }">
            <span :class="row.return >= 0 ? 'up' : 'down'">{{
              formatPercent(row.return)
            }}</span></template
          >
        </el-table-column>
        <el-table-column prop="volatility" label="波动" min-width="120">
          <template #default="{ row }">{{ formatPercent(row.volatility) }}</template>
        </el-table-column>
        <el-table-column prop="bestMonth" label="最佳月" min-width="120" />
        <el-table-column prop="worstMonth" label="最差月" min-width="120" />
      </el-table>
    </div>

    <!-- Pyfolio Tear Sheet -->
    <div v-if="latestBacktestResult" class="bh-result-section glass-card">
      <div class="bh-result-section__header">
        <span class="bh-result-section__title">
          <i class="ri-line-chart-line"></i> Pyfolio Tear Sheet 深度分析
        </span>
        <div class="bh-result-section__meta">
          <span class="bh-result-meta-tag bh-tag--new">增强</span>
          <el-button size="small" text type="primary" @click="showTearSheet = true">
            <i class="ri-file-chart-line"></i>
            完整 Tear Sheet
          </el-button>
        </div>
      </div>
      <QuantTearSheetPanel
        :result="
          (normalizeBacktraderResult(
            latestBacktestResult,
            initialCapital
          ) as BacktestResult | null) || undefined
        "
        :initial-capital="initialCapital"
      />
    </div>

    <!-- 高级绩效分析 -->
    <div v-if="latestBacktestResult" class="bh-result-section glass-card">
      <div class="bh-result-section__header">
        <span class="bh-result-section__title"> <i class="ri-flask-line"></i> 高级绩效分析 </span>
        <span class="bh-result-meta-tag">因子暴露 · 归因 · 往返 · 容量 · 滚动</span>
      </div>
      <el-collapse>
        <!-- 因子暴露分析 -->
        <el-collapse-item title="因子暴露分析" name="factorExposure">
          <div class="bh-advanced-analysis__action">
            <el-button
              size="small"
              type="primary"
              :loading="advancedAnalyses.factorExposure.loading.value"
              @click="advancedAnalyses.factorExposure.run()"
            >
              <i class="ri-play-line"></i> 运行分析
            </el-button>
          </div>
          <div
            v-if="advancedAnalyses.factorExposure.result.value"
            class="bh-advanced-analysis__chart"
          >
            <div ref="factorExposureChartRef" class="bh-analysis-chart"></div>
          </div>
        </el-collapse-item>

        <!-- 归因分析 -->
        <el-collapse-item title="归因分析" name="attribution">
          <div class="bh-advanced-analysis__action">
            <el-button
              size="small"
              type="primary"
              :loading="advancedAnalyses.attribution.loading.value"
              @click="advancedAnalyses.attribution.run()"
            >
              <i class="ri-play-line"></i> 运行分析
            </el-button>
          </div>
          <div v-if="advancedAnalyses.attribution.result.value" class="bh-advanced-analysis__chart">
            <div ref="attributionChartRef" class="bh-analysis-chart"></div>
          </div>
        </el-collapse-item>

        <!-- 往返交易分析 -->
        <el-collapse-item title="往返交易分析" name="roundTrip">
          <div class="bh-advanced-analysis__action">
            <el-button
              size="small"
              type="primary"
              :loading="advancedAnalyses.roundTrip.loading.value"
              @click="advancedAnalyses.roundTrip.run()"
            >
              <i class="ri-play-line"></i> 运行分析
            </el-button>
          </div>
          <div v-if="advancedAnalyses.roundTrip.result.value" class="bh-advanced-analysis__chart">
            <div ref="roundTripChartRef" class="bh-analysis-chart"></div>
          </div>
        </el-collapse-item>

        <!-- 容量分析 -->
        <el-collapse-item title="容量分析" name="capacity">
          <div class="bh-advanced-analysis__action">
            <el-button
              size="small"
              type="primary"
              :loading="advancedAnalyses.capacity.loading.value"
              @click="advancedAnalyses.capacity.run()"
            >
              <i class="ri-play-line"></i> 运行分析
            </el-button>
          </div>
          <div v-if="advancedAnalyses.capacity.result.value" class="bh-advanced-analysis__chart">
            <div ref="capacityChartRef" class="bh-analysis-chart"></div>
          </div>
        </el-collapse-item>

        <!-- 滚动指标 -->
        <el-collapse-item title="滚动指标" name="rolling">
          <div class="bh-advanced-analysis__action">
            <el-button
              size="small"
              type="primary"
              :loading="advancedAnalyses.rolling.loading.value"
              @click="advancedAnalyses.rolling.run()"
            >
              <i class="ri-play-line"></i> 运行分析
            </el-button>
          </div>
          <div v-if="advancedAnalyses.rolling.result.value" class="bh-advanced-analysis__chart">
            <div ref="rollingChartRef" class="bh-analysis-chart"></div>
          </div>
        </el-collapse-item>
      </el-collapse>
    </div>
  </div>
</template>

<script setup lang="ts">
  import type { PropType } from 'vue'
  import { ref, computed } from 'vue'
  import EvalMetricsPanel from '@/components/quant-analysis/EvalMetricsPanel.vue'
  import ReturnHeatmap from '@/components/quant-analysis/ReturnHeatmap.vue'
  import QuantTearSheetPanel from '@/components/quant-analysis/tearsheet/QuantTearSheetPanel.vue'
  import type { BacktestResult } from '@/api/quant/backtrader'
  import { usePerformanceAnalysis } from '../composables/usePerformanceAnalysis'

  interface MonthColumn {
    key: string
    label: string
  }

  interface MonthlyReturnRow {
    month?: string
    year?: string
    values?: number[]
    annual?: string
    [key: string]: unknown
  }

  const props = defineProps({
    latestBacktestResult: {
      // eslint-disable-next-line @typescript-eslint/no-explicit-any
      type: Object as PropType<any>,
      default: null
    },
    monthlyReturnRows: {
      type: Array as PropType<MonthlyReturnRow[]>,
      required: true
    },
    monthColumns: {
      type: Array as PropType<MonthColumn[]>,
      required: true
    },
    monthlyHeatmapRows: {
      type: Array as PropType<MonthlyReturnRow[]>,
      required: true
    },
    formatPercent: {
      type: Function as PropType<(v: number) => string>,
      required: true
    },
    getMonthlyCellClass: {
      type: Function as PropType<(v: unknown) => string>,
      required: true
    },
    formatPercentCell: {
      type: Function as PropType<(v: unknown) => string>,
      required: true
    },
    yearlySummaryRows: {
      type: Array as PropType<Array<Record<string, unknown>>>,
      required: true
    },
    normalizeBacktraderResult: {
      type: Function as PropType<(result: unknown, capital: number) => unknown>,
      required: true
    },
    initialCapital: {
      type: Number,
      required: true
    }
  })

  const showTearSheet = ref(false)

  // ── 高级绩效分析 ──
  const latestResultComputed = computed(() => props.latestBacktestResult)
  const initialCapitalComputed = computed(() => props.initialCapital)
  const { advancedAnalyses, chartRefs: analysisChartRefs } = usePerformanceAnalysis(
    latestResultComputed,
    initialCapitalComputed
  )

  // 模板 ref 绑定：直接使用 composable 返回的 chartRefs
  const factorExposureChartRef = analysisChartRefs.factorExposure
  const attributionChartRef = analysisChartRefs.attribution
  const roundTripChartRef = analysisChartRefs.roundTrip
  const capacityChartRef = analysisChartRefs.capacity
  const rollingChartRef = analysisChartRefs.rolling
</script>

<style lang="scss" scoped>
  .bh-advanced-analysis__action {
    margin-bottom: 12px;
  }

  .bh-advanced-analysis__chart {
    margin-top: 12px;
  }

  .bh-analysis-chart {
    width: 100%;
    height: 320px;
    background: var(--quant-surface-1, rgb(0 0 0 / 2%));
    border-radius: 8px;
  }
</style>
