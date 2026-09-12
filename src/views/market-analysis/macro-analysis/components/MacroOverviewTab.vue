<template>
  <div class="macro-overview-tab">
    <div class="macro-chart-container">
      <!-- 图表右上角浮动面板 -->
      <div class="chart-floating-panel">
        <div class="panel-left">
          <span class="panel-mode">{{ store.mode === 'auto' ? '自动优化' : '手动配置' }}</span>
          <span
            class="panel-mode"
            style="color: var(--el-color-warning); background: var(--el-color-warning-light-9)"
          >
            {{ store.forecastType === 'short' ? '短期预测' : '长期预测' }}
          </span>
          <span class="panel-steps">预测步长: {{ store.forecastSteps }} 月</span>
          <span v-if="annualGrowth !== null" class="panel-annual">
            全年累计: {{ annualGrowth?.toFixed(2) }}%
          </span>
        </div>
        <ElButton
          v-if="store.report"
          class="panel-config-btn"
          size="small"
          @click="detailsDialogVisible = true"
        >
          <i class="ri:bar-chart-box-line" style="margin-right: 4px" />评估详情
        </ElButton>
        <ElButton
          v-auth="'market-analysis:macro-analysis:config'"
          class="panel-config-btn"
          size="small"
          type="primary"
          @click="store.settingsPanelVisible = true"
        >
          <i class="ri:settings-3-line" style="margin-right: 4px" />参数配置
        </ElButton>
      </div>

      <ChartTableCard
        ref="cpiChartRef"
        :option="chartOption"
        :height="450"
        :chart-events="chartEvents"
      />
      <div v-if="!store.report" class="macro-chart-placeholder">
        <span>暂无预测数据，请通过右侧「参数配置」上传数据并执行预测</span>
      </div>
    </div>

    <!-- 模型评估详情弹窗 -->
    <ElDialog v-model="detailsDialogVisible" title="模型评估详情" width="800px" destroy-on-close>
      <div class="evaluation-details-container">
        <div
          v-if="store.mode === 'auto' && store.report?.candidate_rankings?.length"
          class="macro-ranking"
        >
          <h4 class="macro-section-title">候选模型评估排名</h4>
          <ElTable :data="store.report.candidate_rankings" stripe size="small" max-height="300">
            <ElTableColumn prop="rank" label="排名" width="60" />
            <ElTableColumn prop="food_exog" label="食品变量" :formatter="formatExog" />
            <ElTableColumn prop="nonfood_exog" label="非食品变量" :formatter="formatExog" />
            <ElTableColumn prop="rmse_mean" label="RMSE均值" :formatter="fmtNum" />
            <ElTableColumn prop="rmse_std" label="RMSE标准差" :formatter="fmtNum" />
            <ElTableColumn prop="direction_accuracy" label="方向胜率" :formatter="fmtPct" />
          </ElTable>
        </div>

        <!-- 方向预测详情表 -->
        <div v-if="directionRows.length" class="macro-direction mt-4">
          <h4 class="macro-section-title">
            方向预测详情
            <span class="macro-section-subtitle">（比较实际与预测的CPI环比涨跌方向）</span>
          </h4>
          <ElTable
            :data="directionRows"
            stripe
            size="small"
            :row-class-name="directionRowClass"
            max-height="400"
          >
            <ElTableColumn prop="date" label="日期" width="110" sortable />
            <ElTableColumn prop="actualFmt" label="实际环比" width="100" align="right" />
            <ElTableColumn prop="fittedFmt" label="拟合环比" width="100" align="right" />
            <ElTableColumn prop="forecastFmt" label="预测环比" width="100" align="right" />
            <ElTableColumn prop="foodRingFmt" label="食品CPI" width="90" align="right" />
            <ElTableColumn prop="nonfoodRingFmt" label="非食品CPI" width="90" align="right" />
            <ElTableColumn prop="actualDirLabel" label="实际方向" width="90" align="center" />
            <ElTableColumn prop="predDirLabel" label="预测方向" width="90" align="center" />
            <ElTableColumn prop="correctLabel" label="结果" width="80" align="center" />
          </ElTable>
          <!-- 汇总行 -->
          <div class="direction-summary">
            <span class="direction-summary__item">
              方向胜率: <strong>{{ directionAccuracy }}</strong>
            </span>
            <span class="direction-summary__item">
              正确: <span class="text-success">{{ directionCorrectCount }}</span>
            </span>
            <span class="direction-summary__item">
              错误: <span class="text-danger">{{ directionWrongCount }}</span>
            </span>
            <span class="direction-summary__item"> 总计: {{ directionTotalCount }} 个月 </span>
          </div>
        </div>

        <!-- 全部预测点详情（含拟合值、食品/非食品分项） -->
        <div v-if="allPoints.length" class="macro-direction mt-4">
          <h4 class="macro-section-title">
            全部预测点详情
            <span class="macro-section-subtitle">（含历史拟合值与未来预测值）</span>
          </h4>
          <ElTable :data="allPoints" stripe size="small" max-height="500">
            <ElTableColumn prop="date" label="日期" width="110" sortable fixed />
            <ElTableColumn prop="actualFmt" label="CPI实际值" width="100" align="right" />
            <ElTableColumn prop="fittedFmt" label="CPI拟合值" width="100" align="right" />
            <ElTableColumn prop="forecastFmt" label="CPI预测值" width="100" align="right" />
            <ElTableColumn prop="foodRingFmt" label="食品CPI" width="90" align="right" />
            <ElTableColumn prop="nonfoodRingFmt" label="非食品CPI" width="90" align="right" />
            <ElTableColumn prop="lowerFmt" label="置信下限" width="90" align="right" />
            <ElTableColumn prop="upperFmt" label="置信上限" width="90" align="right" />
          </ElTable>
        </div>
      </div>
    </ElDialog>
  </div>
