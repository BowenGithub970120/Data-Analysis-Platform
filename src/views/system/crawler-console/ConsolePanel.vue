<template>
  <ElCard
    shadow="never"
    class="console-panel"
    :body-style="flush ? { padding: 0 } : { padding: '16px' }"
  >
    <template #header>
      <div class="console-panel__header">
        <slot name="header">
          <div class="flex items-center gap-2 min-w-0">
            <ArtSvgIcon v-if="icon" :icon="icon" class="console-panel__icon" aria-hidden="true" />
            <span class="console-panel__title text-g-700">{{ title }}</span>
            <slot name="badge" />
          </div>
        </slot>
        <div v-if="$slots.extra" class="console-panel__extra">
          <slot name="extra" />
        </div>
      </div>
    </template>
    <div class="console-panel__body">
      <slot name="body">
        <slot />
      </slot>
    </div>
  </ElCard>
</template>

<script setup lang="ts">
  defineProps<{
    title?: string
    icon?: string
    flush?: boolean
  }>()
</script>

<style scoped lang="scss">
  .console-panel {
    border: 1px solid var(--el-card-border-color);
    border-radius: var(--radius-lg);
  }

  .console-panel__header {
    display: flex;
    gap: 8px;
    align-items: center;
    justify-content: space-between;
    min-height: 32px;
  }

  .console-panel__icon {
    font-size: 16px;
    color: var(--el-color-primary);
  }

  .console-panel__title {
    font-size: 14px;
    font-weight: 600;
    line-height: 20px;
  }

  .console-panel__extra {
    display: flex;
    flex-shrink: 0;
    gap: 8px;
    align-items: center;
  }

  .console-panel__body {
    min-width: 0;
  }
</style>
