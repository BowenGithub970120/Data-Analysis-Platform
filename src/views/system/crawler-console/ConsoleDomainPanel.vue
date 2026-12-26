<template>
  <section class="cc-domain" :data-console-domain="domainKey">
    <header class="cc-domain__head">
      <div class="cc-domain__head-text">
        <h3 class="cc-domain__title">{{ title }}</h3>
        <p v-if="subtitle" class="cc-domain__subtitle">{{ subtitle }}</p>
      </div>
      <div v-if="$slots.extra" class="cc-domain__extra">
        <slot name="extra" />
      </div>
    </header>
    <div class="cc-domain__body">
      <slot />
    </div>
  </section>
</template>

<script setup lang="ts">
  /**
   * ConsoleDomainPanel — 域面板容器壳（SPEC §0.5.3，纯容器）
   * 只管标题 / 副标题 / extra 插槽与 body 插槽；域专属内容由各域面板组件填充。
   */
  defineProps<{
    /** 域 key，写入 data-console-domain 供「定位」联动 */
    domainKey: string
    title: string
    subtitle?: string
  }>()
</script>

<style scoped lang="scss">
  .cc-domain {
    display: flex;
    flex-direction: column;
    gap: 12px;
    min-width: 0;
  }

  .cc-domain__head {
    display: flex;
    gap: 12px;
    align-items: flex-start;
    justify-content: space-between;
    padding-bottom: 8px;
    border-bottom: 1px solid var(--default-border);
  }

  .cc-domain__head-text {
    min-width: 0;
  }

  .cc-domain__title {
    margin: 0;
    font-size: 14px;
    font-weight: 600;
    line-height: 20px;
    color: var(--art-gray-900);
  }

  .cc-domain__subtitle {
    margin: 2px 0 0;
    font-size: 12px;
    color: var(--art-gray-600);
  }

  .cc-domain__extra {
    display: flex;
    flex-shrink: 0;
    gap: 8px;
    align-items: center;
  }

  .cc-domain__body {
    min-width: 0;
  }
</style>
