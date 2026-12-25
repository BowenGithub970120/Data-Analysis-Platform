<template>
  <ElDialog
    :model-value="modelValue"
    :title="`采集设置 · ${activeDescriptor.title}`"
    :width="dialogWidth"
    top="6vh"
    append-to-body
    destroy-on-close
    :close-on-click-modal="false"
    :close-on-press-escape="!saving && !hasAnyDirty"
    class="console-settings-dialog"
    @update:model-value="handleVisibleChange"
    @open="handleOpen"
    @closed="handleClosed"
  >
    <div class="console-settings-dialog__layout" :class="{ 'is-narrow': isNarrow }">
      <nav v-if="!isNarrow" class="console-settings-dialog__nav" aria-label="设置域导航">
        <button
          v-for="item in settingsDomains"
          :key="item.domainKey"
          type="button"
          class="console-settings-dialog__nav-item"
          :class="{ 'is-active': item.domainKey === activeDomain }"
          @click="switchDomain(item.domainKey)"
        >
          <ArtSvgIcon :icon="item.icon" aria-hidden="true" />
          <span class="text-g-700">{{ item.title }}</span>
          <span v-if="dirtyMap[item.domainKey]" class="console-settings-dialog__dirty-dot" />
        </button>
      </nav>

      <section class="console-settings-dialog__content" aria-live="polite">
        <div v-if="isNarrow" class="console-settings-dialog__select-row">
          <label class="text-xs text-g-700" for="console-settings-domain-select">设置域</label>
          <ElSelect
            id="console-settings-domain-select"
            v-model="activeDomain"
            size="small"
            @change="handleNarrowDomainChange"
          >
            <ElOption
              v-for="item in settingsDomains"
              :key="item.domainKey"
              :label="item.title"
              :value="item.domainKey"
            />
          </ElSelect>
        </div>

        <ElAlert
          v-if="saveError"
          type="error"
          show-icon
          :closable="false"
          class="console-settings-dialog__alert"
        >
          <template #title>
            <span>保存失败：{{ saveError }}。已保留当前输入，可修改后重试。</span>
            <ElButton link type="primary" size="small" @click="handleSave">重试</ElButton>
          </template>
        </ElAlert>

        <ConsoleSettingsBody
          v-if="dialogReady"
          ref="bodyRef"
          :active-domain="activeDomain"
          :source-context="sourceContext"
          @dirty-change="setDirty"
          @rules-saved="handleRulesSaved"
        />
      </section>
    </div>

    <template #footer>
      <div class="console-settings-dialog__footer">
        <span class="text-xs text-g-600">
          <template v-if="activeDescriptor.effect60s">修改后 60 秒内生效</template>
          <template v-else>保存后立即生效</template>
        </span>
        <div class="flex items-center gap-2">
          <ElButton ref="cancelButtonRef" :disabled="saving" @click="handleCancel">取消</ElButton>
          <ElButton
            v-auth="'system:crawler-console:save'"
            type="primary"
            :loading="saving"
            @click="handleSave"
          >
            保存配置
          </ElButton>
        </div>
      </div>
    </template>
  </ElDialog>
</template>

