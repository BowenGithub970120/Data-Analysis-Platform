<template>
  <div>
    <ElAlert
      type="info"
      :closable="false"
      show-icon
      class="cc-price__note"
      title="保存后即时生效；mooket_macro 归属牧集子组，与牧集配置一并保存。"
    />
    <ConsoleFlatTabs
      :tabs="subTabs"
      :model-value="activeSub"
      id-prefix="cc-price-sub"
      aria-label="核心价格子源"
      panel-id="cc-price-sub-panel"
      @change="switchSub"
    />
    <div id="cc-price-sub-panel" role="tabpanel" :aria-labelledby="`cc-price-sub-${activeSub}`">
      <ConsolePriceFormRjs
        v-if="coreForm && activeSub === '肉交所'"
        :config="coreForm.roujiaosuo"
        @dirty="emit('dirty')"
      />
      <ConsolePriceFormBtc
        v-else-if="coreForm && activeSub === '必孚'"
        :config="coreForm.beeftochina"
        @dirty="emit('dirty')"
      />
      <ConsolePriceFormMooket
        v-else-if="coreForm && activeSub === '牧集'"
        :config="coreForm"
        @dirty="emit('dirty')"
      />
      <ConsolePriceFormWechat
        v-else-if="coreForm && activeSub === '公众号价格'"
        :config="coreForm.wechat_price"
        @dirty="emit('dirty')"
      />
      <ConsolePriceFormNxh
        v-else-if="coreForm && activeSub === '牛小号'"
        :config="coreForm.niuxiaohao"
        @dirty="emit('dirty')"
      />
      <div v-else class="cc-settings__desc cc-price__loading">加载中...</div>
    </div>
  </div>
</template>

