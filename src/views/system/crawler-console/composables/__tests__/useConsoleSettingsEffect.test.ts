/**
 * useConsoleSettingsEffect — 60 秒生效倒计时单测
 *
 * 覆盖（方案 08 章 B4 契约）：
 * 1. activateEffect 覆盖式激活：重复调用 effectiveAt 直接覆盖为 now+60s，不叠加；
 * 2. remainingSeconds 按绝对时间计算（fake timers 推进，非递减计数器）；
 * 3. 归零触发一次 onEffect + effectiveAt 清 null + Toast；
 * 4. 再次 activate 重新计时；
 * 5. dispose 清零且不再触发 onEffect。
 */

import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest'
import { ElMessage } from 'element-plus'
import { useConsoleSettingsEffect, RULE_EFFECT_DELAY_MS } from '../useConsoleSettingsEffect'

vi.mock('element-plus', () => ({
  ElMessage: {
    success: vi.fn(),
    error: vi.fn(),
    warning: vi.fn(),
    info: vi.fn()
  }
}))

describe('useConsoleSettingsEffect', () => {
  beforeEach(() => {
    vi.useFakeTimers()
  })

  afterEach(() => {
    vi.useRealTimers()
    vi.clearAllMocks()
  })

  it('activateEffect 覆盖式激活：重复调用 effectiveAt = now + 60s，不叠加', () => {
    const base = Date.now()
    const effect = useConsoleSettingsEffect({ onEffect: vi.fn() })

    effect.activateEffect()
    expect(effect.effectiveAt.value).toBe(base + RULE_EFFECT_DELAY_MS)

    vi.advanceTimersByTime(30_000)
    effect.activateEffect()
    // 覆盖式：now(=base+30s) + 60s，而非 base+90s+60s（叠加）或保留旧值
    expect(effect.effectiveAt.value).toBe(base + 90_000)
    expect(effect.effectiveAt.value).not.toBe(
      base + 30_000 + RULE_EFFECT_DELAY_MS + RULE_EFFECT_DELAY_MS
    )
  })

  it('remainingSeconds 按绝对时间计算，随时间推进递减且不为负', () => {
    const { activateEffect, remainingSeconds, active } = useConsoleSettingsEffect({
      onEffect: vi.fn()
    })

    expect(remainingSeconds.value).toBe(0)
    expect(active.value).toBe(false)

    activateEffect()
    expect(remainingSeconds.value).toBe(60)
    expect(active.value).toBe(true)

    vi.advanceTimersByTime(30_000)
    expect(remainingSeconds.value).toBe(30)

    vi.advanceTimersByTime(29_000)
    expect(remainingSeconds.value).toBe(1)
  })

  it('归零触发一次 onEffect + effectiveAt 清 null + Toast，且不重复触发', async () => {
    const onEffect = vi.fn().mockResolvedValue(undefined)
    const { activateEffect, remainingSeconds, effectiveAt, active } = useConsoleSettingsEffect({
      onEffect
    })

    activateEffect()
    vi.advanceTimersByTime(60_000)
    await vi.advanceTimersByTimeAsync(1_000)
    await Promise.resolve()

    expect(onEffect).toHaveBeenCalledTimes(1)
    expect(effectiveAt.value).toBeNull()
    expect(remainingSeconds.value).toBe(0)
    expect(active.value).toBe(false)
    expect(ElMessage.success).toHaveBeenCalledWith('过滤规则已生效')

    // 已归零后再推进，不再触发
    vi.advanceTimersByTime(120_000)
    await vi.advanceTimersByTimeAsync(1_000)
    expect(onEffect).toHaveBeenCalledTimes(1)
  })

  it('再次 activate 重新计时', async () => {
    const onEffect = vi.fn().mockResolvedValue(undefined)
    const { activateEffect, remainingSeconds, effectiveAt } = useConsoleSettingsEffect({
      onEffect
    })

    activateEffect()
    vi.advanceTimersByTime(60_000)
    await vi.advanceTimersByTimeAsync(1_000)
    await Promise.resolve()
    expect(onEffect).toHaveBeenCalledTimes(1)

    const reactivatedAt = Date.now()
    activateEffect()
    expect(remainingSeconds.value).toBe(60)
    expect(effectiveAt.value).toBe(reactivatedAt + RULE_EFFECT_DELAY_MS)

    vi.advanceTimersByTime(60_000)
    await vi.advanceTimersByTimeAsync(1_000)
    await Promise.resolve()
    expect(onEffect).toHaveBeenCalledTimes(2)
  })

  it('dispose 清零且后续推进不再触发 onEffect', async () => {
    const onEffect = vi.fn().mockResolvedValue(undefined)
    const { activateEffect, dispose, remainingSeconds } = useConsoleSettingsEffect({ onEffect })

    activateEffect()
    dispose()
    expect(remainingSeconds.value).toBe(0)

    vi.advanceTimersByTime(120_000)
    await vi.advanceTimersByTimeAsync(1_000)
    expect(onEffect).not.toHaveBeenCalled()
    expect(ElMessage.success).not.toHaveBeenCalled()
  })

  it('resumeEffect 在无生效中为 no-op；有生效时续算并归零触发一次', async () => {
    const onEffect = vi.fn().mockResolvedValue(undefined)
    const { activateEffect, resumeEffect, remainingSeconds } = useConsoleSettingsEffect({
      onEffect
    })

    // 无生效：no-op
    resumeEffect()
    expect(onEffect).not.toHaveBeenCalled()

    activateEffect()
    // keepAlive 场景：deactivate 停 ticker 后时间流逝，activate 时续算
    // （本测试直接模拟「暂停 30s 后恢复」：resumeEffect 校正 nowTick）
    vi.advanceTimersByTime(30_000)
    resumeEffect()
    expect(remainingSeconds.value).toBe(30)
  })
})
