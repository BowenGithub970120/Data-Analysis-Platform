<template>
  <!-- @ts-nocheck -->
  <div class="market-insight-page bg-bg-secondary text-text-primary p-6">
    <section class="page-hero mb-4">
      <div class="page-hero__content">
        <!-- P3: 一句话自然语言摘要 + 操作入口 -->
        <div class="hero-one-liner">
          <span>{{ executiveSummary }}</span>
          <div class="hero-action-chips">
            <button
              class="settings-trigger"
              type="button"
              @click="store.settingsPanelVisible = true"
            >
              统一设置
            </button>
            <button
              class="settings-trigger"
              type="button"
              @click="store.versionDialogVisible = true"
            >
              版本管理
            </button>
            <button
              class="settings-trigger settings-trigger--train"
              type="button"
              :disabled="store.trainingActive"
              @click.prevent="runTraining"
            >
              <span v-if="store.trainingActive" class="training-dot"></span>
              {{ store.trainingActive ? '训练中…' : '训练模型' }}
            </button>
            <span
              v-if="
                !store.trainingActive &&
                store.enabledModels.length > 0 &&
                store.availableModels.length > 0 &&
                store.enabledModels.length < store.availableModels.length
              "
              class="train-model-hint"
            >
              模型开关仅影响结果展示，训练始终运行全部 {{ store.availableModels.length }} 个模型
            </span>
          </div>
        </div>

        <div class="hero-brief-grid hero-brief-grid--compact">
          <div class="hero-brief-card hero-brief-card--spotlight hero-brief-card--with-sidebar">
            <div class="hero-brief-card__main">
              <div class="hero-brief-card__label"
                >{{ store.summary?.target_month || '目标月份待定' }} 预测总量</div
              >
              <div class="hero-brief-card__value">{{
                formatTon(store.summary?.total_forecast)
              }}</div>
              <div class="hero-brief-card__foot" :class="forecastDelta >= 0 ? 'is-up' : 'is-down'">
                {{ forecastDelta >= 0 ? '↑' : '↓' }} {{ formatTon(Math.abs(forecastDelta)) }}
                <span>较上一期 {{ formatPercent(absoluteForecastChangeRatio) }}</span>
              </div>
              <div class="hero-brief-card__interpretation">
                <div class="hero-interpret-item">
                  <span class="hero-interpret-item__label">区间范围</span>
                  <strong
                    >{{ formatTon(store.forecastInterval?.lower_bound) }} ~
                    {{ formatTon(store.forecastInterval?.upper_bound) }}</strong
                  >
                </div>
              </div>
            </div>
            <div class="hero-brief-card__aside">
              <div class="country-contribution-list country-contribution-list--compact">
                <div
                  v-for="item in topCountryForecasts"
                  :key="item.label"
                  class="country-contribution-item"
                >
                  <div class="country-contribution-item__head">
                    <span>{{ item.label }}</span>
                    <strong>{{ formatTon(item.value) }}</strong>
                  </div>
                  <div class="country-contribution-item__bar">
                    <span :style="{ width: `${item.share}%` }"></span>
                  </div>
                </div>
              </div>
            </div>
          </div>

          <!-- 右侧列：核心指标 + 操作入口 -->
          <div class="hero-brief-grid__right">
            <!-- 核心指标快览：可信度 + 模型 + 误差 + 样本 + 特征，6个chips -->
            <div class="hero-metric-chips">
              <div class="hero-metric-chip">
                <span class="hero-metric-chip__label">预测置信度</span>
                <div class="hero-status-badge hero-status-badge--inline">
                  <span class="hero-status-badge__dot"></span>
                  {{ store.summary?.confidence_level || '待评估' }}
                </div>
              </div>
              <div class="hero-metric-chip">
                <span class="hero-metric-chip__label">主模型</span>
                <strong>{{ store.summary?.selected_model || '—' }}</strong>
              </div>
              <div class="hero-metric-chip">
                <span class="hero-metric-chip__label">历史误差率</span>
                <strong>{{ formatPercent(store.summary?.selected_model_metrics.mape) }}</strong>
              </div>
              <div class="hero-metric-chip">
                <span class="hero-metric-chip__label">绝对误差</span>
                <strong>{{ formatTon(store.summary?.selected_model_metrics.rmse) }}</strong>
              </div>
              <div class="hero-metric-chip">
                <span class="hero-metric-chip__label">样本量</span>
                <strong>{{ store.summary?.selected_model_metrics.sample_size || '—' }}</strong>
              </div>
              <div class="hero-metric-chip">
                <span class="hero-metric-chip__label">特征数</span>
                <strong>{{ store.selectedFeatureColumns.length || '—' }}</strong>
              </div>
            </div>
          </div>
        </div>
      </div>
    </section>

    <section class="insight-tabs mb-4">
      <button
        v-for="item in sectionTabs"
        :key="item.value"
        type="button"
        class="insight-tab"
        :class="{ 'is-active': store.activeSection === item.value }"
        @click="store.activeSection = item.value"
      >
        <span>{{ item.label }}</span>
        <small>{{ item.desc }}</small>
      </button>
    </section>

    <div class="insight-data-area">
      <!-- 训练 / 加载状态横幅（不遮挡内容） -->
      <div v-if="store.loading" class="insight-loading-banner">
        <span class="insight-loading-banner__dot"></span>
        <span class="insight-loading-banner__text">
          {{ store.loadingText || '正在加载数据…' }}
        </span>
        <!-- 训练中：给用户一个"放弃等待"的兜底（清理后端锁 + 取消轮询） -->
        <button
          v-if="store.trainingActive"
          type="button"
          class="insight-loading-banner__action"
          @click="actionsModule.resetTrainingLock()"
        >
          放弃等待
        </button>
      </div>

      <!-- 缓存为空时的占位：提示用户点「训练模型」开始首次训练 -->
      <div v-else-if="!store.summary" class="insight-empty-state">
        <div class="insight-empty-state__icon">📊</div>
        <div class="insight-empty-state__title">暂无训练结果</div>
        <div class="insight-empty-state__desc">
          首次进入请点击「训练模型」按钮，后端会基于 SQLite 中的历史进口数据训练预测模型（耗时约 1-2
          分钟）。 训练结果会自动保存，下次进入页面秒开。
        </div>
        <button class="insight-empty-state__action" type="button" @click="runTraining">
          开始训练
        </button>
      </div>

      <template v-else>
        <InsightOverviewTab
          v-if="store.activeSection === 'overview'"
          :charts-module="chartsModule"
          :actions-module="actionsModule"
          @save-version="actionsModule.saveCurrentVersion"
        />
        <InsightStructureTab
          v-else-if="store.activeSection === 'structure'"
          :charts-module="chartsModule"
          :actions-module="actionsModule"
        />
        <InsightDiagnosticTab
          v-else
          :charts-module="chartsModule"
          :actions-module="actionsModule"
        />
      </template>

      <!-- 版本管理 Drawer -->
      <ElDrawer
        v-model="store.versionDialogVisible"
        title="预测版本管理"
        size="600px"
        direction="rtl"
        class="market-insight-version-drawer"
      >
        <div class="version-drawer-body">
          <!-- 草稿摘要 -->
          <section class="version-draft-card">
            <div class="version-draft-card__header">
              <div class="decision-card__eyebrow">当前草稿</div>
              <span class="panel-badge">{{
                store.forecastVersion?.adopted ? '已保存' : '系统草稿'
              }}</span>
            </div>
            <h3 class="version-draft-card__title">{{
              store.forecastVersion?.version_label || '待生成'
            }}</h3>
            <div class="interpretation-list interpretation-list--draft-compact">
              <div class="interpretation-item">
                <span class="interpretation-item__label">目标月份</span>
                <strong>{{
                  store.forecastVersion?.target_month || store.summary?.target_month || '—'
                }}</strong>
              </div>
              <div class="interpretation-item">
                <span class="interpretation-item__label">预测值</span>
                <strong>{{
                  formatDecimalWithUnit(
                    store.forecastVersion?.forecast_snapshot?.point_forecast,
                    '吨'
                  )
                }}</strong>
              </div>
            </div>
            <div class="version-draft-card__actions">
              <ElButton
                type="primary"
                size="small"
                :disabled="!store.forecastVersion"
                :loading="store.savingVersion"
                @click="actionsModule.saveCurrentVersion"
              >
                保存当前版本
              </ElButton>
              <span class="version-draft-card__hint">保存后会立即出现在下方版本列表。</span>
            </div>
          </section>

          <!-- 版本列表 -->
          <section class="version-list-section">
            <div class="version-list-section__head">
              <div class="decision-card__eyebrow">已保存版本</div>
              <span class="panel-badge">共 {{ store.forecastVersionList.length }} 条</span>
            </div>
            <div v-if="store.forecastVersionList.length" class="version-timeline">
              <article
                v-for="row in store.forecastVersionList"
                :key="row.version_id"
                class="version-timeline-item"
              >
                <div class="version-timeline-item__rail"></div>
                <div class="version-timeline-item__dot"></div>
                <div class="version-timeline-item__content">
                  <div class="version-timeline-item__top">
                    <div>
                      <strong>{{ row.version_label }}</strong>
                      <p>{{ row.model_summary?.model_name || '—' }}</p>
                    </div>
                    <span class="chart-caption-pill">{{ row.target_month }}</span>
                  </div>
                  <div class="version-timeline-item__meta">
                    <span
                      >预测值
                      {{ formatDecimalWithUnit(row.forecast_snapshot?.point_forecast, '吨') }}</span
                    >
                    <span>{{ row.created_at || '—' }}</span>
                  </div>
                  <button
                    type="button"
                    class="version-timeline-item__delete"
                    :class="{ 'is-busy': store.deletingVersionId === row.version_id }"
                    :disabled="store.deletingVersionId === row.version_id"
                    @click="actionsModule.deleteForecastVersion(row.version_id, row.version_label)"
                  >
                    {{ store.deletingVersionId === row.version_id ? '删除中...' : '删除' }}
                  </button>
                </div>
              </article>
            </div>
            <ElEmpty v-else description="暂无已保存版本" />
          </section>
        </div>
      </ElDrawer>

      <!-- 统一设置面板（合并预测设置 + 季节设置 + 运行参数） -->
      <InsightSettingsPanel v-model:visible="store.settingsPanelVisible" @saved="onSettingsSaved" />
    </div>
  </div>
