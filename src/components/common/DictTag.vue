<template>
  <el-tag
    v-if="label"
    :type="tagType"
    :color="tagColor || undefined"
    :style="tagColor ? { color: 'var(--text-inverse)', borderColor: tagColor } : {}"
    size="small"
    disable-transitions
  >
    {{ label }}
  </el-tag>
  <span v-else>{{ value ?? '-' }}</span>
</template>

<script setup lang="ts">
  import { computed } from 'vue'
  import { useUserStore } from '@/store/modules/user'

  interface DictItem {
    value: string | number
    label: string
    color?: string
  }

  const props = withDefaults(
    defineProps<{
      /** 字典类型编码（两者取其一） */
      dictCode?: string | null
      /** 字典类型（dictCode 的别名，兼容 ArtDictTag 用法） */
      dictType?: string | null
      /** 字典值 */
      value: string | number | boolean | null | undefined
      /** 标签尺寸 */
      size?: 'large' | 'default' | 'small'
    }>(),
    {
      dictCode: null,
      dictType: null,
      size: 'small'
    }
  )

  const userStore = useUserStore()

  /** 实际使用的字典键，优先 dictCode，其次 dictType */
  const resolvedCode = computed(() => props.dictCode || props.dictType || '')

  const dictItem = computed(() => {
    if (!resolvedCode.value) return undefined
    const map = userStore.getDictMap
    const list = (map as Record<string, DictItem[]>)[resolvedCode.value] ?? []
    return list.find((item: DictItem) => String(item.value) === String(props.value))
  })

  const label = computed(() => dictItem.value?.label ?? '')
  const tagColor = computed(() => dictItem.value?.color ?? '')

  const tagType = computed(() => {
    const colorMap: Record<string, string> = {
      success: 'success',
      warning: 'warning',
      danger: 'danger',
      info: 'info',
      primary: 'primary'
    }
    const rawColor = dictItem.value?.color ?? ''
    return (colorMap[rawColor] ?? undefined) as
      | 'primary'
      | 'success'
      | 'info'
      | 'warning'
      | 'danger'
      | undefined
  })
</script>
