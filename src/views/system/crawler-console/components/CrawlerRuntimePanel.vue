<template>
  <div class="crawler-runtime-panel rounded-[22px] p-4 md:p-5 space-y-4">
    <div class="flex items-start justify-between gap-3">
      <div class="min-w-0">
        <div class="text-[11px] uppercase tracking-[0.22em] text-primary/70 mb-1.5"
          >Crawler Runtime</div
        >
        <div class="text-sm font-semibold" :class="progressToneClass">
          {{ progressHeadline }}
        </div>
        <div class="text-[11px] text-text-muted mt-1 truncate">
          {{ progressDescription }}
        </div>
      </div>
      <div class="runtime-badge" :class="progressStageClass">
        <span class="runtime-badge__dot" :class="progressDotClass"></span>
        <span>{{ progressMicroStatus }}</span>
      </div>
    </div>

    <div class="runtime-progress-shell">
      <div class="flex items-center justify-between text-[11px] text-text-muted mb-2">
        <span>总体进度</span>
        <span class="text-text-primary font-semibold">{{ progressSummary }}</span>
      </div>
      <div class="runtime-progress-track">
        <div
          class="runtime-progress-fill"
          :class="progressBarClass"
          :style="{ width: `${progressBarWidth}%` }"
        ></div>
      </div>
    </div>

    <div class="runtime-kpi-grid">
      <div class="runtime-kpi-card runtime-kpi-card--focus">
        <div class="runtime-kpi-label">当前焦点</div>
        <div class="runtime-kpi-value truncate">{{ activeSpiderLabel }}</div>
        <div class="runtime-kpi-sub">{{
          progressStage === 'running' ? '正在执行的数据源' : '等待切换'
        }}</div>
      </div>
      <div class="runtime-kpi-card">
        <div class="runtime-kpi-label">执行概况</div>
        <div class="runtime-kpi-value"
          >{{ runningSpiderCount }} / {{ completedSpiderCount }}</div
        >
        <div class="runtime-kpi-sub">运行中 / 已完成</div>
      </div>
      <div class="runtime-kpi-card">
        <div class="runtime-kpi-label">初始化等待</div>
        <div class="runtime-kpi-value">{{ initializationLabel }}</div>
        <div class="runtime-kpi-sub">任务装载耗时</div>
      </div>
    </div>

    <div class="runtime-focus-card">
      <div class="runtime-focus-card__header">
        <div class="flex items-center gap-2 min-w-0">
          <span class="runtime-focus-card__pulse" :class="progressDotClass"></span>
          <div class="min-w-0">
            <div class="text-[11px] uppercase tracking-[0.18em] text-text-muted"
              >实时摘要</div
            >
            <div class="text-sm text-text-primary font-semibold truncate">{{
              progressDescription
            }}</div>
          </div>
        </div>
        <span class="text-[11px] text-text-muted shrink-0">{{ progressMicroStatus }}</span>
      </div>
      <div class="runtime-stat-grid">
        <div class="runtime-stat-card runtime-stat-card--success">
          <div class="runtime-stat-label">成功</div>
          <div class="runtime-stat-value">{{ completedSpiderCount }}</div>
        </div>
        <div class="runtime-stat-card runtime-stat-card--danger">
          <div class="runtime-stat-label">失败</div>
          <div class="runtime-stat-value">{{ failedSpiderCount }}</div>
        </div>
        <div class="runtime-stat-card runtime-stat-card--neutral">
          <div class="runtime-stat-label">等待</div>
          <div class="runtime-stat-value">{{ pendingSpiderCount }}</div>
        </div>
      </div>
    </div>

    <div v-if="visibleSpiderProgressList.length > 0" ref="detailProgressRef" class="pt-1">
      <button
        class="w-full flex items-center justify-between py-1.5 text-left"
        @click="emit('update:showDetailProgress', !showDetailProgress)"
      >
        <div>
          <div class="text-xs text-text-muted">数据源执行明细</div>
          <div class="text-sm text-text-primary font-medium">
            {{ progressSummary }}
          </div>
        </div>
        <span class="text-xs text-primary">
          {{ showDetailProgress ? '收起明细' : '展开明细' }}
        </span>
      </button>

      <div v-if="showDetailProgress" class="space-y-3 pt-1">
        <div v-for="item in visibleSpiderProgressList" :key="item.key" class="source-item">
          <div class="flex items-center justify-between mb-1 gap-3">
            <div class="flex items-center gap-2 min-w-0 flex-1">
              <span class="w-2 h-2 rounded-full shrink-0" :class="item.dotClass"></span>
              <span class="text-sm text-text-secondary truncate">{{ item.label }}</span>
            </div>
            <div class="flex items-center gap-2 shrink-0">
              <span
                class="inline-flex items-center px-2 py-0.5 rounded-full text-[11px]"
                :class="item.badgeClass"
              >
                {{ item.statusLabel }}
              </span>
              <span class="text-sm font-medium text-text-primary">{{
                item.counterText
              }}</span>
            </div>
          </div>
          <div class="h-1.5 bg-bg-panel rounded-full overflow-hidden">
            <div
              class="h-full rounded-full transition-all duration-700"
              :class="item.barClass"
              :style="{ width: `${item.progressWidth}%` }"
            ></div>
          </div>
          <div
            class="mt-1 flex items-center justify-between gap-3 text-[11px] text-text-muted"
          >
            <div class="truncate">{{ item.metaText }}</div>
            <div class="shrink-0 flex items-center gap-2">
              <span>{{ item.durationText }}</span>
              <span v-if="item.newCountText" class="text-primary">{{
                item.newCountText
              }}</span>
            </div>
          </div>
          <div v-if="item.error" class="mt-1 text-[11px] text-danger truncate">
            {{ item.error }}
          </div>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
  interface VisibleSpiderProgressItem {
    key: string
    label: string
    statusLabel: string
    badgeClass: string
    dotClass: string
    barClass: string
    progressWidth: number
    counterText: string
    metaText: string
    durationText: string
    newCountText: string
    error: string
    sortWeight: number
  }

  defineProps<{
    progressStage: string
    progressHeadline: string
    progressDescription: string
    progressSummary: string
    progressBarWidth: number
    progressStageClass: string
    progressDotClass: string
    progressBarClass: string
    progressToneClass: string
    activeSpiderLabel: string
    runningSpiderCount: number
    completedSpiderCount: number
    failedSpiderCount: number
    pendingSpiderCount: number
    initializationLabel: string
    progressMicroStatus: string
    visibleSpiderProgressList: VisibleSpiderProgressItem[]
    showDetailProgress: boolean
  }>()

  const emit = defineEmits<{
    (e: 'update:showDetailProgress', value: boolean): void
  }>()
