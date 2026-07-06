<template>
  <div class="qa-page-header">
    <!-- Hero 区域 -->
    <div v-if="!embedded || showHero" class="qa-hero glass-card">
      <div class="qa-hero__copy">
        <p v-if="eyebrow" class="qa-hero__eyebrow">{{ eyebrow }}</p>
        <h1 v-if="title" class="qa-hero__title">
          <i v-if="titleIcon" :class="titleIcon"></i>
          {{ title }}
        </h1>
        <p v-if="description" class="qa-hero__desc">{{ description }}</p>

        <!-- 插槽：额外描述 -->
        <slot name="description-extra" />
      </div>

      <!-- 右侧区域：操作按钮 + 统计指标 -->
      <div class="qa-hero__right">
        <!-- 统计指标 -->
        <div v-if="stats && stats.length > 0" class="qa-stat-row">
          <div v-for="stat in stats" :key="stat.label" class="qa-stat">
            <span class="qa-stat__label">{{ stat.label }}</span>
            <strong
              class="qa-stat__value"
              :class="{
                'qa-stat__value--up': stat.tone === 'up',
                'qa-stat__value--down': stat.tone === 'down',
                'qa-stat__value--active': stat.tone === 'active',
                'qa-stat__value--alert': stat.tone === 'alert'
              }"
            >
              {{ stat.value }}
            </strong>
          </div>
        </div>

        <!-- 操作按钮 -->
        <div v-if="$slots.actions" class="qa-hero__actions">
          <slot name="actions" />
        </div>
      </div>
    </div>

    <!-- Tab 切换条 -->
    <div v-if="tabs && tabs.length > 0" class="qa-tab-bar" role="tablist">
      <button
        v-for="tab in tabs"
        :key="tab.key"
        class="qa-tab"
        :class="{ 'is-active': modelValue === tab.key }"
        role="tab"
        :aria-selected="modelValue === tab.key"
        @click="handleTabClick(tab)"
      >
        <i v-if="tab.icon" :class="tab.icon"></i>
        <span>{{ tab.label }}</span>
        <el-badge v-if="tab.badge" :value="tab.badge" :max="99" class="qa-tab-badge" />
      </button>
    </div>

    <!-- 插槽：Tab 下方自定义内容 -->
    <slot />
  </div>
</template>

<script setup lang="ts">
  export interface PageHeaderStat {
    label: string
    value: string | number
    tone?: 'up' | 'down' | 'active' | 'alert' | 'default'
  }

  export interface PageHeaderTab {
    key: string
    label: string
    icon?: string
    badge?: number | string
  }

  interface Props {
    // Hero 配置
    eyebrow?: string
    title?: string
    titleIcon?: string
    description?: string
    stats?: PageHeaderStat[]
    embedded?: boolean
    showHero?: boolean

    // Tab 配置
    tabs?: PageHeaderTab[]
    modelValue?: string
  }

  const props = withDefaults(defineProps<Props>(), {
    eyebrow: '',
    title: '',
    titleIcon: '',
    description: '',
    stats: () => [],
    embedded: false,
    showHero: true,
    tabs: () => [],
    modelValue: ''
  })

  const emit = defineEmits<{
    (e: 'update:modelValue', value: string): void
    (e: 'tab-change', tab: PageHeaderTab): void
  }>()

  function handleTabClick(tab: PageHeaderTab) {
    emit('update:modelValue', tab.key)
    emit('tab-change', tab)
  }
</script>

<style lang="scss" scoped>
  // ── PageHeader 主容器 ──────────────────────────────────────────────────────
  .qa-page-header {
    display: flex;
    flex-direction: column;
    gap: 14px;
  }

  // ── Hero 区域 ──────────────────────────────────────────────────────────────
  .qa-hero {
    display: flex;
    flex-wrap: wrap;
    gap: 24px;
    align-items: flex-start;
    justify-content: space-between;
    padding: 22px 26px;

    &__copy {
      flex: 1;
      min-width: 220px;
    }

    &__eyebrow {
      margin: 0 0 4px;
      font-size: 12px;
      font-weight: 700;
      color: var(--art-primary);
      text-transform: uppercase;
      letter-spacing: 0.12em;
    }

    &__title {
      display: flex;
      gap: 10px;
      align-items: center;
      margin: 0 0 8px;
      font-size: 28px;
      font-weight: 800;
      line-height: 1.1;
      color: var(--art-gray-900);

      i {
        color: var(--art-primary);
      }
    }

    &__desc {
      margin: 0;
      font-size: 14px;
      line-height: 1.7;
      color: var(--art-gray-600);
    }

    &__right {
      display: flex;
      flex-direction: column;
      gap: 12px;
      align-items: flex-end;
    }

    &__actions {
      display: flex;
      flex-wrap: wrap;
      gap: 8px;
      align-self: center;
    }
  }

  // ── 统计指标行 ────────────────────────────────────────────────────────────
  .qa-stat-row {
    display: flex;
    gap: 24px;
    align-self: center;
  }

  .qa-stat {
    display: flex;
    flex-direction: column;
    gap: 2px;
    align-items: center;
    min-width: 80px;

    &__label {
      font-size: 11px;
      color: var(--art-gray-500);
      white-space: nowrap;
    }

    &__value {
      font-size: 22px;
      font-weight: 800;
      color: var(--art-gray-900);
      white-space: nowrap;
    }

    &__value--up {
      color: var(--art-error);
    }

    &__value--down {
      color: var(--art-success);
    }

    &__value--active {
      color: var(--art-success);
    }

    &__value--alert {
      color: var(--art-error);
    }
  }

  // ── Tab 切换条 ────────────────────────────────────────────────────────────
  .qa-tab-bar {
    display: flex;
    gap: 8px;
    padding: 8px;
    overflow-x: auto;
    background: var(--default-box-color);
    border: 1px solid var(--default-border);
    border-radius: var(--radius-xl);
    box-shadow: var(--shadow-sm, 0 1px 3px 0 rgb(0 0 0 / 4%));
    scrollbar-width: none;

    &::-webkit-scrollbar {
      display: none;
    }
  }

  .qa-tab {
    display: inline-flex;
    gap: 8px;
    align-items: center;
    padding: 10px 16px;
    font-size: 13px;
    font-weight: 600;
    color: var(--art-gray-600);
    white-space: nowrap;
    cursor: pointer;
    background: transparent;
    border: 1px solid transparent;
    border-radius: 12px;
    transition: all 0.2s ease;

    i {
      font-size: 15px;
    }

    &:hover {
      color: var(--art-primary);
      background: var(--art-hover-color);
      border-color: color-mix(in srgb, var(--art-primary) 14%, transparent);
    }

    &.is-active {
      color: var(--art-primary);
      background: color-mix(in srgb, var(--art-primary) 10%, transparent);
      border-color: color-mix(in srgb, var(--art-primary) 18%, transparent);
      box-shadow: inset 0 0 0 1px color-mix(in srgb, var(--art-primary) 8%, transparent);
    }
  }

  .qa-tab-badge {
    margin-left: 2px;
  }

  // ── 响应式 ───────────────────────────────────────────────────────────────
  @media (max-width: ($breakpoint-md - 1px)) {
    .qa-hero {
      flex-direction: column;
      align-items: stretch;

      &__right {
        align-items: flex-start;
      }
    }

    .qa-stat-row {
      flex-wrap: wrap;
      gap: 12px;
    }

    .qa-stat {
      min-width: 60px;
    }
  }
</style>
