<template>
  <div class="quant-page factor-page-shell animate-slide-up" :class="{ 'no-header': embedded }">
    <!-- ── 顶栏 ────────────────────────────────────────────── -->
    <div class="fa-topbar glass-card">
      <div class="fa-topbar__left">
        <div class="fa-topbar__title-row">
          <div class="fa-topbar__title-wrap">
            <h2 class="fa-topbar__title">
              <i class="ri-flashlight-line"></i>
              因子研究
            </h2>
            <span class="fa-engine-tag">
              <i class="ri-bar-chart-box-line"></i>
              Alphalens
            </span>
            <span class="fa-engine-tag fa-engine-tag--v2">
              <i class="ri-rocket-line"></i>
              v2.0
            </span>
          </div>

          <div class="fa-asset-switcher" role="tablist" aria-label="资产类型">
            <button
              v-for="asset in ASSET_TYPES"
              :key="asset.key"
              class="fa-asset-btn"
              :class="{ 'is-active': activeAsset === asset.key }"
              role="tab"
              :aria-selected="activeAsset === asset.key"
              @click="switchAsset(asset.key)"
            >
              <i :class="asset.icon"></i>
              {{ asset.label }}
            </button>
          </div>
        </div>
        <p class="fa-section-subtitle">三区联动式因子研究平台 · 从单因子筛选到策略落地全流程</p>
      </div>

      <div class="fa-topbar__right">
        <div class="fa-topbar__compact-meta">
          <DataSourceSelector
            v-model="activeDataSource"
            :data-sources="dataSources"
            :allow-csv-upload="true"
            :uploaded-csv-info="uploadedCsv"
            :refreshing="syncingSources"
            @sync-sources="handleSyncSources"
            @csv-select="handleCsvUpload"
          />
        </div>
      </div>
    </div>

    <!-- ── 模式收藏栏（P3-1 新增） ────────────────────────── -->
    <div v-if="favoriteModes.length > 0" class="fa-mode-fav-bar glass-card">
      <span class="fa-mode-fav-bar__label"><i class="ri-star-fill"></i> 收藏</span>
      <button
        v-for="mode in favoriteModes"
        :key="mode.key"
        class="fa-mode-fav-btn"
        :class="{ 'is-active': activeMode === mode.key }"
        @click="activeMode = mode.key"
      >
        <i :class="mode.icon"></i>
        {{ mode.label }}
      </button>
      <el-button size="small" text type="primary" @click="showModeManager = true">
        <i class="ri-settings-line"></i> 管理
      </el-button>
    </div>

    <!-- ── 全局参数条 ─────────────────────────────────────── -->
    <GlobalParamBar
      @open-factor-library="showFactorLibrary = true"
      @open-editor="showEditorDrawer = true"
      @open-copilot="copilotVisible = true"
      @jump-mode="onJumpMode"
    />

    <!-- ── 内容区 ──────────────────────────────────── -->
    <div class="fa-output-area">
      <transition name="mode-content" mode="out-in">
        <SingleFactorPanel
          v-if="activeMode === 'single'"
          key="single"
          :has-history="historyList.length > 0"
          @restore-last="handleRestoreLast"
        />
        <CrossSectionPanel v-else-if="activeMode === 'crossSection'" key="crossSection" />
        <FactorModelPanel v-else-if="activeMode === 'factorModel'" key="factorModel" />
        <OrthogonalPanel v-else-if="activeMode === 'orthogonal'" key="orthogonal" />
        <FactorCompositionPanel v-else-if="activeMode === 'composition'" key="composition" />
        <CostAnalysisPanel v-else-if="activeMode === 'cost'" key="cost" />
        <StabilityPanel v-else-if="activeMode === 'stability'" key="stability" />
        <AdvancedPanel v-else-if="activeMode === 'advanced'" key="advanced" />
        <FactorRankingPanel v-else-if="activeMode === 'ranking'" key="ranking" />
        <DecayAlertPanel v-else-if="activeMode === 'decayAlert'" key="decayAlert" />
        <FactorCorrelationPanel v-else-if="activeMode === 'correlation'" key="correlation" />
        <MultiPeriodComparePanel v-else-if="activeMode === 'multiPeriod'" key="multiPeriod" />
        <BarraBenchmarkPanel v-else-if="activeMode === 'barra'" key="barra" />
        <AnalysisHistoryPanel v-else-if="activeMode === 'history'" key="history" />
        <AutoRefreshPanel v-else-if="activeMode === 'autoRefresh'" key="autoRefresh" />
        <StrategyTemplatePanel
          v-else-if="activeMode === 'strategyTemplate'"
          key="strategyTemplate"
        />
        <RecommendPanel v-else-if="activeMode === 'aiRecommend'" key="aiRecommend" />
        <FactorDirectoryPanel
          v-else-if="activeMode === 'directory'"
          key="directory"
          @open-in-editor="handleOpenInEditor"
        />
        <!-- 未知模式占位 -->
        <div v-else key="placeholder" class="fa-mode-placeholder">
          <i class="ri-tools-line fa-mode-placeholder__icon" />
          <p class="fa-mode-placeholder__title">开发中</p>
          <p class="fa-mode-placeholder__desc">此模式将在后续 Phase 中实现</p>
        </div>
      </transition>
    </div>

    <!-- ── 因子库抽屉 ──────────────────────────────────────── -->
    <FactorLibrary
      v-model="showFactorLibrary"
      :builtin-factors="singleFactorList"
      @select-factor="handleSelectFactor"
    />

    <!-- ── 因子编辑器抽屉（v2.0 新增）──────────────────────── -->
    <FactorEditorDrawer v-model="showEditorDrawer" />

    <!-- ── AI Copilot 抽屉 ── -->
    <AICopilotDrawer
      :visible="copilotVisible"
      context="factor"
      :quick-actions="copilotQuickActions"
      @close="copilotVisible = false"
    />

    <!-- ── 模式管理对话框（P3-1 新增）────────────────────────── -->
    <el-dialog v-model="showModeManager" title="管理模式收藏" width="520px" append-to-body>
      <div class="fa-mode-mgr">
        <p class="fa-mode-mgr__desc">勾选常用的研究模式，它们将显示在收藏栏中方便快速切换。</p>
        <div class="fa-mode-mgr__grid">
          <div
            v-for="mode in RESEARCH_MODES"
            :key="mode.key"
            class="fa-mode-mgr__item"
            :class="{ 'is-fav': isFavorite(mode.key) }"
            @click="toggleFavorite(mode.key)"
          >
            <el-checkbox :model-value="isFavorite(mode.key)" size="large" />
            <i :class="mode.icon" class="fa-mode-mgr__icon"></i>
            <span>{{ mode.label }}</span>
          </div>
        </div>
      </div>
      <template #footer>
        <el-button @click="showModeManager = false">关闭</el-button>
      </template>
    </el-dialog>

    <!-- ── 新手引导（B7）───────────────────────────────────────── -->
    <el-tour v-model="showTour">
      <el-tour-step
        title="欢迎来到因子研究平台"
        description="这里是量化因子研究的核心入口，从单因子筛选到策略落地全流程。让我们快速了解关键操作。"
      />
      <el-tour-step
        target=".fa-topbar__title-wrap"
        title="因子研究工作台"
        description="支持股票、期货、期权三大资产类型。点击右侧按钮切换资产类型。"
      />
      <el-tour-step
        target=".gpb-wrap"
        title="全局参数条"
        description="在这里设置标的代码、K线周期、因子选择、K线数量和中性化方式。修改后点击「运行分析」即可。"
      />
      <el-tour-step
        target=".gpb-row--guide"
        title="分析路径引导"
        description="4步进度条引导你从单因子 → 截面 → 组合 → 实盘的完整研究路径。点击各步骤可快速跳转。"
      />
    </el-tour>
  </div>
