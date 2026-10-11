import { supabase } from '@/plugins/supabase'
import { isBoolean } from 'lodash-es'
import { ElMessage } from '@/utils/element'
import { keysToCamelCaseDeep, keysToSnakeCaseDeep } from '@/utils/string'

export type SupabaseAction = 'select' | 'insert' | 'update' | 'delete' | 'rpc'

/**
 * Options for runQuery
 */
export interface RunQueryOptions {
  showMessage?: boolean // 是否显示提示，默认 false
  showErrorMessage?: boolean // 是否显示错误提示，默认 false
  convertToCamel?: boolean // 是否将返回字段从 snake_case 转为 camelCase，默认 true
  convertToCamelShadow?: boolean // 是否只转换最外层的驼峰命名，默认 false（深层转换）
  returnRawError?: boolean // 是否返回原生错误字段，默认 false
  message?: string
  action?: SupabaseAction
  breakReturn?: boolean //打断返回
  ignoreCheck?: boolean // 👈 是否忽略检查当前角色有写入权限 默认insert update delete 都检查，查询忽略
}

/**
 * 标准返回类型
 */
export type QueryResult<T> = {
  data: T | null
  error: unknown | null
  total?: number
}

// eslint-disable-next-line @typescript-eslint/no-explicit-any -- 泛型 any（动态响应/引用，运行时结构未知）
type QueryFactory = () => PromiseLike<any>

export function useSupabase() {
  /** Only convert top-level object keys to camelCase */
  function keysToCamelShallow<T = unknown>(obj: Record<string, unknown>): T {
    if (Array.isArray(obj)) {
      return obj as unknown as T
    }
    if (obj !== null && typeof obj === 'object' && obj.constructor === Object) {
      const res: Record<string, unknown> = {}
      for (const [k, v] of Object.entries(obj)) {
        res[k.replace(/_([a-z0-9])/g, (_, c: string) => (c ? c.toUpperCase() : ''))] = v
      }
      return res as T
    }
    return obj as T
  }

  /**
   * 通用 query wrapper：可单独导入使用
   * 用法：
   *   import { runQuery } from '@/composables/useSupabase'
   *   const { data, error } = await runQuery<MyType[]>(supabase.from('app_users').select(), { showMessage: true })
   */

  // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
  async function responseHandle<T = any>(
    queryFactory: QueryFactory,
    options: RunQueryOptions = {
      showMessage: false,
      showErrorMessage: false,
      convertToCamel: true,
      convertToCamelShadow: false,
      returnRawError: false,
      breakReturn: false,
      ignoreCheck: false
    }
  ): Promise<QueryResult<T>> {
    const {
      showMessage = false,
      showErrorMessage = false,
      breakReturn = false,
      convertToCamel = true,
      convertToCamelShadow = false,
      returnRawError = false
    } = options ?? {}
    // 写入权限检查由调用方通过 ignoreCheck 参数控制，具体权限逻辑见 usePermission hook

    const result: { data: unknown; error: unknown; count?: number; response?: Response } =
      await queryFactory()
    const { data, error, count, response } = result
    if (error) {
      const responseJson = await response?.json?.()
      let message = String(
        (responseJson?.error || (error instanceof Error ? error.message : undefined)) ??
          JSON.stringify(error)
      )
      // 用户管理的新增/删除/初始化密码依赖 Edge Function；角色/菜单管理不依赖
      if (message.includes('Failed to send a request to the Edge Function')) {
        message =
          '请求失败：Edge Function 未部署或网络异常。用户管理的新增用户、删除用户、初始化密码需部署 sync-user 与 admin_reset_password（见 supabase/README-SETUP.md 第四节）；用户列表与编辑用户不依赖。角色管理、菜单管理不依赖 Edge Function，若在角色/菜单页出现请检查网络或 VITE_SUPABASE_URL。'
        try {
          if (error instanceof Error) {
            error.message = message
          }
        } catch (__) {}
      }
      if (showMessage || showErrorMessage) {
        ElMessage.error(message)
      }
      if (breakReturn) {
        throw new Error(message)
      }
      return {
        data: null,
        error: returnRawError && responseJson ? keysToCamelCaseDeep(responseJson) : error
      }
    }
    if (showMessage) {
      ElMessage.closeAll()
      ElMessage.success(options.message || '操作成功')
    }
    let out: T
    if (isBoolean(convertToCamel) && !convertToCamel) {
      out = data as T
    } else if (convertToCamelShadow) {
      out = keysToCamelShallow<T>(data as Record<string, unknown>)
    } else {
      out = keysToCamelCaseDeep<T>(data)
    }
    return { data: out, total: count ?? 0, error: null }
  }

  return {
    supabase,
    responseHandle,
    keysToSnakeDeep: keysToSnakeCaseDeep
  }
}
