@ts-nocheck
<template>
  <SectionShell title="分国预测" badge="主预测方法" :active="active" @toggle="$emit('toggle')">
    <div class="drawer-guide" style="color: var(--el-color-info)">
      系统对9国分别独立预测并加总，作为唯一预测方法。
    </div>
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
  @use './shared';
</style>
