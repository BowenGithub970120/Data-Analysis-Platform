/**
 * 响应式断点 Hook
 *
 * 提供与 SCSS 变量一致的响应式断点判断。
 * 所有 JS/TS 代码应通过此 Hook 判断屏幕尺寸，禁止硬编码像素值。
 *
 * 断点定义与 src/assets/styles/core/variables.scss 保持同步。
 *
 * @module hooks/core/useBreakpoints
 */

import { computed } from 'vue'
import { useWindowSize } from '@vueuse/core'

/** 断点定义（与 SCSS $breakpoint-* 变量保持同步） */
export const BREAKPOINTS = {
  xs: 480,
  sm: 640,
  md: 768,
  mobile_sidebar: 800,  // 移动端侧边栏 overlay 断点（与 SCSS $breakpoint-mobile-sidebar 同步）
  ml: 960,
  lg: 1024,
  sidebar_collapse: 1180,
  xl: 1280,
  wide: 1400,
  xxl: 1536,
  xxxl: 1920
} as const

export type BreakpointKey = keyof typeof BREAKPOINTS

/**
 * 响应式断点 Hook
 *
 * 用法：
 *   const { isMobile, isTablet, isDesktop, isSidebarCollapsed } = useBreakpoints()
 */
export function useBreakpoints() {
  const { width } = useWindowSize()

  const isMobile = computed(() => width.value < BREAKPOINTS.md)
  const isTablet = computed(() => width.value >= BREAKPOINTS.md && width.value < BREAKPOINTS.lg)
  const isDesktop = computed(() => width.value >= BREAKPOINTS.lg)
  const isWide = computed(() => width.value >= BREAKPOINTS.wide)

  /** 侧边栏是否应折叠（空间不足） */
  const isSidebarCollapsed = computed(() => width.value < BREAKPOINTS.sidebar_collapse)

  /** 是否小于指定断点 */
  const below = (breakpoint: BreakpointKey) => width.value < BREAKPOINTS[breakpoint]

  /** 是否大于等于指定断点 */
  const above = (breakpoint: BreakpointKey) => width.value >= BREAKPOINTS[breakpoint]

  return {
    width,
    isMobile,
    isTablet,
    isDesktop,
    isWide,
    isSidebarCollapsed,
    below,
    above,
    breakpoints: BREAKPOINTS
  }
}
