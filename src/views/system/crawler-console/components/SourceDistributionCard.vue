<template>
  <div class="glass-card p-4 flex-1 min-h-0">
    <div class="flex items-center justify-between mb-3">
      <div class="flex items-center gap-2">
        <span class="text-xl">📊</span>
        <div>
          <div class="text-sm font-medium text-text-primary">来源数据分布</div>
          <div class="text-xs text-text-muted">{{ sources.length }} 个来源的数据占比</div>
        </div>
      </div>
      <span
        class="inline-flex items-center gap-1 text-xs px-2 py-0.5 rounded-full bg-white/8 text-text-muted"
      >
        实时统计
      </span>
    </div>

    <div v-if="sources.length === 0" class="empty-shell text-text-muted h-full min-h-[200px]">
      <span class="text-4xl mb-3">📊</span>
      <span class="text-sm">暂无数据，请先触发爬取</span>
    </div>
    <div v-else class="source-list overflow-y-auto pr-1 max-h-[810px]">
      <div v-for="(item, index) in sortedSources" :key="item.name" class="source-item">
        <div class="flex items-center justify-between mb-1">
          <div class="flex items-center gap-2 min-w-0">
            <span
              class="w-2 h-2 rounded-full shrink-0"
              :class="SPIDER_COLORS[index % SPIDER_COLORS.length]"
            ></span>
            <span class="text-sm text-text-secondary truncate">{{ item.name }}</span>
          </div>
          <span class="text-sm font-medium text-text-primary">{{ item.count }}</span>
        </div>
        <div class="h-1.5 bg-bg-panel rounded-full overflow-hidden">
          <div
            class="h-full rounded-full transition-all duration-700"
            :class="SPIDER_COLORS[index % SPIDER_COLORS.length]"
            :style="{ width: `${(item.count / maxCount) * 100}%` }"
          ></div>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
  import { computed } from 'vue'
  import { SPIDER_COLORS } from '@/utils/crawler-registry'

  export interface SourceStatItem {
    name: string
    count: number
  }

  const props = defineProps<{
    sources: SourceStatItem[]
  }>()

  const sortedSources = computed(() => [...props.sources].sort((a, b) => b.count - a.count))

  const maxCount = computed(() => Math.max(...props.sources.map((s) => s.count), 1))
</script>

<style scoped lang="scss">
  .empty-shell {
    display: flex;
    flex-direction: column;
    align-items: center;
    justify-content: center;
  }

  .source-list {
    @apply space-y-3;
  }

  .source-item {
    @apply pb-2 border-b border-white/5 last:border-0;
  }
</style>
