<!--
  字典标签组件
  
  用于在表格或详情页中显示字典值对应的标签
  标签文本：从后端 dictMap 读取 label
  标签颜色：优先从后端 dict_items.color 读取，fallback 到 DictTagColorMap 硬编码
  
  @example 基础使用
  <ArtDictTag :dict-type="DictType.STATUS" :value="row.status" />
  
  @example 自定义颜色
  <ArtDictTag 
    :dict-type="DictType.SEX" 
    :value="row.gender"
    :color-map="{ '1': 'primary', '2': 'danger' }"
  />
-->
<template>
  <ElTag
    v-if="label"
    :type="tagType"
    :size="size"
    :effect="effect"
    :round="round"
    :closable="closable"
    @close="handleClose"
  >
    {{ label }}
  </ElTag>
  <span v-else class="text-gray-400">{{ emptyText }}</span>
</template>

<script setup lang="ts">
  import { computed } from 'vue'
  import { useUserStore } from '@/store/modules/user'
  import { type DictType, getDictColorFromMap, getDictTagColor } from '@/enums/dictEnum'
  import type { TagProps } from '@/utils/element'

  interface Props {
    /** 字典类型 */
    dictType: DictType | string
    /** 字典值 */
    value?: string | number
    /** 自定义颜色映射 */
    colorMap?: Record<string, TagProps['type']>
    /** 标签尺寸 */
    size?: 'large' | 'default' | 'small'
    /** 标签效果 */
    effect?: 'dark' | 'light' | 'plain'
    /** 是否圆角 */
    round?: boolean
    /** 是否可关闭 */
    closable?: boolean
    /** 空值显示文本 */
    emptyText?: string
  }

  const props = withDefaults(defineProps<Props>(), {
    size: 'default',
    effect: 'light',
    round: false,
    closable: false,
    emptyText: '-',
    value: undefined,
    colorMap: () => ({})
  })

  const emit = defineEmits<{
    close: []
  }>()

  const userStore = useUserStore()

  /** 字典标签文本 */
  const label = computed(() => {
    if (props.value === undefined || props.value === null || props.value === '') {
      return ''
    }
    return userStore.getDictLabelByValue(props.dictType, String(props.value))
  })

  /** 标签类型（颜色）：后端 dict_items.color → 自定义 colorMap → DictTagColorMap 兜底 */
  const tagType = computed<TagProps['type']>(() => {
    if (!props.value) return 'info'

    // 优先使用自定义颜色映射
    if (props.colorMap) {
      return props.colorMap[String(props.value)] || 'info'
    }

    // 优先从后端 dictMap 读取 color 字段
    const dictMapData = userStore.getDictMap
    const backendColor = getDictColorFromMap(dictMapData, props.dictType, props.value)
    if (backendColor) return backendColor

    // 兜底：前端 DictTagColorMap 硬编码
    return getDictTagColor(props.dictType as DictType, props.value) as TagProps['type']
  })

  /** 处理关闭事件 */
  const handleClose = () => {
    emit('close')
  }
</script>

<style scoped lang="scss">
  // 可以添加自定义样式
</style>
