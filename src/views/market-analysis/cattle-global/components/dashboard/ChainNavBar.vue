<!--
  ChainNavBar — 五段式产业链快速导航条

  固定在页面顶部，显示 S1-S5 按钮，点击滚动到对应段。
  使用 IntersectionObserver 高亮当前可视段。
-->
<template>
  <nav v-if="navItems.length > 0" ref="navbarRef" class="chain-navbar">
    <div class="chain-navbar__inner">
      <button
        v-for="item in navItems"
        :key="item.key"
        :class="[
          'chain-navbar__btn',
          `chain-navbar__btn--${item.chain}`,
          { 'chain-navbar__btn--active': activeKey === item.key }
        ]"
        :title="item.title"
        @click="scrollTo(item.key)"
      >
        <span class="chain-navbar__icon" aria-hidden="true">{{ item.icon }}</span>
        <span class="chain-navbar__label">{{ item.label }}</span>
      </button>
    </div>
  </nav>
</template>

<script setup lang="ts">
  /**
   * ChainNavBar — 五段式产业链快速导航条
   *
   * 用法：
   *   <ChainNavBar :sections="USA_CHAIN_SECTIONS" />
   *
   * 工作原理：
   *   1. 从 sections 配置中提取 key/chain/title，生成导航项
   *   2. 点击按钮 → 通过 document.getElementById('chain-section-{key}') 滚动到对应段
   *   3. IntersectionObserver 监听各段在视口中的可见状态，高亮当前段
   */
  import { ref, computed, onMounted, onUnmounted, watch } from 'vue'
  import type { ChainSectionConfig } from './chain-sections'
  import { CHAIN_TYPES } from '../../constants'

  defineOptions({ name: 'ChainNavBar' })

  const props = withDefaults(
    defineProps<{
      sections: ChainSectionConfig[]
      /**
       * 按 chain 分组去重导航项。
       * 当为 true 时，同一 chain 值的多个 section 只显示第一个（作为导航按钮），
       * 点击滚动到该 chain 的第一个 section。用于 Australia 合并场景。
       */
      groupByChain?: boolean
    }>(),
    { groupByChain: false }
  )

  // ── 图标映射（与 ChainSection.vue 的 iconMap 保持一致） ──
  const iconMap: Record<string, string> = {
    [CHAIN_TYPES.FEED]: '🌿',
    [CHAIN_TYPES.LIVE_CATTLE]: '🐂',
    [CHAIN_TYPES.SLAUGHTER]: '🏭',
    [CHAIN_TYPES.BEEF_PRICE]: '💰',
    [CHAIN_TYPES.EXPORT]: '🚢',
    // 巴西/阿根廷 五段（仍用旧 ChainType 值）
    upstream: '🔼',
    midstream: '🏭',
    downstream: '💰',
    trade: '🚢',
    // 气候
    overview: '🔭',
    tropical: '🌴',
    decadal: '🕰️',
    teleconnection: '🔗',
    monitor: '⏱',
    analog: '🔮',
    // 全球
    china: '🇨🇳',
    'balance-sheet': '📊',
    'climate-index': '🌍',
    'trade-flow': '🚢',
    cftc: '📊',
    nass: '🌾',
    'boxed-beef': '🥩',
    'feeder-cattle': '🐂',
    'cold-storage': '🧊',
    'market-depth': '📈',
    drought: '🏜️',
    enso: '🌊',
    amplifier: '🔁',
    regional: '🎯',
    background: '🌡',
    balance: '📊',
    iod: '🌊'
  }

  // ── 导航项 ──
  interface NavItem {
    key: string
    chain: string
    title: string
    label: string
    icon: string
  }

  const navItems = computed<NavItem[]>(() => {
    const seenChains = new Set<string>()
    const filtered = props.groupByChain
      ? props.sections.filter((s) => {
          if (seenChains.has(s.chain)) return false
          seenChains.add(s.chain)
          return true
        })
      : props.sections

    return filtered.map((s) => {
      // 优先使用 navLabel，否则从 title 提取简短标签
      const label =
        s.navLabel || (s.title.length <= 8 ? s.title : s.title.split(' — ')[0] || s.title)
      return {
        key: s.key,
        chain: s.chain,
        title: s.title,
        label,
        icon: iconMap[s.chain] || '⛓'
      }
    })
  })

  // ── 当前激活段 ──
  const activeKey = ref<string>('')
  const navbarRef = ref<HTMLElement | null>(null)
  let scrollContainer: HTMLElement | null = null

  // ── 滚动到指定段 ──
  function scrollTo(key: string): void {
    const el = document.getElementById(`chain-section-${key}`)
    if (!el) return
    const navbarHeight = navbarRef.value?.offsetHeight || 44

    if (scrollContainer) {
      const top = el.offsetTop - navbarHeight - 12
      scrollContainer.scrollTo({ top, behavior: 'smooth' })
    } else {
      const top = el.getBoundingClientRect().top + window.scrollY - navbarHeight - 12
      window.scrollTo({ top, behavior: 'smooth' })
    }
    activeKey.value = key
  }

  // ── IntersectionObserver ──
  let observer: IntersectionObserver | null = null

  function setupObserver(): void {
    cleanupObserver()

    const sectionKeys = props.sections.map((s) => s.key)
    if (sectionKeys.length === 0) return

    const observerOptions: Record<string, unknown> = {
      rootMargin: '-80px 0px -60% 0px',
      threshold: [0, 0.1, 0.25, 0.5]
    }
    if (scrollContainer) {
      observerOptions.root = scrollContainer
    }

    observer = new IntersectionObserver((entries) => {
      // 找出所有当前在视口中的 section
      const visibleEntries = entries.filter((e) => e.isIntersecting)
      if (visibleEntries.length === 0) return

      // 优先选择最靠近顶部的那个（intersectionRatio 最大的）
      visibleEntries.sort((a, b) => b.intersectionRatio - a.intersectionRatio)
      const topEntry = visibleEntries[0]

      // 从 id 中提取 key：chain-section-{key}
      const id = topEntry.target.id
      const key = id.replace(/^chain-section-/, '')
      if (key && sectionKeys.includes(key)) {
        activeKey.value = key
      }
    }, observerOptions)

    // 观察每个 section 元素
    for (const key of sectionKeys) {
      const el = document.getElementById(`chain-section-${key}`)
      if (el) {
        observer.observe(el)
      }
    }
  }

  function cleanupObserver(): void {
    if (observer) {
      observer.disconnect()
      observer = null
    }
  }

  // ── 生命周期 ──
  onMounted(() => {
    // 查找实际滚动容器（项目使用 .page-content 作为滚动区域）
    scrollContainer = navbarRef.value?.closest('.page-content') as HTMLElement | null
    // 延迟一帧，确保 DOM 渲染完成
    requestAnimationFrame(() => {
      setupObserver()
    })
  })

  onUnmounted(() => {
    cleanupObserver()
  })

  // sections 变化时重建 observer
  watch(
    () => props.sections,
    () => {
      requestAnimationFrame(() => {
        setupObserver()
      })
    },
    { deep: true }
  )