</template>

<script setup lang="ts">
  import { computed, ref, onMounted, defineAsyncComponent } from 'vue'
  import { useQuantFactorStore } from '@/store/modules/quant-factor'
  import { useQuantDataSourceStore } from '@/store/modules/quant-datasource'
  import { useSettingStore } from '@/store/modules/setting'

  // 子组件
  import FactorLibrary from '@/components/quant-analysis/FactorLibrary.vue'
  import DataSourceSelector from '@/components/quant-analysis/DataSourceSelector.vue'

  // ── 首屏必需组件（静态 import，零延迟）──
  import GlobalParamBar from './components/GlobalParamBar.vue'
  import SingleFactorPanel from './components/SingleFactorPanel.vue' // 默认激活模式
  import AICopilotDrawer from '@/views/quant-analysis/components/AICopilotDrawer.vue'

  // ── 其他核心面板（首屏 v-else-if 不渲染，全部改为 defineAsyncComponent 懒加载）──
  const FactorEditorDrawer = defineAsyncComponent(
    () => import('./components/FactorEditorDrawer.vue')
  )
  const CrossSectionPanel = defineAsyncComponent(() => import('./components/CrossSectionPanel.vue'))
  const FactorModelPanel = defineAsyncComponent(() => import('./components/FactorModelPanel.vue'))
  const OrthogonalPanel = defineAsyncComponent(() => import('./components/OrthogonalPanel.vue'))
  const FactorCompositionPanel = defineAsyncComponent(
    () => import('./components/FactorCompositionPanel.vue')
  )
  const CostAnalysisPanel = defineAsyncComponent(() => import('./components/CostAnalysisPanel.vue'))

  // v2.0 扩展面板（按需加载，defineAsyncComponent）
  const StabilityPanel = defineAsyncComponent(() => import('./components/StabilityPanel.vue'))
  const AdvancedPanel = defineAsyncComponent(() => import('./components/AdvancedPanel.vue'))
  const FactorRankingPanel = defineAsyncComponent(
    () => import('./components/FactorRankingPanel.vue')
  )
  const DecayAlertPanel = defineAsyncComponent(() => import('./components/DecayAlertPanel.vue'))
  const FactorCorrelationPanel = defineAsyncComponent(
    () => import('./components/FactorCorrelationPanel.vue')
  )
  const MultiPeriodComparePanel = defineAsyncComponent(
    () => import('./components/MultiPeriodComparePanel.vue')
  )
  const BarraBenchmarkPanel = defineAsyncComponent(
    () => import('./components/BarraBenchmarkPanel.vue')
  )
  const AnalysisHistoryPanel = defineAsyncComponent(
    () => import('./components/AnalysisHistoryPanel.vue')
  )
  const AutoRefreshPanel = defineAsyncComponent(() => import('./components/AutoRefreshPanel.vue'))
  const StrategyTemplatePanel = defineAsyncComponent(
    () => import('./components/StrategyTemplatePanel.vue')
  )
  const RecommendPanel = defineAsyncComponent(() => import('./components/RecommendPanel.vue'))
  const FactorDirectoryPanel = defineAsyncComponent(
    () => import('./components/FactorDirectoryPanel.vue')
  )

  // 状态 composables
  import { useFactorState } from './composables/core/useFactorState'
  import { useGlobalParams } from './composables/core/useGlobalParams'
  import {
    useSingleFactor,
    factorList as singleFactorList
  } from './composables/analysis/useSingleFactor'
  import {
    handleSelectFactor,
    switchAsset,
    setupWatchers,
    setupLifecycle
  } from './composables/infra/useFactorActions'
  import { useQuantDataSource } from '@/composables/useQuantDataSource'
  import { useFactorPersistence } from './composables/infra/useFactorPersistence'

  // 常量
  import { ASSET_TYPES, RESEARCH_MODES } from './constants/factor-ui'
  import type { ResearchModeKey } from './constants/factor-ui'

  // CSV
  import { backtraderApi, type UploadedCsvInfo } from '@/api/quant/backtrader'
  import { ElMessage } from '@/utils/element'

  defineOptions({ name: 'QuantFactor' })

  const props = defineProps({
    embedded: { type: Boolean, default: false }
  })

  // ── 数据源 ───────────────────────────────────────────────────────────────────
  const { activeDataSource, dataSources, syncSourcesStatus } = useQuantDataSource({
    allowCsv: true,
    onSourceChange: () => {
      const single = useSingleFactor()
      single.clearData()
      uploadedCsv.value = null
      dsStore.csvPath = undefined
    }
  })

  const dsStore = useQuantDataSourceStore()
  const uploadedCsv = ref<UploadedCsvInfo | null>(null)
  const syncingSources = ref(false)

  async function handleSyncSources() {
    syncingSources.value = true
    try {
      await syncSourcesStatus()
    } finally {
      syncingSources.value = false
    }
  }

  async function handleCsvUpload(file: File) {
    try {
      const data = await backtraderApi.uploadCsv(file)
      uploadedCsv.value = data
      dsStore.csvPath = data.path
      ElMessage.success(`CSV 上传成功：${data.row_count} 行，字段 ${data.columns.join('/')}`)
    } catch (err: unknown) {
      uploadedCsv.value = null
      dsStore.csvPath = undefined
      ElMessage.error(err instanceof Error ? err.message : 'CSV 上传失败')
    }
  }

  // ── 页面状态 ─────────────────────────────────────────────────────────────────
  const factorStore = useQuantFactorStore()
  const { showFactorLibrary, activeAsset } = useFactorState()
  const { state: globalParams } = useGlobalParams()

  // 研究模式（同步 globalParams.activeMode）
  const activeMode = computed<ResearchModeKey>({
    get: () => globalParams.activeMode,
    set: (val) => {
      globalParams.activeMode = val
    }
  })

  // 编辑器抽屉
  const showEditorDrawer = ref(false)

  // ── AI Copilot ──────────────────────────────────────────────────────
  const copilotVisible = ref(false)
  const copilotQuickActions = [
    {
      icon: 'ri-lightbulb-line',
      label: '解释因子含义',
      prompt: '请解释当前选中的因子含义、计算逻辑和适用场景。'
    },
    {
      icon: 'ri-bar-chart-box-line',
      label: '解读IC/IR指标',
      prompt: '如何解读因子的IC和IR指标？什么值算好的因子？'
    },
    {
      icon: 'ri-stack-line',
      label: '推荐因子组合',
      prompt: '根据当前市场环境，推荐适合的因子组合策略。'
    },
    {
      icon: 'ri-filter-line',
      label: '正交化处理',
      prompt: '什么时候需要做因子正交化？具体怎么做？'
    }
  ]

  // ── 因子目录 → 编辑器联动 ──────────────────────────────────────────────────────
  function handleOpenInEditor() {
    showEditorDrawer.value = true
  }

  // ── Theme ─────────────────────────────────────────────────────────────────────
  // 暗色模式由 html.dark 全局控制，不再使用自定义 theme-dark/theme-light 类名

  // ── 模式收藏（P3-1 新增）────────────────────────────────────────────────────
  const FAVORITE_KEY = 'quant-factor-favorite-modes'
  const showModeManager = ref(false)
  const favoriteKeys = ref<string[]>([])

  function loadFavorites() {
    try {
      const raw = localStorage.getItem(FAVORITE_KEY)
      favoriteKeys.value = raw ? JSON.parse(raw) : []
    } catch (error: unknown) {
      console.error('[index->raw] error:', error)
      favoriteKeys.value = []
    }
  }

  function saveFavorites() {
    localStorage.setItem(FAVORITE_KEY, JSON.stringify(favoriteKeys.value))
  }

  function isFavorite(key: string): boolean {
    return favoriteKeys.value.includes(key)
  }

  function toggleFavorite(key: string) {
    const idx = favoriteKeys.value.indexOf(key)
    if (idx >= 0) {
      favoriteKeys.value.splice(idx, 1)
    } else {
      favoriteKeys.value.push(key)
    }
    saveFavorites()
  }

  const favoriteModes = computed(() =>
    RESEARCH_MODES.filter((m) => favoriteKeys.value.includes(m.key))
  )

  loadFavorites()

  // ── 分析路径跳转 ──────────────────────────────────────────────────────────────
  function onJumpMode(mode: ResearchModeKey) {
    activeMode.value = mode
  }

  // ── 恢复上次分析（B4）─────────────────────────────────────────────────────────
  const { historyList, restoreRecord } = useFactorPersistence()

  async function handleRestoreLast() {
    if (historyList.value.length === 0) return
    const lastRecord = historyList.value[0]
    const data = await restoreRecord(lastRecord.id)
    if (data) {
      const single = useSingleFactor()
      single.params.factorName = data.factorName
      single.params.symbol = data.symbol
      single.params.period = data.period
      single.params.count = data.count
      single.params.forwardDays = data.forwardDays
      single.klineData.value = data.klineData
      single.factorValues.value = data.factorValues
      single.icSeries.value = data.icSeries
      single.layerReturnsData.value = data.layerReturnsData
      single.factorStats.value = data.factorStats
      single.qualityScore.value = data.qualityScore
      single.qualityGrade.value = data.qualityGrade
      single.nPeers.value = data.nPeers
      single.peerSymbols.value = data.peerSymbols
      Object.assign(single.icStats, data.icStats)
      single.renderCharts()
    }
  }

  // ── 新手引导（B7）─────────────────────────────────────────────────────────
  const showTour = ref(false)

  onMounted(() => {
    // 首次访问时自动展示引导
    const hasSeenTour = localStorage.getItem('factor-tour-seen')
    if (!hasSeenTour) {
      setTimeout(() => {
        showTour.value = true
      }, 800)
      localStorage.setItem('factor-tour-seen', '1')
    }
  })

  // ── Lifecycle ─────────────────────────────────────────────────────────────────
  setupWatchers()
  setupLifecycle()
