<template>
  <section class="cc-domain" :data-console-domain="domainKey">
    <!-- 域标题已由上方 Tab 承载：仅在有副标题或 extra 插槽时显示紧凑头，避免与 demo 的 toolbar 重复占高 -->
    <header v-if="subtitle || $slots.extra" class="cc-domain__head">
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
    flex: 1;
    flex-direction: column;
    gap: 8px;
    min-width: 0;
    min-height: 0;
  }

  .cc-domain__head {
    display: flex;
    flex-shrink: 0;
    gap: 12px;
    align-items: center;
    justify-content: space-between;
    padding: 8px 16px;
    border-bottom: 1px solid var(--cc-border-soft);
  }

  .cc-domain__head-text {
    min-width: 0;
  }

  .cc-domain__title {
    margin: 0;
    font-size: 10px;
    font-weight: 700;
    line-height: 16px;
    color: var(--cc-ink-3);
    text-transform: uppercase;
    letter-spacing: 0.12em;
  }

  .cc-domain__subtitle {
    margin: 2px 0 0;
    font-size: 12px;
    color: var(--cc-ink-3);
  }

  .cc-domain__extra {
    display: flex;
    flex-shrink: 0;
    gap: 8px;
    align-items: center;
  }

  .cc-domain__body {
    display: flex;
    flex: 1;
    flex-direction: column;
    min-width: 0;
    min-height: 0;
    padding: 0 16px 16px;
    overflow-y: auto;
    scrollbar-width: thin;
  }
</style>