</template>

<script setup lang="ts">
  // @ts-nocheck
  import { useMarketInsightStore } from '@/store/modules/market-insight'
  import { sectionTabs } from './composables/useInsightState'
  import { useInsightFormatters } from './composables/useInsightFormatters'
  import { useInsightComputed } from './composables/useInsightComputed'
  import { useInsightCharts } from './composables/useInsightCharts'
  import { useInsightActions } from './composables/useInsightActions'
  import { useInsightLifecycle } from './composables/useInsightLifecycle'
  import InsightOverviewTab from './components/InsightOverviewTab.vue'
  import InsightStructureTab from './components/InsightStructureTab.vue'
  import InsightDiagnosticTab from './components/InsightDiagnosticTab.vue'
  import InsightSettingsPanel from './components/InsightSettingsPanel.vue'

  defineOptions({ name: 'MarketInsight' })

  // ── Store（单一数据源）────────────────────────────────────────
  const store = useMarketInsightStore()

  // ── Formatters（纯函数）───────────────────────────────────────
  const {
    formatTon,
    formatPercent,
    formatDecimalWithUnit,
    buildMonthRangeFromList
  } = useInsightFormatters()

  // ── Computed ──────────────────────────────────────────────────
  const computedResults = useInsightComputed({
    buildMonthRangeFromList,
    calculateForecastHorizon: (selectedTargetMonth?: string | string[]) => {
      const configHorizon = store.runtimeConfig?.forecast_horizon
      if (configHorizon) return configHorizon
      if (Array.isArray(selectedTargetMonth)) {
        return Math.max(selectedTargetMonth.length, 12)
      }
      if (selectedTargetMonth && store.availableTargetMonths.length > 0) {
        const idx = store.availableTargetMonths.indexOf(selectedTargetMonth as string)
        return idx >= 0 ? store.availableTargetMonths.length - idx : 12
      }
      return 12
    }
  })

  // ── Charts（依赖 computed）────────────────────────────────────
  const chartsModule = useInsightCharts({
    dualChartMonths: computedResults.dualChartMonths,
    topCountryShareSummary: computedResults.topCountryShareSummary,
    selectedSeasonalKeys: computedResults.selectedSeasonalKeys
  })

  // ── Actions（依赖 charts）─────────────────────────────────────
  const actionsModule = useInsightActions(chartsModule)

  // ── Template 暴露（来自 computedResults）──────────────────────
  const { forecastDelta, absoluteForecastChangeRatio, executiveSummary, topCountryForecasts } =
    computedResults

  // ── Lifecycle（onMounted / onActivated）───────────────────────
  useInsightLifecycle({ actionsModule, computedResults, formatters: { buildMonthRangeFromList } })

  // ── 设置面板保存后 ────────────────────────────────────────────
  const onSettingsSaved = () => actionsModule.onSettingsSaved()

  // ── 训练按钮 ──────────────────────────────────────────────────
  const runTraining = () => actionsModule.runTraining()
