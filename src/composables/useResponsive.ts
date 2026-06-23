/**
 * useResponsive — 响应式设备检测 composable
 *
 * 基于 @vueuse/core useBreakpoints，提供响应式屏幕尺寸检测。
 * 断点与 variables.scss 严格同步：
 *   xs: 480, sm: 640, md: 768, ml: 960, lg: 1024, xl: 1280, 2xl: 1536
 *
 * @example
 * const { isMobile, isTablet, isDesktop, breakpoint, width } = useResponsive()
 * // 模板中:
 * <div v-if="isMobile">移动端布局</div>
 * <div v-else-if="isTablet">平板布局</div>
 * <div v-else>桌面布局</div>
 */

import { useBreakpoints, breakpointsTailwind, useWindowSize } from '@vueuse/core'
import { computed } from 'vue'

/** 断点常量（与 variables.scss 严格同步） */
export const BREAKPOINTS = {
  xs: 480,
  sm: 640,
  md: 768,
  ml: 960,
  lg: 1024,
  xl: 1280,
  '2xl': 1536
} as const

/** @vueuse 格式断点 */
const bp = {
  xs: BREAKPOINTS.xs,
  sm: BREAKPOINTS.sm,
  md: BREAKPOINTS.md,
  ml: BREAKPOINTS.ml,
  lg: BREAKPOINTS.lg,
  xl: BREAKPOINTS.xl,
  '2xl': BREAKPOINTS['2xl']
}

let sharedInstance: ReturnType<typeof createResponsive> | null = null

function createResponsive() {
  const breakpoints = useBreakpoints(bp)
  const { width } = useWindowSize()

  // ── 设备类型检测 ──
  const isMobile = breakpoints.smaller('md') // < 768px
  const isTablet = breakpoints.between('md', 'lg') // 768~1023px
  const isDesktop = breakpoints.greaterOrEqual('lg') // >= 1024px
  const isWide = breakpoints.greaterOrEqual('xl') // >= 1280px

  // ── 辅助检测 ──
  const isSmallMobile = breakpoints.smaller('sm') // < 640px
  const isTouchDevice = computed(() => width.value < BREAKPOINTS.lg)

  // ── 当前断点名称 ──
  const breakpoint = computed(() => {
    const w = width.value
    if (w < BREAKPOINTS.xs) return 'base'
    if (w < BREAKPOINTS.sm) return 'xs'
    if (w < BREAKPOINTS.md) return 'sm'
    if (w < BREAKPOINTS.ml) return 'md'
    if (w < BREAKPOINTS.lg) return 'ml'
    if (w < BREAKPOINTS.xl) return 'lg'
    if (w < BREAKPOINTS['2xl']) return 'xl'
    return '2xl'
  })

  return {
    width,
    breakpoint,
    isMobile,
    isTablet,
    isDesktop,
    isWide,
    isSmallMobile,
    isTouchDevice,
    breakpoints
  }
}

/**
 * 响应式设备检测（单例，全局共享响应式状态）
 */
export function useResponsive() {
  if (!sharedInstance) {
    sharedInstance = createResponsive()
  }
  return sharedInstance
}

/**
 * 获取当前是否为移动端（非响应式，用于一次性判断）
 */
export function isMobileDevice(): boolean {
  return typeof window !== 'undefined' && window.innerWidth < BREAKPOINTS.md
}
