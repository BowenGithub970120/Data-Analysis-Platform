<template>
  <div class="page-content art-full-height">
    <ArtResourcePanel v-model="model" :show-action="false" />
  </div>
</template>

<script setup lang="ts">
  defineOptions({ name: 'DataCenterAttachment' })
  import ArtResourcePanel from '@/components/core/forms/art-resource-picker/panel.vue'
  // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 泛型 any（动态响应/引用，运行时结构未知）
  const model = ref<any>()
</script>
