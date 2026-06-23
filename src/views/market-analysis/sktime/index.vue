<template>
  <div class="market-sktime-page bg-bg-secondary text-text-primary">
    <!-- 顶部标题栏 -->
    <div class="sktime-page-header">
      <div class="sktime-page-header__title">
        <h1>时间序列建模驾驶舱</h1>
        <p>五步完成模型选择、执行与结果分析</p>
      </div>
    </div>

    <!-- 步骤指示器 -->
    <div class="sktime-page-step-bar">
      <StepIndicator
        v-model:current-step="currentStep"
        :steps="STEPS"
        @step-change="onStepChange"
      />
    </div>

    <!-- 主内容区 -->
    <div class="sktime-page-body" :class="{ 'is-full-width': currentStep === 'data' }">
      <!-- 侧边栏：模型目录 -->
      <ModelSidebar v-if="currentStep !== 'data'" v-model:selected-model="stepModel" />

      <!-- 步骤内容 -->
      <div class="sktime-page-main">
        <Transition name="step-fade" mode="out-in">
          <Step1Data
            v-if="currentStep === 'data'"
            @next="goStep('model')"
            @quick-demo="onQuickDemo"
          />
          <Step2Model
            v-else-if="currentStep === 'model'"
            v-model:selected-model="stepModel"
            @prev="goStep('data')"
            @next="goStep('params')"
          />
          <Step3Params
            v-else-if="currentStep === 'params'"
            @prev="goStep('model')"
            @next="goStep('execute')"
          />
          <Step4Execute
            v-else-if="currentStep === 'execute'"
            :auto-run="quickDemoMode"
            @prev="goStep('params')"
            @next="goStep('result')"
          />
          <Step5Result
            v-else-if="currentStep === 'result'"
            @prev="goStep('execute')"
            @next="onRestart"
            @switch-model="onSwitchModel"
          />
        </Transition>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
  import { ref } from 'vue'
  import StepIndicator from './components/Steps/StepIndicator.vue'
  import ModelSidebar from './components/Steps/ModelSidebar.vue'
  import Step1Data from './components/Steps/Step1Data.vue'
  import Step2Model from './components/Steps/Step2Model.vue'
  import Step3Params from './components/Steps/Step3Params.vue'
  import Step4Execute from './components/Steps/Step4Execute.vue'
  import Step5Result from './components/Steps/Step5Result.vue'
  import {
    useMarketSktimeDataStore,
    useMarketSktimeExecutionStore,
    useMarketSktimeModelStore
  } from '@/store/modules/market-sktime'

  defineOptions({ name: 'MarketSktime' })

  const dataStore = useMarketSktimeDataStore()
  const modelStore = useMarketSktimeModelStore()
  const executionStore = useMarketSktimeExecutionStore()

  // ── 新增：步骤系统状态 ───────────────────────────────────────────────────
  const STEPS = [
    { key: 'data', label: '数据', desc: '选择数据源' },
    { key: 'model', label: '模型', desc: '选择模型' },
    { key: 'params', label: '参数', desc: '配置参数' },
    { key: 'execute', label: '执行', desc: '运行分析' },
    { key: 'result', label: '结果', desc: '解读结论' }
  ] as const

  type StepKey = (typeof STEPS)[number]['key']

  // 当前步骤（默认从数据开始）
  const currentStep = ref<StepKey>('data')
  // 当前步骤中选中的模型
  const stepModel = ref(modelStore.selectedModel)

  // 一键演示模式
  const quickDemoMode = ref(false)

  const goStep = (step: StepKey) => {
    currentStep.value = step
    if (step === 'model' && stepModel.value) {
      modelStore.selectedModel = stepModel.value
    }
  }

  const onStepChange = (step: string) => {
    currentStep.value = step as StepKey
  }

  const onRestart = () => {
    currentStep.value = 'data'
    quickDemoMode.value = false
  }

  const onQuickDemo = () => {
    quickDemoMode.value = true
    currentStep.value = 'execute'
  }

  const onSwitchModel = (key: string) => {
    modelStore.selectedModel = key
    stepModel.value = key
    currentStep.value = 'params'
  }
</script>