</script>

<style scoped lang="scss">
  .crawler-runtime-panel {
    position: relative;
    background: linear-gradient(
      180deg,
      color-mix(in srgb, var(--el-bg-color-overlay, var(--art-color)) 92%, transparent) 0%,
      color-mix(in srgb, var(--el-fill-color-light, var(--art-gray-200)) 88%, transparent) 100%
    );
    border: 1px solid color-mix(in srgb, var(--el-border-color, #d9d9d9) 72%, transparent);
    box-shadow:
      inset 0 1px 0 color-mix(in srgb, var(--art-color) 75%, transparent),
      0 14px 30px
        color-mix(in srgb, var(--el-text-color-primary, var(--art-gray-900)) 10%, transparent);
  }

  .crawler-runtime-panel::after {
    position: absolute;
    inset: 0;
    pointer-events: none;
    content: '';
    background: radial-gradient(
      circle at top right,
      color-mix(in srgb, var(--el-color-primary, var(--art-primary)) 16%, transparent),
      transparent 34%
    );
    border-radius: 22px;
    opacity: 0.9;
  }

  .crawler-runtime-panel > * {
    position: relative;
    z-index: 1;
  }

  .runtime-badge {
    display: inline-flex;
    gap: 8px;
    align-items: center;
    padding: 7px 10px;
    font-size: 11px;
    line-height: 1;
    color: var(--el-text-color-secondary, var(--art-gray-700));
    background: color-mix(
      in srgb,
      var(--el-fill-color-light, var(--art-gray-200)) 78%,
      transparent
    );
    border: 1px solid color-mix(in srgb, var(--el-border-color, #d9d9d9) 80%, transparent);
    border-radius: 999px;
  }

  .runtime-badge__dot,
  .runtime-focus-card__pulse {
    flex-shrink: 0;
    width: 8px;
    height: 8px;
    border-radius: 999px;
  }

  .runtime-badge--primary {
    color: color-mix(in srgb, var(--el-color-primary, var(--art-primary)) 88%, var(--art-gray-800));
    background: color-mix(
      in srgb,
      var(--el-color-primary-light-9, var(--art-hover-color)) 94%,
      transparent
    );
    border-color: color-mix(in srgb, var(--el-color-primary, var(--art-primary)) 30%, transparent);
  }

  .runtime-badge--success {
    color: color-mix(in srgb, var(--el-color-success, var(--art-success)) 85%, var(--art-gray-800));
    background: color-mix(
      in srgb,
      var(--el-color-success-light-9, var(--art-gray-100)) 92%,
      transparent
    );
    border-color: color-mix(in srgb, var(--el-color-success, var(--art-success)) 28%, transparent);
  }

  .runtime-badge--danger {
    color: color-mix(in srgb, var(--el-color-danger, var(--art-error)) 85%, var(--art-gray-800));
    background: color-mix(
      in srgb,
      var(--el-color-danger-light-9, var(--art-gray-100)) 92%,
      transparent
    );
    border-color: color-mix(in srgb, var(--el-color-danger, var(--art-error)) 28%, transparent);
  }

  .runtime-badge--muted {
    color: var(--el-text-color-secondary, var(--art-gray-700));
    background: color-mix(
      in srgb,
      var(--el-fill-color-light, var(--art-gray-200)) 82%,
      transparent
    );
    border-color: color-mix(in srgb, var(--el-border-color, var(--art-gray-400)) 80%, transparent);
  }

  .runtime-progress-shell {
    padding: 12px 14px;
    background: color-mix(
      in srgb,
      var(--el-fill-color-light, var(--art-gray-200)) 76%,
      transparent
    );
    border: 1px solid
      color-mix(in srgb, var(--el-border-color-light, var(--art-gray-400)) 85%, transparent);
    border-radius: 16px;
  }

  .runtime-progress-track {
    width: 100%;
    height: 8px;
    overflow: hidden;
    background: color-mix(in srgb, var(--el-fill-color, #f0f2f5) 90%, transparent);
    border-radius: 999px;
  }

  .runtime-progress-fill {
    height: 100%;
    border-radius: 999px;
    box-shadow: 0 0 18px
      color-mix(in srgb, var(--el-color-primary, var(--art-primary)) 24%, transparent);
    transition: width 0.5s ease-out;
  }

  .runtime-kpi-grid {
    display: grid;
    grid-template-columns: repeat(3, minmax(0, 1fr));
    gap: 10px;
  }

  .runtime-kpi-card,
  .runtime-stat-card {
    padding: 12px 14px;
    background: linear-gradient(
      180deg,
      color-mix(in srgb, var(--el-bg-color-overlay, var(--art-color)) 96%, transparent),
      color-mix(in srgb, var(--el-fill-color-lighter, var(--art-gray-100)) 94%, transparent)
    );
    border: 1px solid
      color-mix(in srgb, var(--el-border-color-light, var(--art-gray-400)) 88%, transparent);
    border-radius: 16px;
  }

  .runtime-kpi-card--focus {
    background: linear-gradient(
      180deg,
      color-mix(in srgb, var(--el-color-primary-light-9, var(--art-hover-color)) 95%, transparent),
      color-mix(in srgb, var(--el-bg-color-overlay, var(--art-color)) 96%, transparent)
    );
    border-color: color-mix(in srgb, var(--el-color-primary, var(--art-primary)) 22%, transparent);
  }

  .runtime-kpi-label,
  .runtime-stat-label {
    margin-bottom: 6px;
    font-size: 11px;
    color: var(--el-text-color-secondary, var(--art-gray-700));
  }

  .runtime-kpi-value,
  .runtime-stat-value {
    font-size: 13px;
    font-weight: 700;
    color: var(--el-text-color-primary, var(--art-gray-900));
  }

  .runtime-kpi-sub {
    margin-top: 6px;
    font-size: 11px;
    color: var(--el-text-color-secondary, var(--art-gray-600));
  }

  .runtime-focus-card {
    padding: 14px;
    background: linear-gradient(
      180deg,
      color-mix(in srgb, var(--el-bg-color-overlay, var(--art-color)) 96%, transparent),
      color-mix(in srgb, var(--el-fill-color-light, var(--art-gray-200)) 86%, transparent)
    );
    border: 1px solid
      color-mix(in srgb, var(--el-border-color-light, var(--art-gray-400)) 88%, transparent);
    border-radius: 18px;
    box-shadow: inset 0 1px 0 color-mix(in srgb, var(--art-color) 70%, transparent);
  }

  .runtime-focus-card__header {
    display: flex;
    gap: 12px;
    align-items: center;
    justify-content: space-between;
    margin-bottom: 12px;
  }

  .runtime-stat-grid {
    display: grid;
    grid-template-columns: repeat(3, minmax(0, 1fr));
    gap: 10px;
  }

  .runtime-stat-card--success {
    background: linear-gradient(
      180deg,
      color-mix(in srgb, var(--el-color-success-light-9, var(--art-gray-100)) 95%, transparent),
      color-mix(in srgb, var(--el-bg-color-overlay, var(--art-color)) 96%, transparent)
    );
  }

  .runtime-stat-card--danger {
    background: linear-gradient(
      180deg,
      color-mix(in srgb, var(--el-color-danger-light-9, var(--art-gray-100)) 95%, transparent),
      color-mix(in srgb, var(--el-bg-color-overlay, var(--art-color)) 96%, transparent)
    );
  }

  .runtime-stat-card--neutral {
    background: linear-gradient(
      180deg,
      color-mix(in srgb, var(--el-fill-color-light, var(--art-gray-200)) 95%, transparent),
      color-mix(in srgb, var(--el-bg-color-overlay, var(--art-color)) 96%, transparent)
    );
  }

  html.dark .crawler-runtime-panel {
    background:
      linear-gradient(180deg, rgb(15 18 29 / 94%) 0%, rgb(9 11 19 / 96%) 100%),
      radial-gradient(circle at top right, rgb(102 126 234 / 18%), transparent 38%);
    border-color: rgb(161 150 176 / 16%);
    box-shadow:
      inset 0 1px 0 rgb(255 255 255 / 4%),
      0 18px 40px rgb(0 0 0 / 24%);
  }

  html.dark .crawler-runtime-panel::after {
    background: radial-gradient(circle at top right, rgb(102 126 234 / 18%), transparent 38%);
  }

  html.dark .runtime-badge {
    color: rgb(212 212 216 / 90%);
    background: rgb(255 255 255 / 4%);
    border-color: rgb(255 255 255 / 8%);
  }

  html.dark .runtime-badge--primary {
    color: rgb(129 140 248 / 98%);
    background: rgb(79 70 229 / 14%);
    border-color: rgb(99 102 241 / 26%);
  }

  html.dark .runtime-badge--success {
    color: rgb(74 222 128 / 98%);
    background: rgb(21 128 61 / 14%);
    border-color: rgb(34 197 94 / 22%);
  }

  html.dark .runtime-badge--danger {
    color: rgb(248 113 113 / 98%);
    background: rgb(127 29 29 / 18%);
    border-color: rgb(239 68 68 / 22%);
  }

  html.dark .runtime-badge--muted {
    color: rgb(212 212 216 / 90%);
    background: rgb(255 255 255 / 5%);
    border-color: rgb(161 150 176 / 18%);
  }

  html.dark .runtime-progress-shell {
    background: rgb(255 255 255 / 3%);
    border-color: rgb(255 255 255 / 5%);
  }

  html.dark .runtime-progress-track {
    background: rgb(255 255 255 / 8%);
  }

  html.dark .runtime-kpi-card,
  html.dark .runtime-stat-card {
    background: linear-gradient(180deg, rgb(255 255 255 / 4.5%), rgb(255 255 255 / 2.5%));
    border-color: rgb(255 255 255 / 6%);
  }

  html.dark .runtime-kpi-card--focus {
    background:
      linear-gradient(180deg, rgb(99 102 241 / 14%), rgb(79 70 229 / 8%)),
      linear-gradient(180deg, rgb(255 255 255 / 4.5%), rgb(255 255 255 / 2.5%));
    border-color: rgb(99 102 241 / 18%);
  }

  html.dark .runtime-kpi-label,
  html.dark .runtime-stat-label {
    color: rgb(161 161 170 / 95%);
  }

  html.dark .runtime-kpi-value,
  html.dark .runtime-stat-value {
    color: rgb(244 244 245 / 98%);
  }

  html.dark .runtime-kpi-sub {
    color: rgb(161 161 170 / 75%);
  }

  html.dark .runtime-focus-card {
    background: rgb(5 7 13 / 34%);
    border-color: rgb(255 255 255 / 6%);
    box-shadow: inset 0 1px 0 rgb(255 255 255 / 3%);
  }

  html.dark .runtime-stat-card--success {
    background: linear-gradient(180deg, rgb(34 197 94 / 14%), rgb(255 255 255 / 3%));
  }

  html.dark .runtime-stat-card--danger {
    background: linear-gradient(180deg, rgb(239 68 68 / 14%), rgb(255 255 255 / 3%));
  }

  html.dark .runtime-stat-card--neutral {
    background: linear-gradient(180deg, rgb(161 150 176 / 12%), rgb(255 255 255 / 3%));
  }

  @media (max-width: 768px) {
    .runtime-kpi-grid,
    .runtime-stat-grid {
      grid-template-columns: 1fr;
    }

    .runtime-focus-card__header {
      flex-direction: column;
      align-items: flex-start;
    }
  }
</style>
