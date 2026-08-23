<!-- 操作日志搜索组件 -->
<template>
  <ElCard class="mb-4 art-card-xs" shadow="never">
    <ArtForm
      v-model="formData"
      :items="formItems"
      :span="6"
      :gutter="20"
      label-width="80px"
      submit-text="查询"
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
      label: '用户邮箱',
      key: 'user_email',
      type: 'input',
      props: {
        placeholder: '请输入用户邮箱',
        clearable: true
      }
    },
    {
      label: '操作模块',
      key: 'module',
      type: 'input',
      props: {
        placeholder: '请输入模块名称',
        clearable: true
      }
    },
    {
      label: '操作类型',
      key: 'operation_type',
      type: 'input',
      props: {
        placeholder: '请输入操作类型',
        clearable: true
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
