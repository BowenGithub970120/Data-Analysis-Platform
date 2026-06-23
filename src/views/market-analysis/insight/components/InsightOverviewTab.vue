<template>
  <template v-if="true">
    <ElCard v-if="emptyStateMessage" shadow="never" class="art-custom-card mb-4">
      <ElEmpty :description="emptyStateMessage" />
    </ElCard>

    <!-- P0: 图表上移 — "结论→证据→理由" 认知流 -->
    <ElCard shadow="never" class="art-custom-card mb-4 chart-card chart-card--primary">
      <template #header>
        <div class="panel-header panel-header--stack">
          <div>
            <span>进口数量主视图</span>
            <span class="panel-subtitle"
              >拆成上层总计趋势 + 下层国别份额，时间轴联动，便于同时看总量与结构</span
            >
          </div>
          <button class="settings-trigger" type="button" @click="store.settingsPanelVisible = true"
            >调整预测设置</button
          >
        </div>
      </template>
      <div class="dual-chart-layout">
        <section class="dual-chart-panel dual-chart-panel--primary">
          <div class="dual-chart-panel__head">
            <div>
              <strong>进口量走势</strong>
              <p>保留预测起点与预测带，专门服务于总量判断</p>
            </div>
            <span class="panel-badge panel-badge--forecast">Total Line</span>
          </div>
          <ChartErrorBoundary chart-name="进口量走势">
            <div ref="combinedChartRef" class="chart-shell chart-shell--main-top"></div>
          </ChartErrorBoundary>
        </section>
        <section class="dual-chart-panel dual-chart-panel--secondary">
          <div class="dual-chart-panel__head">
            <div>
              <strong>国别份额</strong>
              <p>按月份叠加展示各来源国占比，与上层时间轴联动观察结构切换</p>
            </div>
          </div>
          <div class="chart-share-summary">
            <div
              v-for="item in topCountryShareSummary"
              :key="item.label"
              class="chart-share-summary__item"
            >
              <span class="chart-share-summary__rank">{{ item.rank }}</span>
              <div class="chart-share-summary__body">
                <div class="chart-share-summary__head">
                  <span class="chart-share-summary__label">{{ item.label }}</span>
                  <span class="chart-share-summary__delta">{{ item.deltaText }}</span>
                </div>
                <div class="chart-share-summary__metrics">
                  <strong>{{ item.share.toFixed(1) }}%</strong>
                  <small>{{ formatTon(item.value) }}</small>
                </div>
                <div class="chart-share-summary__bar">
                  <span
                    class="chart-share-summary__bar-fill"
                    :style="{ width: `${item.share}%` }"
                  ></span>
                </div>
              </div>
            </div>
          </div>
          <ChartErrorBoundary chart-name="国别份额">
            <div ref="countryShareChartRef" class="chart-shell chart-shell--main-bottom"></div>
          </ChartErrorBoundary>
          <div
            v-if="!COUNTRY_KEYS.some((key) => hasCountrySeriesData(key))"
            class="chart-runtime-empty"
          >
            暂无可展示的国别结构数据，请先同步数据源或调整目标月份。
          </div>
        </section>
      </div>
    </ElCard>

    <!-- 系统推荐模型 -->
    <ElCard shadow="never" class="art-custom-card briefing-card recommendation-card">
      <template #header>
        <div class="panel-header panel-header--stack">
          <div>
            <span>系统推荐模型</span>
            <span class="panel-subtitle"
              >行情叙事视角 · 结合业务场景输出推荐排序与采用差异提示（纯数理精度排名见
              Sktime）</span
            >
          </div>
          <span class="panel-badge">Model Rank · Insight</span>
        </div>
      </template>
      <div v-if="rankedModelRecommendations.length" class="recommendation-inner">
        <!-- hero 与 alert-card 并列显示在一行 -->
        <div class="recommendation-top-row">
          <div class="recommendation-hero">
            <div>
              <div class="recommendation-hero__label">推荐优先项</div>
              <div class="recommendation-hero__title">{{ recommendedModelLabel }}</div>
              <p class="recommendation-hero__desc">{{
                currentControls?.recommended_model_reason || '等待系统生成推荐依据'
              }}</p>
            </div>
            <div class="recommendation-hero__badge-group">
              <div
                class="recommendation-hero__badge"
                :class="{ 'is-active': store.modelMode === '系统推荐' }"
              >
                {{ store.modelMode === '系统推荐' ? '当前按推荐策略运行' : '当前未按推荐策略运行' }}
              </div>
            </div>
          </div>
          <div v-if="selectedVsRecommendedAlert" class="recommendation-alert-card">
            <div class="recommendation-alert-card__eyebrow">采用差异提示</div>
            <div class="recommendation-alert-card__title">{{
              selectedVsRecommendedAlert.title
            }}</div>
            <p class="recommendation-alert-card__desc">{{ selectedVsRecommendedAlert.desc }}</p>
            <div class="recommendation-alert-card__meta">
              <span>当前采用：{{ store.summary?.selected_model || '—' }}</span>
              <span>系统推荐：{{ recommendedModelLabel }}</span>
            </div>
          </div>
        </div>
        <!-- rank list 用 table 形式展示 -->
        <table class="recommendation-rank-table">
          <thead>
            <tr>
              <th class="recommendation-rank-table__col-rank">#</th>
              <th class="recommendation-rank-table__col-model">模型</th>
              <th class="recommendation-rank-table__col-metric">MAPE</th>
              <th class="recommendation-rank-table__col-metric">MBE</th>
              <th class="recommendation-rank-table__col-metric">峰值偏差</th>
              <th class="recommendation-rank-table__col-metric">RMSE</th>
              <th class="recommendation-rank-table__col-priority">优先级</th>
              <th class="recommendation-rank-table__col-reason">推荐理由</th>
            </tr>
          </thead>
          <tbody>
            <tr
              v-for="(item, index) in decoratedRecommendations"
              :key="item.value"
              class="recommendation-rank-row"
              :class="{
                'is-top': index === 0,
                'is-selected': currentControls?.recommended_model_mode === item.value
              }"
            >
              <td class="recommendation-rank-table__col-rank">
                <span class="recommendation-rank-row__order">{{ index + 1 }}</span>
              </td>
              <td class="recommendation-rank-table__col-model">
                <strong>{{ item.label }}</strong>
              </td>
              <td class="recommendation-rank-table__col-metric">
                <template v-if="hasRecommendationMetrics(item)">
                  {{ formatMetricNumber(item.mape, '%', 2) }}
                </template>
                <span v-else class="recommendation-metric__placeholder">—</span>
              </td>
              <td class="recommendation-rank-table__col-metric" :class="mbeTone(item.mbe)">
                <template v-if="hasRecommendationMetrics(item)">
                  {{ formatMetricNumber(item.mbe, '', 2) }}
                </template>
                <span v-else class="recommendation-metric__placeholder">—</span>
              </td>
              <td class="recommendation-rank-table__col-metric">
                <template v-if="hasRecommendationMetrics(item)">
                  {{ formatMetricNumber(item.peak_deviation, '', 2) }}
                </template>
                <span v-else class="recommendation-metric__placeholder">—</span>
              </td>
              <td class="recommendation-rank-table__col-metric">
                <template v-if="hasRecommendationMetrics(item)">
                  {{ formatMetricNumber(item.rmse, '', 2) }}
                </template>
                <span v-else class="recommendation-metric__placeholder">—</span>
              </td>
              <td class="recommendation-rank-table__col-priority">{{ item.priority }}</td>
              <td class="recommendation-rank-table__col-reason">{{ item.reason }}</td>
            </tr>
          </tbody>
        </table>
      </div>
      <ElEmpty
        v-else
        description="模型推荐数据暂未生成，请检查数据源配置后重新加载"
        :image-size="60"
      />
    </ElCard>
  </template>
