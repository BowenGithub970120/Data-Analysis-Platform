<template>
  <ElDrawer
    :model-value="modelValue"
    direction="rtl"
    :size="DRAWER_SIZE"
    :with-header="false"
    :close-on-click-modal="false"
    :close-on-press-escape="!saving && !hasAnyDirty"
    class="console-settings-drawer"
    @update:model-value="handleVisibleChange"
    @open="handleOpen"
    @closed="handleClosed"
  >
    <div class="cc-settings" data-testid="console-settings-drawer">
      <div class="cc-settings__layout">
        <nav class="cc-settings__nav" aria-label="设置域导航">
          <ConsoleFlatTabs
            vertical
            :tabs="navTabs"
            :model-value="activeDomain"
            id-prefix="cc-domain-tab"
            aria-label="设置域导航"
            @change="(key: string) => void switchDomain(key)"
          />
        </nav>
        <section class="cc-settings__main" aria-live="polite">
          <div v-if="saveError" class="cc-settings__error" role="alert">
            <span>保存失败：{{ saveError }}。已保留当前输入，可修改后重试。</span>
            <button type="button" class="cc-settings__retry" @click="handleSave">重试</button>
          </div>
          <ConsoleSettingsBody
            v-if="bodyReady"
            ref="bodyRef"
            :active-domain="activeDomain"
            :source-context="sourceContext"
            @dirty-change="setDirty"
            @rules-saved="handleRulesSaved"
          />
        </section>
      </div>
      <footer class="cc-settings__footer">
        <span class="cc-settings__hint">
          {{ activeDescriptor?.effect60s ? '修改后 60 秒内生效' : '保存后立即生效' }}
        </span>
        <div class="cc-settings__footer-actions">
          <ElButton :disabled="saving" @click="requestClose">取消</ElButton>
          <ElButton
            v-auth="'system:crawler-console:save'"
            type="primary"
            :loading="saving"
            @click="handleSave"
          >
            保存配置
          </ElButton>
        </div>
      </footer>
    </div>
  </ElDrawer>
</template>

