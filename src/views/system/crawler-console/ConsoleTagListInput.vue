<template>
  <div class="cc-tag-list">
    <ElTag
      v-for="(item, i) in modelValue"
      :key="`${item}-${i}`"
      :type="tagType"
      closable
      size="small"
      @close="removeAt(i)"
    >
      {{ item }}
    </ElTag>
    <ElInput
      :model-value="draft"
      :placeholder="placeholder"
      size="small"
      class="cc-tag-list__input"
      @update:model-value="draft = $event"
      @keyup.enter="addItem"
    />
    <ElButton size="small" :aria-label="addLabel" @click="addItem">+</ElButton>
  </div>
</template>

<script setup lang="ts">
  /**
   * ConsoleTagListInput — 标签列表编辑（定时任务时间 / 公众号账号 / 关键词共用）
   * 语义自 CrawlerConfig.vue 迁移：去重校验文案逐字保留。
   */
  import { ref } from 'vue'
  import { ElMessage } from '@/utils/element'

  const props = withDefaults(
    defineProps<{
      modelValue: string[]
      placeholder?: string
      addLabel?: string
      tagType?: 'success' | 'info' | 'warning' | 'danger' | undefined
      /** HH:MM 校验（定时任务用）；false 关闭 */
      timePattern?: boolean
      /** 重复项提示文案（公众号/关键词表单传入逐字原文） */
      dupMessage?: string
    }>(),
    {
      placeholder: '',
      addLabel: '新增',
      tagType: undefined,
      timePattern: false,
      dupMessage: '该项已存在'
    }
  )

  const emit = defineEmits<{
    (e: 'update:modelValue', value: string[]): void
    (e: 'dirty'): void
  }>()

  const draft = ref('')

  function removeAt(index: number): void {
    const next = [...props.modelValue]
    next.splice(index, 1)
    emit('update:modelValue', next)
    emit('dirty')
  }

  function addItem(): void {
    const value = draft.value.trim()
    if (!value) return
    if (props.timePattern && !/^\d{2}:\d{2}$/.test(value)) {
      ElMessage.warning('时间格式应为 HH:MM，例如 09:00')
      return
    }
    if (props.modelValue.includes(value)) {
      ElMessage.warning(props.dupMessage)
      return
    }
    const next = [...props.modelValue, value].sort()
    emit('update:modelValue', next)
    emit('dirty')
    draft.value = ''
  }
</script>

<style scoped lang="scss">
  .cc-tag-list {
    display: flex;
    flex-wrap: wrap;
    gap: 8px;
    align-items: center;
  }

  .cc-tag-list__input {
    width: 96px;
  }

  :focus-visible {
    outline: 2px solid var(--el-color-primary);
    outline-offset: 2px;
  }

  @media (prefers-reduced-motion: reduce) {
    .cc-tag-list * {
      transition-duration: 0.01ms;
      animation-duration: 0.01ms;
    }
  }
</style>
