/**
 * Auth 状态管理器
 *
 * 纯状态管理：用户信息、token、权限、字典等。
 * 不依赖 router、其他 Store 或任何 UI 模块，仅管理本模块的响应式状态。
 *
 * @module logic/authStateManager
 */

import { ref, computed } from 'vue'
import { LanguageEnum } from '@/enums/appEnum'
import { type AppRouteRecord } from '@/types/router'
import { StorageConfig } from '@/utils/storage/storage-config'
import { logger } from '@/utils/logger'
import { fetchGetUserInfo } from '@/api/auth'
import { API_PREFIX } from '@/config/app.config'
import { getCurrentUserButtonPermissions } from '@/api/system/system-manage'
import { getAccessToken } from '@/services/auth/auth-service'
import { resolveApiUrl } from '@/utils/http/api-origin'

// ── 响应式数据类型 ────────────────────────────────────────────────────────────

interface AppUserResponse {
  id?: string
  user_email?: string | null
  user_name?: string | null
  nick_name?: string | null
  user_phone?: string | null
  user_gender?: string | null
  avatar?: string | null
  role_id?: string | null
  dept_id?: string | null
  created_at?: string | null
  updated_at?: string | null
  roles?:
    | { role_code?: string | null; role_name?: string | null }
    | Array<{ role_code?: string | null; role_name?: string | null }>
    | null
  [key: string]: unknown
}

function userResponseTransformer(data: AppUserResponse): Record<string, unknown> {
  const rolesField = data.roles
  const roleCodes = Array.isArray(rolesField)
    ? rolesField.map((r) => r?.role_code ?? '').filter((v): v is string => Boolean(v))
    : rolesField?.role_code
      ? [rolesField.role_code]
      : []

  return {
    ...data,
    userId: data.id,
    email: data.user_email ?? '',
    userEmail: data.user_email ?? '',
    userName: data.user_name ?? '',
    nickName: data.nick_name ?? '',
    userPhone: data.user_phone ?? '',
    userGender: data.user_gender ?? '',
    avatar: data.avatar ?? '',
    roleId: data.role_id ?? '',
    deptId: data.dept_id ?? '',
    createTime: data.created_at ?? '',
    updateTime: data.updated_at ?? '',
    roles: roleCodes
  }
}

// ── 内部工具 ──────────────────────────────────────────────────────────────────

/**
 * 携带认证头的 fetch 封装（内部使用）
 * 从 authService 动态获取有效 Token
 */
async function authFetchInternal(input: RequestInfo, init?: RequestInit): Promise<Response> {
  const token = (await getAccessToken()) ?? ''
  const headers: Record<string, string> = {
    ...(init?.headers as Record<string, string>),
    ...(token ? { Authorization: `Bearer ${token}` } : {})
  }
  return fetch(typeof input === 'string' ? resolveApiUrl(input) : input, { ...init, headers })
}

// ── 状态 ──────────────────────────────────────────────────────────────────────

/** 语言设置 */
export const language = ref(LanguageEnum.ZH)
/** 登录状态 */
export const isLogin = ref(false)
/** 锁屏状态 */
export const isLock = ref(false)
/** 锁屏密码 */
export const lockPassword = ref('')
/** 用户信息 */
export const info = ref<Partial<Api.Auth.UserInfo>>({})
/** 搜索历史记录 */
export const searchHistory = ref<AppRouteRecord[]>([])
/** 数据字典数据（运行时缓存） */
export const dictMap = ref<Record<string, Api.DataCenter.DictListItem[]>>({})
/** 按钮权限列表（运行时缓存） */
export const buttonPermissions = ref<string[]>([])

// ── 计算属性 ──────────────────────────────────────────────────────────────────

/** 获取用户信息 */
export const getUserInfo = computed(() => info.value)
/** 获取字典映射 */
export const getDictMap = computed(() => dictMap.value)

// ── 字典方法 ──────────────────────────────────────────────────────────────────

/**
 * 设置用户字典（运行时缓存，不持久化）
 */
export const setDictMap = (data: Record<string, Api.DataCenter.DictListItem[]>) => {
  dictMap.value = data
}

/**
 * 清空字典缓存
 */
export const clearDictCache = () => {
  dictMap.value = {}
}

/**
 * 根据字典值获取标签
 */
export const getDictLabelByValue = (dictCode: string, value: string) => {
  if (!value) return ''
  const items = dictMap.value[dictCode]
  if (!items) return ''
  return (
    items.find((item: Api.DataCenter.DictListItem) => String(item.value) === String(value))
      ?.label || ''
  )
}

// ── 权限方法 ──────────────────────────────────────────────────────────────────

/**
 * 设置按钮权限
 */
export const setButtonPermissions = (permissions: string[]) => {
  buttonPermissions.value = permissions
}

// ── 用户信息方法 ──────────────────────────────────────────────────────────────

/**
 * 设置用户信息
 */
export const setUserInfo = (newInfo: Api.Auth.UserInfo) => {
  info.value = newInfo
}

/**
 * 设置登录状态
 */
export const setLoginStatus = (status: boolean) => {
  isLogin.value = status
}

// ── 语言与搜索 ────────────────────────────────────────────────────────────────

