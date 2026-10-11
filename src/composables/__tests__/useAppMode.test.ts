/**
 * useAppMode hook 单元测试
 *
 * 测试 VITE_ACCESS_MODE 环境变量不同值时的响应式状态
 */
import { describe, it, expect, vi } from 'vitest'
import { effectScope } from 'vue'

function withSetup<T>(setup: () => T): T {
  let result!: T
  const scope = effectScope()
  scope.run(() => {
    result = setup()
  })
  return result
}

describe('useAppMode — frontend 模式', () => {
  it('VITE_ACCESS_MODE=frontend → isFrontendMode=true, isBackendMode=false', async () => {
    vi.stubEnv('VITE_ACCESS_MODE', 'frontend')
    vi.resetModules()

    const { useAppMode } = await import('@/composables/useAppMode')
    const { isFrontendMode, isBackendMode, currentMode } = withSetup(() => useAppMode())

    expect(isFrontendMode.value).toBe(true)
    expect(isBackendMode.value).toBe(false)
    expect(currentMode.value).toBe('frontend')

    vi.unstubAllEnvs()
  })
})

describe('useAppMode — backend 模式', () => {
  it('VITE_ACCESS_MODE=backend → isFrontendMode=false, isBackendMode=true', async () => {
    vi.stubEnv('VITE_ACCESS_MODE', 'backend')
    vi.resetModules()

    const { useAppMode } = await import('@/composables/useAppMode')
    const { isFrontendMode, isBackendMode, currentMode } = withSetup(() => useAppMode())

    expect(isFrontendMode.value).toBe(false)
    expect(isBackendMode.value).toBe(true)
    expect(currentMode.value).toBe('backend')

    vi.unstubAllEnvs()
  })
})

describe('useAppMode — 未设置模式', () => {
  it('未设置 VITE_ACCESS_MODE → 两个 flag 均为 false', async () => {
    vi.stubEnv('VITE_ACCESS_MODE', '')
    vi.resetModules()

    const { useAppMode } = await import('@/composables/useAppMode')
    const { isFrontendMode, isBackendMode } = withSetup(() => useAppMode())

    expect(isFrontendMode.value).toBe(false)
    expect(isBackendMode.value).toBe(false)

    vi.unstubAllEnvs()
  })
})