</script>

<style lang="scss" scoped>
  @use './factor-common';
  @use '../quant-common' as *;
  @use '../quant-common-responsive' as *;

  .factor-page-shell {
    --qa-bg:
      radial-gradient(circle at top left, rgb(37 99 235 / 12%), transparent 28%),
      linear-gradient(180deg, rgb(248 250 252 / 96%) 0%, rgb(241 245 249 / 94%) 100%);
    --qa-panel: rgb(255 255 255 / 84%);
    --qa-border: rgb(148 163 184 / 20%);
    --qa-text: #0f172a;
    --qa-text-sub: #64748b;

    padding: 18px;
    background: var(--qa-bg);
  }

  html.dark .factor-page-shell {
    --qa-bg:
      radial-gradient(circle at top left, rgb(56 189 248 / 12%), transparent 28%),
      linear-gradient(180deg, rgb(2 6 23 / 96%) 0%, rgb(15 23 42 / 98%) 100%);
    --qa-panel: rgb(15 23 42 / 82%);
    --qa-border: rgb(71 85 105 / 42%);
    --qa-text: #e2e8f0;
    --qa-text-sub: #94a3b8;
  }

  .factor-page-shell :deep(.glass-card),
  .factor-page-shell :deep(.fa-section-card),
  .factor-page-shell :deep(.fa-chart-shell),
  .factor-page-shell :deep(.fa-topbar) {
    background: var(--qa-panel);
    backdrop-filter: blur(16px);
    border: 1px solid var(--qa-border);
  }

  .factor-page-shell :deep(.fa-topbar__title),
  .factor-page-shell :deep(.fa-panel-title),
  .factor-page-shell :deep(.fa-single-kpi-card__value),
  .factor-page-shell :deep(.el-tabs__item),
  .factor-page-shell :deep(.el-table),
  .factor-page-shell :deep(.el-form-item__label) {
    color: var(--qa-text);
  }

  .factor-page-shell :deep(.fa-section-subtitle),
  .factor-page-shell :deep(.fa-single-kpi-card__hint),
  .factor-page-shell :deep(.fa-datasource-label),
  .factor-page-shell :deep(.fa-xtquant-label) {
    color: var(--qa-text-sub);
  }

  .factor-page-shell :deep(.el-input__wrapper),
  .factor-page-shell :deep(.el-select__wrapper),
  .factor-page-shell :deep(.el-textarea__inner),
  .factor-page-shell :deep(.el-input-number) {
    background: color-mix(in srgb, var(--qa-panel) 92%, transparent);
  }

  :deep(.fa-topbar) {
    display: flex;
    gap: 16px;
    align-items: center;
    justify-content: space-between;
    padding: 16px 20px;
    background: linear-gradient(180deg, rgb(255 255 255 / 97%), rgb(248 250 252 / 92%));
    border: 1px solid rgb(148 163 184 / 16%);
    border-radius: var(--radius-xl);
    box-shadow:
      inset 0 1px 0 rgb(255 255 255 / 56%),
      var(--shadow-md);
  }

  :deep(.fa-topbar__title-row) {
    display: flex;
    flex-wrap: wrap;
    gap: 14px;
    align-items: center;
    justify-content: space-between;
  }

  :deep(.fa-topbar__title-wrap) {
    display: flex;
    flex-wrap: wrap;
    gap: 12px;
    align-items: center;
  }

  :deep(.fa-topbar__title) {
    display: inline-flex;
    gap: 10px;
    align-items: center;
    margin: 0;
    font-size: 26px;
    font-weight: 800;
    line-height: 1.1;
    color: var(--art-gray-900);
  }

  :deep(.fa-engine-tag) {
    display: inline-flex;
    gap: 6px;
    align-items: center;
    padding: 6px 10px;
    font-size: 12px;
    font-weight: 700;
    color: var(--el-color-primary-light-3, #1d4ed8);
    background: rgb(219 234 254 / 95%);
    border: 1px solid rgb(59 130 246 / 18%);
    border-radius: 999px;
  }

  :deep(.fa-engine-tag--v2) {
    color: #7c3aed;
    background: rgb(237 233 254 / 95%);
    border-color: rgb(124 58 237 / 20%);
  }

  :deep(.fa-asset-switcher) {
    display: inline-flex;
    gap: 4px;
    align-items: center;
    padding: 4px;
    background: rgb(255 255 255 / 92%);
    border: 1px solid rgb(148 163 184 / 16%);
    border-radius: var(--radius-lg);
  }

  :deep(.fa-asset-btn) {
    display: inline-flex;
    gap: 6px;
    align-items: center;
    padding: 8px 16px;
    font-size: 13px;
    font-weight: 700;
    color: var(--art-gray-700);
    cursor: pointer;
    background: transparent;
    border: 1px solid transparent;
    border-radius: var(--radius-lg);
    transition: all 0.2s ease;
  }

  :deep(.fa-asset-btn.is-active) {
    color: var(--text-inverse);
    background: linear-gradient(135deg, #2563eb, #3b82f6);
    border-color: rgb(37 99 235 / 24%);
    box-shadow: 0 10px 18px var(--art-primary);
  }

  :deep(.fa-topbar__compact-meta) {
    display: flex;
    flex-wrap: wrap;
    gap: 12px;
    align-items: center;
    justify-content: flex-end;
  }

  /* ── 内容区 ─────────────────────────────────────────────── */
  .fa-output-area {
    min-width: 0;
  }

  /* 占位符 */
  .fa-mode-placeholder {
    display: flex;
    flex-direction: column;
    gap: 8px;
    align-items: center;
    justify-content: center;
    padding: 80px 0;

    &__icon {
      font-size: 48px;
      color: var(--el-border-color);
    }

    &__title {
      margin: 0;
      font-size: 16px;
      font-weight: 600;
      color: var(--art-gray-600);
    }

    &__desc {
      margin: 0;
      font-size: 12px;
      color: var(--art-gray-400);
    }
  }

  /* 模式切换动画 */
  .mode-content-enter-active,
  .mode-content-leave-active {
    transition:
      opacity 0.2s ease,
      transform 0.2s ease;
  }

  .mode-content-enter-from {
    opacity: 0;
    transform: translateX(8px);
  }

  .mode-content-leave-to {
    opacity: 0;
    transform: translateX(-8px);
  }
</style>
