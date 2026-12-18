/**
 * 路由全局前置守卫模块
 *
 * 提供完整的路由导航守卫功能
 *
 * ## 主要功能
 *
 * - 登录状态验证和重定向
 * - 动态路由注册和权限控制
 * - 菜单数据获取和处理（前端/后端模式）
 * - 用户信息获取和缓存
 * - 页面标题设置
 * - 工作标签页管理
 * - 进度条和加载动画控制
 * - 静态路由识别和处理
 * - 错误处理和异常跳转
 *
 * @module router/guards/beforeEach
 */
import type { Router, RouteLocationNormalized, NavigationGuardNext } from 'vue-router'
import type { RouteRegistry, MenuProcessor } from '../core'
import type { AppRouteRecord } from '@/types'

import { nextTick } from 'vue'
import NProgress from 'nprogress'
import { getSession as getAuthSession } from '@/services/auth/auth-service'
import { useSettingStore } from '@/store/modules/setting'
import { useUserStore } from '@/store/modules/user'
import { useMenuStore } from '@/store/modules/menu'
import { setWorktab } from '@/utils/navigation'
import { setPageTitle } from '@/utils/router'
import { RoutesAlias } from '../routesAlias'
import { staticRoutes } from '../routes/staticRoutes'
import { loadingService } from '@/utils/ui'
import { useCommon } from '@/composables/useCommon'
import { getRouteRegistry } from '@/utils/navigation/preload'
import { logger } from '@/utils/logger'
import { QUANT_TRADING_DENIED_MSG } from '@/views/quant-analysis/quant-access'

// 路由注册器实例（优先使用预加载的实例）
let routeRegistry: RouteRegistry | null = null

// 菜单处理器实例
let menuProcessor: MenuProcessor | null = null

/**
 * 路由守卫状态（模块级变量，在 setupBeforeEachGuard 调用时重置，清除 HMR 热更新残留旧状态）
 */
// 跟踪是否需要关闭 loading
let pendingLoading = false
// 路由初始化失败标记，防止死循环
// 一旦设置为 true，只有刷新页面或重新登录才能重置
let routeInitFailed = false
// 路由初始化进行中标记，防止并发请求
let routeInitInProgress = false

/**
 * 获取 pendingLoading 状态
 */
export function getPendingLoading(): boolean {
  return pendingLoading
}

/**
 * 重置 pendingLoading 状态
 */
export function resetPendingLoading(): void {
  pendingLoading = false
}

/**
 * 获取路由初始化失败状态
 */
export function getRouteInitFailed(): boolean {
  return routeInitFailed
}

/**
 * 重置路由初始化状态（用于重新登录场景）
 */
export function resetRouteInitState(): void {
  routeInitFailed = false
  routeInitInProgress = false
}

/**
 * 设置路由全局前置守卫
 */
export function setupBeforeEachGuard(router: Router): void {
  // 重置守卫状态，清除 HMR 热更新可能残留的旧状态
  pendingLoading = false
  routeInitFailed = false
  routeInitInProgress = false

  // 优先使用预加载的路由注册器实例
  routeRegistry = getRouteRegistry()

  // 监听 auth:logout 事件，清理路由和菜单状态（动态导入避免打入主 chunk）
  void import('@/logic/authEventManager').then(({ authEventBus }) => {
    authEventBus.on('auth:logout', () => {
      const menuStore = useMenuStore()
      menuStore.setHomePath('')
      void import('../core').then(({ MenuProcessor: MP }) => MP.clearCache())
      resetRouterState(500)
    })
  })

  router.beforeEach(
    async (
      to: RouteLocationNormalized,
      from: RouteLocationNormalized,
      next: NavigationGuardNext
    ) => {
      try {
        await handleRouteGuard(to, from, next, router)
      } catch (error) {
        logger.error('[RouteGuard] 路由守卫处理失败:', error)
        closeLoading()
        next({ name: 'Exception500' })
      }
    }
  )
}

/**
 * 关闭 loading 效果
 */
function closeLoading(): void {
  if (pendingLoading) {
    nextTick(() => {
      loadingService.hideLoading()
      pendingLoading = false
    })
  }
}

