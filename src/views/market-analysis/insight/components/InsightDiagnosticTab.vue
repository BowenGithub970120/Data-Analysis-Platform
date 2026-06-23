<template>
  <!-- 骨架屏 -->
  <template v-if="store.loading">
    <div style="display: flex; gap: 16px; margin-bottom: 16px">
      <ElCard shadow="never" class="art-custom-card" style="flex: 1">
        <ElSkeleton :rows="3" animated />
      </ElCard>
      <ElCard shadow="never" class="art-custom-card" style="flex: 1">
        <ElSkeleton :rows="3" animated />
      </ElCard>
    </div>
    <div style="display: flex; gap: 16px; margin-bottom: 16px">
      <ElCard shadow="never" class="art-custom-card" style="flex: 1">
        <ElSkeleton :rows="4" animated />
      </ElCard>
      <ElCard shadow="never" class="art-custom-card" style="flex: 1">
        <ElSkeleton :rows="4" animated />
      </ElCard>
    </div>
    <ElCard shadow="never" class="art-custom-card mb-4">
      <ElSkeleton :rows="5" animated />
    </ElCard>
  </template>

  <template v-else-if="emptyStateMessage">
    <ElCard shadow="never" class="art-custom-card mb-4">
      <ElEmpty :description="emptyStateMessage">
        <ElButton type="primary" @click="store.settingsPanelVisible = true">
          打开设置上传数据源
        </ElButton>
      </ElEmpty>
    </ElCard>
  </template>

  <template v-else>
    <!-- P0-ARIMA-cache fix: 显示本次训练失败的模型（如果后端传 failed_models 字段） -->
    <ElAlert
      v-if="failedModelEntries.length"
      :title="`${failedModelEntries.length} 个模型本次训练未成功，结果不完整`"
      type="warning"
      :closable="false"
      show-icon
      class="mb-4"
    >
      <template #default>
        <div class="failed-models-row">
          <span>失败模型：</span>
          <ElTag
            v-for="m in failedModelEntries"
            :key="m.key"
            size="small"
            type="warning"
            effect="plain"
          >
            {{ m.label }}
          </ElTag>
        </div>
      </template>
    </ElAlert>

    <section class="analysis-grid mb-4 analysis-grid--2col-equal">
      <ElCard shadow="never" class="art-custom-card interpretation-card">
        <template #header>
          <div class="panel-header panel-header--stack">
            <div>
              <span>模型解释</span>
              <span class="panel-subtitle">把模型术语翻译成业务可理解的判断依据</span>
            </div>
            <span class="panel-badge">{{ store.summary?.selected_model || '当前模型' }}</span>
          </div>
        </template>
        <div class="interpretation-list interpretation-list--three-cols">
          <div class="interpretation-item">
            <span class="interpretation-item__label">方法含义</span>
            <strong>{{ selectedModelBusinessLabel }}</strong>
          </div>
          <div class="interpretation-item">
            <span class="interpretation-item__label">误差判断</span>
            <strong>{{ accuracyNarrative }}</strong>
          </div>
          <div class="interpretation-item">
            <span class="interpretation-item__label">稳定性提示</span>
            <strong>{{ modelTrustSignal }}</strong>
          </div>
        </div>
      </ElCard>

      <ElCard shadow="never" class="art-custom-card interpretation-card">
        <template #header>
          <div class="panel-header panel-header--stack">
            <div>
              <span>参数与指标提示</span>
              <span class="panel-subtitle">避免用户只看到缩写，不知道它意味着什么</span>
            </div>
            <span class="panel-badge">业务翻译</span>
          </div>
        </template>
        <div class="metric-explain-grid">
          <div class="metric-explain-card">
            <span>MAPE</span>
            <strong>{{ formatPercent(store.summary?.selected_model_metrics.mape) }}</strong>
            <p>表示平均误差比例，越低越稳定。</p>
            <!-- 衰减MAPE -->
            <template
              v-if="
                store.mapeDecayEnabled &&
                store.summary?.selected_model_metrics.decay_mape !== undefined
              "
            >
              <div class="metric-sub"
                >衰减MAPE:
                {{ store.summary.selected_model_metrics.decay_mape?.toFixed(1) ?? '-' }}%</div
              >
            </template>
            <!-- 分段时间窗MAPE -->
            <template v-if="store.summary?.selected_model_metrics.segment_mape">
              <div
                v-for="(value, key) in store.summary.selected_model_metrics.segment_mape"
                :key="key"
                class="metric-sub"
              >
                近{{ key.replace('recent_', '') }}期MAPE: {{ value?.toFixed(1) ?? '-' }}%
              </div>
            </template>
            <!-- 趋势信号 -->
            <template
              v-if="store.mapeShowTrendSignal && store.summary?.selected_model_metrics.trend_signal"
            >
              <div class="metric-sub">
                <ElTag
                  :type="trendTagType(store.summary.selected_model_metrics.trend_signal ?? '')"
                  size="small"
                >
                  {{ trendLabel(store.summary.selected_model_metrics.trend_signal ?? '') }}
                </ElTag>
              </div>
            </template>
          </div>
          <div class="metric-explain-card">
            <span>自回归</span>
            <strong>{{
              store.summary?.selected_model_metrics.uses_autoregression ? '使用' : '未使用'
            }}</strong>
            <p>是否直接利用历史自身节奏做预测。</p>
          </div>
          <div class="metric-explain-card">
            <span>样本量</span>
            <strong>{{ formatInteger(store.summary?.selected_model_metrics.sample_size) }}</strong>
            <p>参与建模的历史样本数量，越多通常越稳。</p>
          </div>
          <div class="metric-explain-card">
            <span>白噪声检验</span>
            <strong>{{
              store.summary?.selected_model_metrics.white_noise_pass === 1
                ? '通过'
                : store.summary?.selected_model_metrics.white_noise_pass === 0
                  ? '未通过'
                  : '待返回'
            }}</strong>
            <p>用于观察残差是否仍含未解释结构。</p>
          </div>
        </div>
      </ElCard>
    </section>

    <!-- P2: 偏差复盘从 Overview 移至 Diagnostic -->
    <ElCard shadow="never" class="art-custom-card insight-panel-card mb-4">
      <template #header>
        <div class="panel-header panel-header--stack">
          <div>
            <span>偏差复盘预览</span>
            <span class="panel-subtitle"
              >回看最近几次历史目标月预测误差与方向，辅助诊断模型偏差</span
            >
          </div>
          <span class="panel-badge">Bias Review</span>
        </div>
      </template>
      <ElEmpty v-if="!sortedBiasReview.length" description="暂无偏差复盘数据" />
      <div v-else class="table-scroll-shell">
        <ElTable
          :data="sortedBiasReview"
          size="small"
          stripe
          max-height="320"
          :row-class-name="biasReviewRowClass"
        >
          <ElTableColumn prop="target_month" label="目标月" width="100" />
          <ElTableColumn prop="model_name" label="模型" min-width="120" show-overflow-tooltip />
          <ElTableColumn label="预测值" min-width="100" align="right">
            <template #default="{ row }">{{
              formatDecimalWithUnit(row.predicted_value, '吨')
            }}</template>
          </ElTableColumn>
          <ElTableColumn label="实际值" min-width="100" align="right">
            <template #default="{ row }">{{
              formatDecimalWithUnit(row.actual_value, '吨')
            }}</template>
          </ElTableColumn>
          <ElTableColumn label="APE" min-width="80" align="right">
            <template #default="{ row }">{{ formatPercent(row.ape) }}</template>
          </ElTableColumn>
          <ElTableColumn prop="direction" label="方向" width="80" />
          <ElTableColumn label="复盘提示" min-width="200" show-overflow-tooltip>
            <template #default="{ row }">{{ row.root_causes?.[0] || '待补充' }}</template>
          </ElTableColumn>
        </ElTable>
      </div>
    </ElCard>

    <!-- P0: 多模型诊断概览（关键指标对比表） -->
    <MultiModelDiagnosticsSummary
      v-if="hasDiagnosticsMap"
      :diagnostics-map="store.modelDiagnosticsMap"
      :label-of="labelOf"
      :color-of="colorOf"
      :visible-model-keys="visibleModelKeys"
      :is-all-visible="isAllVisible"
      :metrics-lookup="metricsLookup"
      @toggle-model="onToggleModel"
      @toggle-all="onToggleAll"
    />

    <!-- P0: 时间序列模型诊断图表（多模型叠加：所有训练结果同图对比，不受选择模型限制） -->
    <InsightDiagnosticCharts
      :diagnostics-map="store.modelDiagnosticsMap"
      @drilldown="handleDiagnosticDrilldown"
    />

    <!-- 机器学习特征面板 + 模型诊断补充：2列并列，页面最下方 -->
    <section class="analysis-grid mb-4 analysis-grid--2col-equal">
      <ElCard shadow="never" class="art-custom-card interpretation-card">
        <template #header>
          <div class="panel-header panel-header--stack">
            <div>
              <span>机器学习特征面板</span>
              <span class="panel-subtitle">直接查看当前启用的特征工程与模型扩展策略</span>
            </div>
            <span class="panel-badge">Feature Config</span>
          </div>
        </template>
        <template v-if="isFeatureModel || isEnsembleModel">
          <div class="feature-preview-grid">
            <div
              v-for="item in featureConfigPreviewRows"
              :key="item.label"
              class="feature-preview-chip"
            >
              <span>{{ item.label }}</span>
              <strong>{{ item.value }}</strong>
            </div>
          </div>
        </template>
        <ElEmpty
          v-else
          description="当前模型未使用特征工程，该面板仅在使用特征工程回归或混合集成模型时展示"
        />
      </ElCard>

      <ElCard shadow="never" class="art-custom-card interpretation-card">
        <template #header>
          <div class="panel-header panel-header--stack">
            <div>
              <span>模型诊断补充</span>
              <span class="panel-subtitle">当使用特征工程或集成模型时，补充展示关键诊断信息</span>
            </div>
            <span class="panel-badge">Diagnostics+</span>
          </div>
        </template>
        <template v-if="isFeatureModel || isEnsembleModel">
          <div class="feature-preview-grid feature-preview-grid--compact">
            <div
              v-for="item in modelDiagnosticCards"
              :key="item.label"
              class="feature-preview-chip"
            >
              <span>{{ item.label }}</span>
              <strong>{{ item.value }}</strong>
              <small>{{ item.desc }}</small>
            </div>
          </div>
        </template>
        <ElEmpty
          v-else
          :description="`当前模型为${store.summary?.selected_model || '基础模型'}，诊断补充信息仅在特征工程或集成模型时可用`"
        />
      </ElCard>
    </section>

    <!-- Top 特征 + 集成权重：2列并列 -->
    <section class="analysis-grid mb-4 analysis-grid--2col-equal">
      <ElCard shadow="never" class="art-custom-card interpretation-card">
        <template #header>
          <div class="panel-header panel-header--stack">
            <div>
              <span>Top 特征</span>
              <span class="panel-subtitle">展示模型当前最核心的输入特征，便于理解预测依据</span>
            </div>
            <span class="panel-badge">Top Features</span>
          </div>
        </template>
        <div v-if="featureImportanceRows.length" class="feature-bars">
          <div v-for="item in featureImportanceRows" :key="item.name" class="feature-bars__row">
            <div class="feature-bars__head">
              <span>{{ item.name }}</span>
              <strong>{{ item.score.toFixed(1) }}%</strong>
            </div>
            <div class="feature-bars__track">
              <div
                class="feature-bars__fill"
                :class="`is-${item.tone}`"
                :style="{ width: `${item.score}%` }"
              ></div>
            </div>
          </div>
        </div>
        <ElEmpty
          v-else
          :description="
            isFeatureModel
              ? '特征工程回归模型尚未返回特征清单'
              : '当前模型未使用特征工程，Top 特征仅在特征工程回归或 XGBoost 模型时可用'
          "
        />
      </ElCard>

      <ElCard shadow="never" class="art-custom-card interpretation-card">
        <template #header>
          <div class="panel-header panel-header--stack">
            <div>
              <span>集成权重</span>
              <span class="panel-subtitle">当采用混合集成时，展示各基模型的当前加权占比</span>
            </div>
            <span class="panel-badge">Ensemble Weight</span>
          </div>
        </template>
        <div
          v-if="selectedEnsembleWeights.length"
          class="feature-preview-grid feature-preview-grid--compact"
        >
          <div
            v-for="item in selectedEnsembleWeights"
            :key="item.name"
            class="feature-preview-chip"
          >
            <span>{{ item.name }}</span>
            <strong>{{ (item.weight * 100).toFixed(1) }}%</strong>
            <div class="feature-preview-progress">
              <div
                class="feature-preview-progress__fill"
                :style="{ width: `${item.weight * 100}%` }"
              ></div>
            </div>
          </div>
        </div>
        <ElEmpty
          v-else
          :description="
            isEnsembleModel
              ? '混合集成模型尚未返回权重信息'
              : '当前模型未使用集成加权，集成权重仅在混合集成模型时可用'
          "
        />
      </ElCard>
    </section>
  </template>
