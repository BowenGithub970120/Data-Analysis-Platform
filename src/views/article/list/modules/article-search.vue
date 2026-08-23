<!-- 文章搜索组件 -->
<template>
  <ElCard class="mb-4 art-card-xs" shadow="never">
    <ArtForm
      v-model="formData"
      :items="formItems"
      :span="6"
      :gutter="20"
      label-width="80px"
      @submit="handleSearch"
      @reset="handleReset"
    />
  </ElCard>
</template>

<script setup lang="ts">
  import ArtForm from '@/components/core/forms/art-form/index.vue'
  import type { FormItem } from '@/components/core/forms/art-form/index.vue'

  const props = defineProps<{
    // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
    modelValue: Record<string, any>
  }>()

  const emits = defineEmits(['update:modelValue', 'search'])

  const formData = computed({
    get: () => props.modelValue,
    set: (val) => emits('update:modelValue', val)
  })

  const formItems: FormItem[] = [
    {
      label: '文章标题',
      key: 'title',
      type: 'input',
      props: {
        placeholder: '请输入文章标题',
        clearable: true
      }
    },
    {
      label: '分类',
      key: 'category',
      type: 'input',
      props: {
        placeholder: '请输入分类',
        clearable: true
      }
    },
    {
      label: '状态',
      key: 'status',
      type: 'select',
      props: {
        placeholder: '请选择状态',
        clearable: true,
        options: [
          { label: '草稿', value: 'draft' },
          { label: '已发布', value: 'published' },
          { label: '已归档', value: 'archived' }
        ]
      }
    }
  ]

  const handleSearch = () => {
    emits('search')
  }

  const handleReset = () => {
    emits('search')
  }
</script>
