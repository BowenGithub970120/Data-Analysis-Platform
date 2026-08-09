<template>
  <div class="glass-card bh-results-tabs" role="tablist" aria-label="结果分析标签">
    <button
      v-for="tab in tabs"
      :key="tab.key"
      type="button"
      class="bh-results-tab"
      :class="{ 'is-active': activeTab === tab.key, 'is-disabled': tab.disabled }"
      role="tab"
      :aria-selected="activeTab === tab.key"
      :aria-disabled="tab.disabled"
      :tabindex="activeTab === tab.key ? 0 : -1"
      :disabled="tab.disabled"
      @click="$emit('update:activeTab', tab.key)"
    >
      <i :class="tab.icon"></i>
      <span>{{ tab.label }}</span>
      <em v-if="tab.count !== undefined">{{ tab.count }}</em>
    </button>
  </div>
</template>

<script setup lang="ts">
  export interface ResultTab {
    key: 'overview' | 'evaluation' | 'risk' | 'trade' | 'optimization' | 'comparison' | 'forward'
    label: string
    icon: string
    disabled?: boolean
    count?: number | undefined
  }

  export interface BacktestResultTabsProps {
    activeTab: string
    tabs: ResultTab[]
  }

  const props = defineProps<BacktestResultTabsProps>()

  defineEmits<{
    'update:activeTab': [value: string]
  }>()
</script>

<style scoped>
  /* 样式可以从父组件继承或在这里定义 */
</style>