</script>

<style lang="scss">
  @use './styles/insight-theme' as *;

  .market-insight-page {
    @include insight-variables;
    @include insight-hero;
    @include insight-tabs;
    @include insight-charts;
    @include insight-diagnostic;
    @include insight-panels;
  }

  /* ── 训练模型按钮 & 状态指示器 ──────────────────────────────── */
  .settings-trigger--train {
    position: relative;

    .training-dot {
      display: inline-block;
      width: 8px;
      height: 8px;
      margin-right: 4px;
      vertical-align: middle;
      background: var(--color-error, #e74c3c);
      border-radius: 50%;
      animation: train-pulse 1.2s ease-in-out infinite;
    }
  }

  .train-model-hint {
    display: inline-block;
    margin-left: 8px;
    padding: 2px 8px;
    font-size: 12px;
    color: var(--color-text-secondary, #909399);
    background: var(--color-bg-secondary, #f5f7fa);
    border-radius: 4px;
    vertical-align: middle;
  }

  @keyframes train-pulse {
    0%,
    100% {
      opacity: 1;
      transform: scale(1);
    }

    50% {
      opacity: 0.4;
      transform: scale(1.3);
    }
  }

  /* ── 加载状态横幅（不遮挡内容）───────────────────────────────── */
  .insight-loading-banner {
    display: flex;
    gap: 8px;
    align-items: center;
    padding: 8px 16px;
    margin-bottom: 12px;
    font-size: 13px;
    color: var(--text-secondary, #555);
    background: color-mix(in srgb, var(--color-warning, #f59e0b) 10%, transparent);
    border: 1px solid color-mix(in srgb, var(--color-warning, #f59e0b) 25%, transparent);
    border-radius: var(--radius-sm, 6px);

    &__dot {
      width: 6px;
      height: 6px;
      background: var(--color-warning, #f59e0b);
      border-radius: 50%;
      animation: train-pulse 1.2s ease-in-out infinite;
    }

    &__text {
      flex: 1;
    }

    &__action {
      padding: 2px 10px;
      font-size: 12px;
      color: var(--text-secondary, #555);
      background: transparent;
      border: 1px solid currentColor;
      border-radius: 4px;
      cursor: pointer;
      opacity: 0.7;
      transition: opacity 0.2s;

      &:hover {
        opacity: 1;
      }
    }
  }

  /* ── 空状态占位（缓存为空时引导用户点「训练模型」）──────────── */
  .insight-empty-state {
    display: flex;
    flex-direction: column;
    align-items: center;
    justify-content: center;
    padding: 80px 24px;
    margin: 24px 0;
    text-align: center;
    background: var(--bg-primary, #fff);
    border: 1px dashed var(--border-color, #e5e7eb);
    border-radius: var(--radius-md, 12px);

    &__icon {
      font-size: 48px;
      margin-bottom: 16px;
      opacity: 0.6;
    }

    &__title {
      font-size: 18px;
      font-weight: 600;
      color: var(--text-primary, #111);
      margin-bottom: 8px;
    }

    &__desc {
      max-width: 480px;
      font-size: 14px;
      line-height: 1.6;
      color: var(--text-secondary, #6b7280);
      margin-bottom: 24px;
    }

    &__action {
      padding: 10px 28px;
      font-size: 14px;
      font-weight: 500;
      color: #fff;
      background: var(--color-primary, #2563eb);
      border: none;
      border-radius: var(--radius-sm, 6px);
      cursor: pointer;
      transition:
        opacity 0.2s,
        transform 0.1s;

      &:hover {
        opacity: 0.9;
      }

      &:active {
        transform: translateY(1px);
      }

      &:disabled {
        opacity: 0.5;
        cursor: not-allowed;
      }
    }
  }
</style>