<style scoped lang="scss">
  .market-sktime-page {
    min-height: 100%;
  }

  .art-custom-card {
    border: 1px solid var(--el-border-color-light);
    border-radius: 24px;
    background: var(--el-bg-color-overlay);
  }

  .sktime-command-deck {
    display: grid;
    grid-template-columns: minmax(0, 1.6fr) 320px;
    gap: 18px;
    padding: 22px;
    border: 1px solid color-mix(in srgb, var(--el-color-primary) 14%, var(--el-border-color-light));
    border-radius: 28px;
    background:
      radial-gradient(
        circle at top left,
        color-mix(in srgb, var(--el-color-primary-light-8) 42%, transparent),
        transparent 36%
      ),
      linear-gradient(
        145deg,
        color-mix(in srgb, var(--el-bg-color-overlay) 88%, transparent),
        color-mix(in srgb, var(--el-fill-color-light) 90%, transparent)
      );
    box-shadow: 0 18px 50px rgba(15, 23, 42, 0.08);
  }

  .sktime-command-deck__main {
    display: flex;
    flex-direction: column;
    gap: 18px;
  }

  .sktime-command-deck__eyebrow,
  .panel-subtitle,
  .compare-card__hint,
  .workspace-card__header p,
  .command-highlight span,
  .aside-panel__label,
  .workspace-section__label,
  .result-brief-panel span,
  .settings-summary-pill span {
    font-size: 12px;
    letter-spacing: 0.08em;
    color: var(--el-text-color-secondary);
    text-transform: uppercase;
  }

  .sktime-command-deck__title-row {
    display: flex;
    justify-content: space-between;
    gap: 18px;
    align-items: flex-start;
  }

  .sktime-command-deck__title {
    margin: 0 0 8px;
    font-size: 34px;
    font-weight: 800;
    line-height: 1.1;
  }

  .sktime-command-deck__desc {
    margin: 0;
    max-width: 760px;
    color: var(--el-text-color-regular);
    line-height: 1.7;
  }

  .sktime-command-deck__status-cluster {
    display: grid;
    grid-template-columns: repeat(3, minmax(0, 1fr));
    gap: 12px;
    min-width: 360px;
  }

  .command-pill {
    padding: 14px 16px;
    border-radius: 18px;
    background: color-mix(in srgb, var(--el-fill-color-light) 70%, transparent);
    border: 1px solid color-mix(in srgb, var(--el-border-color-light) 75%, transparent);
    display: flex;
    flex-direction: column;
    gap: 8px;
  }

  .command-pill--primary {
    background: linear-gradient(
      135deg,
      color-mix(in srgb, var(--el-color-primary-light-8) 78%, transparent),
      color-mix(in srgb, var(--el-fill-color-light) 92%, transparent)
    );
    border-color: color-mix(in srgb, var(--el-color-primary) 22%, transparent);
  }

  .command-pill strong,
  .command-highlight strong,
  .workspace-section strong,
  .result-brief-panel strong,
  .settings-summary-pill strong {
    font-size: 15px;
    color: var(--el-text-color-primary);
  }

  .command-highlights-grid {
    display: grid;
    grid-template-columns: repeat(3, minmax(0, 1fr));
    gap: 14px;
  }

  .command-highlight {
    padding: 18px;
    border-radius: 20px;
    background: linear-gradient(
      160deg,
      color-mix(in srgb, var(--el-fill-color-light) 72%, transparent),
      color-mix(in srgb, var(--el-bg-color-overlay) 92%, transparent)
    );
    border: 1px solid color-mix(in srgb, var(--el-border-color-light) 82%, transparent);
    display: flex;
    flex-direction: column;
    gap: 10px;
  }

  .command-highlight--spotlight {
    background: linear-gradient(
      145deg,
      color-mix(in srgb, var(--el-color-primary-light-8) 72%, transparent),
      color-mix(in srgb, var(--el-color-success-light-9) 34%, transparent)
    );
    border-color: color-mix(in srgb, var(--el-color-primary) 24%, transparent);
  }

  .command-highlight p,
  .workspace-section small,
  .result-brief-panel p,
  .wizard-result-card__item p,
  .recommendation-card__summary p,
  .recommendation-card__best p,
  .settings-card__help {
    margin: 0;
    color: var(--el-text-color-regular);
    line-height: 1.7;
    text-transform: none;
  }

  .sktime-command-deck__aside {
    display: flex;
  }

  .aside-panel {
    width: 100%;
    padding: 18px;
    border-radius: 22px;
    background: linear-gradient(
      180deg,
      color-mix(in srgb, var(--el-bg-color-overlay) 92%, transparent),
      color-mix(in srgb, var(--el-fill-color-light) 92%, transparent)
    );
    border: 1px solid color-mix(in srgb, var(--el-border-color-light) 82%, transparent);
    display: flex;
    flex-direction: column;
    gap: 14px;
  }

  .aside-actions {
    display: flex;
    flex-direction: column;
    gap: 12px;
  }

  .aside-action-button {
    border: 1px solid color-mix(in srgb, var(--el-border-color) 72%, transparent);
    border-radius: 16px;
    background: var(--el-bg-color-overlay);
    padding: 14px 16px;
    font-weight: 700;
    text-align: left;
    transition:
      transform 0.2s ease,
      border-color 0.2s ease,
      box-shadow 0.2s ease;
  }

  .aside-action-button:hover,
  .workspace-section:hover,
  .wizard-result-card__item:hover,
  .insight-tab:hover {
    transform: translateY(-2px);
    box-shadow: 0 12px 24px rgba(15, 23, 42, 0.08);
  }

  .aside-action-button--primary {
    background: linear-gradient(
      135deg,
      var(--el-color-primary),
      color-mix(in srgb, var(--el-color-primary) 72%, white)
    );
    color: #fff;
    border-color: transparent;
  }

  .insight-tabs {
    display: grid;
    grid-template-columns: repeat(3, minmax(0, 1fr));
    gap: 12px;
  }

  .insight-tab {
    border: 1px solid var(--el-border-color-light);
    border-radius: 18px;
    background: var(--el-bg-color-overlay);
    padding: 16px 18px;
    display: flex;
    flex-direction: column;
    gap: 6px;
    text-align: left;
    transition: all 0.2s ease;
  }

  .insight-tab span {
    font-size: 15px;
    font-weight: 700;
    color: var(--el-text-color-primary);
  }

  .insight-tab small {
    color: var(--el-text-color-secondary);
    line-height: 1.5;
  }

  .insight-tab.is-active {
    border-color: color-mix(in srgb, var(--el-color-primary) 55%, var(--el-border-color-light));
    background: linear-gradient(
      135deg,
      color-mix(in srgb, var(--el-color-primary-light-9) 88%, transparent),
      var(--el-bg-color-overlay)
    );
    box-shadow: 0 10px 24px rgba(0, 0, 0, 0.08);
  }

  .workspace-grid {
    display: grid;
    grid-template-columns: minmax(0, 1.1fr) minmax(320px, 0.9fr);
    gap: 18px;
  }

  .workspace-card {
    min-height: 100%;
  }

  .workspace-card__header,
  .panel-header,
  .compare-card__toolbar,
  .wizard-result-card__meta {
    display: flex;
    gap: 12px;
    flex-wrap: wrap;
    align-items: center;
    justify-content: space-between;
  }

  .workspace-card__header span,
  .panel-header span {
    font-size: 18px;
    font-weight: 700;
    color: var(--el-text-color-primary);
  }

  .workspace-card__header p {
    margin: 6px 0 0;
    letter-spacing: normal;
  }

  .workspace-card__badge {
    padding: 8px 12px;
    border-radius: 999px;
    background: color-mix(in srgb, var(--el-color-primary-light-8) 65%, transparent);
    color: var(--el-color-primary);
    font-size: 12px;
    font-weight: 700;
    letter-spacing: 0.08em;
    text-transform: uppercase;
  }

  .workspace-section-list,
  .result-brief-stack {
    display: flex;
    flex-direction: column;
    gap: 14px;
  }

  .workspace-section {
    width: 100%;
    border: 1px solid color-mix(in srgb, var(--el-border-color-light) 80%, transparent);
    border-radius: 20px;
    background: linear-gradient(
      150deg,
      color-mix(in srgb, var(--el-fill-color-lighter) 92%, transparent),
      color-mix(in srgb, var(--el-bg-color-overlay) 92%, transparent)
    );
    padding: 18px;
    display: flex;
    justify-content: space-between;
    gap: 16px;
    align-items: flex-start;
    text-align: left;
    transition: all 0.2s ease;
  }

  .workspace-section div,
  .result-brief-panel {
    display: flex;
    flex-direction: column;
    gap: 8px;
  }

  .result-brief-panel {
    padding: 18px;
    border-radius: 20px;
    background: linear-gradient(
      160deg,
      color-mix(in srgb, var(--el-bg-color-overlay) 90%, transparent),
      color-mix(in srgb, var(--el-fill-color-light) 92%, transparent)
    );
    border: 1px solid color-mix(in srgb, var(--el-border-color-light) 82%, transparent);
  }

  .result-brief-panel--primary {
    background: linear-gradient(
      145deg,
      color-mix(in srgb, var(--el-color-primary-light-8) 66%, transparent),
      color-mix(in srgb, var(--el-bg-color-overlay) 94%, transparent)
    );
    border-color: color-mix(in srgb, var(--el-color-primary) 18%, transparent);
  }

  .result-brief-grid,
  .decision-grid,
  .command-highlights-grid,
  .settings-card__grid {
    display: grid;
    grid-template-columns: repeat(3, minmax(0, 1fr));
    gap: 14px;
  }

  .immersive-results__hero,
  .compare-card,
  .benchmark-card,
  .recommendation-card,
  .wizard-result-card,
  .settings-card {
    border-radius: 24px;
  }

  .outcome-ribbon {
    display: grid;
    grid-template-columns: repeat(3, minmax(0, 1fr));
    gap: 14px;
    margin-bottom: 16px;
  }

  .decision-panel {
    padding: 18px;
    border-radius: 20px;
    border: 1px solid color-mix(in srgb, var(--el-color-primary) 12%, transparent);
    background:
      linear-gradient(
        135deg,
        color-mix(in srgb, var(--el-bg-color-overlay) 88%, transparent),
        color-mix(in srgb, var(--el-color-primary-light-9) 24%, transparent)
      ),
      var(--el-fill-color-lighter);
  }

  .decision-panel__eyebrow {
    font-size: 12px;
    color: var(--el-text-color-secondary);
    margin-bottom: 8px;
    text-transform: uppercase;
    letter-spacing: 0.08em;
  }

  .decision-panel__title {
    font-size: 20px;
    font-weight: 700;
    margin-bottom: 10px;
  }

  .decision-panel__meta {
    display: flex;
    flex-direction: column;
    gap: 8px;
    color: var(--el-text-color-regular);
    line-height: 1.6;
  }

  .overview-secondary-grid {
    display: grid;
    grid-template-columns: minmax(0, 1.1fr) minmax(0, 0.9fr);
    gap: 16px;
  }

  .overview-secondary-card {
    height: 100%;
  }

  .wizard-result-card__grid {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(180px, 1fr));
    gap: 12px;
    margin-top: 14px;
  }

  .wizard-result-card__item {
    padding: 14px;
    text-align: left;
    border-radius: 16px;
    border: 1px solid var(--el-border-color-light);
    background: var(--el-fill-color-lighter);
    transition: all 0.2s ease;
  }

  .recommendation-card {
    overflow: hidden;
    border: 1px solid color-mix(in srgb, var(--el-color-primary) 16%, transparent);
    background:
      radial-gradient(
        circle at top right,
        color-mix(in srgb, var(--el-color-primary-light-8) 65%, transparent),
        transparent 42%
      ),
      linear-gradient(
        135deg,
        color-mix(in srgb, var(--el-bg-color-overlay) 78%, transparent),
        color-mix(in srgb, var(--el-color-success-light-9) 22%, transparent)
      );
  }

  .recommendation-card__grid {
    display: grid;
    grid-template-columns: repeat(2, minmax(0, 1fr));
    gap: 16px;
  }

  .recommendation-card__summary,
  .recommendation-card__best {
    padding: 18px;
    border-radius: 16px;
    background: color-mix(in srgb, var(--el-bg-color-overlay) 86%, transparent);
    border: 1px solid var(--el-border-color-lighter);
  }

  .recommendation-card__summary h3,
  .recommendation-card__best h3 {
    margin: 10px 0 8px;
    font-size: 22px;
  }

  .recommendation-card__badge {
    display: inline-flex;
    padding: 5px 10px;
    border-radius: 999px;
    font-size: 12px;
    font-weight: 700;
    color: var(--el-color-primary);
    background: color-mix(in srgb, var(--el-color-primary-light-8) 70%, transparent);
  }

  .recommendation-card__badge--accent {
    color: var(--el-color-success);
    background: color-mix(in srgb, var(--el-color-success-light-8) 72%, transparent);
  }

  .recommendation-card__actions {
    display: flex;
    flex-wrap: wrap;
    gap: 10px;
    margin-top: 16px;
  }

  .result-stage {
    display: flex;
    flex-direction: column;
    gap: 16px;
  }

  .compare-card__body {
    display: flex;
    flex-direction: column;
    gap: 12px;
  }

  .compare-card__title {
    font-weight: 700;
    margin-bottom: 4px;
  }

  .compare-summary-row {
    display: flex;
    flex-wrap: wrap;
    gap: 12px;
  }

  .compare-summary-pill {
    min-width: 160px;
    padding: 14px 16px;
    border-radius: 16px;
    background: var(--el-fill-color-lighter);
    border: 1px solid var(--el-border-color-light);
    display: flex;
    flex-direction: column;
    gap: 8px;
  }

  .compare-card__group {
    display: flex;
    flex-wrap: wrap;
    gap: 10px;
  }

  .compare-card__checkbox {
    margin-right: 0;
  }

  .settings-card__summary {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 12px;
  }

  .settings-summary-pill {
    min-width: 160px;
    padding: 14px 16px;
    border-radius: 14px;
    background: var(--el-fill-color-lighter);
    border: 1px solid var(--el-border-color-light);
    display: flex;
    flex-direction: column;
    gap: 8px;
  }

  .settings-card__section {
    padding: 16px;
    border-radius: 16px;
    border: 1px solid var(--el-border-color-light);
    background: var(--el-fill-color-lighter);
  }

  .settings-card__section--accent {
    background: linear-gradient(
      135deg,
      color-mix(in srgb, var(--el-color-warning-light-9) 40%, transparent),
      var(--el-fill-color-lighter)
    );
  }

  .settings-card__label {
    margin-bottom: 12px;
    font-weight: 700;
  }

  .settings-card__switches,
  .settings-card__preprocess {
    display: flex;
    flex-direction: column;
    gap: 12px;
  }

  .settings-card__control {
    width: 100%;
  }

  .benchmark-model-cell {
    display: flex;
    align-items: center;
    gap: 8px;
    flex-wrap: wrap;
  }

  .json-preview {
    min-height: 126px;
    margin: 0;
    padding: 12px;
    overflow: auto;
    border-radius: 12px;
    background: color-mix(in srgb, var(--el-text-color-primary) 90%, transparent);
    color: var(--el-color-primary-light-9);
    font-size: 12px;
    line-height: 1.6;
  }

  @media (max-width: 1280px) {
    .sktime-command-deck,
    .workspace-grid,
    .overview-secondary-grid,
    .recommendation-card__grid {
      grid-template-columns: 1fr;
    }

    .sktime-command-deck__status-cluster,
    .command-highlights-grid,
    .result-brief-grid,
    .outcome-ribbon,
    .settings-card__grid {
      grid-template-columns: 1fr;
      min-width: 0;
    }
  }

  @media (max-width: 900px) {
    .insight-tabs {
      grid-template-columns: 1fr;
    }

    .sktime-command-deck__title {
      font-size: 28px;
    }

    .sktime-command-deck__title-row,
    .workspace-section,
    .compare-card__toolbar {
      flex-direction: column;
      align-items: stretch;
    }
  }

  // ── 新版布局样式 ───────────────────────────────────────────────────────
  .market-sktime-page {
    display: flex;
    flex-direction: column;
    min-height: 100%;
    padding: 0;
  }

  .sktime-page-header {
    display: flex;
    align-items: center;
    justify-content: space-between;
    padding: 16px 24px 12px;
    background: var(--el-bg-color);

    &__title {
      h1 {
        font-size: 18px;
        font-weight: 700;
        color: var(--el-text-color-primary);
        margin: 0 0 2px;
      }
      p {
        font-size: 12px;
        color: var(--el-text-color-placeholder);
        margin: 0;
      }
    }
  }

  .sktime-page-step-bar {
    background: var(--el-bg-color);
    padding: 0 24px 16px;
    border-bottom: 1px solid var(--el-border-color-lighter);
  }

  .sktime-page-body {
    display: flex;
    flex: 1;
    overflow: hidden;
    gap: 16px;
    padding: 16px 24px;

    &.is-full-width {
      .sktime-page-main {
        width: 100%;
      }
    }
  }

  .sktime-page-main {
    flex: 1;
    min-width: 0;
    overflow-y: auto;
    padding-right: 4px;

    &::-webkit-scrollbar {
      width: 4px;
    }
    &::-webkit-scrollbar-thumb {
      background: var(--el-border-color);
      border-radius: 2px;
    }
  }

  // 步骤切换动画
  .step-fade-enter-active,
  .step-fade-leave-active {
    transition:
      opacity 0.2s ease,
      transform 0.2s ease;
  }

  .step-fade-enter-from {
    opacity: 0;
    transform: translateX(16px);
  }

  .step-fade-leave-to {
    opacity: 0;
    transform: translateX(-16px);
  }

  // 响应式
  @media (max-width: ($breakpoint-lg - 1px)) {
    .sktime-page-body {
      flex-direction: column;
      overflow-y: auto;
    }
  }
</style>
