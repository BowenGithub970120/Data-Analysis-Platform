/**
 * console-locate — 「定位」三步联动（E3：切域 Tab → 滚动工作区源块 → 2s 高亮 + focus）
 *
 * 从 index.vue 原样迁出的编排层逻辑（index 需 ≤250 行），数据契约不变：
 * 只读 viewModel / activeTab，调 requestConsoleLocate（composables 不改）。
 * 2s 高亮样式见 index.vue 全局块 `.crawler-console-located`（现网保留，勿删）。
 */
import { nextTick, onUnmounted } from 'vue'
import type { Ref } from 'vue'
import type { ConsoleRegistryViewModel } from './composables/console-source-registry'
import { requestConsoleLocate } from './composables/useConsoleLocate'

const DOMAIN_TO_TAB: Record<string, string> = {
  article: 'market-price',
  'market-price': 'market-price',
  customs: 'customs',
  'mini-program': 'mini-program',
  'cg-global': 'cg-global',
  other: 'more'
}

export function createConsoleLocate(deps: {
  viewModel: Ref<ConsoleRegistryViewModel>
  activeTab: Ref<string>
  workspaceAnchor: Ref<HTMLElement | null>
  onEcho?: (text: string) => void
}) {
  let locateHighlightTimer: ReturnType<typeof setTimeout> | null = null
  let locatedElement: HTMLElement | null = null

  function clearLocateHighlight(): void {
    if (locateHighlightTimer !== null) clearTimeout(locateHighlightTimer)
    locateHighlightTimer = null
    locatedElement?.classList.remove('crawler-console-located')
    locatedElement = null
  }

  onUnmounted(() => clearLocateHighlight())

  async function locateByKey(key: string): Promise<void> {
    const row = deps.viewModel.value.rows.find((item) => item.nativeKey === key || item.key === key)
    if (!row) return
    const sourceKey = row.nativeKey ?? row.key
    deps.activeTab.value = DOMAIN_TO_TAB[row.domainKey] ?? 'more'
    requestConsoleLocate({ key: sourceKey, domainKey: row.domainKey, group: row.group })
    await nextTick()
    await nextTick()
    const container = deps.workspaceAnchor.value
    const escaped = typeof CSS !== 'undefined' && CSS.escape ? CSS.escape(sourceKey) : sourceKey
    const target =
      container?.querySelector<HTMLElement>(`[data-console-source-key="${escaped}"]`) ??
      container?.querySelector<HTMLElement>(`[data-console-domain="${deps.activeTab.value}"]`) ??
      container
    clearLocateHighlight()
    target?.scrollIntoView({ behavior: 'smooth', block: 'center' })
    if (target) {
      deps.onEcho?.(`已定位「${row.name}」`)
      locatedElement = target
      target.classList.add('crawler-console-located')
      target.setAttribute('tabindex', '-1')
      target.focus({ preventScroll: true })
      locateHighlightTimer = setTimeout(() => clearLocateHighlight(), 2000)
    }
  }

  return { locateByKey }
}
