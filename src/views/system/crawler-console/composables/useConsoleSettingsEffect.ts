/**
 * 过滤规则「60 秒生效」页面级唯一倒计时。
 *
 * 设计要点（方案 08 章 / useConsoleSettingsEffect 契约）：
 * - effectiveAt 为绝对时间戳，activateEffect 覆盖式刷新（重复保存不叠加）；
 * - remainingSeconds 按 now - effectiveAt 计算，不维护递减计数器，
 *   keepAlive 下 onDeactivated 停 ticker、onActivated 立即续算归零；
 * - 归零触发一次 Toast + 刷新回调后自动清除。
 */
import { computed, getCurrentInstance, onActivated, onDeactivated, onUnmounted, ref } from 'vue'
import { ElMessage } from 'element-plus'

export const RULE_EFFECT_DELAY_MS = 60_000

export interface ConsoleSettingsEffectOptions {
  /** 倒计时归零后的生效回调（刷新过滤相关数据） */
  onEffect: () => void | Promise<void>
}

export function useConsoleSettingsEffect(options: ConsoleSettingsEffectOptions) {
  const effectiveAt = ref<number | null>(null)
  /** 触发一次 ref，仅用于驱动 remainingSeconds 每秒重算 */
  const nowTick = ref(Date.now())

  let ticker: ReturnType<typeof setInterval> | null = null

  const remainingSeconds = computed(() => {
    void nowTick.value
    if (effectiveAt.value === null) return 0
    return Math.max(0, Math.ceil((effectiveAt.value - Date.now()) / 1000))
  })

  const active = computed(() => effectiveAt.value !== null && remainingSeconds.value > 0)

  function startTicker(): void {
    if (ticker !== null) return
    ticker = setInterval(() => {
      nowTick.value = Date.now()
      if (effectiveAt.value !== null && remainingSeconds.value <= 0) {
        effectiveAt.value = null
        stopTicker()
        void Promise.resolve(options.onEffect()).then(() => {
          ElMessage.success('过滤规则已生效')
        })
      }
    }, 1000)
  }

  function stopTicker(): void {
    if (ticker !== null) {
      clearInterval(ticker)
      ticker = null
    }
  }

  /** 覆盖式激活：重复保存时 effectiveAt 直接覆盖为 now + 60s */
  function activateEffect(delayMs = RULE_EFFECT_DELAY_MS): void {
    effectiveAt.value = Date.now() + delayMs
    nowTick.value = Date.now()
    startTicker()
  }

  /** keepAlive 续算：恢复页签时立即校正并处理已归零的生效 */
  function resumeEffect(): void {
    if (effectiveAt.value === null) return
    nowTick.value = Date.now()
    if (remainingSeconds.value <= 0) {
      effectiveAt.value = null
      stopTicker()
      void options.onEffect()
      ElMessage.success('过滤规则已生效')
      return
    }
    startTicker()
  }

  function dispose(): void {
    stopTicker()
    effectiveAt.value = null
  }

  // 组件级钩子仅在组件实例上下文注册；纯函数式调用（单测 / 非组件环境）不告警
  if (getCurrentInstance()) {
    onDeactivated(() => stopTicker())
    onActivated(() => resumeEffect())
    onUnmounted(() => dispose())
  }

  return { effectiveAt, remainingSeconds, active, activateEffect, resumeEffect, dispose }
}
