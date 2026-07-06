<template>
  <div class="run-summary glass-subcard">
    <div class="run-summary__main">
      <div class="summary-item">
        <span class="summary-label">当前策略</span>
        <strong>{{ selectedStrategy?.name || '未选择策略' }}</strong>
      </div>
      <div class="summary-item">
        <span class="summary-label">策略状态</span>
        <strong>{{ strategyLifecycleLabel }}</strong>
      </div>
      <div class="summary-item">
        <span class="summary-label">运行类型</span>
        <strong>{{ strategyRuntimeLabel }}</strong>
      </div>
      <div class="summary-item">
        <span class="summary-label">资产范围</span>
        <strong>{{ strategyAssetScopeLabel }}</strong>
      </div>
      <div class="summary-item">
        <span class="summary-label">模式</span>
        <strong>{{ runModeText }}</strong>
      </div>
      <div class="summary-item">
        <span class="summary-label">标的数</span>
        <strong>{{ localDataSource === 'csv' ? 1 : selectedSymbols.length }}</strong>
      </div>
      <div class="summary-item">
        <span class="summary-label">K线周期</span>
        <strong>{{ params.period }}</strong>
      </div>
      <div class="summary-item summary-item--wide">
        <span class="summary-label">时间范围</span>
        <strong>{{ params.start_date }} ~ {{ params.end_date }}</strong>
      </div>
    </div>
    <div
      v-if="selectedStrategy?.requiresSpecialData"
      class="strategy-alert strategy-alert--warning"
    >
      <i class="ri-alert-line"></i>
      <span>
        该策略依赖特殊扩展列数据；当前数据画像为 {{ selectedStrategyDataProfileLabel }}，
        {{
          selectedStrategyProviderReady
            ? '已接入真实 provider，可优先读取真实扩展数据。'
            : '暂未接入真实 provider，缺少真实数据时仅用于验证执行通路。'
        }}
      </span>
    </div>
    <div
      v-else-if="
        selectedStrategy?.runtimeType === 'demo_strategy' ||
        selectedStrategy?.runtimeType === 'signal_adapter'
      "
      class="strategy-alert strategy-alert--info"
    >
      <i class="ri-information-line"></i>
      <span>该策略属于示例/演示策略，适合验证引擎能力，不建议直接作为正式策略绩效结论。</span>
    </div>
    <div v-if="streamState.active || streamState.message" class="run-stream-status">
      <div class="run-stream-status__meta">
        <strong>{{ formatStreamStepLabel(streamState.step) || '执行中' }}</strong>
        <span>{{
          normalizeTaskMessage(streamState.message) ||
          (streamState.active ? '正在等待上流接口返回' : '已完成')
        }}</span>
      </div>
      <el-progress
        :percentage="streamState.progress"
        :status="streamState.error ? 'exception' : streamState.done ? 'success' : undefined"
        :stroke-width="10"
      />
    </div>
    <div v-if="currentTask || streamTimeline.length" class="run-stream-rail">
      <div v-if="streamTimeline.length" class="run-stream-timeline">
        <div
          v-for="item in streamTimeline"
          :key="item.key"
          class="run-stream-timeline__item"
          :class="[`is-${item.tone}`]"
        >
          <div class="run-stream-timeline__dot"></div>
          <div class="run-stream-timeline__body">
            <strong>{{ item.title }}</strong>
            <span>{{ item.desc }}</span>
          </div>
        </div>
      </div>
      <div v-if="currentTask" class="run-task-chip">
        <span class="run-task-chip__label">执行任务</span>
        <strong class="run-task-chip__name">{{ currentTask.strategyName || '未命名策略' }}</strong>
        <span class="run-task-chip__status" :class="`is-${currentTask.status}`">{{
          formatTaskStatusLabel(currentTask.status)
        }}</span>
        <span class="run-task-chip__progress">{{ currentTask.progress }}%</span>
      </div>
    </div>
    <div v-if="latestTask?.errorMessage" class="run-task-detail">
      <span class="is-error">失败原因：{{ latestTask.errorMessage }}</span>
    </div>
  </div>
</template>

<script setup lang="ts">
  import type { BacktestRequest } from '@/api/quant/backtrader'
  import type { BacktestTaskRecord } from '@/types/quant-analysis'
  import type { ResearchStrategy } from '@/strategies'

  defineProps<{
    selectedStrategy: ResearchStrategy | undefined
    strategyLifecycleLabel: string
    strategyRuntimeLabel: string
    strategyAssetScopeLabel: string
    runModeText: string
    localDataSource: string
    selectedSymbols: string[]
    params: BacktestRequest
    selectedStrategyDataProfileLabel: string
    selectedStrategyProviderReady: boolean
    streamState: {
      active: boolean
      progress: number
      step: string
      message: string
      done: boolean
      error: boolean
    }
    formatStreamStepLabel: (step: string) => string
    normalizeTaskMessage: (msg: string) => string
    currentTask: BacktestTaskRecord | null
    streamTimeline: Array<{ key: string; tone: string; title: string; desc: string }>
    formatTaskStatusLabel: (status: string) => string
    latestTask: BacktestTaskRecord | null
  }>()
</script>