/**
 * 设置语言（纯状态，不操作 router）
 */
export const setLanguageState = (lang: LanguageEnum) => {
  language.value = lang
}

/**
 * 设置搜索历史
 */
export const setSearchHistory = (list: AppRouteRecord[]) => {
  searchHistory.value = list
}

// ── 锁屏方法 ──────────────────────────────────────────────────────────────────

/**
 * 设置锁屏状态
 */
export const setLockStatus = (status: boolean) => {
  isLock.value = status
}

/**
 * 设置锁屏密码
 */
export const setLockPassword = (password: string) => {
  lockPassword.value = password
}

// ── 状态清理 ──────────────────────────────────────────────────────────────────

/**
 * 重置所有 auth 状态（登出时调用）
 * 仅清理本模块管理的响应式状态，不涉及其他 Store/Router
 */
export const resetAuthState = () => {
  // 保存 lastUserId
  const currentUserId = info.value.userId
  if (currentUserId) {
    localStorage.setItem(StorageConfig.LAST_USER_ID_KEY, String(currentUserId))
  }

  info.value = {}
  isLogin.value = false
  isLock.value = false
  lockPassword.value = ''
  clearDictCache()
  sessionStorage.removeItem('iframeRoutes')
}

/**
 * 检查并清理工作台标签页（如果不是同一用户登录）
 * 注意：这里需要 worktabStore 参数由调用方传入，避免直接依赖
 */
export const getAndClearLastUserId = (): string | null => {
  const lastUserId = localStorage.getItem(StorageConfig.LAST_USER_ID_KEY)
  localStorage.removeItem(StorageConfig.LAST_USER_ID_KEY)
  return lastUserId
}

/**
 * 获取当前用户 ID
 */
export const getCurrentUserId = () => info.value.userId

// ── 数据获取 ──────────────────────────────────────────────────────────────────

/**
 * 获取用户信息
 * 带超时保护（8s），避免阻塞路由初始化
 */
export const fetchUserInfo = async () => {
  try {
    const { data } = await Promise.race([
      fetchGetUserInfo(),
      new Promise<never>((_, reject) =>
        setTimeout(() => reject(new Error('获取用户信息超时')), 8000)
      )
    ])
    if (!data) return

    const userInfoData = userResponseTransformer(data as AppUserResponse)
    setUserInfo(userInfoData as unknown as Api.Auth.UserInfo)
  } catch (error) {
    logger.error('[fetchUserInfo] 加载用户信息失败:', error)
  }
}

/**
 * 获取字典列表
 * 带超时保护，避免后端不可达时阻塞页面加载
 */
export const fetchDictList = async () => {
  try {
    const controller = new AbortController()
    const timeoutId = setTimeout(() => controller.abort(), 8000)

    const res = await authFetchInternal(`${API_PREFIX.DICT}/all`, {
      signal: controller.signal
    })
    clearTimeout(timeoutId)

    const json = await res.json()
    const typesList: { id?: string; code?: string }[] = json?.types ?? []
    const items: { type_id?: string; sort?: number; [key: string]: unknown }[] = json?.items ?? []

    if (!items.length) {
      logger.warn('[fetchDictList] 字典数据为空，跳过初始化')
      return
    }

    const typeIdToCode: Record<string, string> = {}
    typesList.forEach((t) => {
      if (t.id && t.code) typeIdToCode[t.id] = t.code
    })

    const groupData: Record<string, Api.DataCenter.DictListItem[]> = {}
    items.forEach((item) => {
      const code = typeIdToCode[item.type_id ?? ''] || item.type_id || 'unknown'
      if (!groupData[code]) groupData[code] = []
      groupData[code].push(item as unknown as Api.DataCenter.DictListItem)
    })

    Object.keys(groupData).forEach((key) => {
      groupData[key] = groupData[key].slice().sort((a, b) => {
        return Number(a.sort || 0) - Number(b.sort || 0)
      })
    })

    setDictMap(groupData)
  } catch (error) {
    if (error instanceof DOMException && error.name === 'AbortError') {
      logger.warn('[fetchDictList] 请求超时（8s），跳过字典加载')
    } else {
      logger.error('[fetchDictList] 加载字典数据失败:', error)
    }
  }
}

/**
 * 获取按钮权限
 * 带超时保护（8s）
 */
export const fetchButtonPermissions = async () => {
  try {
    const result = await Promise.race([
      getCurrentUserButtonPermissions(),
      new Promise<never>((_, reject) =>
        setTimeout(() => reject(new Error('获取按钮权限超时')), 8000)
      )
    ])

    if (result.error) {
      logger.error('[fetchButtonPermissions] API 返回错误:', result.error)
      return
    }

    if (result.data && Array.isArray(result.data)) {
      setButtonPermissions(result.data)
    } else {
      logger.warn('[fetchButtonPermissions] 返回数据格式不正确:', result.data)
      setButtonPermissions([])
    }
  } catch (error) {
    if (error instanceof Error && error.message.includes('超时')) {
      logger.warn('[fetchButtonPermissions] 请求超时，使用空权限列表')
    } else {
      logger.error('[fetchButtonPermissions] 加载按钮权限失败:', error)
    }
    setButtonPermissions([])
  }
}
