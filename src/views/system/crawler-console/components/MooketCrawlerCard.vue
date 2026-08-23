<template>
  <div class="glass-card p-4">
    <!-- 标题行 -->
    <div class="flex items-center justify-between mb-3">
      <div class="flex items-center gap-2">
        <span class="text-xl">🐂</span>
        <div>
          <div class="text-sm font-medium text-text-primary">牧集爬虫</div>
          <div class="text-xs text-text-muted">web.mooket.com</div>
        </div>
      </div>
      <span
        class="inline-flex items-center gap-1 text-xs px-2 py-0.5 rounded-full"
        :class="
          status.mooket?.running ? 'bg-primary/15 text-primary' : 'bg-white/8 text-text-muted'
        "
      >
        <span
          v-if="status.mooket?.running"
          class="w-1.5 h-1.5 rounded-full bg-primary animate-pulse"
        />
        {{ status.mooket?.running ? '运行中' : '空闲' }}
      </span>
    </div>

    <!-- KPI 卡片 -->
    <div class="grid grid-cols-3 gap-2 mb-3">
      <div class="bg-bg-panel rounded-lg p-2 text-center">
        <div class="text-base font-bold text-text-primary">{{
          stats.mooket?.total?.toLocaleString() ?? '—'
        }}</div>
        <div class="text-xs text-text-muted">总记录</div>
      </div>
      <div class="bg-bg-panel rounded-lg p-2 text-center">
        <div class="text-base font-bold text-primary">+{{ stats.mooket?.today ?? 0 }}</div>
        <div class="text-xs text-text-muted">今日新增</div>
      </div>
      <div class="bg-bg-panel rounded-lg p-2 text-center">
        <div class="text-xs font-medium text-text-secondary truncate">
          {{ stats.mooket?.last_update ? stats.mooket.last_update.slice(5, 16) : '—' }}
        </div>
        <div class="text-xs text-text-muted">最近更新</div>
      </div>
    </div>

    <!-- 按钮区 -->
    <div class="flex gap-2">
      <!-- 牛肉按钮：可独立启动/停止 -->
      <button
        v-if="status.mooket?.running && mooketRunningCategory === '牛'"
        v-auth="'system:crawler-console:stop'"
        class="flex-1 py-2 rounded-lg text-xs font-medium transition-all bg-danger/15 text-danger border border-danger/30 hover:bg-danger/25"
        :disabled="mooketStopping && mooketRunningCategory !== '牛'"
        @click="$emit('stop', 'mooket')"
      >
        <span v-if="mooketStopping && mooketRunningCategory === '牛'">⏳ 停止中...</span>
        <span v-else>⏹ 停止</span>
      </button>
      <button
        v-else
        v-auth="'system:crawler-console:start'"
        class="flex-1 py-2 rounded-lg text-xs font-medium transition-all bg-primary/15 text-primary border border-primary/30 hover:bg-primary/25"
        @click="$emit('start', 'mooket', '牛')"
      >
        🐂 爬取牛肉
      </button>
      <!-- 猪肉按钮：可独立启动/停止 -->
      <button
        v-if="status.mooket?.running && mooketRunningCategory === '猪'"
        v-auth="'system:crawler-console:stop'"
        class="flex-1 py-2 rounded-lg text-xs font-medium transition-all bg-danger/15 text-danger border border-danger/30 hover:bg-danger/25"
        :disabled="mooketStopping && mooketRunningCategory !== '猪'"
        @click="$emit('stop', 'mooket')"
      >
        <span v-if="mooketStopping && mooketRunningCategory === '猪'">⏳ 停止中...</span>
        <span v-else>⏹ 停止</span>
      </button>
      <button
        v-else
        v-auth="'system:crawler-console:start'"
        class="flex-1 py-2 rounded-lg text-xs font-medium transition-all bg-primary/15 text-primary border border-primary/30 hover:bg-primary/25"
        @click="$emit('start', 'mooket', '猪')"
      >
        🐖 爬取猪肉
      </button>
      <button
        v-if="status.mooket_macro?.running"
        v-auth="'system:crawler-console:sync'"
        class="flex-1 py-2 rounded-lg text-xs font-medium transition-all bg-danger/15 text-danger border border-danger/30 hover:bg-danger/25"
        :disabled="status.mooket?.running"
        @click="$emit('toggleMacro')"
      >
        ⏹ 停止宏观
      </button>
      <button
        v-else
        v-auth="'system:crawler-console:sync'"
        class="flex-1 py-2 rounded-lg text-xs font-medium transition-all bg-primary/15 text-primary border border-primary/30 hover:bg-primary/25"
        :disabled="status.mooket?.running"
        @click="$emit('toggleMacro')"
      >
        🌐 爬取宏观
      </button>
      <button
        v-auth="'system:crawler-console:auth'"
        class="px-3 py-2 rounded-lg text-xs text-warning border border-warning/30 hover:border-warning/50 transition-all"
        @click="$emit('openLoginDialog')"
      >
        🔐
      </button>
      <button
        class="px-3 py-2 rounded-lg text-xs text-text-muted border border-[var(--art-gray-600)]/30 hover:border-[var(--art-gray-600)]/50 hover:text-[var(--art-gray-600)] transition-all"
        @click="$emit('openConfig', 'mooket')"
      >
        ⚙
      </button>
    </div>

    <!-- 牧集认证状态行 -->
    <div class="flex items-center justify-between mt-2 px-0.5">
      <div class="flex items-center gap-1.5">
        <span
          class="inline-block w-1.5 h-1.5 rounded-full"
          :class="mooketAuthStatus.has_auth ? 'bg-success' : 'bg-warning'"
        />
        <span class="text-xs" :class="mooketAuthStatus.has_auth ? 'text-success' : 'text-warning'">
          {{ mooketAuthStatus.has_auth ? '已登录' : '未登录' }}
        </span>
        <span
          v-if="mooketAuthStatus.has_auth && mooketAuthStatus.captured_at"
          class="text-xs text-text-muted"
        >
          · {{ mooketAuthStatus.captured_at.slice(0, 16).replace('T', ' ') }}
        </span>
      </div>
      <button
        v-if="mooketAuthStatus.has_auth"
        v-auth="'system:crawler-console:auth'"
        class="text-xs text-danger/70 hover:text-danger transition-colors"
        :disabled="clearingMooketAuth"
        @click="$emit('clearAuth')"
      >
        {{ clearingMooketAuth ? '清除中...' : '清除认证' }}
      </button>
    </div>

    <!-- 日志区 -->
    <div
      v-if="
        status.mooket?.running ||
        status.mooket_macro?.running ||
        logs.mooket.length > 0 ||
        logs.mooket_macro.length > 0
      "
      class="mt-3"
    >
      <div class="flex items-center justify-between mb-1">
        <span class="text-xs text-text-muted">最近日志</span>
        <span class="text-xs text-text-muted">
          {{ (status.mooket_macro?.running ? logs.mooket_macro : logs.mooket).length }} 条
        </span>
      </div>
      <div
        ref="mkLogBoxRef"
        class="bg-bg-panel rounded-lg p-2 max-h-48 overflow-y-auto space-y-0.5"
      >
        <template
          v-if="(status.mooket_macro?.running ? logs.mooket_macro : logs.mooket).length > 0"
        >
          <div
            v-for="(line, i) in (status.mooket_macro?.running
              ? logs.mooket_macro
              : logs.mooket
            ).slice(-50)"
            :key="i"
            class="text-xs text-text-secondary font-mono leading-relaxed"
          >
            {{ line }}
          </div>
        </template>
        <div v-else class="text-xs text-text-muted leading-relaxed">
          {{
            status.mooket?.running || status.mooket_macro?.running
              ? '正在等待日志输出…'
              : '暂无日志'
          }}
        </div>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
  // 审计#9批次2: 类型错误已修复
  import { ref, watch, nextTick } from 'vue'
  import type {
    CrawlerStatus,
    CrawlerStats,
    MooketAuthStatus,
    CrawlerName
  } from '@/api/system/crawler-manage'

  interface Props {
    status: Record<string, CrawlerStatus>
    stats: Record<string, CrawlerStats>
    logs: Record<string, string[]>
    mooketRunningCategory: string
    mooketStopping: boolean
    mooketAuthStatus: MooketAuthStatus
    clearingMooketAuth: boolean
  }

  const props = defineProps<Props>()

  const _emit = defineEmits<{
    (e: 'start', name: CrawlerName, category?: string): void
    (e: 'stop', name: CrawlerName): void
    (e: 'toggleMacro'): void
    (e: 'openLoginDialog'): void
    (e: 'openConfig', name: string): void
    (e: 'clearAuth'): void
  }>()

  // 日志自动滚动（同时监听 mooket 和 mooket_macro 日志变化）
  const mkLogBoxRef = ref<HTMLElement | null>(null)

  watch(
    () => [props.logs.mooket.length, props.logs.mooket_macro.length],
    () =>
      nextTick(() => {
        if (mkLogBoxRef.value) {
          mkLogBoxRef.value.scrollTop = mkLogBoxRef.value.scrollHeight
        }
      })
  )
</script>

<style scoped>
  /* 日志区样式复用父组件的 glass-card 风格 */
</style>
