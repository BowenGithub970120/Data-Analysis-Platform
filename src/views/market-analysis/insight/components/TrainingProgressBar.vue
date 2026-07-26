<script setup lang="ts">
  /**
   * TrainingProgressBar — 训练进度条（分国预测）
   *
   * 展示9国预测的实时进度：完成数/总数、当前国家、已完成国家列表。
   * 仅在训练进行中（store.trainingActive && store.countryProgress）时渲染。
   */
  import { computed } from 'vue'
  import { useMarketInsightStore } from '@/store/modules/market-insight/main'

  const store = useMarketInsightStore()

  const COUNTRY_LABELS: Record<string, string> = {
    brazil: '巴西',
    argentina: '阿根廷',
    uruguay: '乌拉圭',
    australia: '澳大利亚',
    new_zealand: '新西兰',
    usa: '美国',
    other_countries: '其他国家'
  }

  const totalCountries = 7

  const progress = computed(() => {
    const cp = store.countryProgress
    if (!cp) return null
    return {
      finished: cp.finished,
      total: cp.total || totalCountries,
      current: COUNTRY_LABELS[cp.current] || cp.current,
      currentKey: cp.current,
      pct: Math.round((cp.finished / (cp.total || totalCountries)) * 100)
    }
  })

  const isTraining = computed(() => store.trainingActive && progress.value !== null)
</script>

<template>
  <Transition name="el-zoom-in-top">
    <div v-if="isTraining && progress" class="training-progress-bar">
      <div class="progress-header">
        <span class="progress-title">分国预测进度</span>
        <span class="progress-count">{{ progress.finished }} / {{ progress.total }}</span>
      </div>

      <el-progress
        :percentage="progress.pct"
        :stroke-width="8"
        :show-text="false"
        color="#14b8ff"
      />

      <div class="progress-detail">
        <span v-if="progress.current" class="current-country">
          正在预测：<strong>{{ progress.current }}</strong>
        </span>
        <span v-else class="current-country">准备中…</span>
      </div>
    </div>
  </Transition>
</template>

<style scoped>
  .training-progress-bar {
    padding: 12px 16px;
    margin: 12px 0;
    background: var(--el-color-primary-light-9);
    border: 1px solid var(--el-color-primary-light-5);
    border-radius: 8px;

    html.dark & {
      background: rgb(59 130 246 / 12%);
      border-color: rgb(59 130 246 / 25%);
    }
  }

  .progress-header {
    display: flex;
    align-items: center;
    justify-content: space-between;
    margin-bottom: 8px;
  }

  .progress-title {
    font-size: 13px;
    font-weight: 500;
    color: var(--el-color-primary-dark-2);

    html.dark & {
      color: var(--el-color-primary-light-3);
    }
  }

  .progress-count {
    font-size: 12px;
    font-variant-numeric: tabular-nums;
    color: var(--el-color-primary);

    html.dark & {
      color: var(--el-color-primary-light-3);
    }
  }

  .progress-detail {
    margin-top: 6px;
  }

  .current-country {
    font-size: 12px;
    color: #64748b;
  }

  .current-country strong {
    font-weight: 600;
    color: #0369a1;
  }
</style>
