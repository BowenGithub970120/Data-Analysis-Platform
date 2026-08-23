<template>
  <div class="bh-overview glass-card">
    <div class="bh-overview__copy">
      <p class="bh-overview__eyebrow"><strong>Backtest Command Center</strong></p>
      <h1 class="bh-overview__title"><strong>策略回测</strong></h1>
      <p class="bh-overview__desc">
        直接引用「策略研究」中的策略，集中完成单次回测、批量回测、评价分析和风险分析。
      </p>
    </div>
    <div class="bh-overview__actions">
      <el-badge :value="historyCount" :hidden="historyCount === 0">
        <button class="bh-history-btn" title="回测历史" @click="$emit('show-history')">
          <i class="ri-history-line"></i>
        </button>
      </el-badge>
      <div class="bh-overview__shortcuts">
        <kbd>Ctrl</kbd>+<kbd>K</kbd> 打开历史 <kbd>Ctrl</kbd>+<kbd>R</kbd> 重新回测
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
  export interface BacktestOverviewProps {
    historyCount: number
  }

  const _props = defineProps<BacktestOverviewProps>()

  defineEmits<{
    'show-history': []
  }>()
</script>
