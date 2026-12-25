<template>
  <div class="console-workspace grid grid-cols-12 gap-4 items-start">
    <div class="col-span-12 xl:col-span-5 min-w-0">
      <ConsolePanel :title="articleDomain.tabLabel" :icon="articleDomain.icon">
        <CrawlerPanel :category-filter="categoryFilter" />
      </ConsolePanel>
    </div>

    <div class="col-span-12 xl:col-span-7 min-w-0">
      <ConsolePanel title="采集任务分组" icon="ri:layers-line">
        <template #extra>
          <div class="flex items-center gap-2">
            <span class="text-xs text-g-600">{{ allDomainTabs.length }} 个分组</span>
            <ElDropdown
              v-if="overflowTabs.length > 0"
              trigger="click"
              @command="handleOverflowCommand"
            >
              <ElButton size="small" text>
                <ArtSvgIcon icon="ri:more-2-line" class="mr-1" aria-hidden="true" />
                更多分组
              </ElButton>
              <template #dropdown>
                <ElDropdownMenu>
                  <ElDropdownItem
                    v-for="tab in overflowTabs"
                    :key="tab.name"
                    :command="tab.name"
                    :disabled="!tab.component"
                  >
                    <ArtSvgIcon :icon="tab.icon" class="mr-1" aria-hidden="true" />
                    {{ tab.label }}
                  </ElDropdownItem>
                </ElDropdownMenu>
              </template>
            </ElDropdown>
          </div>
        </template>

        <ElTabs
          v-model="innerTab"
          class="console-workspace__tabs"
          lazy
          @keydown.left="handleArrowKey"
          @keydown.right="handleArrowKey"
        >
          <ElTabPane v-for="tab in visibleTabs" :key="tab.name" :label="tab.label" :name="tab.name">
            <template #label>
              <span class="flex items-center gap-1">
                <ArtSvgIcon :icon="tab.icon" aria-hidden="true" />
                {{ tab.label }}
              </span>
            </template>
            <div v-if="tab.component" :data-console-domain="tab.name">
              <component :is="tab.component" />
            </div>
            <ElEmpty v-else :image-size="60">
              <template #description>
                <div class="text-xs text-g-700">{{ tab.label }}暂无配置面板</div>
                <ElButton
                  size="small"
                  class="mt-2"
                  @click="emit('update:activeTab', 'market-price')"
                >
                  返回采集任务
                </ElButton>
              </template>
            </ElEmpty>
          </ElTabPane>
        </ElTabs>
      </ConsolePanel>
    </div>
  </div>
</template>

