<template>
  <div class="fmp-shell">
    <!-- Step 切换器 -->
    <div class="glass-card fmp-step-bar">
      <div class="fmp-step-tabs">
        <button
          class="fmp-step-tab"
          :class="{ 'is-active': currentStep === 1, 'is-done': step1Done }"
          @click="currentStep = 1"
        >
          <span class="fmp-step-num">①</span>
          <span>截面验证</span>
          <i v-if="step1Done" class="ri-check-line fmp-step-check" />
        </button>
        <div class="fmp-step-arrow"><i class="ri-arrow-right-line" /></div>
        <button
          class="fmp-step-tab"
          :class="{ 'is-active': currentStep === 2, 'is-disabled': !step1Done }"
          :disabled="!step1Done"
          @click="step1Done && (currentStep = 2)"
        >
          <span class="fmp-step-num">②</span>
          <span>因子模型</span>
          <el-tag v-if="!step1Done" size="small" type="info" effect="plain" class="fmp-step-hint"
            >需先完成截面验证</el-tag
          >
        </button>
      </div>
    </div>

    <!-- Step 1: 截面验证 -->
    <transition name="fmp-slide" mode="out-in">
      <Step1CrossValidation
        v-if="currentStep === 1"
        key="step1"
        :symbols="modeParams.factorModel.symbols"
        :quantiles="modeParams.factorModel.quantiles"
        :periods="modeParams.factorModel.periods"
        :loading="step1Loading"
        :result="step1Result"
        :ic-summary-cards="icSummaryCards"
        @run="runStep1"
        @proceed="currentStep = 2"
        @update:symbols="modeParams.factorModel.symbols = $event"
        @update:quantiles="modeParams.factorModel.quantiles = $event"
        @update:periods="modeParams.factorModel.periods = $event"
      />

      <!-- Step 2: 因子模型 -->
      <Step2FactorModel
        v-else
        key="step2"
        :extract-method="modeParams.factorModel.extractMethod"
        :rotation="modeParams.factorModel.rotation"
        :score-method="modeParams.factorModel.scoreMethod"
        :loading="step2Loading"
        :result="step2Result as unknown as Record<string, unknown>"
        :score-rank-data="scoreRankData"
        :bartlett-p="bartlettP"
        :bartlett-p-class="bartlettPClass"
        :kmo-value="kmoValue"
        :kmo-class="kmoClass"
        :cumulative-variance="cumulativeVariance"
        :loadings-heatmap-ref="loadingsHeatmapRef ?? undefined"
        :score-rank-ref="scoreRankRef ?? undefined"
        :cluster-ref="clusterRef ?? undefined"
        :attribution-ref="attributionRef ?? undefined"
        :cluster-loading="clusterLoading"
        :cluster-result="clusterResult as unknown as Record<string, unknown>"
        :attribution-loading="attributionLoading"
        :attribution-result="attributionResult as unknown as Record<string, unknown>"
        @run="runStep2"
        @go-back="currentStep = 1"
        @export-scores="exportScores"
        @collapse-change="onStep2CollapseChange"
        @update:extract-method="modeParams.factorModel.extractMethod = $event as 'pca' | 'efa'"
        @update:rotation="modeParams.factorModel.rotation = $event as 'varimax' | 'promax' | 'none'"
        @update:score-method="
          modeParams.factorModel.scoreMethod = $event as
            | 'variance_weighted'
            | 'equal'
            | 'ic_weighted'
        "
      />
    </transition>
  </div>
</template>

