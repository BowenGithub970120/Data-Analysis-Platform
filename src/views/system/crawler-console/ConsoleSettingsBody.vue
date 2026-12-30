<template>
  <div ref="rootEl" class="console-settings-body">
    <!-- ① 资讯调度与翻译 -->
    <div v-show="activeDomain === 'article-schedule'" data-settings-domain="article-schedule">
      <ConsoleSettingsArticle ref="articleRef" @dirty="markDirty('article-schedule')" />
    </div>

    <!-- ①b 资讯数据源明细（独立滚动，不挤压其它设置域） -->
    <div v-show="activeDomain === 'article-sources'" data-settings-domain="article-sources">
      <ConsoleArticleStats ref="articleSourcesRef" />
    </div>

    <!-- ② 核心价格源（6 子源 tab 在域内） -->
    <div v-show="activeDomain === 'core-price'" data-settings-domain="core-price">
      <ConsoleSettingsPrice
        ref="priceRef"
        :sub="sourceContext?.sub ?? null"
        @dirty="markDirty('core-price')"
      />
    </div>

    <!-- ③ 小程序配置 -->
    <div v-show="activeDomain === 'mini-program'" data-settings-domain="mini-program">
      <ConsoleSettingsMini ref="miniRef" @dirty="markDirty('mini-program')" />
    </div>

    <!-- ④ 过滤规则（60 秒生效） -->
    <div v-show="activeDomain === 'filter-rules'" data-settings-domain="filter-rules">
      <ConsoleSettingsFilter
        ref="filterRef"
        @dirty="markDirty('filter-rules')"
        @saved="emit('rules-saved')"
      />
    </div>

    <!-- ⑤ 牧集授权（即时生效） -->
    <div v-show="activeDomain === 'mooket-auth'" data-settings-domain="mooket-auth">
      <ConsoleSettingsMooket ref="mooketRef" />
    </div>
  </div>
</template>

<script setup lang="ts">
  /**
   * ConsoleSettingsBody — 6 域分发壳（纯容器，不含任何表单逻辑）
   *
   * 域路由：article-schedule / article-sources / core-price / mini-program / filter-rules / mooket-auth。
   * 每个域子组件自持加载与保存，并 expose { loadDomain, saveDomain }；
   * 本壳只做 dirty 归集、loadActiveDomain/saveDomain 转发与锚点定位（props down / events up）。
   */
  import { nextTick, onMounted, reactive, ref } from 'vue'
  import ConsoleArticleStats from './ConsoleArticleStats.vue'
  import ConsoleSettingsArticle from './ConsoleSettingsArticle.vue'
  import ConsoleSettingsPrice from './ConsoleSettingsPrice.vue'
  import ConsoleSettingsMini from './ConsoleSettingsMini.vue'
  import ConsoleSettingsFilter from './ConsoleSettingsFilter.vue'
  import ConsoleSettingsMooket from './ConsoleSettingsMooket.vue'
  import type { ConsoleSourceContext } from './ConsoleSettingsDrawer.vue'

  interface SettingsDomainSection {
    loadDomain: () => Promise<void>
    saveDomain: () => Promise<void>
  }

  const props = defineProps<{
    activeDomain: string
    sourceContext?: ConsoleSourceContext | null
  }>()

  const emit = defineEmits<{
    (e: 'dirty-change', domainKey: string, dirty: boolean): void
    (e: 'rules-saved'): void
  }>()

  const rootEl = ref<HTMLElement | null>(null)
  const articleRef = ref<SettingsDomainSection | null>(null)
  const articleSourcesRef = ref<SettingsDomainSection | null>(null)
  const priceRef = ref<SettingsDomainSection | null>(null)
  const miniRef = ref<SettingsDomainSection | null>(null)
  const filterRef = ref<SettingsDomainSection | null>(null)
  const mooketRef = ref<SettingsDomainSection | null>(null)
  const dirtyMap = reactive<Record<string, boolean>>({})

  function markDirty(domainKey: string, dirty = true): void {
    if (dirtyMap[domainKey] === dirty) return
    dirtyMap[domainKey] = dirty
    emit('dirty-change', domainKey, dirty)
  }

  function sectionOf(domainKey: string): SettingsDomainSection | null {
    const sections: Record<string, SettingsDomainSection | null> = {
      'article-schedule': articleRef.value,
      'article-sources': articleSourcesRef.value,
      'core-price': priceRef.value,
      'mini-program': miniRef.value,
      'filter-rules': filterRef.value,
      'mooket-auth': mooketRef.value
    }
    return sections[domainKey] ?? null
  }

  async function loadActiveDomain(domainKey: string): Promise<void> {
    const section = sectionOf(domainKey)
    if (section) await section.loadDomain()
  }

  async function saveDomain(domainKey: string): Promise<void> {
    const section = sectionOf(domainKey)
    if (!section) return
    await section.saveDomain()
    markDirty(domainKey, false)
  }

  function isDirty(domainKey: string): boolean {
    return Boolean(dirtyMap[domainKey])
  }

  function hasAnyDirty(): boolean {
    return Object.values(dirtyMap).some(Boolean)
  }

  /** 按源行入口自动展开分组 + 滚动 + 2s 高亮（语义自旧 body 迁移） */
  async function focusAnchor(context: ConsoleSourceContext | null): Promise<void> {
    if (!context) return
    await nextTick()
    const anchor = context.anchor ?? context.nativeKey ?? context.domainKey ?? ''
    if (!anchor) return
    const escaped = typeof CSS !== 'undefined' && CSS.escape ? CSS.escape(anchor) : anchor
    const target =
      rootEl.value?.querySelector<HTMLElement>(`[data-console-source-key="${escaped}"]`) ??
      rootEl.value?.querySelector<HTMLElement>(`[data-settings-domain="${props.activeDomain}"]`)
    if (!target) return
    target.scrollIntoView({ behavior: 'smooth', block: 'center' })
    target.classList.add('crawler-console-located')
    target.setAttribute('tabindex', '-1')
    target.focus({ preventScroll: true })
    setTimeout(() => target.classList.remove('crawler-console-located'), 2000)
  }

  onMounted(async () => {
    await loadActiveDomain(props.activeDomain)
  })

  defineExpose({ saveDomain, isDirty, hasAnyDirty, focusAnchor, loadActiveDomain })
</script>
