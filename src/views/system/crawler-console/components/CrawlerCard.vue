<template>
  <div class="glass-card p-4">
    <div class="flex items-center justify-between mb-3">
      <div class="flex items-center gap-2">
        <span class="text-xl">{{ emoji }}</span>
        <div>
          <div class="text-sm font-medium text-text-primary">{{ label }}</div>
          <div class="text-xs text-text-muted">{{ subtitle }}</div>
        </div>
      </div>
      <span
        class="inline-flex items-center gap-1 text-xs px-2 py-0.5 rounded-full"
        :class="status?.running ? 'bg-primary/15 text-primary' : 'bg-white/8 text-text-muted'"
      >
        <span v-if="status?.running" class="w-1.5 h-1.5 rounded-full bg-primary animate-pulse" />
        {{ status?.running ? '运行中' : '空闲' }}
      </span>
    </div>

    <div class="grid grid-cols-3 gap-2 mb-3">
      <div class="bg-bg-panel rounded-lg p-2 text-center">
        <div class="text-base font-bold text-text-primary">{{
          (stats?.total ?? 0).toLocaleString()
        }}</div>
        <div class="text-xs text-text-muted">总记录</div>
      </div>
      <div class="bg-bg-panel rounded-lg p-2 text-center">
        <div class="text-base font-bold text-primary">+{{ stats?.today ?? 0 }}</div>
        <div class="text-xs text-text-muted">今日新增</div>
      </div>
      <div class="bg-bg-panel rounded-lg p-2 text-center">
        <div class="text-xs font-medium text-text-secondary truncate">
          {{ stats?.last_update ? stats.last_update.slice(5, 16) : '—' }}
        </div>
        <div class="text-xs text-text-muted">最近更新</div>
      </div>
    </div>

    <div class="flex gap-2">
      <button
        v-if="status?.running"
        v-auth="'system:crawler-console:stop'"
        class="flex-1 py-2 rounded-lg text-xs font-medium transition-all bg-danger/15 text-danger border border-danger/30 hover:bg-danger/25"
        @click="handleToggle"
      >
        ⏹ 停止
      </button>
      <button
        v-else
        v-auth="'system:crawler-console:start'"
        class="flex-1 py-2 rounded-lg text-xs font-medium transition-all bg-primary/15 text-primary border border-primary/30 hover:bg-primary/25"
        @click="handleToggle"
      >
        ▶ 立即爬取
      </button>
      <button
        class="px-3 py-2 rounded-lg text-xs text-text-muted border border-[var(--art-gray-600)]/30 hover:border-[var(--art-gray-600)]/50 hover:text-[var(--art-gray-600)] transition-all"
        @click="$emit('openConfig', name)"
      >
        ⚙
      </button>
    </div>

    <div v-if="logs.length > 0" class="mt-3">
      <div class="flex items-center justify-between mb-1">
        <span class="text-xs text-text-muted">最近日志</span>
        <span class="text-xs text-text-muted">{{ logs.length }} 条</span>
      </div>
      <div ref="logBoxRef" class="bg-bg-panel rounded-lg p-2 max-h-48 overflow-y-auto space-y-0.5">
        <div
          v-for="(line, i) in logs.slice(-50)"
          :key="i"
          class="text-xs text-text-secondary font-mono leading-relaxed"
        >
          {{ line }}
        </div>
      </div>
    </div>

    <!-- 牧集额外：产品分类选择 -->
    <div v-if="name === 'mooket' && status?.running !== true" class="mt-3 flex flex-col gap-2">
      <div class="text-xs text-text-muted">选择爬取分类：</div>
      <div class="flex gap-2">
        <button
          v-for="cat in ['牛', '猪', '全部分类']"
          :key="cat"
          class="px-3 py-1.5 rounded-lg text-xs border transition-all"
          :class="
            mooketRunningCategory === cat
              ? 'bg-primary/15 text-primary border-primary/30'
              : 'text-text-muted border-white/15 hover:border-white/30'
          "
          @click="$emit('mooketCategoryChange', cat)"
        >
          {{ cat }}
        </button>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
  import { ref, watch, nextTick, type PropType } from 'vue'

  const props = defineProps({
    name: { type: String as PropType<string>, required: true },
    emoji: { type: String, default: '📰' },
    label: { type: String, required: true },
    subtitle: { type: String, default: '' },
    // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
    status: { type: Object as PropType<Record<string, any>>, default: () => ({}) },
    // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
    stats: { type: Object as PropType<Record<string, any>>, default: () => ({}) },
    logs: { type: Array as PropType<string[]>, default: () => [] },
    mooketRunningCategory: { type: String, default: '牛' }
  })

  const emit = defineEmits<{
    (e: 'start', category?: string): void
    (e: 'stop'): void
    (e: 'openConfig', name: string): void
    (e: 'mooketCategoryChange', category: string): void
  }>()

  const logBoxRef = ref<HTMLElement | null>(null)

  function handleToggle() {
    if (props.status?.running) {
      emit('stop')
    } else {
      if (props.name === 'mooket') {
        emit('start', props.mooketRunningCategory)
      } else {
        emit('start')
      }
    }
  }

  // 日志更新时自动滚动到底部
  watch(
    () => props.logs.length,
    async () => {
      await nextTick()
      if (logBoxRef.value) {
        logBoxRef.value.scrollTop = logBoxRef.value.scrollHeight
      }
    }
  )
</script>
