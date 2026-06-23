/**
 * Pinia Store 配置模块
 *
 * 提供全局状态管理的初始化和配置
 *
 * ## 主要功能
 *
 * - Pinia Store 实例创建
 * - 持久化插件配置（pinia-plugin-persistedstate）
 * - 版本化存储键管理
 * - 自动数据迁移（跨版本）
 * - LocalStorage 序列化配置
 * - Store 初始化函数
 *
 * ## 持久化策略
 *
 * - 使用 StorageKeyManager 生成版本化的存储键
 * - 格式：sys-v{version}-{storeId}
 * - 自动迁移旧版本数据到当前版本
 * - 使用 localStorage 作为存储介质
 *
 * @module store/index
 */
import type { App } from 'vue'
import { createPinia } from 'pinia'
import { storeToRefs as piniaStoreToRefs } from 'pinia'
import type { Ref } from 'vue'
import { createPersistedState } from 'pinia-plugin-persistedstate'
import { StorageKeyManager } from '@/utils/storage/storage-key-manager'

/**
 * Pinia 3 安全版 storeToRefs
 *
 * 兼容处理：state 中包含 null/undefined 值的情况，防止崩溃。
 * 仅对有实际值的属性创建 Ref，null/undefined 被静默跳过。
 */
export function storeToRefs<T extends object>(store: T): Partial<Record<keyof T, Ref>> {
  // Pinia 3: store.$state 可能包含 null 值，直接用 piniaStoreToRefs 在某些版本会崩溃
  // eslint-disable-next-line @typescript-eslint/no-explicit-any -- Pinia generic type mismatch requires any cast
  const refs = piniaStoreToRefs(store as any) as Record<string, Ref | undefined>
  const result: Partial<Record<keyof T, Ref>> = {}
  for (const key of Object.keys(refs)) {
    const val = refs[key]
    // 跳过 null/undefined，防止 Pinia 3 内部处理报错
    if (val !== null && val !== undefined) {
      ;(result as Record<string, Ref>)[key] = val as Ref
    }
  }
  return result
}

const LEGACY_STORE_IDS_TO_CLEAR = ['quantAnalysis']

const clearLegacyStoreData = () => {
  LEGACY_STORE_IDS_TO_CLEAR.forEach((storeId) => {
    const pattern = new RegExp(storeId, 'i')
    Object.keys(localStorage)
      .filter((key) => pattern.test(key))
      .forEach((key) => localStorage.removeItem(key))
  })
}

export const store = createPinia()

// 创建存储键管理器实例
const storageKeyManager = new StorageKeyManager()

// 配置持久化插件
store.use(
  createPersistedState({
    key: (storeId: string) => storageKeyManager.getStorageKey(storeId),
    storage: localStorage,
    serializer: {
      serialize: JSON.stringify,
      deserialize: JSON.parse
    }
  })
)

/**
 * 初始化 Store
 */
export function initStore(app: App<Element>): void {
  // 在 store 挂载前清理旧版本持久化数据，避免 import 时副作用
  clearLegacyStoreData()
  app.use(store)
}