</template>

<script setup lang="ts">
  import { ref, computed } from 'vue'
  import { useMacroAnalysisStore } from '@/store/modules/macro-analysis/main'
  import { useMacroChartOptions } from '../composables/useMacroChartOptions'
  import type { ForecastPoint, SubItemForecastPoint } from '@/api/market/macro-analysis'
  import ChartTableCard from '@/views/market-analysis/_shared/chart-kit/ChartTableCard.vue'

  defineOptions({ name: 'MacroOverviewTab' })

  const cpiChartRef = ref<InstanceType<typeof ChartTableCard> | null>(null)

  const store = useMacroAnalysisStore()
  const detailsDialogVisible = ref(false)

  // 受数据周期控制器裁剪：按 displayDateStart/End 过滤历史数据，保留全部未来预测值
  const forecastPoints = computed<ForecastPoint[]>(() => {
    const all = store.report?.forecast ?? []
    const dateStart = store.displayDateStart?.substring(0, 7) || ''
    const dateEnd = store.displayDateEnd?.substring(0, 7) || ''
    if (!dateStart && !dateEnd) return all
    return all.filter((p) => {
      if (dateStart && p.date < dateStart) return false
      // 未来预测点（actual === null）始终保留，不受 dateEnd 裁剪
      if (p.actual === null && p.forecast !== null) return true
      if (dateEnd && p.date > dateEnd) return false
      return true
    })
  })
  const subItemForecasts = computed<SubItemForecastPoint[]>(() => {
    const all = store.report?.sub_item_forecasts ?? []
    const dateStart = store.displayDateStart?.substring(0, 7) || ''
    const dateEnd = store.displayDateEnd?.substring(0, 7) || ''
    if (!dateStart && !dateEnd) return all
    return all.filter((p) => {
      if (dateStart && p.date < dateStart) return false
      if (p.actual === null && p.forecast !== null) return true
      if (dateEnd && p.date > dateEnd) return false
      return true
    })
  })

  const { chartOption, subItemLegendLink } = useMacroChartOptions(forecastPoints, subItemForecasts)

  const chartEvents = { legendselectchanged: subItemLegendLink }

  function formatPct(val: number | null): string {
    if (val === null || val === undefined) return '—'
    return (val * 100).toFixed(2) + '%'
  }
  function formatRingVal(val: number | null): string {
    if (val === null || val === undefined) return '—'
    const pct = val.toFixed(2)
    return (val >= 0 ? '+' : '') + pct + '%'
  }

  // ── 方向预测详情 ──
  interface DirectionRow {
    date: string
    actualFmt: string
    fittedFmt: string
    forecastFmt: string
    foodRingFmt: string
    nonfoodRingFmt: string
    actualDirLabel: string
    predDirLabel: string
    correctLabel: string
    correct: boolean
  }

  const DIR_LABELS: Record<string, string> = { up: '涨 ↑', down: '跌 ↓', flat: '平 →' }

  const directionRows = computed<DirectionRow[]>(
    () =>
      store.report?.forecast
        .filter((p) => p.actual_direction !== null && p.actual !== null && p.forecast !== null)
        .map((p) => ({
          date: p.date.substring(0, 7),
          actualFmt: formatRingVal(p.actual),
          fittedFmt: formatRingVal(p.fitted),
          forecastFmt: formatRingVal(p.forecast),
          foodRingFmt: formatRingVal(p.food_ring),
          nonfoodRingFmt: formatRingVal(p.nonfood_ring),
          actualDirLabel: DIR_LABELS[p.actual_direction!] || '—',
          predDirLabel: DIR_LABELS[p.pred_direction!] || '—',
          correctLabel: p.direction_correct ? '✓ 正确' : '✗ 错误',
          correct: p.direction_correct!
        })) ?? []
  )

  // ── 全部预测点详情（含历史拟合值与未来预测值） ──
  interface AllPointRow {
    date: string
    actualFmt: string
    fittedFmt: string
    forecastFmt: string
    foodRingFmt: string
    nonfoodRingFmt: string
    lowerFmt: string
    upperFmt: string
  }

  const allPoints = computed<AllPointRow[]>(
    () =>
      store.report?.forecast
        .filter((p) => p.actual !== null || p.fitted !== null || p.forecast !== null)
        .map((p) => ({
          date: p.date.substring(0, 7),
          actualFmt: formatRingVal(p.actual),
          fittedFmt: formatRingVal(p.fitted),
          forecastFmt: formatRingVal(p.forecast),
          foodRingFmt: formatRingVal(p.food_ring),
          nonfoodRingFmt: formatRingVal(p.nonfood_ring),
          lowerFmt: formatRingVal(p.lower),
          upperFmt: formatRingVal(p.upper)
        })) ?? []
  )

  const directionTotalCount = computed(() => directionRows.value.length)
  const directionCorrectCount = computed(() => directionRows.value.filter((r) => r.correct).length)
  const directionWrongCount = computed(() => directionRows.value.filter((r) => !r.correct).length)
  const directionAccuracy = computed(() => {
    if (!directionTotalCount.value) return '—'
    return formatPct(directionCorrectCount.value / directionTotalCount.value)
  })

  function directionRowClass({ row }: { row: DirectionRow }) {
    return row.correct ? 'direction-row--correct' : 'direction-row--wrong'
  }

  const _latestForecast = computed(() => {
    const withForecast = forecastPoints.value.filter((p) => p.forecast !== null)
    return withForecast.length ? withForecast[withForecast.length - 1] : null
  })

  const _latestYoY = computed(() => {
    const yoy = store.report?.cpi_yoy
    return yoy?.length ? yoy[yoy.length - 1] : null
  })

  // 全年累计 CPI 环比 = 连乘 - 1
  const annualGrowth = computed(() => {
    const points = forecastPoints.value.filter((p) => p.forecast !== null)
    if (!points.length) return null
    const ringVals = points.map((p) => 1 + (p.forecast ?? 0) / 100)
    const product = ringVals.reduce((acc, v) => acc * v, 1)
    return (product - 1) * 100
  })

  // ── 外生变量中文映射 ──
  const EXOG_CN_MAP: Record<string, string> = {
    spring_pre: '春节前',
    spring_dur: '春节中',
    spring_post: '春节后',
    veg_l1: '蔬菜(滞后1)',
    veg_l3: '蔬菜(滞后3)',
    pork_l1: '猪肉(滞后1)',
    pork_l3: '猪肉(滞后3)',
    sow_l6: '能繁母猪(滞后6)',
    crb_l1: 'CRB(滞后1)',
    crude_l1: '原油(滞后1)',
    pmi_l1: 'PMI(滞后1)',
    ppi_consumer_l1: 'PPI(滞后1)',
    agri_input_l1: '农资(滞后1)',
    m1_l6: 'M1(滞后6)',
    soi_l1: 'SOI(滞后1)',
    coal_l1: '焦煤(滞后1)',
    pig_grain_l3: '猪粮比(滞后3)',
    bond10y_l1: '国债(滞后1)'
  }

  function formatExog(_row: Record<string, unknown>, _col: unknown, val: unknown): string {
    if (typeof val !== 'string' || !val) return String(val)
    if (val === 'no_exog') return '无外生变量'
    try {
      // 解析 Python 列表字符串: "['a', 'b']" → ["a", "b"]
      const items: string[] = JSON.parse(val.replace(/'/g, '"'))
      return items.map((v) => EXOG_CN_MAP[v] || v).join('，')
    } catch (error: unknown) {
      console.error('[MacroOverviewTab->formatExog] error:', error)
      return val
    }
  }

  function fmtNum(_row: Record<string, unknown>, _col: unknown, val: unknown) {
    return typeof val === 'number' ? val.toFixed(2) : String(val)
  }

  function fmtPct(_row: Record<string, unknown>, _col: unknown, val: unknown) {
    return typeof val === 'number' ? `${(val * 100).toFixed(2)}%` : String(val)
  }
</script>

<style scoped lang="scss">
  .macro-overview-tab {
    .macro-chart-container {
      position: relative;
      padding: 16px;
      margin-bottom: 16px;
      background: var(--el-bg-color, #fff);
      border: 1px solid var(--el-border-color-lighter, var(--art-gray-300));
      border-radius: var(--radius-lg);
    }

    // ── 图表右上角浮动面板 ──
    .chart-floating-panel {
      position: absolute;
      top: 0;
      right: 16px;
      z-index: 10;
      display: flex;
      flex-wrap: wrap;
      gap: 10px;
      align-items: center;
      max-width: 60%;
      padding: 6px 12px;
      font-size: 13px;
      color: var(--el-text-color-regular, var(--art-gray-700));
      background: var(--el-bg-color-overlay, rgb(255 255 255 / 95%));
      border: 1px solid var(--el-border-color-lighter, var(--art-gray-400));
      border-radius: 8px;
      box-shadow: var(--el-box-shadow-light, var(--shadow-sm));

      .panel-left {
        display: flex;
        flex-wrap: wrap;
        gap: 8px;
        align-items: center;
      }

      .panel-mode {
        padding: 2px 8px;
        font-size: 12px;
        color: var(--el-color-primary, var(--art-primary));
        background: var(--el-color-primary-light-9, rgb(64 158 255 / 10%));
        border-radius: var(--radius-lg);
      }

      .panel-steps {
        padding: 2px 8px;
        font-size: 12px;
        color: var(--el-color-success, var(--art-success));
        background: var(--el-color-success-light-9, rgb(103 194 58 / 10%));
        border-radius: var(--radius-lg);
      }

      .panel-annual {
        padding: 2px 8px;
        font-size: 12px;
        color: var(--el-color-warning, var(--art-warning));
        background: var(--el-color-warning-light-9, rgb(230 162 60 / 10%));
        border-radius: var(--radius-lg);
      }

      .panel-config-btn {
        margin-left: 4px;
      }
    }

    .macro-chart {
      width: 100%;
    }

    .evaluation-details-container {
      display: flex;
      flex-direction: column;
      gap: 20px;
    }

    .macro-chart-placeholder {
      position: absolute;
      top: 50%;
      left: 50%;
      font-size: 14px;
      color: var(--el-text-color-placeholder, var(--art-gray-500));
      pointer-events: none;
      transform: translate(-50%, -50%);
    }

    .macro-section-title {
      margin-bottom: 12px;
      font-size: 15px;
      font-weight: 600;
      color: var(--el-text-color-primary, var(--art-gray-900));
    }

    .macro-ranking {
      padding: 0;
      margin-bottom: 0;
      background: transparent;
      border: none;
      border-radius: 0;
    }

    .macro-direction {
      padding: 0;
      background: transparent;
      border: none;
      border-radius: 0;
    }

    .macro-section-subtitle {
      margin-left: 6px;
      font-size: 13px;
      font-weight: 400;
      color: var(--el-text-color-secondary, var(--art-gray-600));
    }

    .direction-summary {
      display: flex;
      gap: 20px;
      padding: 10px 16px;
      margin-top: 12px;
      font-size: 14px;
      color: var(--el-text-color-regular, var(--art-gray-700));
      background: var(--el-fill-color-light, var(--art-gray-200));
      border-radius: 8px;

      &__item {
        display: inline-flex;
        gap: 4px;
        align-items: center;

        strong {
          font-size: 15px;
          color: var(--el-color-primary, var(--art-primary));
        }
      }
    }

    .text-success {
      font-weight: 600;
      color: var(--el-color-success, var(--art-success));
    }

    .text-danger {
      font-weight: 600;
      color: var(--el-color-danger, var(--art-error));
    }

    .mb-4 {
      margin-bottom: 16px;
    }

    .mt-4 {
      margin-top: 16px;
    }
  }
</style>

<style>
  /* 方向预测表行高亮（非 scoped，因为 row-class-name 在 el-table 内部） */
  .direction-row--correct {
    --el-table-tr-bg-color: var(--art-gray-100);
  }

  .direction-row--wrong {
    --el-table-tr-bg-color: var(--art-gray-100);
  }
</style>
