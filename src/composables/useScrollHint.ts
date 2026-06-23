/**
 * useScrollHint - 滚动指示器 composable
 *
 * 为横向滚动容器添加视觉提示，告知用户可以滚动。
 * 当内容滚到底部/右侧时自动隐藏指示器。
 *
 * @example
 * ```vue
 * <div ref="scrollRef" class="art-table-responsive">
 *   <el-table ... />
 * </div>
 *
 * const scrollRef = ref<HTMLElement>()
 * const { isScrolledEnd } = useScrollHint(scrollRef)
 * ```
 */

import { ref, readonly, onMounted, onUnmounted, watch, type Ref } from 'vue'

export function useScrollHint(
  containerRef: Ref<HTMLElement | undefined>,
  options?: {
    /** 滚动阈值（距离末尾多少 px 时认为已滚到底），默认 10 */
    threshold?: number
    /** 监听方向，默认 'horizontal' */
    direction?: 'horizontal' | 'vertical'
  }
) {
  const { threshold = 10, direction = 'horizontal' } = options ?? {}

  const isScrolledEnd = ref(false)
  const isScrollable = ref(false)

  const updateScrollState = () => {
    const el = containerRef.value
    if (!el) return

    if (direction === 'horizontal') {
      isScrollable.value = el.scrollWidth > el.clientWidth
      isScrolledEnd.value = el.scrollWidth - el.scrollLeft - el.clientWidth <= threshold
    } else {
      isScrollable.value = el.scrollHeight > el.clientHeight
      isScrolledEnd.value = el.scrollHeight - el.scrollTop - el.clientHeight <= threshold
    }

    // 自动添加/移除 CSS 类
    el.classList.toggle('is-scrolled-end', isScrolledEnd.value)
    el.classList.toggle('is-scrollable', isScrollable.value)
  }

  const onScroll = () => updateScrollState()

  // 监听容器引用变化
  let resizeObserver: ResizeObserver | null = null
  let mutationObserver: MutationObserver | null = null

  const setupObservers = () => {
    const el = containerRef.value
    if (!el) return

    // 监听滚动
    el.addEventListener('scroll', onScroll, { passive: true })

    // 监听尺寸变化
    resizeObserver = new ResizeObserver(() => updateScrollState())
    resizeObserver.observe(el)

    // 监听内容变化
    mutationObserver = new MutationObserver(() => updateScrollState())
    mutationObserver.observe(el, { childList: true, subtree: true })

    // 初始检查
    updateScrollState()
  }

  const cleanupObservers = () => {
    const el = containerRef.value
    if (el) {
      el.removeEventListener('scroll', onScroll)
    }
    resizeObserver?.disconnect()
    mutationObserver?.disconnect()
    resizeObserver = null
    mutationObserver = null
  }

  onMounted(() => {
    setupObservers()
  })

  onUnmounted(() => {
    cleanupObservers()
  })

  // 当容器引用改变时重新绑定
  watch(containerRef, (_newVal, _oldVal) => {
    cleanupObservers()
    setupObservers()
  })

  return {
    isScrolledEnd: readonly(isScrolledEnd),
    isScrollable: readonly(isScrollable)
  }
}