</template>

<script setup lang="ts">
  import { useMarketInsightStore } from '@/store/modules/market-insight'
  import { COUNTRY_KEYS } from '../composables/useInsightState'
  import { useInsightFormatters } from '../composables/useInsightFormatters'
  import { useInsightComputed } from '../composables/useInsightComputed'
  import ChartErrorBoundary from './ChartErrorBoundary.vue'
  import type { useInsightCharts } from '../composables/useInsightCharts'

  const props = defineProps<{
    chartsModule: ReturnType<typeof useInsightCharts>
    actionsModule: {
      calculateForecastHorizon: (selectedTargetMonth?: string | string[]) => number
    }
  }>()

  defineEmits<{
    saveVersion: []
  }>()

  const store = useMarketInsightStore()
  const { formatTon, formatPercent, formatDecimalWithUnit, buildMonthRangeFromList } =
    useInsightFormatters()

  const computedResults = useInsightComputed({
    buildMonthRangeFromList,
    calculateForecastHorizon: props.actionsModule.calculateForecastHorizon
  })

  const {
    recommendedModelLabel,
    currentControls,
    selectedVsRecommendedAlert,
    rankedModelRecommendations,
    topCountryShareSummary,
    emptyStateMessage,
    parameterSourceShortLabel,
    hasCountrySeriesData
  } = computedResults

  const { combinedChartRef, countryShareChartRef } = props.chartsModule

  // ── 推荐卡指标渲染辅助 ─────────────────────────────────────────
  // modelResults 是后端训练结果（key = model_name），含 mape/mae/rmse/mbe/peak_deviation。
  // 用 model_name 索引，方便推荐项直接拉到 RMSE。
  const modelRowMap = computed(() => {
    const map = new Map<string, Record<string, unknown>>()
    const results = (store.modelResults as unknown as Record<string, Record<string, unknown>>) || {}
    for (const [key, row] of Object.entries(results || {})) {
      if (!row) continue
      const modelName = String((row as { model_name?: string }).model_name || key)
      map.set(modelName, row as Record<string, unknown>)
    }
    return map
  })

  const decoratedRecommendations = computed(() =>
    rankedModelRecommendations.value.map((item) => {
      // 优先按 label 取（modelName），其次按 value（key）
      const row = modelRowMap.value.get(item.label) || modelRowMap.value.get(item.value)
      return {
        ...item,
        // 给 RMSE 兜底（已存在的指标优先用 item 自带）
        rmse:
          (item as Record<string, unknown>).rmse ??
          (row?.backtest_rmse as number | null | undefined) ??
          null
      }
    })
  )

  /** 任意一项指标有效（mape/mbe/peak_deviation/rmse）就显示指标行 */
  const hasRecommendationMetrics = (item: Record<string, unknown>) => {
    return ['mape', 'mbe', 'peak_deviation', 'rmse'].some((k) => {
      const v = item?.[k]
      return v !== undefined && v !== null && !Number.isNaN(v)
    })
  }

  /**
   * 数字格式化：null / NaN 显示 —，否则按「值域」自适应精度并附加单位。
   * ARIMA/SARIMA 族 MAPE 普遍在 0.0001~0.001 量级，硬编码 2 位会显示成 "0.00%"，
   * 视觉上等同于"没结果"；按量级自动切位能保证不论大数小数都看得见。
   */
  const formatMetricNumber = (value: unknown, suffix = '', digits = 2): string => {
    if (value === null || value === undefined) return '—'
    const num = Number(value)
    if (Number.isNaN(num)) return '—'
    const abs = Math.abs(num)
    let effectiveDigits = digits
    if (abs !== 0) {
      if (abs < 0.01) effectiveDigits = 4
      else if (abs < 1) effectiveDigits = 3
      else if (abs < 100) effectiveDigits = 2
      else effectiveDigits = 0
    }
    return num.toFixed(effectiveDigits) + suffix
  }

  /** MBE 方向：正（低估）显示暖色，负（高估）显示冷色 */
  const mbeTone = (value: unknown): string => {
    const num = Number(value)
    if (!Number.isFinite(num)) return ''
    if (num > 0) return 'recommendation-metric__value--warm'
    if (num < 0) return 'recommendation-metric__value--cool'
    return ''
  }
</script>
