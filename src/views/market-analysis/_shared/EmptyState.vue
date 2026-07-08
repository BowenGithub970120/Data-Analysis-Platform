<template>
  <div class="mac-empty" :class="`mac-empty--${type}`" :style="style">
    <div class="mac-empty__icon">
      <svg
        v-if="type === 'error'"
        viewBox="0 0 64 64"
        width="56"
        height="56"
        fill="none"
        stroke="currentColor"
        stroke-width="2.5"
      >
        <circle cx="32" cy="32" r="26" />
        <line x1="32" y1="20" x2="32" y2="36" />
        <line x1="32" y1="42" x2="32" y2="44" />
      </svg>
      <svg
        v-else
        viewBox="0 0 64 64"
        width="56"
        height="56"
        fill="none"
        stroke="currentColor"
        stroke-width="2.5"
      >
        <rect x="10" y="14" width="44" height="36" rx="4" />
        <line x1="10" y1="24" x2="54" y2="24" />
        <line x1="18" y1="34" x2="38" y2="34" />
        <line x1="18" y1="42" x2="30" y2="42" />
      </svg>
    </div>
    <div class="mac-empty__title">{{ title }}</div>
    <div v-if="description" class="mac-empty__desc">{{ description }}</div>
    <button v-if="actionText" class="mac-empty__action" @click="$emit('action')">
      {{ actionText }}
    </button>
  </div>
</template>

<script setup lang="ts">
  /**
   * EmptyState — 统一空态 / 错误态
   *
   * 用法：
   *   <EmptyState title="暂无数据" description="请调整筛选条件" />
   *   <EmptyState type="error" title="加载失败" action-text="重试" @action="retry" />
   */
  defineOptions({ name: 'EmptyState' })

  withDefaults(
    defineProps<{
      type?: 'empty' | 'error'
      title?: string
      description?: string
      actionText?: string
      style?: Record<string, string>
    }>(),
    { type: 'empty', title: '暂无数据', description: '', actionText: '', style: () => ({}) }
  )
  defineEmits<{ (e: 'action'): void }>()
</script>

<style lang="scss">
  .mac-empty {
    display: flex;
    flex-direction: column;
    align-items: center;
    justify-content: center;
    gap: 8px;
    width: 100%;
    padding: 24px;
    text-align: center;
  }
  .mac-empty--error {
    color: var(--art-error, #ef4444);
  }
  .mac-empty--empty {
    color: var(--text-muted, #909399);
  }

  .mac-empty__icon {
    display: flex;
    align-items: center;
    justify-content: center;
    opacity: 0.6;
  }
  .mac-empty__title {
    font-size: 14px;
    font-weight: 500;
    color: var(--text-secondary, #606266);
  }
  .mac-empty__desc {
    max-width: 360px;
    font-size: 12px;
    color: var(--text-muted, #909399);
  }
  .mac-empty__action {
    display: inline-flex;
    align-items: center;
    padding: 5px 14px;
    margin-top: 4px;
    font-size: 13px;
    color: var(--default-box-color, #fff);
    cursor: pointer;
    background: var(--art-primary, #5b8def);
    border: 1px solid var(--art-primary, #5b8def);
    border-radius: var(--radius-sm, 6px);
    transition: opacity 0.2s;
  }
  .mac-empty__action:hover {
    opacity: 0.9;
  }
</style>
