<!-- 分析面板通用卡片骨架：仅承载标题 / 副标题 / 右侧操作区与内容，不含业务逻辑 -->
<template>
  <section class="analysis-card">
    <div class="analysis-card__head">
      <span class="analysis-card__title">{{ title }}</span>
      <span v-if="sub" class="analysis-card__sub">{{ sub }}</span>
      <div v-if="$slots.actions" class="analysis-card__actions">
        <slot name="actions"></slot>
      </div>
    </div>
    <slot></slot>
  </section>
</template>

<script setup lang="ts">
  defineProps<{
    title: string
    sub?: string
  }>()
</script>

<style scoped lang="scss">
  @use '../../styles/analysis.scss' as *;
</style>
