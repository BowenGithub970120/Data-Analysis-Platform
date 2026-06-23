<template>
  <div class="sr-inline-field sr-inline-field--tags">
    <label class="quant-label quant-label--prominent">策略标签</label>
    <div class="sr-tags-input">
      <el-tag
        v-for="tag in localTags"
        :key="tag"
        closable
        size="default"
        type="info"
        class="sr-tag"
        @close="handleRemoveTag(tag)"
      >
        {{ tag }}
      </el-tag>
      <el-input
        v-if="showTagInput"
        ref="tagInputRef"
        v-model="newTag"
        size="small"
        class="sr-tag-input"
        placeholder="输入标签后回车"
        @keyup.enter="handleAddTag"
        @blur="handleAddTag"
      />
      <button
        v-else-if="localTags.length < maxTags"
        class="sr-tag-add-btn"
        type="button"
        @click="startAddTag"
      >
        <i class="ri-add-line"></i>
        <span>添加标签</span>
      </button>
    </div>
    <small class="sr-tag-hint">最多 {{ maxTags }} 个标签</small>
  </div>
</template>

<script setup lang="ts">
  import { ref, watch, nextTick } from 'vue'
  import { ElInput } from 'element-plus'

  const props = defineProps<{
    modelValue: string[]
    maxTags?: number
  }>()

  const emit = defineEmits<{
    'update:modelValue': [value: string[]]
  }>()

  const maxTags = props.maxTags ?? 5
  const localTags = ref<string[]>([...props.modelValue])
  const showTagInput = ref(false)
  const newTag = ref('')
  const tagInputRef = ref<InstanceType<typeof ElInput>>()

  // 同步外部变化（加内容比较，避免因 emit 触发的父组件回传造成多余同步）
  watch(
    () => props.modelValue,
    (val) => {
      const same =
        val.length === localTags.value.length && val.every((t, i) => t === localTags.value[i])
      if (!same) {
        localTags.value = [...val]
      }
    },
    { immediate: true }
  )

  // 同步变化到外部
  watch(
    localTags,
    (val) => {
      emit('update:modelValue', [...val])
    },
    { deep: true }
  )

  function handleAddTag(): void {
    const tag = newTag.value.trim()
    if (tag && !localTags.value.includes(tag) && localTags.value.length < maxTags) {
      localTags.value.push(tag)
    }
    newTag.value = ''
    showTagInput.value = false
  }

  function handleRemoveTag(tag: string): void {
    localTags.value = localTags.value.filter((t) => t !== tag)
  }

  function startAddTag(): void {
    showTagInput.value = true
    nextTick(() => tagInputRef.value?.focus())
  }
</script>

<style lang="scss" scoped>
  .sr-inline-field--tags {
    display: flex;
    flex-direction: column;
    gap: 8px;
  }

  .sr-tags-input {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 8px;
    min-height: 32px;
  }

  .sr-tag {
    margin: 0;
  }

  .sr-tag-input {
    width: 120px;
  }

  .sr-tag-add-btn {
    display: inline-flex;
    align-items: center;
    gap: 4px;
    padding: 4px 10px;
    border: 1px dashed var(--sr-border, var(--art-gray-400));
    border-radius: 4px;
    background: transparent;
    color: var(--sr-text-sub, var(--art-gray-600));
    font-size: 12px;
    cursor: pointer;
    transition: all 0.2s;

    &:hover {
      border-color: var(--sr-accent, var(--art-primary));
      color: var(--sr-accent, var(--art-primary));
    }

    i {
      font-size: 14px;
    }
  }

  .sr-tag-hint {
    font-size: 11px;
    color: var(--sr-text-sub, var(--art-gray-500));
  }
</style>
