/**
 * router.ts — formatMenuTitle 测试
 * mock @/locales 和 @/config
 */
import { describe, it, expect, vi, beforeEach } from 'vitest'

const { mockTe, mockT } = vi.hoisted(() => ({
  mockTe: vi.fn(),
  mockT: vi.fn()
}))

vi.mock('@/locales', () => ({
  default: { global: { te: mockTe } },
  i18n: { global: { te: mockTe } },
  $t: mockT
}))

vi.mock('@/config', () => ({
  default: { systemInfo: { name: 'TestApp' } }
}))

// stub NProgress + its CSS
vi.mock('nprogress', () => ({ default: { configure: vi.fn() } }))
vi.mock('nprogress/nprogress.css', () => ({}))

import { formatMenuTitle } from '@/utils/router'

describe('utils/router — formatMenuTitle', () => {
  beforeEach(() => {
    vi.clearAllMocks()
  })

  it('should return plain title as-is', () => {
    expect(formatMenuTitle('仪表盘')).toBe('仪表盘')
  })

  it('should return empty string for empty input', () => {
    expect(formatMenuTitle('')).toBe('')
  })

  it('should translate i18n key when it exists', () => {
    mockTe.mockReturnValue(true)
    mockT.mockReturnValue('用户管理')
    expect(formatMenuTitle('menus.system.user')).toBe('用户管理')
    expect(mockTe).toHaveBeenCalledWith('menus.system.user')
  })

  it('should fallback to last segment when i18n key missing', () => {
    mockTe.mockReturnValue(false)
    expect(formatMenuTitle('menus.system.user')).toBe('user')
  })

  it('should return full key when single segment key missing', () => {
    mockTe.mockReturnValue(false)
    expect(formatMenuTitle('unknownKey')).toBe('unknownKey')
  })
})
