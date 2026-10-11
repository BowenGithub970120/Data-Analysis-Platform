/**
 * useStorage - 类型安全的本地存储 composable
 *
 * ## 功能
 * - 泛型支持（string / number / boolean / object）
 * - 默认值（key 不存在或 JSON 解析失败时返回）
 * - 响应式 value ref（set 后自动更新视图）
 * - JSON 自动序列化/反序列化
 * - 存储失败时静默降级（不抛异常）
 * - 支持 sessionStorage（可选）
 *
 * ## 使用场景
 * 替代代码库中 66 处 `localStorage.getItem/setItem` 直接调用，
 * 提供统一的类型安全和错误处理。
 *
 * ## 使用示例
 * ```ts
 * // 字符串
 * const { value: theme, set: setTheme } = useStorage<string>('theme', 'light')
 *
 * // 对象
 * const { value: settings, set: saveSettings, remove } = useStorage<Settings>('settings', defaultSettings)
 *
 * // sessionStorage
 * const { value: token } = useStorage<string>('token', '', { session: true })
 * ```
 *
 * @module composables/useStorage
 */
import { ref, type Ref } from 'vue'
import { logger } from '@/utils/logger'

export interface UseStorageOptions {
  /** 使用 sessionStorage 替代 localStorage（默认 false） */
  session?: boolean
}

export interface UseStorageReturn<T> {
  /** 响应式当前值 */
  value: Ref<T>
  /** 设置新值（自动序列化并写入存储） */
  set: (newValue: T) => void
  /** 删除 key（value 回到 defaultValue） */
  remove: () => void
}

/**
 * 类型安全的本地存储 composable
 *
 * @param key       存储 key
 * @param defaultValue  默认值（key 不存在或解析失败时返回）
 * @param options   可选配置（session / localStorage）
 */
export function useStorage<T>(
  key: string,
  defaultValue: T,
  options: UseStorageOptions = {}
): UseStorageReturn<T> {
  const storage = options.session ? sessionStorage : localStorage

  /**
   * 从存储中安全读取并反序列化
   */
  function read(): T {
    try {
      const raw = storage.getItem(key)
      if (raw === null) return defaultValue
      return JSON.parse(raw) as T
    } catch (error: unknown) {
      logger.error('[useStorage->raw] error:', error)
      // JSON 解析失败（损坏数据）→ 降级返回默认值
      return defaultValue
    }
  }

  /**
   * 安全写入（序列化 + 存储异常静默处理）
   */
  function write(newValue: T): void {
    try {
      if (newValue === null || newValue === undefined) {
        storage.removeItem(key)
      } else {
        storage.setItem(key, JSON.stringify(newValue))
      }
    } catch (error: unknown) {
      logger.error('[useStorage->write] error:', error)
      // 存储空间不足或无权限 → 静默忽略，value 仍更新
    }
  }

  // 响应式值，初始从存储中读取
  const value = ref<T>(read()) as Ref<T>

  /**
   * 设置新值并持久化
   */
  const set = (newValue: T): void => {
    value.value = newValue
    write(newValue)
  }

  /**
   * 移除 key，value 回到 defaultValue
   */
  const remove = (): void => {
    storage.removeItem(key)
    value.value = defaultValue
  }

  return { value, set, remove }
}
