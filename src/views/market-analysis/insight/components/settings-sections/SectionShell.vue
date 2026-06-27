@ts-nocheck
<template>
  <div class="settings-section" :class="{ 'is-open': active }">
    <div class="settings-section__header" @click="$emit('toggle')">
      <span class="settings-section__title">{{ title }}</span>
      <span class="settings-section__badge">{{ badge }}</span>
      <ElIcon :class="{ 'is-rotate': active }"><ArrowDown /></ElIcon>
    </div>
    <div v-show="active" class="settings-section__body">
      <slot />
    </div>
  </div>
</template>

<script setup lang="ts">
  import { ArrowDown } from '@element-plus/icons-vue'

  defineProps<{
    title: string
    badge: string
    active: boolean
  }>()

  defineEmits<{
    toggle: []
  }>()
</script>

<style lang="scss" scoped>
  @use './shared.scss';
</style>
