<!--
  字典单选框组组件
  
  用于在表单中以单选框形式选择字典值
  
  @example
  <ArtDictRadio v-model="formData.status" :dict-type="DictType.STATUS" />
-->
<template>
  <ElRadioGroup
    :model-value="modelValue"
    :disabled="disabled"
    :size="size"
    @update:model-value="handleChange"
  >
    <component
      :is="button ? ElRadioButton : ElRadio"
      v-for="item in dictOptions"
      :key="item.value"
      :value="item.value"
      :disabled="item.status === '2'"
    >
      {{ item.label }}
    </component>
  </ElRadioGroup>
</template>

<script setup lang="ts">
  import { computed } from 'vue'
  import { ElRadio, ElRadioButton, ElRadioGroup } from 'element-plus'
  import { useUserStore } from '@/store/modules/user'
  import { type DictType } from '@/enums/dictEnum'

  interface DictItem {
    value: string | number
    label: string
    status?: string
  }

  interface Props {
    /** 绑定值 */
    modelValue?: string | number // eslint-disable-line vue/require-default-prop -- 可选 prop（undefined 由组件内部处理）
    /** 字典类型 */
    dictType: DictType | string
    /** 是否禁用 */
    disabled?: boolean
    /** 尺寸 */
    size?: 'large' | 'default' | 'small'
    /** 是否使用按钮样式 */
    button?: boolean
    /** 自定义过滤函数 */
    filter?: (item: DictItem) => boolean // eslint-disable-line vue/require-default-prop -- 可选 prop（undefined 由组件内部处理）
  }

  const props = withDefaults(defineProps<Props>(), {
    disabled: false,
    size: 'default',
    button: false
  })

  const emit = defineEmits<{
    'update:modelValue': [value: string | number | boolean | undefined]
    change: [value: string | number | boolean | undefined]
  }>()

  const userStore = useUserStore()

  /** 字典选项列表 */
  const dictOptions = computed(() => {
    const options = userStore.dictMap[props.dictType] || []

    if (props.filter) {
      return options.filter(props.filter as any) // eslint-disable-line @typescript-eslint/no-explicit-any -- 动态边界：echarts 事件/运行时结构未知（ADR-003）
    }

    return options
  })

  /** 处理值变化 */
  const handleChange = (value: string | number | boolean | undefined) => {
    emit('update:modelValue', value)
    emit('change', value)
  }
</script>