<script setup lang="ts">
  import { ref, nextTick } from 'vue'
  import { ElMessage } from '@/utils/element'
  import { useGlobalParams } from '../composables/core/useGlobalParams'
  import { useMultiFactor } from '../composables/analysis/useMultiFactor'
  import { useFactorModel } from '../composables/analysis/useFactorModel'
  import { factorApi } from '@/api/quant/factor'
  import Step1CrossValidation from './factor-model/Step1CrossValidation.vue'
  import Step2FactorModel from './factor-model/Step2FactorModel.vue'

  const { state: globalState, modeParams, markStepComplete } = useGlobalParams()

  // Step 1: 复用 useMultiFactor 的截面分析
  const {
    alphaLoading: step1Loading,
    alphalensResult: step1Result,
    icSummaryCards,
    alphaParams,
    runTearSheet: _runStep1
  } = useMultiFactor()

  // Step 2: 新的因子模型逻辑
  const {
    loading: step2Loading,
    result: step2Result,
    scoreRankData,
    bartlettP,
    bartlettPClass,
    kmoValue,
    kmoClass,
    cumulativeVariance,
    loadingsHeatmapRef,
    scoreRankRef,
    clusterRef,
    attributionRef,
    runFactorModel,
    exportScores,
    renderClusterChart,
    renderAttributionChart,
    resizeAllCharts
  } = useFactorModel()

  // 步骤状态
  const currentStep = ref<1 | 2>(1)
  const step1Done = ref(false)

  // ── 聚类/归因状态 ─────────────────────────────────────────────────────────
  const clusterLoading = ref(false)
  const clusterResult = ref<Awaited<ReturnType<typeof factorApi.clustering>> | null>(null)
  const attributionLoading = ref(false)
  const attributionResult = ref<Awaited<ReturnType<typeof factorApi.attribution>> | null>(null)

  async function runStep1() {
    const syms =
      modeParams.factorModel.symbols.length >= 2
        ? modeParams.factorModel.symbols
        : [globalState.symbol]

    if (syms.length < 2) {
      ElMessage.warning('截面分析至少需要 2 个标的，请先在选股池中添加标的')
      return
    }

    // 将参数同步到 alphaParams，再调用无参 runTearSheet
    alphaParams.symbols = syms
    alphaParams.factorName = globalState.factorName
    alphaParams.period = globalState.period
    alphaParams.count = globalState.count
    alphaParams.quantiles = modeParams.factorModel.quantiles
    alphaParams.periods = modeParams.factorModel.periods
    alphaParams.demeaned = true
    alphaParams.group_adjust = false
    alphaParams.zero_aware = false

    await _runStep1()
    step1Done.value = true
    markStepComplete('factorModel')
  }

  async function runStep2() {
    // 重置聚类/归因结果
    clusterResult.value = null
    attributionResult.value = null

    await runFactorModel({
      symbols: modeParams.factorModel.symbols,
      factorName: globalState.factorName,
      period: globalState.period,
      count: globalState.count,
      extractMethod: modeParams.factorModel.extractMethod,
      rotation: modeParams.factorModel.rotation,
      scoreMethod: modeParams.factorModel.scoreMethod
    })
  }

  /** 折叠面板展开时自动调用对应 API */
  async function onStep2CollapseChange(opened: string[]) {
    await nextTick()
    resizeAllCharts()

    if (opened.includes('cluster') && !clusterResult.value && step2Result.value) {
      await runClustering()
    }
    if (opened.includes('attribution') && !attributionResult.value && step2Result.value) {
      await runAttribution()
    }
  }

  async function runClustering() {
    if (!step2Result.value) return
    clusterLoading.value = true
    try {
      const res = await factorApi.clustering({
        loadings: step2Result.value.loadings,
        labels: step2Result.value.score_rank.map((r) => r.symbol),
        method: 'ward'
      })
      clusterResult.value = res
      await nextTick()
      renderClusterChart(res)
    } catch (err: unknown) {
      ElMessage.error(err instanceof Error ? err.message : '聚类分析失败')
    } finally {
      clusterLoading.value = false
    }
  }

  async function runAttribution() {
    if (!step2Result.value) return
    attributionLoading.value = true
    try {
      const res = await factorApi.attribution({
        loadings: step2Result.value.loadings,
        explained_variance: step2Result.value.explained_variance,
        score_rank: step2Result.value.score_rank
      })
      attributionResult.value = res
      await nextTick()
      renderAttributionChart(res)
    } catch (err: unknown) {
      ElMessage.error(err instanceof Error ? err.message : '归因分析失败')
    } finally {
      attributionLoading.value = false
    }
  }
</script>

<style lang="scss" scoped>
  .fmp-shell {
    display: flex;
    flex-direction: column;
    gap: 16px;
  }

  /* 步骤导航栏 */
  .fmp-step-bar {
    padding: 16px;
  }

  .fmp-step-tabs {
    display: flex;
    gap: 4px;
    align-items: center;
  }

  .fmp-step-tab {
    display: inline-flex;
    gap: 6px;
    align-items: center;
    padding: 6px 14px;
    font-size: 13px;
    font-weight: 600;
    color: var(--art-gray-600);
    cursor: pointer;
    background: transparent;
    border: 1px solid var(--el-border-color);
    border-radius: var(--radius-lg);
    transition: all 0.18s ease;

    &.is-active {
      color: var(--el-color-primary);
      background: rgb(59 130 246 / 8%);
      border-color: var(--el-color-primary);
    }

    &.is-done {
      color: var(--art-success);
      background: rgb(34 197 94 / 6%);
      border-color: rgb(34 197 94 / 40%);
    }

    &.is-disabled {
      cursor: not-allowed;
      opacity: 0.5;
    }
  }

  .fmp-step-num {
    font-size: 15px;
  }

  .fmp-step-check {
    color: var(--art-success);
  }

  .fmp-step-hint {
    margin-left: 4px;
  }

  .fmp-step-arrow {
    display: flex;
    align-items: center;
    margin: 0 4px;
    font-size: 16px;
    color: var(--art-gray-400);
  }

  /* 步骤切换动画 */
  .fmp-slide-enter-active,
  .fmp-slide-leave-active {
    transition:
      opacity 0.2s ease,
      transform 0.2s ease;
  }

  .fmp-slide-enter-from {
    opacity: 0;
    transform: translateX(8px);
  }

  .fmp-slide-leave-to {
    opacity: 0;
    transform: translateX(-8px);
  }
</style>
