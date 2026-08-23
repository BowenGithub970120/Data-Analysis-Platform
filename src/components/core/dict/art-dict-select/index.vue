<!--
  字典选择组件
  
  用于在表单中选择字典值
  
  @example
  <ArtDictSelect v-model="formData.status" :dict-type="DictType.STATUS" />
  
  @example 带占位符和清空
  <ArtDictSelect 
    v-model="formData.gender" 
    :dict-type="DictType.SEX" 
    placeholder="请选择性别"
    clearable
  />
-->
<template>
  <ElSelect
    :model-value="modelValue"
    :placeholder="placeholder"
    :clearable="clearable"
    :disabled="disabled"
    :multiple="multiple"
    :filterable="filterable"
    :size="size"
    :loading="loading"
    @update:model-value="handleChange"
  >
    <ElOption
      v-for="item in dictOptions"
      :key="item.value"
      :value="item.value as any"
      :label="item.label"
      :disabled="item.status === '2'"
    >
      <span>{{ item.label }}</span>
      <span v-if="showCode" class="text-xs text-gray-400 ml-2">({{ item.code }})</span>
    </ElOption>
  </ElSelect>
</template>

<script setup lang="ts">
  import { computed } from 'vue'
  import { useUserStore } from '@/store/modules/user'
  import { type DictType } from '@/enums/dictEnum'

  interface DictItem {
    value: string | number
    label: string
    status?: string
    code?: string
  }

  interface Props {
    /** 绑定值 */
    modelValue?: string | number | string[] | number[] // eslint-disable-line vue/require-default-prop -- 可选 prop（undefined 由组件内部处理）
    /** 字典类型 */
    dictType: DictType | string
    /** 占位符 */
    placeholder?: string
    /** 是否可清空 */
    clearable?: boolean
    /** 是否禁用 */
    disabled?: boolean
    /** 是否多选 */
    multiple?: boolean
    /** 是否可搜索 */
    filterable?: boolean
    /** 尺寸 */
    size?: 'large' | 'default' | 'small'
    /** 是否显示字典编码 */
    showCode?: boolean
    /** 自定义过滤函数 */
    filter?: (item: DictItem) => boolean // eslint-disable-line vue/require-default-prop -- 可选 prop（undefined 由组件内部处理）
  }

  const props = withDefaults(defineProps<Props>(), {
    placeholder: '请选择',
    clearable: false,
    disabled: false,
    multiple: false,
    filterable: false,
    size: 'default',
    showCode: false
  })

  const emit = defineEmits<{
    'update:modelValue': [value: string | number | string[] | number[] | undefined]
    change: [value: string | number | string[] | number[] | undefined]
  }>()

  const userStore = useUserStore()
  const loading = ref(false)

  /** 字典选项列表 */
  const dictOptions = computed(() => {
    const options = userStore.dictMap[props.dictType] || []

    // 如果有自定义过滤函数，应用过滤
    if (props.filter) {
      return options.filter(props.filter as any) // eslint-disable-line @typescript-eslint/no-explicit-any -- 动态边界：echarts 事件/运行时结构未知（ADR-003）
    }

    return options
  })

  /** 处理值变化 */
  const handleChange = (value: string | number | string[] | number[] | undefined) => {
    emit('update:modelValue', value)
    emit('change', value)
  }
</script>

<style scoped lang="scss">
  .el-select {
    width: 100%;
  }
</style>
