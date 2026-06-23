/**
 * 因子编辑桥接 — 连接因子目录与 Monaco 编辑器
 * =================================================
 * 模块级单例：目录面板设置 pendingFactor，编辑器面板消费它
 * 两个组件无需直接引用彼此，通过此桥接实现解耦联动
 */
import { ref, type Ref } from 'vue'
import type { RegistryFileItem } from '@/api/quant/factor'

/** 待编辑的因子（从目录传入） */
const pendingFactor: Ref<RegistryFileItem | null> = ref(null)

/** 标记：待编辑因子是否已被消费 */
const pendingConsumed = ref(true)

export function useFactorEditBridge() {
  /**
   * 目录面板调用：请求编辑某个因子
   * 设置 pendingFactor 后，编辑器会自动检测并加载
   */
  function requestEdit(factor: RegistryFileItem) {
    pendingFactor.value = { ...factor }
    pendingConsumed.value = false
  }

  /**
   * 编辑器面板调用：消费待编辑因子
   * 返回后自动清除，防止重复加载
   */
  function consumePending(): RegistryFileItem | null {
    if (pendingConsumed.value) return null
    const f = pendingFactor.value
    pendingConsumed.value = true
    return f
  }

  /** 当前待编辑因子（只读，用于 watch） */
  function getPending(): RegistryFileItem | null {
    return pendingFactor.value
  }

  /** 是否有待消费的编辑请求 */
  function hasPending(): boolean {
    return !pendingConsumed.value && pendingFactor.value !== null
  }

  return {
    pendingFactor,
    requestEdit,
    consumePending,
    getPending,
    hasPending
  }
}