</template>

<script setup lang="ts">
  import { useMarketInsightStore } from '@/store/modules/market-insight'
  import { useInsightFormatters } from '../composables/useInsightFormatters'
  import { useInsightComputed } from '../composables/useInsightComputed'
  import { useMultiModelVisibility } from '../composables/useMultiModelVisibility'
  import type { useInsightCharts } from '../composables/useInsightCharts'
  import InsightDiagnosticCharts from './InsightDiagnosticCharts.vue'
  import MultiModelDiagnosticsSummary from './MultiModelDiagnosticsSummary.vue'

  const props = defineProps<{
    chartsModule: ReturnType<typeof useInsightCharts>
    actionsModule: {
      calculateForecastHorizon: (selectedTargetMonth?: string | string[]) => number
    }
  }>()

  const store = useMarketInsightStore()
  const {
    formatTon,
    formatPercent,
    formatInteger,
    formatDecimalWithUnit,
    buildMonthRangeFromList
  } = useInsightFormatters()

  const computedResults = useInsightComputed({
    buildMonthRangeFromList,
    calculateForecastHorizon: props.actionsModule.calculateForecastHorizon
  })

  const {
    selectedModelBusinessLabel,
    accuracyNarrative,
    modelTrustSignal,
    featureConfigPreviewRows,
    modelDiagnosticCards,
    featureImportanceRows,
    selectedEnsembleWeights,
    emptyStateMessage,
    isFeatureModel,
    isEnsembleModel,
    currentModelFamily
  } = computedResults

  // ── 偏差复盘按目标月升序 ─────────────────────────────────────
  import { computed, ref } from 'vue'
  const sortedBiasReview = computed(() =>
    [...(store.biasReviewPreview || [])].sort((a, b) =>
      a.target_month.localeCompare(b.target_month)
    )
  )

  // ── 诊断图表联动下钻：高亮偏差复盘表对应行 ─────────────────
  const drilldownHighlightRow = ref<string | null>(null)

  const handleDiagnosticDrilldown = (payload: {
    chartType: string
    dataPoint: Record<string, unknown>
  }) => {
    console.warn('[DiagnosticTab] drilldown:', payload)
    // 从 dataPoint 提取月份用于高亮
    const month = payload.dataPoint?.name as string | undefined
    if (month) {
      drilldownHighlightRow.value = month
      // 3 秒后自动清除高亮
      setTimeout(() => {
        drilldownHighlightRow.value = null
      }, 3000)
    }
  }

  // 偏差复盘表格行高亮样式
  const biasReviewRowClass = ({ row }: { row: { target_month: string } }) => {
    if (drilldownHighlightRow.value && row.target_month === drilldownHighlightRow.value) {
      return 'bias-review-row--highlighted'
    }
    return ''
  }

  // ── 趋势信号辅助函数 ─────────────────────────────────────────
  const trendTagType = (signal: string) => {
    switch (signal) {
      case 'improving':
        return 'success'
      case 'degrading':
        return 'danger'
      default:
        return 'info'
    }
  }
  const trendLabel = (signal: string) => {
    switch (signal) {
      case 'improving':
        return '改善 ↑'
      case 'degrading':
        return '恶化 ↓'
      default:
        return '稳定 →'
    }
  }

  // ── P0-ARIMA-cache fix: 本次训练失败的模型列表 ──────────────────
  // 后端 result_builder.py 在 result 顶层会注入 failed_models（key 列表）
  // 这里与 modelDetailMap 里的中文 label 组合，前端 Alert 用更友好的名称展示。
  const failedModelEntries = computed<Array<{ key: string; label: string }>>(() => {
    const list = (store.summary as unknown as { failed_models?: string[] } | null)?.failed_models
    if (!Array.isArray(list) || list.length === 0) return []
    return list.map((key) => {
      const detail = store.modelDetailMap?.[key]
      return { key, label: detail?.model_name ?? key }
    })
  })

  // ── P0: 多模型诊断概览所需的 props / handlers ─────────────────
  const hasDiagnosticsMap = computed(
    () => Object.keys(store.modelDiagnosticsMap ?? {}).length > 0
  )

  // 复用同一个 multi-model visibility 实例，使 summary 表格与图表 chip 状态同步
  const visibility = useMultiModelVisibility(
    computed(() => store.modelDiagnosticsMap ?? {}),
    {
      labelResolver: (key) => store.modelDetailMap?.[key]?.model_name ?? key
    }
  )
  const { visibleModelKeys, isAllVisible, toggleModel, setAllVisible } = visibility
  const colorOf = visibility.colorOf
  const labelOf = visibility.labelOf
  const onToggleModel = (key: string) => toggleModel(key)
  const onToggleAll = (visible: boolean) => setAllVisible(visible)

  /** 指标对照表（用于表格的 MAPE / RMSE / MBE / 峰值偏差 列） */
  // modelResults 的 key 来自后端 router：model_name（中文/英文名，如 "ARIMA"）
  // modelDetailMap 的 key 是 model_key（英文，如 "arima"）
  // 这里把 modelResults 重新按 model_key 索引，方便与 modelDiagnosticsMap 合并使用
  const metricsLookup = computed<
    Record<string, { mape?: number | null; rmse?: number | null; mbe?: number | null; peak_deviation?: number | null }>
  >(() => {
    const out: Record<
      string,
      { mape?: number | null; rmse?: number | null; mbe?: number | null; peak_deviation?: number | null }
    > = {}
    const map = store.modelResults ?? {}
    const detailMap = store.modelDetailMap ?? {}
    // 建立 model_name → model_key 反向索引（一个 model_name 在当前系统里只对应一个 model_key）
    const nameToKey: Record<string, string> = {}
    for (const [modelKey, detail] of Object.entries(detailMap)) {
      if (detail?.model_name) nameToKey[detail.model_name] = modelKey
    }
    for (const [name, row] of Object.entries(map)) {
      const modelKey = nameToKey[name] ?? name
      out[modelKey] = {
        mape: row.backtest_mape ?? null,
        rmse: row.backtest_rmse ?? null,
        mbe: row.backtest_mbe ?? null,
        peak_deviation: row.backtest_peak_deviation ?? null
      }
    }
    return out
  })
</script>

<style lang="scss" scoped>
  /* ── MAPE 子指标行 ─────────────────────────────────────────── */
  .metric-sub {
    margin-top: 4px;
    font-size: 12px;
    line-height: 1.6;
    color: var(--el-text-color-secondary);
  }

  /* ── 诊断图表联动高亮行 ───────────────────────────────────── */
  :deep(.bias-review-row--highlighted) {
    background-color: color-mix(in srgb, var(--el-color-primary) 18%, transparent) !important;
    transition: background-color 0.3s ease;
  }

  /* ── 失败模型行 ─────────────────────────────────────────── */
  .failed-models-row {
    display: flex;
    flex-wrap: wrap;
    gap: 6px;
    align-items: center;
    font-size: 12px;
    color: var(--el-text-color-regular);
  }
</style>
