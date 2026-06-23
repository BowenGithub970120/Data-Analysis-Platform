/**
 * id.ts 测试 — 补齐 Date.now() 降级分支 (2 行未覆盖)
 */
import { describe, it, expect, vi, beforeEach } from 'vitest'

describe('utils/id — safeRandomId', () => {
  let safeRandomId: (prefix?: string) => string

  beforeEach(async () => {
    vi.resetModules()
    // 重置 crypto 状态
    vi.unstubAllGlobals()
  })

  it('should use crypto.randomUUID when available', async () => {
    vi.stubGlobal('crypto', {
      randomUUID: () => 'test-uuid-123'
    })
    const mod = await import('@/utils/id')
    const id = mod.safeRandomId()
    expect(id).toBe('id-test-uuid-123')
  })

  it('should use prefix in crypto path', async () => {
    vi.stubGlobal('crypto', {
      randomUUID: () => 'uuid-x'
    })
    const mod = await import('@/utils/id')
    expect(mod.safeRandomId('custom')).toBe('custom-uuid-x')
  })

  it('should fallback to Date.now when crypto is unavailable', async () => {
    vi.stubGlobal('crypto', undefined)
    const now = Date.now()
    vi.setSystemTime(now)
    const mod = await import('@/utils/id')
    const id = mod.safeRandomId()
    expect(id).toMatch(/^id-\d+-[\w]{8}$/)
  })

  it('should use prefix in fallback path', async () => {
    vi.stubGlobal('crypto', undefined)
    vi.setSystemTime(Date.now())
    const mod = await import('@/utils/id')
    const id = mod.safeRandomId('fallback')
    expect(id).toMatch(/^fallback-\d+-[\w]{8}$/)
  })
})
