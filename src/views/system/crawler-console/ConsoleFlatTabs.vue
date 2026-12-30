<template>
  <div
    ref="root"
    class="cc-tabs"
    :class="{ 'cc-tabs--vertical': vertical }"
    role="tablist"
    :aria-label="ariaLabel"
  >
    <button
      v-for="tab in tabs"
      :id="tabId(tab.key)"
      :key="tab.key"
      type="button"
      role="tab"
      class="cc-tab"
      :aria-selected="tab.key === modelValue"
      :aria-controls="panelId"
      :tabindex="tab.key === modelValue ? 0 : -1"
      :data-tab="tab.key"
      @click="select(tab.key)"
      @keydown="onKeydown($event, tab.key)"
    >
      <span>{{ tab.label }}</span>
      <span v-if="tab.count !== undefined" class="cc-tab__count font-mono">{{ tab.count }}</span>
      <span v-if="tab.dirty" class="cc-tab__dirty" title="有未保存修改">·</span>
    </button>
  </div>
</template>

<script setup lang="ts">
  /**
   * ConsoleFlatTabs — 扁平域 Tab（VISUAL-SPEC §8 / UX-SPEC §4.1）
   *
   * 域切换与设置中心 price 子源切换共用；不使用 ElTabs 默认样式
   * （EP 激活条更粗、带额外内边距与动画，破坏扁平语言）。
   *
   * - role="tablist" + <button role="tab" aria-selected>
   * - roving tabindex：仅激活项 tabindex=0，其余 -1
   * - 键盘：←/→ 循环移动并立即激活；Home/End 跳首尾；方向键切换后焦点留在 tab 按钮上
   * - 选中态 = 主色文字 + 2px 发光下划线（对齐 demo .tab.is-active）
   */
  import { computed, ref } from 'vue'

  const props = withDefaults(
    defineProps<{
      tabs: Array<{ key: string; label: string; count?: number; dirty?: boolean }>
      modelValue: string
      /** tablist 的无障碍名称，如「数据源域」「核心价格子源」 */
      ariaLabel?: string
      /** tab id 前缀（同一页面出现多组 tab 时必须区分） */
      idPrefix?: string
      /** 面板 id，供 aria-controls 指向 */
      panelId?: string
      /** 竖排 nav（设置中心 6 域）：↑/↓ 循环 + 2px 主色左条选中语言（VISUAL-SPEC §12） */
      vertical?: boolean
    }>(),
    {
      ariaLabel: '切换选项卡',
      idPrefix: 'cc-tab',
      panelId: undefined,
      vertical: false
    }
  )

  const emit = defineEmits<{
    (e: 'update:modelValue', value: string): void
    (e: 'change', value: string): void
  }>()

  const root = ref<HTMLElement | null>(null)

  const tabId = (key: string) => `${props.idPrefix}-${key}`

  const orderedKeys = computed(() => props.tabs.map((tab) => tab.key))

  function select(key: string): void {
    if (key === props.modelValue) return
    emit('update:modelValue', key)
    emit('change', key)
  }

  function focusTab(key: string): void {
    const el = root.value?.querySelector<HTMLElement>(`[data-tab="${key}"]`)
    el?.focus()
  }

  function onKeydown(event: KeyboardEvent, currentKey: string): void {
    const keys = orderedKeys.value
    if (!keys.length) return
    const index = keys.indexOf(currentKey)
    const forward = props.vertical ? 'ArrowDown' : 'ArrowRight'
    const backward = props.vertical ? 'ArrowUp' : 'ArrowLeft'
    let next = -1
    if (event.key === forward) next = (index + 1) % keys.length
    else if (event.key === backward) next = (index - 1 + keys.length) % keys.length
    else if (event.key === 'Home') next = 0
    else if (event.key === 'End') next = keys.length - 1
    if (next < 0) return
    event.preventDefault()
    const key = keys[next]
    select(key)
    focusTab(key)
  }
</script>

<style scoped lang="scss">
  .cc-tabs {
    display: flex;
    gap: 4px;
    padding: 8px 12px 0;
    overflow-x: auto;
    border-bottom: 1px solid var(--cc-border-soft);
    scrollbar-width: thin;
  }

  .cc-tab {
    position: relative;
    display: inline-flex;
    gap: 4px;
    align-items: center;
    min-height: 32px;
    padding: 0 12px;
    font-size: 12px;
    font-weight: 600;
    color: var(--cc-ink-3);
    white-space: nowrap;
    cursor: pointer;
    background: transparent;
    border: 0;
    border-radius: var(--radius-sm) var(--radius-sm) 0 0;
    transition:
      color 160ms ease,
      background-color 160ms ease;
  }

  .cc-tab:hover {
    color: var(--cc-ink-1);
    background: var(--cc-surface-3);
  }

  .cc-tab:focus-visible {
    outline: 2px solid var(--cc-accent);
    outline-offset: 2px;
  }

  /* 选中态：主色文字 + 2px 发光下划线（对齐 demo .tab.is-active，不铺背景块） */
  .cc-tab[aria-selected='true'] {
    color: var(--cc-accent-text);
  }

  .cc-tab[aria-selected='true']::after {
    position: absolute;
    right: 8px;
    bottom: -1px;
    left: 8px;
    height: 2px;
    content: '';
    background: var(--cc-accent);
    border-radius: var(--radius-sm);
    box-shadow: 0 0 10px var(--cc-accent);
  }

  .cc-tab__count {
    padding: 0 4px;
    margin-left: 4px;
    font-family: var(--cc-font-mono);
    font-size: 9px;
    font-variant-numeric: tabular-nums;
    color: var(--cc-ink-3);
    background: var(--cc-surface-4);
    border-radius: var(--radius-sm);
  }

  /* dirty 标记：中性墨「·」，不占用状态色（VISUAL-SPEC §12：dirty 是导航态非告警态） */
  .cc-tab__dirty {
    margin-left: 4px;
    font-weight: 700;
    color: var(--cc-ink-3, var(--cc-ink-2));
  }

  /* 竖排 nav（设置中心 6 域）：选中 = 左侧 2px 主色条 + 600 字重 */
  .cc-tabs--vertical {
    flex-direction: column;
    overflow-x: visible;
    border-bottom: 0;
  }

  .cc-tabs--vertical .cc-tab {
    justify-content: flex-start;
    width: 100%;
    min-height: 36px;
    padding: 0 20px;
    font-size: 14px;
    text-align: left;
    border-bottom: 0;
    border-left: 2px solid transparent;
  }

  .cc-tabs--vertical .cc-tab[aria-selected='true'] {
    font-weight: 600;
    color: var(--cc-ink-1);
    border-left-color: var(--cc-accent);
  }

  @media (forced-colors: active) {
    .cc-tabs--vertical .cc-tab[aria-selected='true'] {
      border-left-color: Highlight;
    }
  }

  @media (forced-colors: active) {
    .cc-tab[aria-selected='true'] {
      color: CanvasText;
      border-bottom-color: Highlight;
    }
  }
</style>