/**
 * 给 Promise 加超时兜底。超时即 reject（由调用方 .catch 降级），
 * 防止 Supabase / 网络重试导致守卫内的 await 长时间挂起——那样全屏 loading
 * 遮罩（loadingService）会永不关闭、目标页永不渲染（2026-11-05 实测：
 * 无后端时 fetchUserInfo 抛 AuthRetryableFetchError 并指数退避重试）。
 */
function withTimeout<T>(promise: Promise<T>, ms: number, label: string): Promise<T> {
  let timer: ReturnType<typeof setTimeout> | undefined
  const timeout = new Promise<never>((_, reject) => {
    timer = setTimeout(() => reject(new Error(`${label} 超时(${ms}ms)`)), ms)
  })
  return Promise.race([promise, timeout]).finally(() => {
    if (timer) clearTimeout(timer)
  })
}

/**
 * 处理路由守卫逻辑
 */
async function handleRouteGuard(
  to: RouteLocationNormalized,
  from: RouteLocationNormalized,
  next: NavigationGuardNext,
  router: Router
): Promise<void> {
  const settingStore = useSettingStore()
  const userStore = useUserStore()

  // 启动进度条
  if (settingStore.showNprogress) {
    NProgress.start()
  }

  // 1. 检查登录状态
  if (!(await handleLoginStatus(to, userStore, next))) {
    return
  }

  // 2. 检查路由初始化是否已失败（防止死循环）
  if (routeInitFailed) {
    // 已经失败过，直接放行到错误页面，不再重试
    if (to.matched.length > 0) {
      next()
    } else {
      // 未匹配到路由，跳转到 500 页面
      next({ name: 'Exception500', replace: true })
    }
    return
  }

  // 3. 处理动态路由注册（仅在未注册时才显示 loading）
  // 🚀 性能优化: 每次导航都尝试从 preload 模块同步已注册的 registry，
  // 避免 preloadRoutes() 注册后 guard 仍使用旧实例导致重复 fetch 菜单。
  const preloadRegistry = getRouteRegistry()
  if (preloadRegistry?.isRegistered() && !routeRegistry?.isRegistered()) {
    routeRegistry = preloadRegistry
  }

  if (!routeRegistry?.isRegistered() && userStore.isLogin) {
    // 防止并发请求（快速连续导航场景）
    if (routeInitInProgress) {
      // 正在初始化中，等待完成后重新导航
      next(false)
      return
    }
    await handleDynamicRoutes(to, next, router)
    return
  }

  // 4. 处理根路径重定向
  if (handleRootPathRedirect(to, next)) {
    return
  }

  // 5. 处理已匹配的路由
  if (to.matched.length > 0) {
    setWorktab(to)
    setPageTitle(to)
    next()
    return
  }

  // 6. 未匹配到路由，跳转到 404
  next({ name: 'Exception404' })
}

/**
 * 处理登录状态
 * @returns true 表示可以继续，false 表示已处理跳转
 *
 * 性能优化：对于已确认登录态的用户，跳过 session 网络校验，
 * 仅在本地状态异常或首次加载时才调 getSession。
 * Supabase 的 onAuthStateChange 会自动处理 token 过期和刷新。
 */
async function handleLoginStatus(
  to: RouteLocationNormalized,
  userStore: ReturnType<typeof useUserStore>,
  next: NavigationGuardNext
): Promise<boolean> {
  const isPublicRoute = to.path === RoutesAlias.Login || isStaticRoute(to.path)

  // 已登录态时，轻量校验：只在怀疑 session 丢失时才做网络检查
  if (userStore.isLogin) {
    // 快速路径：本地已有 userInfo（说明之前已成功加载），跳过 session 校验
    // Supabase onAuthStateChange + axios 401 拦截器会兜底处理 token 过期
    if (userStore.getUserInfo?.userId) {
      return true
    }

    // 本地无 userInfo（异常状态），需要验证 session 是否真实存在
    const {
      data: { session }
    } = await getAuthSession()

    if (session) {
      return true
    }

    // 本地是登录态但实际无 session，重置登录状态并跳转登录页
    userStore.setLoginStatus(false)
    userStore.setUserInfo({} as Api.Auth.UserInfo)

    if (isPublicRoute) {
      return true
    }

    next({
      name: 'Login',
      query: { redirect: to.fullPath }
    })
    return false
  }

  // 未登录：允许访问公开路由
  if (isPublicRoute) {
    return true
  }

  // 未登录且访问需要权限的页面，跳转到登录页并携带 redirect 参数
  next({
    name: 'Login',
    query: { redirect: to.fullPath }
  })
  return false
}

