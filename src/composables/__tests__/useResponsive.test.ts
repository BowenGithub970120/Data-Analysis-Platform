import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest'
import { ref, nextTick } from 'vue'
import { BREAKPOINTS, useResponsive, isMobileDevice } from '@/composables/useResponsive'

// Mock @vueuse/core
const mockGreaterOrEqual = vi.fn()
const mockBetween = vi.fn()
const mockSmaller = vi.fn()

vi.mock('@vueuse/core', () => ({
  useBreakpoints: () => ({
    smaller: mockSmaller,
    between: mockBetween,
    greaterOrEqual: mockGreaterOrEqual
  }),
  breakpointsTailwind: {},
  useWindowSize: () => ({ width: ref(1024) })
}))

describe('composables/useResponsive', () => {
  beforeEach(() => {
    vi.resetAllMocks()
    mockSmaller.mockReturnValue(ref(false))
    mockBetween.mockReturnValue(ref(false))
    mockGreaterOrEqual.mockReturnValue(ref(false))
  })

  afterEach(() => {
    vi.unstubAllGlobals()
  })

  it('exports BREAKPOINTS with expected keys', () => {
    expect(BREAKPOINTS.xs).toBe(480)
    expect(BREAKPOINTS.md).toBe(768)
    expect(BREAKPOINTS.lg).toBe(1024)
    expect(BREAKPOINTS.xl).toBe(1280)
  })

  it('returns responsive flags and breakpoint', () => {
    mockSmaller.mockReturnValue(ref(true))
    mockBetween.mockReturnValue(ref(false))
    mockGreaterOrEqual.mockReturnValue(ref(true))

    const result = useResponsive()
    expect(result.width.value).toBe(1024)
    expect(result.isMobile.value).toBe(true)
    expect(result.isTablet.value).toBe(false)
    expect(result.isDesktop.value).toBe(true)
  })

  it('computes breakpoint based on width', async () => {
    const { width, breakpoint } = useResponsive()
    width.value = 500
    await nextTick()
    expect(breakpoint.value).toBe('xs')

    width.value = 800
    await nextTick()
    expect(breakpoint.value).toBe('md')

    width.value = 1600
    await nextTick()
    expect(breakpoint.value).toBe('2xl')
  })

  it('isMobileDevice returns true for small window width', () => {
    vi.stubGlobal('window', { innerWidth: 500 })
    expect(isMobileDevice()).toBe(true)
  })

  it('isMobileDevice returns false for large window width', () => {
    vi.stubGlobal('window', { innerWidth: 1200 })
    expect(isMobileDevice()).toBe(false)
  })
})