<script setup lang="ts">
  import { computed, nextTick, watch } from 'vue'
  import type { Component } from 'vue'
  import ConsolePanel from './ConsolePanel.vue'
  import CrawlerPanel from './CrawlerPanel.vue'
  import CrawlerManager from './CrawlerManager.vue'
  import CustomsCrawlerPanel from './CustomsCrawlerPanel.vue'
  import MiniProgramCrawlerPanel from './MiniProgramCrawlerPanel.vue'
  import CattleGlobalPanel from './CattleGlobalPanel.vue'
  import { CONSOLE_DOMAINS } from './composables/console-domain-catalog'
  import {
    DEFAULT_DOMAIN_ICON,
    OTHER_DOMAIN_KEY,
    OTHER_DOMAIN_LABEL,
    type ConsoleDomainDescriptor,
    type ConsoleRegistryViewModel
  } from './composables/console-source-registry'
  import { useConsoleLocateRequest } from './composables/useConsoleLocate'

  interface WorkspaceTab {
    name: string
    label: string
    icon: string
    order: number
    component: Component | null
  }

  const MAX_VISIBLE_TABS = 5

  /** 6 项漏配降级：body 未登记为 null，图标/标签/顺序由 hydrateDomainDescriptor 兜底 */
  const DOMAIN_BODIES: Record<string, Component | null> = {
    'market-price': CrawlerManager,
    customs: CustomsCrawlerPanel,
    'mini-program': MiniProgramCrawlerPanel,
    'cg-global': CattleGlobalPanel
  }

  const props = withDefaults(
    defineProps<{
      activeTab?: string
      viewModel?: ConsoleRegistryViewModel | null
      categoryFilter?: string | null
    }>(),
    { activeTab: 'market-price', viewModel: null, categoryFilter: null }
  )

  const emit = defineEmits<{
    (e: 'update:activeTab', value: string): void
  }>()

  const articleDomain = computed<ConsoleDomainDescriptor>(
    () => CONSOLE_DOMAINS.find((d) => d.domainKey === 'article') ?? CONSOLE_DOMAINS[0]
  )

  const allDomainTabs = computed<WorkspaceTab[]>(() => {
    const tabs: WorkspaceTab[] = CONSOLE_DOMAINS.map((domain) => ({
      name: domain.domainKey,
      label: domain.tabLabel || domain.domainKey,
      icon: domain.icon || DEFAULT_DOMAIN_ICON,
      order: domain.order,
      component: DOMAIN_BODIES[domain.domainKey] ?? null
    }))
    if (props.viewModel?.sources.some((s) => s.domainKey === OTHER_DOMAIN_KEY)) {
      tabs.push({
        name: OTHER_DOMAIN_KEY,
        label: OTHER_DOMAIN_LABEL,
        icon: DEFAULT_DOMAIN_ICON,
        order: 999,
        component: null
      })
    }
    return tabs.sort((a, b) => a.order - b.order)
  })

  const rightTabs = computed(() => allDomainTabs.value.filter((tab) => tab.name !== 'article'))
  const overflowTabs = computed(() => rightTabs.value.slice(MAX_VISIBLE_TABS - 1))
  const visibleTabs = computed(() => {
    const base = rightTabs.value.slice(0, MAX_VISIBLE_TABS - 1)
    const active = overflowTabs.value.find((tab) => tab.name === props.activeTab)
    return active ? [...base, active] : base
  })

  const innerTab = computed({
    get: () => {
      const current = props.activeTab ?? 'market-price'
      return visibleTabs.value.some((tab) => tab.name === current)
        ? current
        : (visibleTabs.value[0]?.name ?? 'market-price')
    },
    set: (value: string) => emit('update:activeTab', value)
  })

  function handleOverflowCommand(command: string): void {
    emit('update:activeTab', command)
  }

  /** 方向键在可见 Tab 间循环；overflow 项由 ElDropdown 独立管理 */
  function handleArrowKey(event: KeyboardEvent): void {
    const list = visibleTabs.value
    if (list.length === 0) return
    const index = list.findIndex((tab) => tab.name === innerTab.value)
    const delta = event.key === 'ArrowRight' ? 1 : -1
    const next = list[(index + delta + list.length) % list.length]
    if (next) {
      event.preventDefault()
      emit('update:activeTab', next.name)
    }
  }

  // 「定位」信号穿透：溢出分组切换到对应 Tab 并滚动高亮
  const locateRequest = useConsoleLocateRequest()
  watch(locateRequest, async (request) => {
    if (!request) return
    const target = allDomainTabs.value.find((tab) => tab.name === request.domainKey)
    if (!target) return
    if (overflowTabs.value.some((tab) => tab.name === target.name)) {
      emit('update:activeTab', target.name)
    }
    await nextTick()
    const escaped = typeof CSS !== 'undefined' && CSS.escape ? CSS.escape(request.key) : request.key
    const node = document.querySelector<HTMLElement>(`[data-console-source-key="${escaped}"]`)
    node?.scrollIntoView({ behavior: 'smooth', block: 'center' })
  })
</script>

<style scoped lang="scss">
  .console-workspace__tabs {
    min-width: 0;
  }

  .console-workspace__tabs :deep(.el-tabs__header) {
    margin-bottom: 12px;
    overflow-x: auto;
    scrollbar-width: thin;
  }

  .console-workspace__tabs :deep(.el-tabs__nav-wrap) {
    overflow-x: auto;
  }

  .console-workspace__tabs :deep(.el-tabs__item) {
    font-size: 13px;
    color: var(--art-gray-700);
    white-space: nowrap;
  }
</style>