/**
 * 检查路由是否为静态路由
 */
function isStaticRoute(path: string): boolean {
  const checkRoute = (routes: Record<string, unknown>[], targetPath: string): boolean => {
    return routes.some((route) => {
      // 处理动态路由参数匹配
      const routePath = String(route.path ?? '')
      const pattern = routePath.replace(/:[^/]+/g, '[^/]+').replace(/\*/g, '.*')
      const regex = new RegExp(`^${pattern}$`)

      if (regex.test(targetPath)) {
        return true
      }
      const children = route.children as Record<string, unknown>[] | undefined
      if (children && children.length > 0) {
        return checkRoute(children, targetPath)
      }
      return false
    })
  }

  return checkRoute(staticRoutes as unknown as Record<string, unknown>[], path)
}

/**
 * 处理动态路由注册
 */
async function handleDynamicRoutes(
  to: RouteLocationNormalized,
  next: NavigationGuardNext,
  router: Router
): Promise<void> {
  // 标记初始化进行中
  routeInitInProgress = true

  // 显示 loading（仅在首次初始化时显示）
  pendingLoading = true
  loadingService.showLoading()

  try {
    // 动态导入路由核心类，避免打入主 chunk
    const {
      RouteRegistry: RR,
      MenuProcessor: MP,
      IframeRouteManager,
      RoutePermissionValidator
    } = await import('../core')
    const { default: TreeUtils } = await import('@utils/tree')
    const { useWorktabStore } = await import('@/store/modules/worktab')

    // 1. 获取用户信息和按钮权限（改为串行请求，避免 Supabase auth token lock 竞争）
    // ⚠️ 网络不可达时 Supabase getUser 会抛 AuthRetryableFetchError 并指数退避重试，
    // 导致下方 await 长时间挂起、全屏 loading 遮罩永不关闭、目标页永不渲染。
    // 因此加 10s 超时兜底：超时即降级（不阻塞路由初始化），由 afterEach 负责关闭遮罩。
    const userStore = useUserStore()
    if (!userStore.getUserInfo?.userId) {
      await withTimeout(userStore.fetchUserInfo(), 10000, 'fetchUserInfo').catch((e) =>
        logger.warn('[RouteGuard] 获取用户信息失败（已超时/降级）:', (e as Error)?.message || e)
      )
      await withTimeout(userStore.fetchButtonPermissions(), 10000, 'fetchButtonPermissions').catch(
        (e) =>
          logger.warn('[RouteGuard] 获取按钮权限失败（已超时/降级）:', (e as Error)?.message || e)
      )
    }

    // 2. 获取菜单数据（MenuProcessor 内部已对后端失败回退前端菜单，但同样加超时防挂起）
    if (!menuProcessor) {
      menuProcessor = new MP()
    }
    const menuList = await withTimeout(menuProcessor.getMenuList(), 15000, 'getMenuList')

    // 3. 验证菜单数据
    if (!menuProcessor.validateMenuList(menuList)) {
      throw new Error('获取菜单列表失败，请重新登录')
    }

    // 4. 注册动态路由
    if (!routeRegistry) {
      routeRegistry = getRouteRegistry() || new RR(router)
    }
    routeRegistry.register(menuList)

    // 5. 装配路由
    const treeUtils = new TreeUtils({
      idKey: 'id',
      parentKey: 'parentId',
      childrenKey: 'children',
      deepClone: true
    })
    const menuStore = useMenuStore()
    menuStore.setMenuList(treeUtils.sortTreeByField(menuList, 'sort') as AppRouteRecord[])
    menuStore.addRemoveRouteFns(routeRegistry?.getRemoveRouteFns() || [])

    // 6. 保存 iframe 路由
    IframeRouteManager.getInstance().save()

    // 7. 验证工作标签页
    useWorktabStore().validateWorktabs(router)

    // 8. 验证目标路径权限
    const { homePath } = useCommon()
    const { path: validatedPath, hasPermission } = RoutePermissionValidator.validatePath(
      to.path,
      menuList,
      homePath.value || '/'
    )

    // 初始化成功，重置进行中标记
    routeInitInProgress = false

    // 9. 重新导航到目标路由
    if (!hasPermission) {
      // 无权限访问
      closeLoading()

      // P1-3：对量化实盘执行组的路径（trading / monitor），不再静默跳首页，
      // 而是跳转到 403 页面并携带业务定制提示文案，让用户理解"为什么这个菜单消失了"。
      // quant-access.ts 已声明该常量但此前未被任何代码消费，本条是它的首次接入。
      const quantTradingForbidden =
        to.path === '/quant-analysis/trading' || to.path === '/quant-analysis/monitor'

      if (quantTradingForbidden) {
        logger.warn(
          `[RouteGuard] 用户无权限访问量化实盘执行路径: ${to.path}，跳转到 403 并展示业务提示`
        )
        next({
          name: 'Exception403',
          replace: true,
          // P1-3：把业务定制文案直接透传到 403 页面，避免 403 模块反向依赖 quant-access
          query: { reason: 'quant-trading', msg: QUANT_TRADING_DENIED_MSG }
        })
      } else {
        // 其他无权限路径：保留原有跳首页行为
        logger.warn(`[RouteGuard] 用户无权限访问路径: ${to.path}，已跳转到首页`)
        next({
          path: validatedPath,
          replace: true
        })
      }
    } else {
      // 有权限，正常导航
      next({
        path: to.path,
        query: to.query,
        hash: to.hash,
        replace: true
      })
    }
  } catch (error) {
    logger.error('[RouteGuard] 动态路由注册失败:', error)

    // 关闭 loading
    closeLoading()

    // 动态导入错误处理工具
    const { ApiStatus } = await import('@/utils/http/status')
    const { isHttpError } = await import('@/utils/http/error')

    // 401 错误：axios 拦截器已处理退出登录，取消当前导航
    if (isUnauthorizedError(error, isHttpError, ApiStatus)) {
      // 重置状态，允许重新登录后再次初始化
      routeInitInProgress = false
      next(false)
      return
    }

    // 标记初始化失败，防止死循环
    routeInitFailed = true
    routeInitInProgress = false

    // 输出详细错误信息，便于排查
    if (isHttpError(error)) {
      logger.error(`[RouteGuard] 错误码: ${error.code}, 消息: ${error.message}`)
    }

    // 跳转到 403 页面，使用 replace 避免产生历史记录
    next({ name: 'Exception403', replace: true })
  }
}

