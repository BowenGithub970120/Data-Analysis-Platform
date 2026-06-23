<template>
  <div class="model-visibility-chips">
    <div class="model-visibility-chips__header">
      <span class="model-visibility-chips__label">参与对比的模型</span>
      <span class="model-visibility-chips__count"
        >已选 {{ visibleCount }} / {{ candidateModelKeys.length }}</span
      >
      <ElButton
        link
        size="small"
        type="primary"
        :disabled="candidateModelKeys.length === 0"
        @click="onToggleAll"
      >
        {{ isAllVisible ? '全不选' : '全选' }}
      </ElButton>
      <ElButton
        link
        size="small"
        type="info"
        :disabled="candidateModelKeys.length === 0"
        @click="resetToDefault"
      >
        重置
      </ElButton>
    </div>
    <div class="model-visibility-chips__list">
      <ElCheckTag
        v-for="key in candidateModelKeys"
        :key="key"
        :checked="visibleSet.has(key)"
        :style="chipStyle(key)"
        class="model-visibility-chip"
        @change="toggleModel(key)"
      >
        <span class="model-visibility-chip__dot" :style="dotStyle(key)"></span>
        <span class="model-visibility-chip__name">{{ labelOf(key) }}</span>
      </ElCheckTag>
    </div>
  </div>
</template>

<script setup lang="ts">
  import { computed } from 'vue'
  import { ElCheckTag, ElButton } from 'element-plus'

  const props = defineProps<{
    candidateModelKeys: string[]
    visibleModelKeys: Set<string>
    colorOf: (key: string) => string
    labelOf: (key: string) => string
    isAllVisible: boolean
  }>()

  const emit = defineEmits<{
    (e: 'toggle-model', key: string): void
    (e: 'toggle-all', visible: boolean): void
    (e: 'reset'): void
  }>()

  const visibleSet = computed(() => props.visibleModelKeys)
  const visibleCount = computed(() => props.visibleModelKeys.size)

  function toggleModel(key: string) {
    emit('toggle-model', key)
  }
  function onToggleAll() {
    emit('toggle-all', !props.isAllVisible)
  }
  function resetToDefault() {
    emit('reset')
  }

  function chipStyle(key: string) {
    const color = props.colorOf(key)
    const visible = props.visibleModelKeys.has(key)
    return {
      borderColor: color,
      backgroundColor: visible ? `color-mix(in srgb, ${color} 18%, transparent)` : 'transparent',
      color: visible ? color : 'var(--el-text-color-secondary)'
    }
  }
  function dotStyle(key: string) {
    return { backgroundColor: props.colorOf(key) }
  }
</script>

<style lang="scss" scoped>
  .model-visibility-chips {
    display: flex;
    flex-direction: column;
    gap: 8px;
    padding: 10px 12px;
    border: 1px solid var(--el-border-color-lighter);
    border-radius: 6px;
    background: var(--el-fill-color-blank);

    &__header {
      display: flex;
      align-items: center;
      gap: 12px;
      font-size: 12px;
    }
    &__label {
      font-weight: 600;
      color: var(--el-text-color-primary);
    }
    &__count {
      color: var(--el-text-color-secondary);
      font-size: 12px;
    }
    &__list {
      display: flex;
      flex-wrap: wrap;
      gap: 6px;
    }
  }

  .model-visibility-chip {
    display: inline-flex;
    align-items: center;
    gap: 4px;
    font-size: 12px;
    line-height: 1.2;
    padding: 2px 8px;

    &__dot {
      width: 8px;
      height: 8px;
      border-radius: 50%;
      display: inline-block;
    }
    &__name {
      white-space: nowrap;
    }
  }
</style>
