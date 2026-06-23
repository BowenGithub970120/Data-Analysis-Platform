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
    border: 1px solid rgba(59, 130, 246, 0.12);
    background: linear-gradient(135deg, rgba(59, 130, 246, 0.08), rgba(15, 23, 42, 0.02));
    border-radius: 16px;
    padding: 14px 16px;
  }

  .run-summary__main {
    display: grid;
    grid-template-columns: repeat(4, minmax(0, 1fr));
    gap: 12px;

    @media (max-width: 960px) {
      grid-template-columns: repeat(3, minmax(0, 1fr));
    }

    @media (max-width: ($breakpoint-sm - 1px)) {
      grid-template-columns: repeat(2, minmax(0, 1fr));
    }
  }

  .strategy-alert {
    margin-top: 12px;
    display: flex;
    align-items: flex-start;
    gap: 10px;
    padding: 12px 14px;
    border-radius: 14px;
    font-size: 12px;
    line-height: 1.65;
    border: 1px solid transparent;
  }

  .strategy-alert i {
    margin-top: 2px;
    font-size: 16px;
    flex-shrink: 0;
  }

  .strategy-alert--warning {
    background: rgba(245, 158, 11, 0.1);
    border-color: rgba(245, 158, 11, 0.2);
    color: #9a3412;
  }

  .strategy-alert--info {
    background: rgba(59, 130, 246, 0.1);
    border-color: rgba(59, 130, 246, 0.18);
    color: #1d4ed8;
  }

  .run-stream-status {
    margin-top: 14px;
    display: flex;
    flex-direction: column;
    gap: 8px;
  }

  .run-stream-status__meta {
    display: flex;
    justify-content: space-between;
    gap: 12px;
    font-size: 12px;
    color: var(--art-gray-600);
  }

  .run-stream-rail {
    margin-top: 12px;
    display: flex;
    align-items: flex-start;
    gap: 12px;
    flex-wrap: wrap;

    @media (max-width: ($breakpoint-sm - 1px)) {
      flex-direction: column;
    }
  }

  .run-task-chip {
    margin-top: 0;
    display: inline-flex;
    align-items: center;
    gap: 10px;
    flex-wrap: wrap;
    padding: 10px 14px;
    border-radius: 16px;
    border: 1px solid rgba(148, 163, 184, 0.24);
    background: linear-gradient(135deg, rgba(255, 255, 255, 0.86), rgba(241, 245, 249, 0.92));
    box-shadow: 0 10px 24px rgba(15, 23, 42, 0.08);
  }

  .run-task-chip__label {
    font-size: 11px;
    font-weight: 700;
    letter-spacing: 0.08em;
    text-transform: uppercase;
    color: var(--art-gray-500);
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
    border-radius: 999px;
    font-size: 12px;
    font-weight: 600;
  }

  .run-task-chip__status {
    background: rgba(148, 163, 184, 0.16);
    color: var(--art-gray-700);
  }

  .run-task-chip__status.is-success {
    background: rgba(22, 163, 74, 0.14);
    color: #15803d;
  }

  .run-task-chip__status.is-running,
  .run-task-chip__status.is-queued {
    background: rgba(59, 130, 246, 0.14);
    color: #2563eb;
  }

  .run-task-chip__status.is-failed,
  .run-task-chip__status.is-cancelled {
    background: rgba(220, 38, 38, 0.14);
    color: #dc2626;
  }

  .run-task-chip__progress {
    background: rgba(15, 23, 42, 0.06);
    color: var(--art-gray-800);
  }

  .run-task-detail {
    margin-top: 10px;
    display: flex;
    flex-wrap: wrap;
    gap: 10px;
    font-size: 12px;
    color: var(--art-gray-600);
  }

  .run-stream-timeline {
    display: flex;
    gap: 10px;
    flex-wrap: wrap;
    align-items: stretch;
    flex: 1 1 520px;
    min-width: 0; // 防止 flex 子项撑破父容器
  }

  .run-stream-timeline__item {
    display: grid;
    grid-template-columns: 12px 1fr;
    gap: 10px;
    align-items: center;
    min-height: 48px;
    padding: 10px 12px;
    border-radius: 12px;
    background: rgba(255, 255, 255, 0.55);
    border: 1px solid rgba(148, 163, 184, 0.16);
    flex: 0 1 auto;
    white-space: nowrap;
  }

  .run-stream-timeline__dot {
    width: 10px;
    height: 10px;
    border-radius: 999px;
    margin-top: 4px;
    background: #94a3b8;
  }

  .run-stream-timeline__body {
    display: flex;
    align-items: center;
    gap: 8px;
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
    background: #16a34a;
  }

  .run-stream-timeline__item.is-danger .run-stream-timeline__dot {
    background: #dc2626;
  }

  .run-task-detail .is-error {
    color: #dc2626;
    font-weight: 600;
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

  @media (max-width: 960px) {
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
