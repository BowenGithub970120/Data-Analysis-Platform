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
  import { nextTick, onActivated, onMounted } from 'vue'
  import {
    getMarketInsightRuntimeConfig,
    getMarketInsightAvailableColumns,
    saveMarketInsightRuntimeConfig,
    setMarketInsightTargetConfig
  } from '@/api/market/market-insight'
  import { useMarketInsightStore } from '@/store/modules/market-insight'
  import { sectionTabs } from './composables/useInsightState'
  import { useInsightFormatters } from './composables/useInsightFormatters'
  import { useInsightComputed } from './composables/useInsightComputed'
  import { useInsightCharts } from './composables/useInsightCharts'
  import { useInsightActions, buildRuntimePayload } from './composables/useInsightActions'
  import InsightOverviewTab from './components/InsightOverviewTab.vue'
  import InsightStructureTab from './components/InsightStructureTab.vue'
  import InsightDiagnosticTab from './components/InsightDiagnosticTab.vue'
  import InsightSettingsPanel from './components/InsightSettingsPanel.vue'
  import { ElMessage } from '@/utils/element'

  defineOptions({ name: 'MarketInsight' })

  // ── Store（单一数据源）────────────────────────────────────────
  const store = useMarketInsightStore()

  // ── Formatters（纯函数）───────────────────────────────────────
  const {
    formatTon,
    formatPercent,
    formatInteger,
    formatDecimalWithUnit,
    buildMonthRangeFromList
  } = useInsightFormatters()

  // ── Computed ──────────────────────────────────────────────────
  const computedResults = useInsightComputed({
    buildMonthRangeFromList,
    calculateForecastHorizon: (selectedTargetMonth?: string | string[]) => {
      // 从 runtimeConfig 读取真实预测步长；若无则以 availableTargetMonths 长度推算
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

  // ── Lifecycle ─────────────────────────────────────────────────
  onMounted(async () => {
    console.warn(
      '[Insight] onMounted 开始, trainingActive=',
      store.trainingActive,
      'summary=',
      !!store.summary,
      'enabledModels=',
      store.enabledModels
    )
    // 每次页面挂载（刷新/首次加载）必然无训练进行中，重置标识
    store.trainingActive = false

    // ── 一次性迁移：从后端 DB 拉取历史训练结果到 localStorage ──
    store.seedModelResults()

    const runtimeResult = await getMarketInsightRuntimeConfig()
    if (runtimeResult.data) {
      // ── 关键修复：不要用后端 runtime config 覆盖已经在 localStorage 里的「用户最新选择」 ──
      // 之前无脑 `store.modelMode = ...` / `store.seasonalPeriod = ...` 会把用户
      // 刚在设置面板里改的、但还没点「保存设置」的值，用后端上次保存的旧值打回原形。
      // 规则：
      //   ① 字段在 persist pick 列表里（modelMode / seasonalPeriod / runtimeConfig / ...）→
      //      以 localStorage 为准；只在未初始化时才用 runtime config 兜底
      //   ② 字段不在 persist pick 列表里（chartFocus / chartMetricMode）→ 以 runtime config 为准
      if (!store.runtimeConfig) {
        store.runtimeConfig = runtimeResult.data
      }
      if (store.modelMode === '自动优选' && runtimeResult.data.model_mode) {
        // 仅在「用户从未主动改过」（当前值仍是默认的「自动优选」）时才用后端值覆盖
        store.modelMode =
          runtimeResult.data.model_mode === 'auto'
            ? '自动优选'
            : runtimeResult.data.model_mode === 'recommended'
              ? '系统推荐'
              : runtimeResult.data.model_mode
      }
      // chartFocus / chartMetricMode 不在 persist pick 列表里 → 从 runtime config 初始化
      store.chartFocus = runtimeResult.data.chart_focus ?? store.chartFocus
      store.chartMetricMode = runtimeResult.data.chart_metric_mode ?? store.chartMetricMode
      // targetMonth / selectedBackcastTargets 在 persist pick 列表里 → 不覆盖
    }
    // 确保 availableColumns 在 loadPageData 前已加载（解决竞态条件）
    if (!store.availableColumns.length) {
      const columnsResult = await getMarketInsightAvailableColumns()
      if (columnsResult.data?.length) {
        store.availableColumns = columnsResult.data
      }
    }
    if (!store.featureColumnSchema?.feature_tree?.length) {
      await store.loadFeatureColumnSchema(true)
    }

    // 关键修复：之前依赖 store.summary 判定"是否有缓存"，但 persist 的 afterRestore
    //          钩子里 loadUserState 是 fire-and-forget，可能还没完成。
    //          → onMounted 误以为无缓存，触发 2-3 分钟的 /report 重新训练。
    //          现在显式 await loadInsightCache 强制等待后端缓存加载完成。
    // ── 行为变更：启动只读缓存，缓存为空时不再自动训练 ──
    // 旧逻辑：缓存空 → 调 loadPageData() → 触发 80s 训练
    // 新逻辑：缓存空 → 空状态，提示用户点「训练模型」
    // 这样避免用户每次 pnpm dev 启动 / 刷新页面都等 80s，
    // 也避免训练结果不慎覆盖掉用户上一轮的合理缓存。
    const cacheHit = await actionsModule.loadInsightCache({ force: true })
    if (cacheHit) {
      console.warn('[Insight] onMounted → 命中后端缓存, 不触发训练')
      // 命中缓存后再检查后端是否有未完成的训练（防御性检查：
      // 正常情况下缓存命中时不应该有锁，但用户可能缓存刚被清掉）
      const trainingActive = await actionsModule.checkTrainingOnMount()
      if (trainingActive) {
        console.warn('[Insight] onMounted → 缓存命中但后端训练仍在跑, 接管轮询')
      }
      return
    }

    // 缓存空 → 看看后端是不是还在跑（页面刷新恢复场景）
    const trainingActive = await actionsModule.checkTrainingOnMount()
    if (trainingActive) {
      console.warn('[Insight] onMounted → 后端训练仍在跑, 接管轮询')
      return
    }

    console.warn('[Insight] onMounted → 后端缓存为空, 等待用户点击「训练模型」')
    ElMessage.info('暂无训练结果，请点击「训练模型」开始首次训练')
    store.trainingActive = false
    store.loading = false
    return
  })

  onActivated(async () => {
    // ── 方案 B：keep-alive 持久化 store ──
    // 场景 1：训练仍在进行中（组件未被销毁，trainingActive 仍为 true）→ 等待完成即可
    if (store.trainingActive) {
      console.warn('[Insight] onActivated → 训练进行中，保持当前状态')
      return
    }
    // 场景 2：训练已在后台完成（summary 已填充）→ 刷新图表即可，无需重读缓存
    if (store.summary) {
      console.warn('[Insight] onActivated → 训练已完成，刷新图表')
      await actionsModule.refreshCharts()
      return
    }
    // 场景 3：正常激活（首次加载或缓存恢复）→ 原有逻辑
    // 确保 availableColumns 在 loadPageData 前已加载
    if (!store.availableColumns.length) {
      const columnsResult = await getMarketInsightAvailableColumns()
      if (columnsResult.data?.length) {
        store.availableColumns = columnsResult.data
      }
    }
    if (!store.featureColumnSchema?.feature_tree?.length) {
      await store.loadFeatureColumnSchema(true)
    }
    // 同 onMounted：先检查后端是否有未完成的训练（刷新恢复场景）
    const trainingActive = await actionsModule.checkTrainingOnMount()
    if (trainingActive) {
      console.warn('[Insight] onActivated → 检测到后端训练仍在跑, 接管轮询')
      await nextTick()
      return
    }
    const cacheHit = await actionsModule.loadInsightCache({ force: true })
    if (cacheHit) {
      console.warn('[Insight] onActivated → 命中后端缓存, 不触发训练')
      await nextTick()
      return
    }
    console.warn('[Insight] onActivated → 后端缓存为空, 等待用户点击「训练模型」')
    store.trainingActive = false
    store.loading = false
    await nextTick()
  })

  // ── 设置面板保存后：轻量重载（仅刷新数据区，Hero 保持可见） ──
  // 修复：之前这里调 loadPageData() 会触发 /report 重新训练，2-3 分钟。
  //      现在 store 已有缓存数据（来自 user-state），先尝试重读缓存；只有缓存为空时才退回训练。
  //      注意：用户改了 modelMode / enabledModels 等"模型参数"时，
  //      缓存的 summary 可能与新参数不一致，此时用户应主动点「训练模型」重训。
  const onSettingsSaved = async () => {
    // 修复：之前在 loadInsightCache 里恢复 store.summary，但缓存是 watch + 2s debounce
    //      异步写入的，刚保存完时缓存仍是旧数据，loadInsightCache 会把
    //      switchDisplayedModel 已经切到新模型的 summary 又回退到旧模型。
    //      现在不再调用 loadInsightCache：
    //        1) 模型显示：saveSettingsOnly 已经调过 switchDisplayedModel，store 已是新值
    //        2) 缓存刷新：交给 store 的 watch + 2s debounce 自己处理
    //        3) 缓存空判断：直接看 store.summary 即可
    if (!store.summary) {
      // 缓存空 → 行为变更：不再自动训练，提示用户点「训练模型」
      console.warn('[Insight] onSettingsSaved → 缓存空, 不自动训练, 等用户点「训练模型」')
      ElMessage.info('暂无训练结果，请点击「训练模型」开始首次训练')
      return
    }
    // 检查参数是否变化（saveSettingsOnly 已经把新值写到 store.runtimeConfig）
    const runtimeMode = store.runtimeConfig?.model_mode
    const newMode = store.modelMode
    const newModeKey =
      newMode === '自动优选' ? 'auto' : newMode === '系统推荐' ? 'recommended' : newMode
    if (runtimeMode && newModeKey && runtimeMode !== newModeKey) {
      ElMessage.warning(
        `检测到模型模式变更（${runtimeMode} → ${newModeKey}），请点击「训练模型」重新训练以应用新参数`
      )
    }
    // 检测 historyWindow 变更：图表已通过前端 filterByHistoryWindow 即时调整显示范围，
    // 但模型训练参数（拟合区间、训练集）仍需重新训练才能同步
    const runtimeHistoryWindow = (store.runtimeConfig as Record<string, unknown>)
      ?.history_window as number | undefined
    if (runtimeHistoryWindow && runtimeHistoryWindow !== store.historyWindow) {
      ElMessage.warning(
        `检测到历史窗口变更（${runtimeHistoryWindow} → ${store.historyWindow} 期），图表已即时调整，建议点击「训练模型」重新训练以同步模型拟合区间`
      )
    }
  }

  // ── 页面「训练模型」按钮 ──────────────────────────────────────
  // 修复点：
  //   1. 后端 /report 是同步训练端点：训练完成前不会返回，每次调用耗时 2-3 分钟。
  //   2. 之前 fire-and-forget + 轮询 model_performance_log 的方案有 3 个 bug：
  //      a) `totalExpected = total_registered`（15），但后端每次训练只写 1 条 best-model 记录，
  //         导致 `allSeen` 永远为 false，依赖 `timedOut`（24s）兜底；
  //      b) timedOut 后调用 `loadPageData({quiet:true})`，里面又跑一次 `getMarketInsightReport`，
  //         等于又触发一次完整训练（2-3 min），用户看到页面"卡住"；
  //      c) 轮询完成前 fire-and-forget 的 /report 早已返回，response 数据被丢弃，
  //         store 仍要等 loadPageData 二次取数才能刷新。
  //   3. 正确做法：直接 await /report，把 response 喂给 store，
  //      轮询改为只做"心跳"展示（无新记录 = 仍在训练），不再依赖 seenModels >= totalExpected 判定。
  const runTraining = async () => {
    console.warn(
      '[Insight] runTraining 触发, trainingActive=',
      store.trainingActive,
      'enabledModels=',
      store.enabledModels,
      'modelMode=',
      store.modelMode
    )
    if (store.trainingActive) {
      console.warn('[Insight] runTraining 跳过(已在训练中)')
      return
    }
    store.trainingActive = true
    store.loadingText = '正在训练模型…'
    console.warn('[Insight] trainingActive 设为 true')

    let maxId = 0
    try {
      // 1. 查询当前 DB 最大 ID（训练前基准）
      const baseUrl = import.meta.env.VITE_API_BASE || '/api/v1'
      const progReq = await fetch(`${baseUrl}/market-insight/training-progress?since_id=0`)
      const progJson = await progReq.json()
      maxId = progJson?.data?.max_id ?? 0

      // 2. 保存当前全部设置
      const payload = buildRuntimePayload(true)
      await saveMarketInsightRuntimeConfig(payload)
      store.runtimeConfig = payload
      if (store.targetCol) {
        await setMarketInsightTargetConfig(
          store.targetCol,
          store.targetLabel,
          store.dataSourceMode,
          store.selectedFeatureColumns
        )
      }
    } catch (err) {
      console.error('[Insight] 保存设置失败:', err)
      ElMessage.error(err instanceof Error ? err.message : '保存设置失败，已取消本次训练')
      store.trainingActive = false
      return
    }

    // 3. 触发训练（直接 await；/report 是同步端点，返回即代表训练完成）
    const params = new URLSearchParams({
      model_mode:
        store.modelMode === '自动优选'
          ? 'auto'
          : store.modelMode === '系统推荐'
            ? 'recommended'
            : store.modelMode,
      history_window: String(store.historyWindow),
      horizon: String(store.forecastHorizon),
      seasonal_period: String(store.seasonalPeriod),
      seasonal_model: store.seasonalModel
    })
    // 训练始终运行全部模型（enabledModels 仅影响前端结果展示，不参与训练过滤）
    const baseUrl = import.meta.env.VITE_API_BASE || '/api/v1'
    const reportUrl = `${baseUrl}/market-insight/report?${params.toString()}`
    console.warn('[Insight] 触发训练:', reportUrl.substring(0, 120))

    // ── beforeunload 守卫：防止训练中误刷新/关闭标签页导致训练状态丢失 ──
    const handleBeforeUnload = (e: BeforeUnloadEvent) => {
      e.preventDefault()
      e.returnValue = ''
    }
    window.addEventListener('beforeunload', handleBeforeUnload)

    // ── 心跳轮询：仅用于"训练中"文案展示（让用户知道后端还在跑），不参与完成判定 ──
    let pollCount = 0
    const heartbeat = setInterval(async () => {
      pollCount++
      try {
        const req = await fetch(`${baseUrl}/market-insight/training-progress?since_id=${maxId}`)
        const json = await req.json()
        const data = json?.data ?? {}
        const newRecords = data.new_records ?? 0
        if (newRecords > 0) {
          maxId = data.max_id ?? maxId
          store.loadingText = `已完成 ${data.recent_models?.length ?? 0} 个模型…`
        } else {
          store.loadingText = `正在训练（已等待 ${pollCount * 4}s）…`
        }
      } catch (e) {
        // 心跳失败不打断主流程
        console.warn('[Insight] 心跳轮询失败:', e)
      }
    }, 4000)

    try {
      const resp = await fetch(reportUrl)
      clearInterval(heartbeat)
      if (!resp.ok) {
        const errText = await resp.text().catch(() => '')
        throw new Error(`训练请求失败 HTTP ${resp.status}: ${errText.slice(0, 200)}`)
      }
      const json = await resp.json()
      const reportData = json?.data
      if (!reportData) {
        throw new Error('训练响应为空')
      }
      // 4. 直接用 response 更新 store（与 loadPageData 末尾的赋值同源）
      //    关键：避免调用 loadPageData，否则它会再次跑 /report 触发第二次训练
      store.summary = reportData.summary
      store.forecastInterval = reportData.forecastInterval || null
      store.forecastVersion = reportData.forecastVersion || null
      store.forecastVersionList = reportData.forecastVersionList || []
      store.biasReviewPreview = reportData.biasReviewPreview || []
      store.backcastRows = reportData.backcastRows || []
      store.forecastTimelineRows = reportData.forecastTimelineRows || []
      store.totalSeriesRows = reportData.totalSeriesRows || []
      store.countryStructureRows = reportData.countryStructureRows || []
      store.seasonalDecompositionMap = reportData.seasonalDecompositionMap || {
        total_import: reportData.seasonalDecomposition
      }
      // 按模型合并训练结果
      const prevModelResults: Record<string, unknown> = { ...(store.modelResults as object) }
      if (Array.isArray(reportData.modelRows)) {
        for (const row of reportData.modelRows) {
          if (row?.model_name) {
            prevModelResults[row.model_name] = row
          }
        }
        store.modelResults = prevModelResults as typeof store.modelResults
      }
      const prevDetailMap: Record<string, unknown> = { ...(store.modelDetailMap as object) }
      if (reportData.modelDetailMap) {
        Object.assign(prevDetailMap, reportData.modelDetailMap)
        store.modelDetailMap = prevDetailMap as typeof store.modelDetailMap
      }
      // controls / availableTargetMonths / selectedSeasonalSeries 等也尽量同步
      // 关键：availableXxx 列表基于相同数据+配置下不会变化，避免重复 buildTargetMonthOptions
      //      （该函数定义在 useInsightActions 闭包内，外部拿不到）
      const ctrls = reportData.controls
      if (ctrls) {
        if (!store.selectedBackcastTargets.length) {
          store.selectedBackcastTargets = ctrls.default_backcast_targets || []
        }
        if (!store.targetMonth && (ctrls.target_month || reportData.summary?.target_month)) {
          store.targetMonth = ctrls.target_month || reportData.summary.target_month
        }
        // 仅在当前为空时回填，避免覆盖用户后续修改
        if (ctrls.available_history_windows?.length && !store.availableHistoryWindows.length) {
          store.availableHistoryWindows = ctrls.available_history_windows
        }
        if (ctrls.available_seasonal_periods?.length && !store.availableSeasonalPeriods.length) {
          store.availableSeasonalPeriods = ctrls.available_seasonal_periods
        }
        if (ctrls.available_seasonal_models?.length && !store.availableSeasonalModels.length) {
          store.availableSeasonalModels = ctrls.available_seasonal_models
        }
        if (ctrls.available_models?.length && !store.availableModels.length) {
          store.availableModels = ctrls.available_models
        }
        store.insightControls = ctrls
      }
      // 触发图表重绘（refreshCharts 来自 useInsightCharts，由 useInsightActions 包装暴露）
      // 方案 B：图表刷新可能因组件未激活（keep-alive deactivated）而失败，
      // 此时 store 已更新，onActivated 重入时会自动重试 refreshCharts
      try {
        await actionsModule.refreshCharts()
      } catch (chartErr) {
        console.warn(
          '[Insight] refreshCharts 失败（可能组件未激活），onActivated 会重试:',
          chartErr
        )
      }
      ElMessage.success(
        `训练完成！最优模型：${reportData.summary?.selected_model || '未知'}，已写入 ${reportData.modelRows?.length ?? 0} 条结果`
      )
      // 关键：训练结果已经写回 store（上方赋值），watch + debounce 2s 异步写缓存。
      //      这里再等 2.5s 强同步一次 loadInsightCache，确保下次进入页面时
      //      loadInsightCache 一定能命中刚写好的缓存，而不是读到上一次的旧数据。
      await new Promise((resolve) => setTimeout(resolve, 2500))
      const reloaded = await actionsModule.loadInsightCache({ force: true })
      if (reloaded) {
        console.warn('[Insight] 训练后从缓存重读成功, summary=', !!store.summary)
      } else {
        console.warn('[Insight] 训练后从缓存重读为空（可能 debounce 还没完成）')
      }
    } catch (err) {
      console.error('[Insight] 训练失败:', err)
      ElMessage.error(err instanceof Error ? err.message : '训练失败，请稍后重试')
    } finally {
      clearInterval(heartbeat)
      window.removeEventListener('beforeunload', handleBeforeUnload)
      store.trainingActive = false
      store.loadingText = '正在加载数据…'
      console.warn('[Insight] trainingActive 设为 false (runTraining 结束)')
    }
  }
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
