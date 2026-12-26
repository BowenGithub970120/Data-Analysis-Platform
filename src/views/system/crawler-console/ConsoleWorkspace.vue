<template>
  <div class="console-workspace">
    <div class="console-workspace__col">
      <ConsoleCrawlerColumn @open-settings="forwardOpenSettings" />
    </div>

    <div class="console-workspace__col">
      <ConsoleFlatTabs
        v-model="innerTab"
        class="console-workspace__tabs"
        :tabs="rightTabs"
        aria-label="数据源域"
        id-prefix="cc-domain-tab"
        panel-id="cc-domain-panel"
      />
      <ConsoleDomainPanel
        class="console-workspace__panel"
        :domain-key="innerTab"
        :title="activeTabLabel"
        role="tabpanel"
      >
        <component :is="activeBody" v-if="activeBody" @open-settings="forwardOpenSettings" />
        <div v-else-if="isOtherTab" class="console-workspace__empty">
          <span>其他数据源暂无配置面板</span>
          <ElButton size="small" @click="innerTab = 'market-price'">返回采集任务</ElButton>
        </div>
      </ConsoleDomainPanel>
    </div>
  </div>
</template>

<script setup lang="ts">
  /**
   * ConsoleWorkspace — 左 5 / 右 7 编排壳（SPEC §0.5.3，纯容器 ≤300）
   * 左栏 = ConsoleCrawlerColumn（资讯）；右栏 = ConsoleFlatTabs 切域 + 域面板路由。
   * 旧版的 :category-filter 失效透传（C1 裁定）与 ElTabs/溢出下拉一并移除：
   * ConsoleFlatTabs 横向滚动天然容纳全部域，定位不再需要「切进可见 tab」的溢出分支。
   */
  import { computed } from 'vue'
  import type { Component } from 'vue'
  import ConsoleCrawlerColumn from './ConsoleCrawlerColumn.vue'
  import ConsoleFlatTabs from './ConsoleFlatTabs.vue'
  import ConsoleDomainPanel from './ConsoleDomainPanel.vue'
  import ConsoleMooketPanel from './ConsoleMooketPanel.vue'
  import ConsoleCustomsPanel from './ConsoleCustomsPanel.vue'
  import ConsoleMiniPanel from './ConsoleMiniPanel.vue'
  import ConsoleCgPanel from './ConsoleCgPanel.vue'
  import { CONSOLE_DOMAINS } from './composables/console-domain-catalog'
  import {
    DEFAULT_DOMAIN_ICON,
    OTHER_DOMAIN_KEY,
    OTHER_DOMAIN_LABEL,
    type ConsoleRegistryViewModel
  } from './composables/console-source-registry'

  const props = withDefaults(
    defineProps<{
      activeTab?: string
      viewModel?: ConsoleRegistryViewModel | null
    }>(),
    { activeTab: 'market-price', viewModel: null }
  )

  const emit = defineEmits<{
    (e: 'update:activeTab', value: string): void
    (e: 'open-settings', domainKey: string, sub?: string | null): void
  }>()

  /** 6 项漏配降级：body 未登记为 null */
  const DOMAIN_BODIES: Record<string, Component | null> = {
    'market-price': ConsoleMooketPanel,
    customs: ConsoleCustomsPanel,
    'mini-program': ConsoleMiniPanel,
    'cg-global': ConsoleCgPanel
  }

  interface WorkspaceTab {
    key: string
    label: string
  }

  const rightTabs = computed<WorkspaceTab[]>(() => {
    const tabs: WorkspaceTab[] = CONSOLE_DOMAINS.filter((d) => d.domainKey !== 'article').map(
      (domain) => ({ key: domain.domainKey, label: domain.tabLabel || domain.domainKey })
    )
    if (props.viewModel?.sources.some((s) => s.domainKey === OTHER_DOMAIN_KEY)) {
      tabs.push({ key: OTHER_DOMAIN_KEY, label: OTHER_DOMAIN_LABEL })
    }
    return tabs.sort(
      (a, b) =>
        (CONSOLE_DOMAINS.find((d) => d.domainKey === a.key)?.order ?? 999) -
        (CONSOLE_DOMAINS.find((d) => d.domainKey === b.key)?.order ?? 999)
    )
  })

  const DEFAULT_TAB = 'market-price'

  const innerTab = computed({
    get: () => {
      // locateByKey 对 other 域发 'more'（DOMAIN_TO_TAB），映射回真实 other tab
      const wanted =
        props.activeTab === 'more' ? OTHER_DOMAIN_KEY : (props.activeTab ?? DEFAULT_TAB)
      return rightTabs.value.some((tab) => tab.key === wanted)
        ? wanted
        : (rightTabs.value[0]?.key ?? DEFAULT_TAB)
    },
    set: (value: string) => emit('update:activeTab', value)
  })

  const activeTabLabel = computed(
    () => rightTabs.value.find((tab) => tab.key === innerTab.value)?.label ?? ''
  )
  const activeBody = computed(() => DOMAIN_BODIES[innerTab.value] ?? null)
  const isOtherTab = computed(() => innerTab.value === OTHER_DOMAIN_KEY)

  function forwardOpenSettings(domainKey: string, sub?: string | null): void {
    emit('open-settings', domainKey, sub)
  }
</script>

<style scoped lang="scss" src="./styles/console-workspace.scss"></style>