<script setup lang="ts">
  /**
   * ConsoleSettingsDrawer — 设置中心抽屉壳：只管抽屉壳 + 6 域 nav + 保存/关闭契约，
   * 表单内容交给 ConsoleSettingsBody 分发。契约：E4 草稿归外壳零丢失；§5.4 保存失败不关
   * 抽屉 + 内联错误 + 重试；§5.5 跨域 dirty 文案唯一「保留草稿并切换」；§4.3 焦点归还。
   */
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
  import ConsoleFlatTabs from './ConsoleFlatTabs.vue'
  import ConsoleSettingsBody from './ConsoleSettingsBody.vue'
  import type { ConsoleSourceContext } from './console-price-sub'

  /** 源行「配置/授权」上下文契约（定义于 console-price-sub.ts，此处对外再导出） */
  export type { ConsoleSourceContext } from './console-price-sub'

  interface SettingsBodyApi {
    saveDomain: (domainKey: string) => Promise<void>
    loadActiveDomain: (domainKey: string) => Promise<void>
    focusAnchor: (context: ConsoleSourceContext | null) => Promise<void>
  }

  const DRAWER_SIZE = 'min(1120px, calc(100vw - 32px))'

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

  const activeDomain = ref(props.initialDomain)
  const saving = ref(false)
  /** 保存成功后关闭抽屉的过渡标志：禁止保存流程中弹出切域/关闭确认 */
  const closingAfterSave = ref(false)
  const saveError = ref<string | null>(null)
  const bodyReady = ref(false)
  const bodyRef = ref<SettingsBodyApi | null>(null)
  /** 草稿按域归属外壳，切域/关闭均不清空（E4）；provide 下发避免 body 改写 prop */
  const drafts = reactive<ConsoleSettingsDrafts>({})
  const dirtyMap = reactive<Record<string, boolean>>({})
  provideConsoleSettingsDrafts(drafts)
  let previousFocus: HTMLElement | null = null

  const activeDescriptor = computed<ConsoleSettingsDescriptor | undefined>(() =>
    CONSOLE_SETTINGS_REGISTRY.find((item) => item.domainKey === activeDomain.value)
  )
  const hasAnyDirty = computed(() => Object.values(dirtyMap).some(Boolean))
  const navTabs = computed(() =>
    CONSOLE_SETTINGS_REGISTRY.map((item) => ({
      key: item.domainKey,
      label: item.title,
      dirty: Boolean(dirtyMap[item.domainKey])
    }))
  )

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

  /** §4.3：焦点落到 6 域 nav 的当前项 */
  function focusActiveTab(): void {
    const tab = document.querySelector<HTMLElement>(`[data-tab="${activeDomain.value}"]`)
    tab?.focus({ preventScroll: true })
  }
  async function activateDomain(domainKey: string): Promise<void> {
    saveError.value = null
    await nextTick()
    await bodyRef.value?.loadActiveDomain(domainKey)
    focusActiveTab()
  }

  async function handleOpen(): Promise<void> {
    previousFocus = document.activeElement as HTMLElement | null
    closingAfterSave.value = false
    activeDomain.value = props.sourceContext?.domainKey ?? props.initialDomain
    ensureDraft(activeDomain.value)
    bodyReady.value = true
    await activateDomain(activeDomain.value)
    if (props.sourceContext) await bodyRef.value?.focusAnchor(props.sourceContext)
  }

  function handleClosed(): void {
    bodyReady.value = false
    bodyRef.value = null
    saveError.value = null
    closingAfterSave.value = false
    previousFocus?.focus?.() // §4.3：关闭后焦点归还触发元素
    previousFocus = null
  }
  /** §5.5：跨域 dirty 仅 1 次确认；草稿不清空，切走后 nav dirty 点仍显示 */
  async function switchDomain(domainKey: string): Promise<void> {
    if (saving.value || closingAfterSave.value || domainKey === activeDomain.value) return
    if (dirtyMap[activeDomain.value]) {
      try {
        await ElMessageBox.confirm(
          `「${activeDescriptor.value?.title ?? activeDomain.value}」有未保存修改，切换后草稿会保留，可随时回到本域继续编辑。`,
          '存在未保存修改',
          {
            confirmButtonText: '保留草稿并切换',
            cancelButtonText: '留在本域',
            type: 'warning',
            autofocus: false
          }
        )
      } catch {
        return
      }
    }
    ensureDraft(domainKey)
    activeDomain.value = domainKey
    await activateDomain(domainKey)
  }

  function handleVisibleChange(value: boolean): void {
    if (saving.value || closingAfterSave.value) return
    if (!value) void requestClose()
    else emit('update:modelValue', true)
  }

  /** 关闭确认与跨域切域同款语义：确认后草稿保留在 drafts[domainKey]（不丢弃） */
  async function requestClose(): Promise<void> {
    // 保存成功后的关闭不弹 dirty 确认；其它域草稿仍保留在 drafts 中
    if (closingAfterSave.value) {
      emit('update:modelValue', false)
      return
    }
    if (hasAnyDirty.value) {
      try {
        await ElMessageBox.confirm(
          '当前存在跨域未保存的修改，关闭后将保留草稿，是否继续？',
          '放弃未保存的修改？',
          { confirmButtonText: '关闭', cancelButtonText: '继续编辑', type: 'warning' }
        )
      } catch {
        return
      }
    }
    emit('update:modelValue', false)
  }

  function handleRulesSaved(): void {
    emit('saved', 'filter-rules')
  }

  async function handleSave(): Promise<void> {
    if (saving.value || closingAfterSave.value) return
    saving.value = true
    saveError.value = null
    const domainKey = activeDomain.value
    try {
      await bodyRef.value?.saveDomain(domainKey)
      setDirty(domainKey, false)
      emit('saved', domainKey)
      closingAfterSave.value = true
      emit('update:modelValue', false)
    } catch (error: unknown) {
      // §5.4 硬规则：保存失败/超时/409 绝不关抽屉、绝不清空/回滚输入
      saveError.value = error instanceof Error ? error.message : '请求失败，请稍后重试'
    } finally {
      saving.value = false
    }
  }

  defineExpose({ drafts, dirtyMap, setDirty, switchDomain })
</script>

<style scoped lang="scss" src="./styles/console-settings.scss"></style>
<style lang="scss" src="./styles/console-settings-drawer.scss"></style>