</script>

<style scoped lang="scss">
  .chain-navbar {
    position: sticky;
    top: 0;
    z-index: 100;
    width: 100%;
    padding: 8px 0;
    background: var(--default-box-color, #fff);
    box-shadow: 0 2px 8px rgb(0 0 0 / 6%);
  }

  .chain-navbar__inner {
    display: flex;
    gap: 8px;
    overflow-x: auto;
    scrollbar-width: none;

    &::-webkit-scrollbar {
      display: none;
    }

    @media (width <= 767.98px) {
      gap: 6px;
    }
  }

  .chain-navbar__btn {
    display: flex;
    gap: 4px;
    align-items: center;
    height: 36px;
    padding: 6px 14px;
    font-size: 13px;
    font-weight: 500;
    line-height: 1;
    color: var(--el-text-color-secondary, #666);
    white-space: nowrap;
    cursor: pointer;
    user-select: none;
    background: var(--el-fill-color-light, #f5f5f5);
    border: 1px solid transparent;
    border-radius: var(--radius-md, 8px);
    transition:
      background 0.2s ease,
      color 0.2s ease,
      box-shadow 0.2s ease;

    &:hover {
      color: var(--text-primary, #333);
      background: var(--el-fill-color, #ebebeb);
    }

    &:focus-visible {
      outline: 2px solid var(--el-color-primary, #409eff);
      outline-offset: 2px;
    }
  }

  // ── 激活态：使用 ChainType 对应颜色 ──
  .chain-navbar__btn--active {
    color: #fff;
    box-shadow: 0 2px 6px rgb(0 0 0 / 15%);

    &.chain-navbar__btn--feed {
      background: #22c55e;
      border-color: #22c55e;
    }

    &.chain-navbar__btn--live-cattle,
    &.chain-navbar__btn--upstream {
      background: #f97316;
      border-color: #f97316;
    }

    &.chain-navbar__btn--slaughter,
    &.chain-navbar__btn--midstream {
      background: #3b82f6;
      border-color: #3b82f6;
    }

    &.chain-navbar__btn--beef-price,
    &.chain-navbar__btn--downstream {
      background: #eab308;
      border-color: #eab308;
    }

    &.chain-navbar__btn--export,
    &.chain-navbar__btn--trade {
      background: #ef4444;
      border-color: #ef4444;
    }

    // 气候 Tab
    &.chain-navbar__btn--overview {
      background: #06b6d4;
      border-color: #06b6d4;
    }

    &.chain-navbar__btn--tropical {
      background: #ef4444;
      border-color: #ef4444;
    }

    &.chain-navbar__btn--decadal {
      background: #8b5cf6;
      border-color: #8b5cf6;
    }

    &.chain-navbar__btn--teleconnection {
      background: #3b82f6;
      border-color: #3b82f6;
    }

    &.chain-navbar__btn--monitor {
      background: #6b7280;
      border-color: #6b7280;
    }

    &.chain-navbar__btn--analog {
      background: #a855f7;
      border-color: #a855f7;
    }

    // 牧区 Tab
    &.chain-navbar__btn--drought {
      background: #d97706;
      border-color: #d97706;
    }

    // 全球仪表盘
    &.chain-navbar__btn--china,
    &.chain-navbar__btn--balance-sheet,
    &.chain-navbar__btn--trade-flow {
      background: #ef4444;
      border-color: #ef4444;
    }
  }

  .chain-navbar__icon {
    font-size: 16px;
    line-height: 1;
  }

  .chain-navbar__label {
    font-size: 13px;

    @media (width <= 767.98px) {
      font-size: 12px;
    }
  }
</style>