/**
 * 重置路由相关状态
 */
export function resetRouterState(delay: number): void {
  setTimeout(() => {
    routeRegistry?.unregister()

    // 动态导入 IframeRouteManager
    void import('../core').then(({ IframeRouteManager }) => {
      IframeRouteManager.getInstance().clear()
    })

    const menuStore = useMenuStore()
    menuStore.removeAllDynamicRoutes()
    menuStore.setMenuList([])

    // 重置路由初始化状态，允许重新登录后再次初始化
    resetRouteInitState()
  }, delay)
}

/**
 * 处理根路径重定向到首页
 * @returns true 表示已处理跳转，false 表示无需跳转
 */
function handleRootPathRedirect(to: RouteLocationNormalized, next: NavigationGuardNext): boolean {
  if (to.path !== '/') {
    return false
  }

  const { homePath } = useCommon()
  if (homePath.value && homePath.value !== '/') {
    next({ path: homePath.value, replace: true })
    return true
  }

  return false
}

/**
 * 判断是否为未授权错误（401）
 */
function isUnauthorizedError(
  error: unknown,
  isHttpError: (e: unknown) => e is { code: number; message: string },
  ApiStatus: { unauthorized: number }
): boolean {
  return isHttpError(error) && error.code === ApiStatus.unauthorized
}
