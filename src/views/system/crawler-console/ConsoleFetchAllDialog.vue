<template>
  <ElDialog
    :model-value="modelValue"
    title="一键采集 · 范围确认"
    :width="dialogWidth"
    top="12vh"
    append-to-body
    :close-on-click-modal="false"
    class="console-fetch-all-dialog"
    @update:model-value="emit('update:modelValue', $event)"
    @open="handleOpen"
  >
    <div class="console-fetch-all-dialog__hint">
      <ElAlert type="info" show-icon :closable="false">
        <template #title
          >默认仅勾选空闲源；运行中的源不可勾选，采集完成后可在状态表查看进度。</template
        >
      </ElAlert>
    </div>

    <div class="console-fetch-all-dialog__groups">
      <section
        v-for="group in groups"
        :key="group.domainKey"
        class="console-fetch-all-dialog__group"
        :aria-label="group.label"
      >
        <header class="console-fetch-all-dialog__group-header">
          <ArtSvgIcon :icon="group.icon" aria-hidden="true" />
          <span class="text-sm font-medium text-g-800">{{ group.label }}</span>
          <span class="text-xs text-g-600">{{ group.items.length }} 源</span>
        </header>
        <div class="console-fetch-all-dialog__items">
          <label
            v-for="item in group.items"
            :key="item.key"
            class="console-fetch-all-dialog__item"
            :class="{ 'is-disabled': item.checkboxDisabled }"
          >
            <input
              v-model="checked[item.key]"
              type="checkbox"
              :disabled="item.checkboxDisabled"
              :aria-label="item.name"
            />
            <span class="console-fetch-all-dialog__item-name">{{ item.name }}</span>
            <ElTag v-if="item.running" size="small" type="warning" effect="light">运行中</ElTag>
            <ElTag
              v-if="!item.stopSupported"
              size="small"
              type="info"
              effect="plain"
              class="console-fetch-all-dialog__stop-note"
            >
              不支持单独停止
            </ElTag>
          </label>
        </div>
      </section>

      <ElEmpty v-if="groups.length === 0" :image-size="60" description="暂无已启用的数据源" />
    </div>

    <template #footer>
      <div class="console-fetch-all-dialog__footer">
        <span class="text-xs text-g-600">
          已选 {{ selectedCount }} 项，确认后按域分发采集任务
        </span>
        <div class="flex items-center gap-2">
          <ElButton ref="cancelButtonRef" @click="emit('update:modelValue', false)">取消</ElButton>
          <ElButton
            type="primary"
            :disabled="selectedCount === 0"
            :loading="submitting"
            @click="handleConfirm"
          >
            开始采集
          </ElButton>
        </div>
      </div>
    </template>
  </ElDialog>
</template>

