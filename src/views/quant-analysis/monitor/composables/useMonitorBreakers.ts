/**
 * useMonitorBreakers — 熔断器状态管理
 * 从 monitor/index.vue 拆分
 */
import { ref, computed } from 'vue'
import { ElMessage } from '@/utils/element'
import { API_PREFIX } from '@/config/app.config'
import {
  quantMonitorApi,
  type CircuitBreakerInfo,
  type CircuitBreakerState
} from '@/api/quant/quant-monitor'

export function useMonitorBreakers() {
  const breakers = ref<CircuitBreakerInfo[]>([])
  const breakerLoading = ref(false)

  const breakerOpenCount = computed(() => breakers.value.filter((b) => b.state === 'OPEN').length)

  function breakerStateTagType(
    state: CircuitBreakerState
  ): 'success' | 'warning' | 'danger' | 'info' {
    switch (state) {
      case 'CLOSED':
        return 'success'
      case 'HALF_OPEN':
        return 'warning'
      case 'OPEN':
        return 'danger'
      default:
        return 'info'
    }
  }

  function breakerStateLabel(state: CircuitBreakerState): string {
    switch (state) {
      case 'CLOSED':
        return '正常'
      case 'HALF_OPEN':
        return '半开'
      case 'OPEN':
        return '熔断'
      default:
        return state
    }
  }

  async function loadCircuitBreakers() {
    breakerLoading.value = true
    try {
      const res = await quantMonitorApi.circuitBreakers()
      breakers.value = res?.breakers ?? []
    } catch (err) {
      console.warn('[Monitor] 熔断器端点不可用:', err)
      breakers.value = []
    } finally {
      breakerLoading.value = false
    }
  }

  async function triggerBreaker(name: string) {
    try {
      const res = await fetch(
        `${API_PREFIX.MONITOR}/circuit-breaker/${encodeURIComponent(name)}/trigger`,
        { method: 'POST' }
      )
      if (res.ok) {
        ElMessage.success(`熔断器「${name}」已手动触发`)
        await loadCircuitBreakers()
      } else {
        ElMessage.warning('后端可能尚未支持手动熔断操作')
      }
    } catch (error: unknown) {
      console.error('[useMonitorBreakers->trigger] error:', error)
      ElMessage.warning('后端可能尚未支持手动熔断操作')
    }
  }

  async function resetBreaker(name: string) {
    try {
      const res = await fetch(
        `${API_PREFIX.MONITOR}/circuit-breaker/${encodeURIComponent(name)}/reset`,
        { method: 'POST' }
      )
      if (res.ok) {
        ElMessage.success(`熔断器「${name}」已手动恢复`)
        await loadCircuitBreakers()
      } else {
        ElMessage.warning('后端可能尚未支持手动恢复操作')
      }
    } catch (error: unknown) {
      console.error('[useMonitorBreakers->reset] error:', error)
      ElMessage.warning('后端可能尚未支持手动恢复操作')
    }
  }

  return {
    breakers,
    breakerLoading,
    breakerOpenCount,
    breakerStateTagType,
    breakerStateLabel,
    loadCircuitBreakers,
    triggerBreaker,
    resetBreaker
  }
}
