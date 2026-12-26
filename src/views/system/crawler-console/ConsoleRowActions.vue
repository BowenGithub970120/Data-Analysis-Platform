<template>
  <div ref="root" class="cc-row-actions" :class="{ 'is-compact': isCompact }">
    <span v-for="item in flatItems" :key="item.action" class="cc-row-actions__cell">
      <button
        v-auth="item.authKey"
        v-bind="btnAttrs(item)"
        class="cc-row-actions__btn"
        :class="{ 'is-disabled': item.disabled }"
        @click="handleClick(item.action)"
      >
        {{ item.label }}
      </button>
      <span v-if="item.reason" :id="item.reasonId" class="cc-row-actions__sr">{{
        item.reason
      }}</span>
    </span>

    <button
      v-if="isCompact"
      ref="moreBtn"
      type="button"
      class="cc-row-actions__more"
      :aria-expanded="menuOpen"
      :aria-controls="menuId"
      @click="toggleMenu"
    >
      更多 ▾
    </button>

    <div
      v-if="isCompact"
      v-show="menuOpen"
      :id="menuId"
      ref="menuEl"
      class="cc-row-actions__menu"
      role="group"
      aria-label="更多操作"
      @keydown="onMenuKeydown"
    >
      <span v-for="item in overflowItems" :key="item.action" class="cc-row-actions__cell">
        <button
          v-auth="item.authKey"
          v-bind="btnAttrs(item)"
          class="cc-row-actions__btn"
          :class="{ 'is-disabled': item.disabled }"
          @click="handleClick(item.action)"
        >
          {{ item.label }}
        </button>
        <span v-if="item.reason" :id="item.reasonId" class="cc-row-actions__sr">{{
          item.reason
        }}</span>
      </span>
    </div>
  </div>
</template>

<script setup lang="ts">
  /**
   * ConsoleRowActions — 行内 7 动作（VISUAL-SPEC §7 / UX-SPEC §3.3）
   *
   * 独占「可见性 + 禁用判定」：visibleActions / actionTooltip / isActionDisabled
   * 三段逻辑整段搬入 `console-row-actions.ts`（纯函数，B1~B12 边界逐条可单测）。
   *
   * - 桌面：全部动作平铺，轻量文字链（12px/16px、无边框无底色、min-height 28px）
   * - 窄屏（≤480px）或 compact：保留「定位 / 日志」2 个高频动作常显，其余收进「更多 ▾」
   * - 禁用态：aria-disabled + title + aria-describedby；按钮**仍可聚焦**（读屏用户需听到原因），
   *   点击被拦截但不触发动作
   * - 权限：每个动作按 row.vAuth[action] 挂 v-auth，无权即不渲染（不留空按钮）
   */
  import { computed, onBeforeUnmount, onMounted, ref, useId, watch } from 'vue'
  import type { ConsoleActionKey, ConsoleTableRow } from './composables/console-source-registry'
  import type { ConsoleConfigTarget } from './console-price-sub'
  import {
    actionAuthKey,
    actionLabel,
    actionTooltip,
    isActionDisabled,
    resolveActionTarget,
    visibleActions
  } from './console-row-actions'

  const props = withDefaults(
    defineProps<{
      row: ConsoleTableRow
      /** 强制收进「更多 ▾」（窄容器场景，与视口宽度无关） */
      compact?: boolean
    }>(),
    { compact: false }
  )

  const emit = defineEmits<{
    (
      e: 'action',
      payload: {
        action: ConsoleActionKey
        row: ConsoleTableRow
        /** 动作落点：config → 呈现层覆盖表；auth → mooket-auth 域；其余 null */
        target: ConsoleConfigTarget | null
      }
    ): void
  }>()

  interface ActionItem {
    action: ConsoleActionKey
    label: string
    authKey: string | undefined
    disabled: boolean
    reason: string
    reasonId: string
  }

  const uid = useId()
  const root = ref<HTMLElement | null>(null)
  const moreBtn = ref<HTMLButtonElement | null>(null)
  const menuEl = ref<HTMLElement | null>(null)
  const menuOpen = ref(false)
  const narrow = ref(false)
  let mql: MediaQueryList | null = null

  const isCompact = computed(() => props.compact || narrow.value)
  const menuId = computed(() => `cc-row-actions-${uid}-menu`)

  const allItems = computed<ActionItem[]>(() =>
    visibleActions(props.row).map((action) => {
      const reason = actionTooltip(props.row, action)
      return {
        action,
        label: actionLabel(action),
        authKey: actionAuthKey(props.row, action),
        disabled: isActionDisabled(props.row, action),
        reason,
        reasonId: `cc-row-actions-${uid}-${action}-why`
      }
    })
  )

  /** 窄屏只常显前 2 个（定位 / 日志），其余进「更多 ▾」 */
  const flatItems = computed(() => (isCompact.value ? allItems.value.slice(0, 2) : allItems.value))
  const overflowItems = computed(() => (isCompact.value ? allItems.value.slice(2) : []))

  function btnAttrs(item: ActionItem): Record<string, string | undefined> {
    return {
      type: 'button',
      'aria-disabled': item.disabled ? 'true' : undefined,
      'aria-describedby': item.disabled ? item.reasonId : undefined,
      title: item.reason || undefined
    }
  }

  function handleClick(action: ConsoleActionKey): void {
    const item = allItems.value.find((entry) => entry.action === action)
    if (item?.disabled) return
    if (isCompact.value) closeMenu(false)
    emit('action', { action, row: props.row, target: resolveActionTarget(props.row, action) })
  }

  function closeMenu(restoreFocus: boolean): void {
    if (!menuOpen.value) return
    menuOpen.value = false
    if (restoreFocus) moreBtn.value?.focus()
  }

  function toggleMenu(): void {
    menuOpen.value = !menuOpen.value
    if (!menuOpen.value) return
    void Promise.resolve().then(() => {
      menuEl.value?.querySelector<HTMLButtonElement>('button')?.focus()
    })
  }

  function onMenuKeydown(event: KeyboardEvent): void {
    if (event.key === 'Escape') {
      event.preventDefault()
      closeMenu(true)
      return
    }
    if (event.key !== 'ArrowDown' && event.key !== 'ArrowUp') return
    const buttons = Array.from(menuEl.value?.querySelectorAll<HTMLButtonElement>('button') ?? [])
    if (!buttons.length) return
    event.preventDefault()
    const index = buttons.indexOf(document.activeElement as HTMLButtonElement)
    const offset = event.key === 'ArrowDown' ? 1 : -1
    const next = (index + offset + buttons.length) % buttons.length
    buttons[next]?.focus()
  }

  function onDocumentPointer(event: MouseEvent): void {
    if (!root.value?.contains(event.target as Node)) closeMenu(false)
  }

  function syncNarrow(event: MediaQueryListEvent | MediaQueryList): void {
    narrow.value = event.matches
  }

  onMounted(() => {
    if (typeof window === 'undefined' || typeof window.matchMedia !== 'function') return
    mql = window.matchMedia('(max-width: 480px)')
    syncNarrow(mql)
    mql.addEventListener('change', syncNarrow)
  })

  onBeforeUnmount(() => {
    mql?.removeEventListener('change', syncNarrow)
    document.removeEventListener('click', onDocumentPointer, true)
  })

  watch(menuOpen, (open) => {
    if (open) document.addEventListener('click', onDocumentPointer, true)
    else document.removeEventListener('click', onDocumentPointer, true)
  })

  watch(isCompact, (compact) => {
    if (!compact) menuOpen.value = false
  })
</script>

<style scoped lang="scss" src="./console-row-actions.scss"></style>
