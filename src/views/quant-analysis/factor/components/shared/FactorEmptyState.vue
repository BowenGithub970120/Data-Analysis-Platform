<template>
  <div class="fa-empty">
    <i v-if="icon" :class="`${icon} fa-empty__icon`" />
    <p v-if="title" class="fa-empty__title">{{ title }}</p>
    <p v-if="desc" class="fa-empty__desc">{{ desc }}</p>
    <slot />
  </div>
</template>

<script setup lang="ts">
  defineProps<{
    /** Remix Icon 类名（如 ri-magic-line） */
    icon?: string
    /** 标题 */
    title?: string
    /** 描述文字 */
    desc?: string
  }>()

  defineOptions({ name: 'FactorEmptyState' })
</script>

<style lang="scss" scoped>
  .fa-empty {
    display: flex;
    flex-direction: column;
    align-items: center;
    justify-content: center;
    padding: 60px 0;
    gap: 8px;
  }

  .fa-empty__icon {
    font-size: 48px;
    color: var(--el-border-color);
  }

  .fa-empty__title {
    font-size: 16px;
    font-weight: 600;
    color: var(--art-gray-600);
    margin: 0;
  }

  .fa-empty__desc {
    font-size: 12px;
    color: var(--art-gray-400);
    margin: 0;
    max-width: 420px;
    text-align: center;
  }
</style>