<script setup lang="ts">
  import { computed, nextTick, reactive, ref, watch } from 'vue'
  import { ElMessageBox } from 'element-plus'
  import {
    CONSOLE_SETTINGS_REGISTRY,
    type ConsoleSettingsDescriptor
  } from './composables/console-source-registry'
  import {
    provideConsoleSettingsDrafts,
    type ConsoleSettingsDrafts
  } from './composables/useConsoleSettingsDraft'
  import ConsoleSettingsBody from './ConsoleSettingsBody.vue'

  export interface ConsoleSourceContext {
    domainKey?: string
    nativeKey?: string
    group?: string
    anchor?: string
  }

  const props = withDefaults(
    defineProps<{
      modelValue: boolean
      initialDomain?: string
      sourceContext?: ConsoleSourceContext | null
    }>(),
    {
      initialDomain: 'article-schedule',
      sourceContext: null
    }
  )

  const emit = defineEmits<{
    (e: 'update:modelValue', value: boolean): void
    (e: 'saved', domainKey: string): void
    (e: 'dirty-change', domainKey: string, dirty: boolean): void
  }>()

  const settingsDomains = CONSOLE_SETTINGS_REGISTRY
  const activeDomain = ref(props.initialDomain)
  const saving = ref(false)
  const saveError = ref<string | null>(null)
  const dialogReady = ref(false)
  const cancelButtonRef = ref<{ focus?: () => void } | null>(null)
  const bodyRef = ref<{
    saveDomain: (domainKey: string) => Promise<void>
    isDirty: (domainKey: string) => boolean
    hasAnyDirty: () => boolean
    focusAnchor: (context: ConsoleSourceContext | null) => Promise<void>
    loadActiveDomain: (domainKey: string) => Promise<void>
  } | null>(null)
  /** 草稿按域归属外壳，切域不清空；通过 provide 下发，避免 body 直接改写 prop */
  const drafts = reactive<ConsoleSettingsDrafts>({})
  const dirtyMap = reactive<Record<string, boolean>>({})
  provideConsoleSettingsDrafts(drafts)

  const activeDescriptor = computed<ConsoleSettingsDescriptor>(
    () =>
      settingsDomains.find((item) => item.domainKey === activeDomain.value) ??
      settingsDomains[0] ?? {
        domainKey: 'article-schedule',
        title: '资讯调度与翻译',
        icon: 'ri:calendar-schedule-line',
        width: 720,
        effect60s: false
      }
  )

  const isNarrow = computed(() => activeDescriptor.value.width <= 440)
  const dialogWidth = computed(() => `min(${activeDescriptor.value.width}px, calc(100vw - 32px))`)
  const hasAnyDirty = computed(() => Object.values(dirtyMap).some(Boolean))

  watch(
    () => props.initialDomain,
    (value) => {
      if (props.modelValue && value) activeDomain.value = value
    }
  )

  function ensureDraft(domainKey: string): void {
    if (!drafts[domainKey]) drafts[domainKey] = {}
  }

  function setDirty(domainKey: string, dirty: boolean): void {
    if (dirtyMap[domainKey] === dirty) return
    dirtyMap[domainKey] = dirty
    emit('dirty-change', domainKey, dirty)
  }

  async function handleOpen(): Promise<void> {
    const domainFromContext = props.sourceContext?.domainKey
    activeDomain.value = domainFromContext ?? props.initialDomain
    ensureDraft(activeDomain.value)
    dialogReady.value = true
    saveError.value = null
    await nextTick()
    await bodyRef.value?.loadActiveDomain(activeDomain.value)
    if (props.sourceContext) await bodyRef.value?.focusAnchor(props.sourceContext)
    cancelButtonRef.value?.focus?.()
  }

  function handleClosed(): void {
    dialogReady.value = false
    bodyRef.value = null
    saveError.value = null
  }

  async function switchDomain(domainKey: string): Promise<void> {
    if (domainKey === activeDomain.value) return
    ensureDraft(domainKey)
    activeDomain.value = domainKey
    saveError.value = null
    await nextTick()
    await bodyRef.value?.loadActiveDomain(domainKey)
  }

  function handleNarrowDomainChange(value: string): void {
    void switchDomain(value)
  }

  function handleVisibleChange(value: boolean): void {
    if (saving.value) return
    if (!value) {
      void requestClose()
      return
    }
    emit('update:modelValue', true)
  }

  /** 跨域 dirty 仅 1 次确认；草稿保留在外壳，不因关闭而清空 */
  async function requestClose(): Promise<void> {
    if (hasAnyDirty.value) {
      try {
        await ElMessageBox.confirm(
          '当前存在跨域未保存的修改，关闭后将保留草稿，是否继续？',
          '放弃未保存的修改？',
          {
            confirmButtonText: '关闭',
            cancelButtonText: '继续编辑',
            type: 'warning'
          }
        )
      } catch {
        return
      }
    }
    emit('update:modelValue', false)
  }

  function handleCancel(): void {
    void requestClose()
  }

  function handleRulesSaved(): void {
    emit('saved', 'filter-rules')
  }

  async function handleSave(): Promise<void> {
    if (saving.value) return
    saving.value = true
    saveError.value = null
    const domainKey = activeDomain.value
    try {
      await bodyRef.value?.saveDomain(domainKey)
      setDirty(domainKey, false)
      emit('saved', domainKey)
      emit('update:modelValue', false)
    } catch (error: unknown) {
      // 硬规则：保存失败/超时/409 绝不关弹窗、绝不清空/回滚输入
      saveError.value = error instanceof Error ? error.message : '请求失败，请稍后重试'
    } finally {
      saving.value = false
    }
  }

  defineExpose({ drafts, dirtyMap, setDirty, switchDomain })
</script>

<style scoped lang="scss">
  .console-settings-dialog__layout {
    display: flex;
    gap: 16px;
    min-height: 280px;
  }

  .console-settings-dialog__nav {
    display: flex;
    flex-direction: column;
    flex-shrink: 0;
    gap: 4px;
    width: 180px;
    padding-right: 12px;
    border-right: 1px solid var(--el-card-border-color);
  }

  .console-settings-dialog__nav-item {
    display: flex;
    gap: 8px;
    align-items: center;
    width: 100%;
    padding: 8px 12px;
    font-size: 13px;
    text-align: left;
    cursor: pointer;
    background: transparent;
    border: none;
    border-radius: var(--radius-md);
  }

  .console-settings-dialog__nav-item:hover {
    background: var(--art-hover-color);
  }

  .console-settings-dialog__nav-item.is-active {
    color: var(--el-color-primary);
    background: var(--art-active-color);
  }

  .console-settings-dialog__dirty-dot {
    width: 6px;
    height: 6px;
    margin-left: auto;
    background: var(--el-color-warning);
    border-radius: var(--radius-sm);
  }

  .console-settings-dialog__content {
    flex: 1;
    min-width: 0;
  }

  .console-settings-dialog__select-row {
    display: flex;
    gap: 8px;
    align-items: center;
    margin-bottom: 12px;
  }

  .console-settings-dialog__alert {
    margin-bottom: 12px;
  }

  .console-settings-dialog__placeholder {
    display: flex;
    align-items: center;
    justify-content: center;
    min-height: 220px;
  }

  .console-settings-dialog__footer {
    display: flex;
    gap: 12px;
    align-items: center;
    justify-content: space-between;
  }
</style>