<script setup lang="ts">
  /**
   * ConsoleSettingsPrice — core-price 域（22 项 + 6 子源，语义自 CrawlerConfig.vue 迁移）
   *
   * 6 子源 tab 复用 ConsoleFlatTabs（UX-SPEC §4.1）；由源行「配置」打开时按
   * PRICE_SUB_OF 预定位到对应子源（props.sub）；子源切换前先 snapshot 当前子源草稿。
   */
  import { computed, onMounted, ref, watch } from 'vue'
  import {
    getCrawlerConfig,
    updateCrawlerConfig,
    type CrawlerConfig as CrawlerConfigType,
    type CrawlerName
  } from '@/api/system/crawler-core'
  import { PRICE_SUB_SOURCES, type PriceSubSource } from './console-price-sub'
  import { PRICE_SUB_NAME_OF, normalizeCrawlerConfig } from './console-price-defaults'
  import { useConsoleSettingsDrafts } from './composables/useConsoleSettingsDraft'
  import ConsoleFlatTabs from './ConsoleFlatTabs.vue'
  import ConsolePriceFormRjs from './ConsolePriceFormRjs.vue'
  import ConsolePriceFormBtc from './ConsolePriceFormBtc.vue'
  import ConsolePriceFormMooket from './ConsolePriceFormMooket.vue'
  import ConsolePriceFormWechat from './ConsolePriceFormWechat.vue'
  import ConsolePriceFormNxh from './ConsolePriceFormNxh.vue'

  const props = withDefaults(defineProps<{ sub?: string | null }>(), { sub: null })
  const emit = defineEmits<{ (e: 'dirty'): void }>()

  const drafts = useConsoleSettingsDrafts()
  const coreConfig = ref<CrawlerConfigType | null>(null)
  const coreForm = ref<CrawlerConfigType | null>(null)
  const activeSub = ref<PriceSubSource>('肉交所')

  const subTabs = computed(() => PRICE_SUB_SOURCES.map((label) => ({ key: label, label })))

  function draftStore(): Record<string, CrawlerConfigType> {
    return ((drafts['core-price']?.bySource ?? {}) as Record<string, CrawlerConfigType>) ?? {}
  }

  /** 当前子源表单快照写入 drafts['core-price'].bySource（E4：切域/关闭零丢失） */
  function snapshotCoreDraft(): void {
    if (!coreForm.value) return
    const bySource = draftStore()
    bySource[activeSub.value] = JSON.parse(JSON.stringify(coreForm.value)) as CrawlerConfigType
    drafts['core-price'] = { ...drafts['core-price'], bySource }
  }

  /** 子源未保存草稿回填（从 bySource 恢复对应子源切片；牧集切片含 macro 一并恢复） */
  function restoreSubDraft(name: CrawlerName): void {
    const saved = draftStore()[activeSub.value]
    if (saved && coreForm.value && saved[name]) {
      Object.assign(coreForm.value[name], saved[name])
    }
    if (activeSub.value === '牧集' && saved?.mooket_macro && coreForm.value) {
      Object.assign(coreForm.value.mooket_macro, saved.mooket_macro)
    }
  }

  function switchSub(sub: string): void {
    if (sub === activeSub.value) return
    snapshotCoreDraft()
    activeSub.value = sub as PriceSubSource
    restoreSubDraft(PRICE_SUB_NAME_OF[sub])
    drafts['core-price'] = { ...drafts['core-price'], active: sub }
  }

  watch(
    () => props.sub,
    (sub) => {
      if (sub && PRICE_SUB_SOURCES.includes(sub as PriceSubSource)) switchSub(sub)
    },
    { immediate: true }
  )

  async function loadDomain(): Promise<void> {
    try {
      const cfg = await getCrawlerConfig()
      coreConfig.value = normalizeCrawlerConfig(cfg)
      coreForm.value = normalizeCrawlerConfig(cfg)
      const draft = drafts['core-price']
      if (draft?.active && typeof draft.active === 'string') {
        activeSub.value = draft.active as PriceSubSource
      }
      // 回填各子源未保存草稿（抽屉重开后恢复）
      const bySource = draftStore()
      for (const sub of Object.keys(bySource)) {
        const name = PRICE_SUB_NAME_OF[sub]
        if (name && bySource[sub][name] && coreForm.value) {
          Object.assign(coreForm.value[name], bySource[sub][name])
        }
      }
    } catch (error: unknown) {
      console.error('[ConsoleSettingsPrice] load error:', error)
    }
  }

  async function saveDomain(): Promise<void> {
    if (!coreConfig.value) throw new Error('核心价格源配置尚未加载，请稍后重试')
    snapshotCoreDraft()
    const bySource = draftStore()
    const full: CrawlerConfigType = JSON.parse(
      JSON.stringify(coreConfig.value)
    ) as CrawlerConfigType
    for (const [sub, snapshot] of Object.entries(bySource)) {
      const name = PRICE_SUB_NAME_OF[sub]
      if (name && full[name]) Object.assign(full[name], snapshot[name])
      // mooket_macro 归属牧集子组，与牧集配置一并保存（提示文案同口径）
      if (sub === '牧集' && full.mooket_macro && snapshot.mooket_macro) {
        Object.assign(full.mooket_macro, snapshot.mooket_macro)
      }
    }
    await updateCrawlerConfig(full)
    coreConfig.value = normalizeCrawlerConfig(full)
    coreForm.value = normalizeCrawlerConfig(full)
    drafts['core-price'] = { bySource: {}, active: activeSub.value }
  }

  onMounted(() => {
    void loadDomain()
  })

  defineExpose({ loadDomain, saveDomain })
</script>

<style scoped lang="scss" src="./styles/console-settings.scss"></style>

<style scoped lang="scss">
  .cc-price__note {
    margin-bottom: 12px;
  }

  .cc-price__loading {
    padding: 24px 0;
    text-align: center;
  }

  :focus-visible {
    outline: 2px solid var(--el-color-primary);
    outline-offset: 2px;
  }

  @media (prefers-reduced-motion: reduce) {
    .cc-price__note,
    .cc-price__loading {
      transition-duration: 0.01ms;
      animation-duration: 0.01ms;
    }
  }
</style>