<script setup lang="ts">
  import { computed, nextTick, reactive, ref, watch } from 'vue'
  import { ElMessage } from 'element-plus'
  import { CG_FETCH_ALL_KEY, supportsIndividualStop } from './composables/useConsoleSourceActions'
  import type { ConsoleSourceDescriptor } from './composables/console-source-registry'

  const props = defineProps<{
    modelValue: boolean
    /** 全量源描述符（viewModel.sources），内部按域分组 */
    sources: ConsoleSourceDescriptor[]
  }>()

  const emit = defineEmits<{
    (e: 'update:modelValue', value: boolean): void
    (e: 'confirm', keys: string[]): void
  }>()

  const dialogWidth = 'min(560px, calc(100vw - 32px))'
  const cancelButtonRef = ref<{ focus?: () => void } | null>(null)
  const submitting = ref(false)
  const checked = reactive<Record<string, boolean>>({})

  interface FetchItem {
    key: string
    name: string
    running: boolean
    stopSupported: boolean
    checkboxDisabled: boolean
  }

  const DOMAIN_GROUP_META: Array<{ domainKey: string; label: string; icon: string }> = [
    { domainKey: 'article', label: '资讯采集', icon: 'ri:newspaper-line' },
    { domainKey: 'market-price', label: '核心价格源', icon: 'ri:price-tag-3-line' },
    { domainKey: 'customs', label: '海关数据', icon: 'ri:file-search-line' },
    { domainKey: 'mini-program', label: '小程序', icon: 'ri:smartphone-line' },
    { domainKey: 'cg-global', label: 'Cattle Global', icon: 'ri:earth-line' }
  ]

  const groups = computed<
    Array<{ domainKey: string; label: string; icon: string; items: FetchItem[] }>
  >(() => {
    const enabled = props.sources.filter((s) => s.enabled)
    return DOMAIN_GROUP_META.map((meta) => {
      const bucket = enabled.filter((s) => s.domainKey === meta.domainKey)
      if (bucket.length === 0) return { ...meta, items: [] }
      if (meta.domainKey === 'cg-global') {
        // CG 整组聚合为 1 个勾选项（走 startCGDDDFetchAll 子集契约）
        const anyRunning = bucket.some((s) => s.state === 'running' || s.state === 'starting')
        return {
          ...meta,
          items: [
            {
              key: CG_FETCH_ALL_KEY,
              name: `全部 CG 源（${bucket.length} 个）`,
              running: anyRunning,
              stopSupported: false,
              checkboxDisabled: anyRunning
            }
          ]
        }
      }
      return {
        ...meta,
        items: bucket.map((s) => ({
          key: s.nativeKey,
          name: s.name,
          running: s.state === 'running' || s.state === 'starting',
          stopSupported: supportsIndividualStop(s),
          checkboxDisabled: s.state === 'running' || s.state === 'starting'
        }))
      }
    }).filter((group) => group.items.length > 0)
  })

  const selectedCount = computed(() => Object.values(checked).filter(Boolean).length)

  /** 默认仅勾选 IDLE 源；warn_auth / error / disabled 不自动勾选 */
  function syncDefaults(): void {
    for (const group of groups.value) {
      for (const item of group.items) {
        if (item.key === CG_FETCH_ALL_KEY) {
          checked[item.key] = !item.running
          continue
        }
        const source = props.sources.find((s) => s.nativeKey === item.key)
        checked[item.key] = source?.state === 'idle'
      }
    }
  }

  function handleOpen(): void {
    syncDefaults()
    void nextTick(() => cancelButtonRef.value?.focus?.())
  }

  function handleConfirm(): void {
    const keys = Object.entries(checked)
      .filter(([, value]) => value)
      .map(([key]) => key)
    if (keys.length === 0) {
      ElMessage.info('请至少勾选一个数据源')
      return
    }
    submitting.value = true
    emit('confirm', keys)
  }

  watch(
    () => props.modelValue,
    (visible) => {
      if (!visible) submitting.value = false
    }
  )

  defineExpose({ finishSubmit: () => (submitting.value = false) })
</script>

<style scoped lang="scss">
  .console-fetch-all-dialog__hint {
    margin-bottom: 12px;
  }

  .console-fetch-all-dialog__groups {
    display: flex;
    flex-direction: column;
    gap: 16px;
    max-height: 52vh;
    padding-right: 4px;
    overflow-y: auto;
  }

  .console-fetch-all-dialog__group-header {
    display: flex;
    gap: 8px;
    align-items: center;
    padding-bottom: 8px;
    margin-bottom: 8px;
    border-bottom: 1px solid var(--el-card-border-color);
  }

  .console-fetch-all-dialog__items {
    display: grid;
    grid-template-columns: repeat(auto-fill, minmax(220px, 1fr));
    gap: 8px;
  }

  .console-fetch-all-dialog__item {
    display: flex;
    gap: 8px;
    align-items: center;
    padding: 4px 8px;
    cursor: pointer;
    border: 1px solid var(--el-card-border-color);
    border-radius: var(--radius-md);

    &.is-disabled {
      cursor: not-allowed;
      opacity: 0.6;
    }

    input[type='checkbox'] {
      accent-color: var(--art-primary);
    }
  }

  .console-fetch-all-dialog__item-name {
    flex: 1;
    min-width: 0;
    overflow: hidden;
    font-size: 12px;
    color: var(--art-gray-800);
    text-overflow: ellipsis;
    white-space: nowrap;
  }

  .console-fetch-all-dialog__stop-note {
    flex-shrink: 0;
  }

  .console-fetch-all-dialog__footer {
    display: flex;
    gap: 12px;
    align-items: center;
    justify-content: space-between;
  }
</style>
