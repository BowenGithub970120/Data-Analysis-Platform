<template>
  <div class="ap-shell">
    <div class="grid grid-cols-12 gap-4">
      <!-- 左侧：参数配置 -->
      <div class="col-span-12 lg:col-span-3">
        <div class="glass-card p-4 fa-sticky-card">
          <div class="fa-panel-header">
            <h3 class="fa-panel-title">参数配置</h3>
          </div>
          <div class="space-y-4">
            <div class="fa-param-summary">
              <div class="fa-param-summary__row">
                <span class="fa-param-summary__label">标的</span>
                <span class="fa-param-summary__val">{{ globalState.symbol }}</span>
              </div>
              <div class="fa-param-summary__row">
                <span class="fa-param-summary__label">因子</span>
                <span class="fa-param-summary__val">{{ globalState.factorName }}</span>
              </div>
              <div class="fa-param-summary__row">
                <span class="fa-param-summary__label">周期</span>
                <span class="fa-param-summary__val">{{ periodLabel }}</span>
              </div>
              <div class="fa-param-summary__row">
                <span class="fa-param-summary__label">K线</span>
                <span class="fa-param-summary__val">{{ globalState.count }} 根</span>
              </div>
            </div>

            <div>
              <label class="quant-label">预测天数: {{ apParams.forwardDays }}</label>
              <el-slider
                v-model="apParams.forwardDays"
                :min="1"
                :max="20"
                :step="1"
                :show-tooltip="true"
              />
            </div>

            <div class="ap-action-group">
              <el-button type="primary" plain @click="lifecycleRef?.run()">
                <i class="ri-pulse-line" /> 运行生命周期分析
              </el-button>
              <el-button type="warning" plain @click="bootstrapRef?.run()">
                <i class="ri-shuffle-line" /> 运行 Bootstrap 检验
              </el-button>
              <el-button type="success" plain @click="eventRef?.run()">
                <i class="ri-flashlight-line" /> 运行事件驱动分析
              </el-button>
            </div>
          </div>
        </div>
      </div>

      <!-- 右侧：结果区 -->
      <div class="col-span-12 lg:col-span-9">
        <!-- 空状态 -->
        <FactorEmptyState
          v-if="!hasAnySection"
          icon="ri-magic-line"
          title="进阶因子分析"
          desc="运行生命周期 / Bootstrap / 事件驱动分析，获取因子更深层次的统计洞察"
        />

        <!-- 3 个自包含 section -->
        <LifecycleSection
          ref="lifecycleRef"
          :symbol="globalState.symbol"
          :factor-name="globalState.factorName"
          :period="globalState.period"
          :count="globalState.count"
          :forward-days="apParams.forwardDays"
          @complete="onSectionComplete"
        />
        <BootstrapSection
          ref="bootstrapRef"
          :symbol="globalState.symbol"
          :factor-name="globalState.factorName"
          :period="globalState.period"
          :count="globalState.count"
          :forward-days="apParams.forwardDays"
          @complete="onSectionComplete"
        />
        <EventDrivenSection
          ref="eventRef"
          :symbol="globalState.symbol"
          :factor-name="globalState.factorName"
          :period="globalState.period"
          :count="globalState.count"
          @complete="onSectionComplete"
        />
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
  import { reactive, ref, onMounted, onBeforeUnmount } from 'vue'
  import { useGlobalParams } from '../composables/core/useGlobalParams'
  import FactorEmptyState from './shared/FactorEmptyState.vue'
  import LifecycleSection from './advanced/LifecycleSection.vue'
  import BootstrapSection from './advanced/BootstrapSection.vue'
  import EventDrivenSection from './advanced/EventDrivenSection.vue'

  const { state: globalState, periodLabel, markStepComplete } = useGlobalParams()

  const apParams = reactive({ forwardDays: 5 })

  // Section refs — 调用各 section 的 run() / resize()
  const lifecycleRef = ref<InstanceType<typeof LifecycleSection>>()
  const bootstrapRef = ref<InstanceType<typeof BootstrapSection>>()
  const eventRef = ref<InstanceType<typeof EventDrivenSection>>()

  // 空状态判断：各 section 自带 v-if，无结果时不渲染 DOM
  // 这里用简单方式：假设初始时无 section 显示
  const hasAnySection = ref(false)

  function onSectionComplete() {
    hasAnySection.value = true
    markStepComplete('advanced')
  }

  // Resize 统一转发
  let resizeObserver: ResizeObserver | null = null

  onMounted(() => {
    resizeObserver = new ResizeObserver(() => {
      lifecycleRef.value?.resize()
      bootstrapRef.value?.resize()
      eventRef.value?.resize()
    })
    const shell = document.querySelector('.ap-shell')
    if (shell) resizeObserver.observe(shell)
  })

  onBeforeUnmount(() => {
    resizeObserver?.disconnect()
  })

  defineOptions({ name: 'AdvancedPanel' })
</script>

<style lang="scss" scoped>
  @use '../factor-common';

  .ap-shell {
    display: flex;
    flex-direction: column;
  }

  .fa-panel-title {
    font-size: 13px;
    font-weight: 700;
    color: var(--art-gray-800);
    margin: 0 0 6px;
  }

  .quant-label {
    display: block;
    font-size: 12px;
    font-weight: 600;
    color: var(--art-gray-600);
    margin-bottom: 4px;
  }

  .space-y-4 > * + * {
    margin-top: 14px;
  }

  .fa-param-summary {
    background: rgba(99, 102, 241, 0.04);
    border: 1px solid rgba(99, 102, 241, 0.12);
    border-radius: 12px;
    padding: 12px 14px;
    display: flex;
    flex-direction: column;
    gap: 6px;
  }

  .fa-param-summary__row {
    display: flex;
    justify-content: space-between;
    align-items: baseline;
    font-size: 12px;
    line-height: 1.5;
  }

  .fa-param-summary__label {
    color: var(--el-text-color-secondary, var(--art-gray-700));
    font-weight: 600;
  }

  .fa-param-summary__val {
    color: var(--el-text-color-primary, var(--art-gray-900));
    font-weight: 700;
    font-family: 'JetBrains Mono', monospace;
    font-size: 11px;
  }

  .fa-sticky-card {
    position: sticky;
    top: 80px;
    align-self: start;
  }

  .ap-action-group {
    display: flex;
    flex-direction: column;
    gap: 8px;

    .el-button {
      width: 100%;
      justify-content: center;
      padding-left: 14px;
      padding-right: 14px;
    }

    .el-button :deep(i) {
      display: inline-block;
      width: 1.25em;
      text-align: center;
      margin-right: 4px;
    }
  }
</style>
