@ts-nocheck
<template>
  <SectionShell title="分国预测" badge="可选" :active="active" @toggle="$emit('toggle')">
    <CountryModelSelector />
  </SectionShell>
</template>

<script setup lang="ts">
  import SectionShell from './SectionShell.vue'
  import CountryModelSelector from '../CountryModelSelector.vue'

  defineProps<{ active: boolean }>()
  defineEmits<{ toggle: [] }>()
</script>

<style lang="scss" scoped>
  @use './shared.scss';
</style>
