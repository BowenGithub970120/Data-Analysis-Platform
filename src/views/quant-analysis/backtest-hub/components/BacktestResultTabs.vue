<template>
  <div
    class="glass-card bh-results-tabs"
    role="tablist"
    aria-label="结果分析标签"
    @keydown="onTabKeydown"
  >
    <button
      v-for="tab in tabs"
      :id="tabDomId(tab.key)"
      :key="tab.key"
      type="button"
      class="bh-results-tab"
      :class="{ 'is-active': activeTab === tab.key, 'is-disabled': tab.disabled }"
      role="tab"
      :aria-selected="activeTab === tab.key"
      :aria-disabled="tab.disabled"
      :aria-controls="panelDomId(tab.key)"
      :tabindex="activeTab === tab.key ? 0 : -1"
      @click="selectTab(tab)"
    >
      <i :class="tab.icon"></i>
      <span>{{ tab.label }}</span>
      <em v-if="tab.count !== undefined">{{ tab.count }}</em>
    </button>
  </div>
</template>

<script setup lang="ts">
  import { nextTick } from 'vue'

  export interface ResultTab {
    key: 'overview' | 'evaluation' | 'risk' | 'advanced'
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

  const emit = defineEmits<{
    'update:activeTab': [value: string]
  }>()

  const tabDomId = (key: string) => `bh-result-tab-${key}`
  const panelDomId = (key: string) => `bh-result-panel-${key}`

  const selectTab = (tab: ResultTab) => {
    if (tab.disabled) return
    emit('update:activeTab', tab.key)
  }

  const focusTab = (key: string) => {
    void nextTick(() => document.getElementById(tabDomId(key))?.focus())
  }

  const onTabKeydown = (e: KeyboardEvent) => {
    const enabled = props.tabs.filter((tab) => !tab.disabled)
    if (!enabled.length) return
    const currentIndex = enabled.findIndex((tab) => tab.key === props.activeTab)
    let nextIndex = currentIndex
    switch (e.key) {
      case 'ArrowRight':
        nextIndex = currentIndex < 0 ? 0 : (currentIndex + 1) % enabled.length
        break
      case 'ArrowLeft':
        nextIndex = currentIndex <= 0 ? enabled.length - 1 : currentIndex - 1
        break
      case 'Home':
        nextIndex = 0
        break
      case 'End':
        nextIndex = enabled.length - 1
        break
      default:
        return
    }
    e.preventDefault()
    const target = enabled[nextIndex]
    if (!target) return
    emit('update:activeTab', target.key)
    focusTab(target.key)
  }
</script>

<style scoped>
  /* 样式由全局 result-tabs.scss 提供 */
</style>
