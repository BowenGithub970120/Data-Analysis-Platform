/**
 * Format 工具测试 — formatSize (file) + formatMenuTitle (router)
 */
import { describe, it, expect, vi, beforeEach } from 'vitest'

// ═══════════════════════════════════════
// formatSize — @/utils/file/index
// ═══════════════════════════════════════
import { formatSize } from '@/utils/file/index'

describe('formatSize', () => {
  it('should format bytes (< 1024)', () => {
    expect(formatSize(0)).toBe('0 B')
    expect(formatSize(1)).toBe('1 B')
    expect(formatSize(1023)).toBe('1023 B')
  })

  it('should format kilobytes (>= 1024, < 1048576)', () => {
    expect(formatSize(1024)).toBe('1.00 KB')
    expect(formatSize(1536)).toBe('1.50 KB')
    expect(formatSize(1024000)).toBe('1000.00 KB')
  })

  it('should format megabytes (>= 1048576, < 1073741824)', () => {
    expect(formatSize(1048576)).toBe('1.00 MB')
    expect(formatSize(1048576 * 2.5)).toBe('2.50 MB')
  })

  it('should format gigabytes (>= 1073741824)', () => {
    expect(formatSize(1073741824)).toBe('1.00 GB')
    expect(formatSize(1073741824 * 5)).toBe('5.00 GB')
  })

  it('should handle large values', () => {
    const terabyte = 1099511627776
    expect(formatSize(terabyte)).toBe('1024.00 GB')
  })

  it('should always return string', () => {
    expect(typeof formatSize(0)).toBe('string')
    expect(typeof formatSize(1024)).toBe('string')
  })
})

// ═══════════════════════════════════════
// formatMenuTitle — @/utils/router
// ═══════════════════════════════════════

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

vi.mock('nprogress', () => ({ default: { configure: vi.fn() } }))
vi.mock('nprogress/nprogress.css', () => ({}))

import { formatMenuTitle } from '@/utils/router'

describe('formatMenuTitle', () => {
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