<style scoped lang="scss">
  .glass-subcard {
    padding: 14px 16px;
    background: linear-gradient(135deg, rgb(59 130 246 / 8%), rgb(15 23 42 / 2%));
    border: 1px solid rgb(59 130 246 / 12%);
    border-radius: 16px;
  }

  .run-summary__main {
    display: grid;
    grid-template-columns: repeat(4, minmax(0, 1fr));
    gap: 12px;

    @media (width <= 960px) {
      grid-template-columns: repeat(3, minmax(0, 1fr));
    }

    @media (max-width: ($breakpoint-sm - 1px)) {
      grid-template-columns: repeat(2, minmax(0, 1fr));
    }
  }

  .strategy-alert {
    display: flex;
    gap: 10px;
    align-items: flex-start;
    padding: 12px 14px;
    margin-top: 12px;
    font-size: 12px;
    line-height: 1.65;
    border: 1px solid transparent;
    border-radius: var(--radius-lg);
  }

  .strategy-alert i {
    flex-shrink: 0;
    margin-top: 2px;
    font-size: 16px;
  }

  .strategy-alert--warning {
    color: #9a3412;
    background: rgb(245 158 11 / 10%);
    border-color: rgb(245 158 11 / 20%);
  }

  .strategy-alert--info {
    color: #1d4ed8;
    background: rgb(59 130 246 / 10%);
    border-color: rgb(59 130 246 / 18%);
  }

  .run-stream-status {
    display: flex;
    flex-direction: column;
    gap: 8px;
    margin-top: 14px;
  }

  .run-stream-status__meta {
    display: flex;
    gap: 12px;
    justify-content: space-between;
    font-size: 12px;
    color: var(--art-gray-600);
  }

  .run-stream-rail {
    display: flex;
    flex-wrap: wrap;
    gap: 12px;
    align-items: flex-start;
    margin-top: 12px;

    @media (max-width: ($breakpoint-sm - 1px)) {
      flex-direction: column;
    }
  }

  .run-task-chip {
    display: inline-flex;
    flex-wrap: wrap;
    gap: 10px;
    align-items: center;
    padding: 10px 14px;
    margin-top: 0;
    background: linear-gradient(135deg, rgb(255 255 255 / 86%), rgb(241 245 249 / 92%));
    border: 1px solid rgb(148 163 184 / 24%);
    border-radius: 16px;
    box-shadow: 0 10px 24px rgb(15 23 42 / 8%);
  }

  .run-task-chip__label {
    font-size: 11px;
    font-weight: 700;
    color: var(--art-gray-500);
    text-transform: uppercase;
    letter-spacing: 0.08em;
  }

  .run-task-chip__name {
    font-size: 13px;
    color: var(--art-gray-900);
  }

  .run-task-chip__status,
  .run-task-chip__progress {
    display: inline-flex;
    align-items: center;
    height: 26px;
    padding: 0 10px;
    font-size: 12px;
    font-weight: 600;
    border-radius: 999px;
  }

  .run-task-chip__status {
    color: var(--art-gray-700);
    background: rgb(148 163 184 / 16%);
  }

  .run-task-chip__status.is-success {
    color: #15803d;
    background: rgb(22 163 74 / 14%);
  }

  .run-task-chip__status.is-running,
  .run-task-chip__status.is-queued {
    color: #2563eb;
    background: rgb(59 130 246 / 14%);
  }

  .run-task-chip__status.is-failed,
  .run-task-chip__status.is-cancelled {
    color: var(--art-danger);
    background: rgb(220 38 38 / 14%);
  }

  .run-task-chip__progress {
    color: var(--art-gray-800);
    background: rgb(15 23 42 / 6%);
  }

  .run-task-detail {
    display: flex;
    flex-wrap: wrap;
    gap: 10px;
    margin-top: 10px;
    font-size: 12px;
    color: var(--art-gray-600);
  }

  .run-stream-timeline {
    display: flex;
    flex: 1 1 520px;
    flex-wrap: wrap;
    gap: 10px;
    align-items: stretch;
    min-width: 0; // 防止 flex 子项撑破父容器
  }

  .run-stream-timeline__item {
    display: grid;
    flex: 0 1 auto;
    grid-template-columns: 12px 1fr;
    gap: 10px;
    align-items: center;
    min-height: 48px;
    padding: 10px 12px;
    white-space: nowrap;
    background: rgb(255 255 255 / 55%);
    border: 1px solid rgb(148 163 184 / 16%);
    border-radius: 12px;
  }

  .run-stream-timeline__dot {
    width: 10px;
    height: 10px;
    margin-top: 4px;
    background: #94a3b8;
    border-radius: 999px;
  }

  .run-stream-timeline__body {
    display: flex;
    gap: 8px;
    align-items: center;
  }

  .run-stream-timeline__body strong {
    font-size: 12px;
    color: var(--art-gray-800);
  }

  .run-stream-timeline__body span {
    font-size: 12px;
    color: var(--art-gray-600);
  }

  .run-stream-timeline__item.is-success .run-stream-timeline__dot {
    background: var(--art-success);
  }

  .run-stream-timeline__item.is-danger .run-stream-timeline__dot {
    background: var(--art-danger);
  }

  .run-task-detail .is-error {
    font-weight: 600;
    color: var(--art-danger);
  }

  .summary-item {
    display: flex;
    flex-direction: column;
    gap: 6px;
  }

  .summary-item--wide {
    grid-column: span 2;

    @media (max-width: ($breakpoint-sm - 1px)) {
      grid-column: span 1;
    }
  }

  .summary-label {
    font-size: 11px;
    color: var(--art-gray-500);
    text-transform: uppercase;
    letter-spacing: 0.08em;
  }

  @media (width <= 960px) {
    .run-summary__main {
      grid-template-columns: repeat(3, minmax(0, 1fr));
    }
  }

  @media (max-width: ($breakpoint-sm - 1px)) {
    .run-summary__main {
      grid-template-columns: repeat(2, minmax(0, 1fr));
    }

    .summary-item--wide {
      grid-column: span 1;
    }
  }
</style>
