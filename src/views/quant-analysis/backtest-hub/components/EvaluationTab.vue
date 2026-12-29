<template>
  <div class="bh-tab-stack bh-tab-stack--evaluation">
    <!-- 策略体检报告（产品化升级） -->
    <StrategyHealthReport v-if="latestBacktestResult" />

    <!-- 诊断洞察 + 行动建议（产品化升级） -->
    <DiagnosticInsights v-if="latestBacktestResult" @navigate="handleInsightNavigate" />

    <!-- 月度收益热力 -->
    <div v-if="latestBacktestResult" class="bh-result-section glass-card">
      <div class="bh-result-section__header">
        <span class="bh-result-section__title"
          ><i class="ri-calendar-event-line"></i> 月度收益热力</span
        >
        <div class="bh-result-section__meta">
          <span class="bh-result-meta-tag">{{ monthlyReturnRows.length }} 个年月</span>
          <el-radio-group v-model="monthlyView" size="small">
            <el-radio-button value="heat">热力图</el-radio-button>
            <el-radio-button value="table">明细表</el-radio-button>
          </el-radio-group>
        </div>
      </div>
      <ReturnHeatmap v-if="monthlyView === 'heat'" :rows="monthlyHeatmapRows" />
      <el-table v-else :data="monthlyReturnRows" size="small" stripe>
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
          <span class="bh-result-meta-tag">10 类图表 · 独立弹窗</span>
          <el-button size="small" type="primary" plain @click="showTearSheet = true">
            <i class="ri-external-link-line"></i>
            打开 Tear Sheet
          </el-button>
        </div>
      </div>
      <p class="bh-tearsheet-intro">
        收益曲线、回撤、滚动指标、风险、能力归因、交易、全量指标、Round-Trip、容量、绩效归因等 10
        类深度图表统一放在弹窗中查看，避免与页内图表重复。
      </p>
    </div>

    <el-dialog v-model="showTearSheet" title="Pyfolio Tear Sheet 深度分析" width="82%" top="5vh">
      <QuantTearSheetPanel
        v-if="showTearSheet"
        :result="
          (normalizeBacktraderResult(
            latestBacktestResult,
            initialCapital
          ) as BacktestResult | null) || undefined
        "
        :initial-capital="initialCapital"
      />
    </el-dialog>

    <!-- 高级绩效分析（自动懒加载） -->
    <div v-if="latestBacktestResult" class="bh-result-section glass-card">
      <div class="bh-result-section__header">
        <span class="bh-result-section__title"> <i class="ri-flask-line"></i> 高级绩效分析 </span>
        <span class="bh-result-meta-tag">因子暴露 · 归因 · 往返 · 容量 · 滚动</span>
      </div>
      <el-collapse v-model="activeCollapsePanels">
        <!-- 因子暴露分析 -->
        <el-collapse-item title="因子暴露分析" name="factorExposure">
          <div
            v-if="advancedAnalyses.factorExposure.loading.value"
            class="bh-advanced-analysis__empty"
          >
            <i class="ri-loader-4-line"></i> 加载中...
          </div>
          <div
            v-if="advancedAnalyses.factorExposure.result.value"
            class="bh-advanced-analysis__chart"
          >
            <div ref="factorExposureChartRef" class="bh-analysis-chart"></div>
          </div>
          <div
            v-if="
              !advancedAnalyses.factorExposure.result.value &&
              !advancedAnalyses.factorExposure.loading.value
            "
            class="bh-advanced-analysis__empty"
          >
            暂无因子暴露数据
          </div>
        </el-collapse-item>

        <!-- 归因分析 -->
        <el-collapse-item title="归因分析" name="attribution">
          <div
            v-if="advancedAnalyses.attribution.loading.value"
            class="bh-advanced-analysis__empty"
          >
            <i class="ri-loader-4-line"></i> 加载中...
          </div>
          <div v-if="advancedAnalyses.attribution.result.value" class="bh-advanced-analysis__chart">
            <div ref="attributionChartRef" class="bh-analysis-chart"></div>
          </div>
          <div
            v-if="
              !advancedAnalyses.attribution.result.value &&
              !advancedAnalyses.attribution.loading.value
            "
            class="bh-advanced-analysis__empty"
          >
            暂无归因数据
          </div>
        </el-collapse-item>

        <!-- 往返交易分析 -->
        <el-collapse-item title="往返交易分析" name="roundTrip">
          <div v-if="advancedAnalyses.roundTrip.loading.value" class="bh-advanced-analysis__empty">
            <i class="ri-loader-4-line"></i> 加载中...
          </div>
          <div v-if="advancedAnalyses.roundTrip.result.value" class="bh-advanced-analysis__chart">
            <div ref="roundTripChartRef" class="bh-analysis-chart"></div>
          </div>
          <div
            v-if="
              !advancedAnalyses.roundTrip.result.value && !advancedAnalyses.roundTrip.loading.value
            "
            class="bh-advanced-analysis__empty"
          >
            暂无往返交易数据
          </div>
        </el-collapse-item>

        <!-- 容量分析 -->
        <el-collapse-item title="容量分析" name="capacity">
          <div v-if="advancedAnalyses.capacity.loading.value" class="bh-advanced-analysis__empty">
            <i class="ri-loader-4-line"></i> 加载中...
          </div>
          <div v-if="advancedAnalyses.capacity.result.value" class="bh-advanced-analysis__chart">
            <div ref="capacityChartRef" class="bh-analysis-chart"></div>
          </div>
          <div
            v-if="
              !advancedAnalyses.capacity.result.value && !advancedAnalyses.capacity.loading.value
            "
            class="bh-advanced-analysis__empty"
          >
            暂无容量数据
          </div>
        </el-collapse-item>

        <!-- 滚动指标 -->
        <el-collapse-item title="滚动指标" name="rolling">
          <div v-if="advancedAnalyses.rolling.loading.value" class="bh-advanced-analysis__empty">
            <i class="ri-loader-4-line"></i> 加载中...
          </div>
          <div v-if="advancedAnalyses.rolling.result.value" class="bh-advanced-analysis__chart">
            <div ref="rollingChartRef" class="bh-analysis-chart"></div>
          </div>
          <div
            v-if="!advancedAnalyses.rolling.result.value && !advancedAnalyses.rolling.loading.value"
            class="bh-advanced-analysis__empty"
          >
            暂无滚动指标数据
          </div>
        </el-collapse-item>
      </el-collapse>
    </div>

    <!-- 原始指标（与页面其他区块统一：标题栏 + 展开按钮） -->
    <div v-if="latestBacktestResult" class="bh-result-section glass-card">
      <div class="bh-result-section__header">
        <span class="bh-result-section__title">
          <i class="ri-table-line"></i>
          原始指标
        </span>
        <div class="bh-result-section__meta">
          <span class="bh-result-meta-tag">14 项</span>
          <el-button size="small" text type="primary" @click="showRawMetrics = !showRawMetrics">
            <i :class="showRawMetrics ? 'ri-arrow-up-s-line' : 'ri-arrow-down-s-line'"></i>
            {{ showRawMetrics ? '收起' : '展开全部' }}
          </el-button>
        </div>
      </div>
      <div v-if="showRawMetrics" class="bh-result-section__body">
        <EvalMetricsPanel embedded :show-only-table="true" />
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
  import type { PropType } from 'vue'
  import { ref, computed, watch, nextTick } from 'vue'
  import EvalMetricsPanel from '@/components/quant-analysis/EvalMetricsPanel.vue'
  import StrategyHealthReport from '@/components/quant-analysis/StrategyHealthReport.vue'
  import DiagnosticInsights from '@/components/quant-analysis/DiagnosticInsights.vue'
  import ReturnHeatmap from '@/components/quant-analysis/ReturnHeatmap.vue'
  import QuantTearSheetPanel from '@/components/quant-analysis/tearsheet/QuantTearSheetPanel.vue'
  import type { BacktestResult } from '@/api/quant/backtrader'
  import { usePerformanceAnalysis } from '../composables/usePerformanceAnalysis'
  import { echarts } from '@/plugins/echarts'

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

  // 原始指标默认收起（专业用户下钻用，不占首屏）
  const showRawMetrics = ref(false)
  // 月度收益默认热力图，明细表按需切换（同一数据不并排展示）
  const monthlyView = ref<'heat' | 'table'>('heat')
  const showTearSheet = ref(false)

  // ── 高级绩效分析（自动懒加载） ──
  const latestResultComputed = computed(() => props.latestBacktestResult)
  const initialCapitalComputed = computed(() => props.initialCapital)
  const { advancedAnalyses, chartRefs: analysisChartRefs } = usePerformanceAnalysis(
    latestResultComputed,
    initialCapitalComputed
  )

  // 默认展开第一个面板
  const activeCollapsePanels = ref<string[]>(['factorExposure'])

  // 自动懒加载：有回测结果时自动调用所有 5 个高级分析
  let autoLoaded = false
  watch(
    latestResultComputed,
    async (result) => {
      if (!result || autoLoaded) return
      autoLoaded = true
      await nextTick()
      // 并行触发所有分析，无需用户手动点击
      Promise.allSettled([
        advancedAnalyses.factorExposure.run(),
        advancedAnalyses.attribution.run(),
        advancedAnalyses.roundTrip.run(),
        advancedAnalyses.capacity.run(),
        advancedAnalyses.rolling.run()
      ])
    },
    { immediate: true }
  )

  // ECharts 在折叠面板隐藏（display:none）时初始化会得到 0 尺寸，
  // 展开后不 resize 就会看到一整块空白占位。
  watch(activeCollapsePanels, async () => {
    await nextTick()
    Object.values(analysisChartRefs).forEach((refEl) => {
      const dom = refEl.value
      if (dom) echarts.getInstanceByDom(dom)?.resize()
    })
  })

  // 模板 ref 绑定：直接使用 composable 返回的 chartRefs
  const factorExposureChartRef = analysisChartRefs.factorExposure
  const attributionChartRef = analysisChartRefs.attribution
  const roundTripChartRef = analysisChartRefs.roundTrip
  const capacityChartRef = analysisChartRefs.capacity
  const rollingChartRef = analysisChartRefs.rolling

  // ── 诊断洞察导航（跳转到对应 Tab）──
  const emit = defineEmits<{ 'navigate-to-tab': [tab: string] }>()

  function handleInsightNavigate(target: string) {
    // 目标 Tab 名映射：optimization → 进阶分析/参数优化, risk → 风险与交易,
    // live → 进阶分析/前向测试（二级视图由父组件消化）
    const tabMap: Record<string, string> = {
      optimization: 'advanced:optimization',
      risk: 'risk',
      live: 'advanced:forward'
    }
    const tab = tabMap[target]
    if (tab) {
      emit('navigate-to-tab', tab)
    }
  }
</script>

<style lang="scss" scoped>
  .bh-advanced-analysis__chart {
    margin-top: 12px;
  }

  .bh-advanced-analysis__empty {
    padding: 24px;
    font-size: 12px;
    color: var(--art-gray-500);
    text-align: center;
  }

  .bh-analysis-chart {
    width: 100%;
    height: 320px;
    background: var(--quant-surface-1, rgb(0 0 0 / 2%));
    border-radius: 8px;
  }

  .bh-tearsheet-intro {
    margin: 0;
    font-size: 12px;
    line-height: 1.6;
    color: var(--art-gray-500);
  }
</style>
