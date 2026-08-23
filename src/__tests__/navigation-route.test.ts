import { describe, it, expect } from 'vitest'
import { isIframe, getFirstMenuPath } from '@/utils/navigation/route'
import type { AppRouteRecord } from '@/types'

describe('isIframe', () => {
  it('should return true for iframe paths', () => {
    expect(isIframe('/outside/iframe/some-page')).toBe(true)
    expect(isIframe('/outside/iframe/')).toBe(true)
  })

  it('should return false for non-iframe paths', () => {
    expect(isIframe('/dashboard')).toBe(false)
    expect(isIframe('/outside/not-iframe')).toBe(false)
    expect(isIframe('')).toBe(false)
    expect(isIframe('/outside/iframe-extra')).toBe(false)
  })
})

describe('getFirstMenuPath', () => {
  it('should return empty string for empty array', () => {
    expect(getFirstMenuPath([])).toBe('')
  })

  it('should return empty string for null/undefined input', () => {
    // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
    expect(getFirstMenuPath(null as any)).toBe('')
    // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
    expect(getFirstMenuPath(undefined as any)).toBe('')
  })

  it('should return normalized path of first valid menu', () => {
    // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
    const menu: AppRouteRecord[] = [{ path: 'dashboard', meta: {} } as any]
    expect(getFirstMenuPath(menu)).toBe('/dashboard')
  })

  it('should keep leading slash if already present', () => {
    // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
    const menu: AppRouteRecord[] = [{ path: '/dashboard', meta: {} } as any]
    expect(getFirstMenuPath(menu)).toBe('/dashboard')
  })

  it('should skip hidden menus', () => {
    const menu: AppRouteRecord[] = [
      // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
      { path: '/hidden', meta: { isHide: true } } as any,
      // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
      { path: '/visible', meta: {} } as any
    ]
    expect(getFirstMenuPath(menu)).toBe('/visible')
  })

  it('should skip menus with empty path', () => {
    const menu: AppRouteRecord[] = [
      // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
      { path: '', meta: {} } as any,
      // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
      { path: '/valid', meta: {} } as any
    ]
    expect(getFirstMenuPath(menu)).toBe('/valid')
  })

  it('should skip menus with whitespace-only path', () => {
    const menu: AppRouteRecord[] = [
      // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
      { path: '   ', meta: {} } as any,
      // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
      { path: '/valid', meta: {} } as any
    ]
    expect(getFirstMenuPath(menu)).toBe('/valid')
  })

  it('should recurse into children before returning parent path', () => {
    const menu: AppRouteRecord[] = [
      {
        path: '/parent',
        meta: {},
        // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
        children: [{ path: '/child', meta: {} } as any]
        // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
      } as any
    ]
    expect(getFirstMenuPath(menu)).toBe('/child')
  })

  it('should fall back to parent if children are all hidden', () => {
    const menu: AppRouteRecord[] = [
      {
        path: '/parent',
        meta: {},
        // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
        children: [{ path: '/hidden-child', meta: { isHide: true } } as any]
        // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
      } as any
    ]
    expect(getFirstMenuPath(menu)).toBe('/parent')
  })

  it('should recurse deeply nested children', () => {
    const menu: AppRouteRecord[] = [
      {
        path: '/level-1',
        meta: {},
        children: [
          {
            path: '/level-2',
            meta: {},
            // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
            children: [{ path: '/level-3', meta: {} } as any]
            // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
          } as any
        ]
        // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
      } as any
    ]
    expect(getFirstMenuPath(menu)).toBe('/level-3')
  })

  it('should skip invalid first-level, move to second', () => {
    const menu: AppRouteRecord[] = [
      // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
      { path: '/hidden-1', meta: { isHide: true } } as any,
      // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
      { path: '/visible-1', meta: {} } as any
    ]
    expect(getFirstMenuPath(menu)).toBe('/visible-1')
  })

  it('should return empty string if all menus are invalid', () => {
    const menu: AppRouteRecord[] = [
      // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
      { path: '/hidden', meta: { isHide: true } } as any,
      // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
      { path: '', meta: {} } as any
    ]
    expect(getFirstMenuPath(menu)).toBe('')
  })
})
