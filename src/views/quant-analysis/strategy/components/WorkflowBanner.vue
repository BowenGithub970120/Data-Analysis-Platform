<template>
  <div class="sr-banner glass-card">
    <!-- 左：标题区 -->
    <div class="sr-banner__copy">
      <p class="sr-banner__eyebrow"><strong>Strategy Research Center</strong></p>
      <h1 class="sr-banner__title"><strong>策略研究</strong></h1>
      <p class="sr-banner__desc"> 编写、管理和迭代你的量化策略，研究完成后一键发送回测工作台。 </p>
    </div>

    <!-- 中：统计徽章 -->
    <div class="sr-banner__stats">
      <div class="sr-banner__stat">
        <span class="sr-banner__stat-val">{{ mineStrategyTotal }}</span>
        <span class="sr-banner__stat-lbl">我的策略</span>
      </div>
      <div class="sr-banner__stat-divider"></div>
      <div class="sr-banner__stat">
        <span class="sr-banner__stat-val">{{ engineLibraryTotal }}</span>
        <span class="sr-banner__stat-lbl">引擎模板</span>
      </div>
      <div class="sr-banner__stat-divider"></div>
      <div class="sr-banner__stat">
        <span
          class="sr-banner__stat-val"
          :class="
            selectedStrategy?.latestEvaluation === 'pass'
              ? 'is-up'
              : selectedStrategy?.latestEvaluation === 'fail'
                ? 'is-down'
                : ''
          "
        >
          {{
            selectedStrategy?.latestEvaluation === 'pass'
              ? '通过'
              : selectedStrategy?.latestEvaluation === 'fail'
                ? '未通过'
                : '—'
          }}
        </span>
        <span class="sr-banner__stat-lbl">最近评估</span>
      </div>
      <div v-if="selectedStrategyScore !== '待评估'" class="sr-banner__stat-divider"></div>
      <div v-if="selectedStrategyScore !== '待评估'" class="sr-banner__stat">
        <span class="sr-banner__stat-val">{{ selectedStrategyScore }}</span>
        <span class="sr-banner__stat-lbl">回测评分</span>
      </div>
    </div>

    <!-- 右：操作区 -->
    <div class="sr-banner__actions">
      <button class="sr-banner-btn" title="策略库" @click="emit('open-library-drawer')">
        <i class="ri-booklet-line"></i>
        <span>策略库</span>
      </button>
      <button
        class="sr-banner-btn sr-banner-btn--primary"
        :disabled="!draft?.id"
        title="去回测"
        @click="emit('go-to-research-backtest')"
      >
        <i class="ri-arrow-right-line"></i>
        <span>去回测</span>
      </button>
      <div class="sr-banner__shortcuts">
        <kbd>Ctrl</kbd>+<kbd>S</kbd> 保存 &nbsp;<kbd>Ctrl</kbd>+<kbd>N</kbd> 新建
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
  import type { ResearchStrategy } from '@/strategies'

  const props = defineProps<{
    draft?: ResearchStrategy
    selectedStrategy?: ResearchStrategy | null
    selectedStrategyScore?: string
    selectedStrategyConclusion?: string
    selectedStrategyReason?: string
    mineStrategyTotal?: number
    engineLibraryTotal?: number
    libraryTotal?: number
  }>()

  const emit = defineEmits<{
    'go-to-research-backtest': []
    'open-library-drawer': []
  }>()
</script>

<style lang="scss" scoped>
  .sr-banner {
    display: flex;
    align-items: center;
    gap: 24px;
    padding: 16px 20px;
  }

  .sr-banner__copy {
    flex: 0 0 auto;
  }

  .sr-banner__eyebrow {
    font-size: 11px;
    font-weight: 700;
    text-transform: uppercase;
    letter-spacing: 0.1em;
    color: var(--quant-text-subtle, var(--art-gray-600));
    margin: 0 0 4px 0;
  }

  .sr-banner__title {
    font-size: 22px;
    font-weight: 700;
    margin: 0 0 4px 0;
    color: var(--quant-text-main, var(--art-gray-900));
  }

  .sr-banner__desc {
    font-size: 12px;
    color: var(--quant-text-muted, var(--art-gray-700));
    margin: 0;
    max-width: 300px;
  }

  .sr-banner__stats {
    display: flex;
    align-items: center;
    gap: 16px;
    flex: 1;
    justify-content: center;
  }

  .sr-banner__stat {
    display: flex;
    flex-direction: column;
    align-items: center;
    gap: 2px;
  }

  .sr-banner__stat-val {
    font-size: 20px;
    font-weight: 700;
    color: var(--quant-text-main, var(--art-gray-900));

    &.is-up {
      color: var(--el-color-danger, var(--art-error));
    }
    &.is-down {
      color: var(--el-color-success, var(--art-success));
    }
  }

  .sr-banner__stat-lbl {
    font-size: 11px;
    color: var(--quant-text-subtle, var(--art-gray-600));
  }

  .sr-banner__stat-divider {
    width: 1px;
    height: 28px;
    background: var(--quant-border-soft);
    opacity: 0.5;
  }

  .sr-banner__actions {
    display: flex;
    align-items: center;
    gap: 10px;
    flex: 0 0 auto;
  }

  .sr-banner-btn {
    display: inline-flex;
    align-items: center;
    gap: 6px;
    padding: 8px 14px;
    border: 1px solid var(--quant-border-soft);
    border-radius: 8px;
    background: var(--quant-surface-3);
    color: var(--quant-text-main, var(--art-gray-800));
    font-size: 13px;
    font-weight: 500;
    cursor: pointer;
    transition: all 0.2s;

    i {
      font-size: 16px;
    }

    &:hover {
      background: var(--quant-surface-4);
      border-color: var(--quant-accent);
      color: var(--quant-accent);
    }

    &--primary {
      background: rgba(var(--quant-accent-rgb), 0.12);
      border-color: rgba(var(--quant-accent-rgb), 0.35);
      color: var(--quant-accent);

      &:hover:not(:disabled) {
        background: rgba(var(--quant-accent-rgb), 0.22);
      }

      &:disabled {
        opacity: 0.4;
        cursor: not-allowed;
      }
    }
  }

  .sr-banner__shortcuts {
    font-size: 11px;
    color: var(--quant-text-subtle, var(--art-gray-600));
    white-space: nowrap;

    kbd {
      display: inline-block;
      padding: 1px 4px;
      border: 1px solid currentColor;
      border-radius: 3px;
      font-size: 10px;
    }
  }
</style>
