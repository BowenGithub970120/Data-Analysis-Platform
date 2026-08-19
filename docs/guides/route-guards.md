# 路由守卫与导航拦截规范

> **适用版本**: v3.0.1  
> **最后更新**: 2026-07-29  
> **相关文件**: `src/router/guards/beforeEach.ts`、`src/router/guards/afterEach.ts`、`src/router/index.ts`、`src/router/routes/staticRoutes.ts`

---

## 1. 概述

本规范定义路由守卫链的完整执行流程，包括前置守卫（`beforeEach`）和后置守卫（`afterEach`）的行为约定，以及导航拦截、异常处理和降级策略。

路由守卫是前端权限体系的第一道防线（配合后端 `@require_perm_async` 构成双层防御），负责：

- 登录态验证与重定向
- 动态路由注册与权限校验
- 页面标题设置与工作标签页管理
- 导航异常的统一降级处理

---

## 2. 守卫注册架构

守卫在 `src/router/index.ts` 的 `initRouter()` 中按序注册：

```
initRouter()
  ├── configureNProgress()          // 顶部进度条配置
  ├── setupBeforeEachGuard(router)  // 前置守卫（主逻辑）
  └── setupAfterEachGuard(router)   // 后置守卫（收尾）
```

**注册顺序不可调整**：`beforeEach` 必须在 `afterEach` 之前注册，否则导航生命周期错乱。

---

## 3. beforeEach 守卫链执行顺序

基于 `src/router/guards/beforeEach.ts` 实际代码，`handleRouteGuard()` 按以下顺序执行 6 个步骤：

```
router.beforeEach
  │
  ├─ NProgress.start()                          // 启动进度条
  │
  ├─ [1] handleLoginStatus()                    // 登录状态检查
  │     ├─ 已登录 + 本地有 userInfo → 快速通过（跳过网络校验）
  │     ├─ 已登录 + 本地无 userInfo → getSession 兜底校验
  │     ├─ 未登录 + 公开路由 → 放行
  │     └─ 未登录 + 需权限 → 跳转 Login（携带 redirect）
  │
  ├─ [2] routeInitFailed 检查                   // 防死循环保护
  │     └─ 已失败 → 放行已匹配路由 或 跳转 Exception500
  │
  ├─ [3] handleDynamicRoutes()                  // 动态路由注册（首次访问时）
  │     ├─ 防止并发：routeInitInProgress → next(false)
  │     ├─ fetchUserInfo() + fetchButtonPermissions()
  │     ├─ MenuProcessor.getMenuList()           // 前端/后端模式菜单
  │     ├─ RouteRegistry.register()              // 注册动态路由
  │     ├─ RoutePermissionValidator.validatePath()  // 权限验证
  │     └─ 重新导航到目标路由
  │
  ├─ [4] handleRootPathRedirect()               // 根路径 → 首页重定向
  │
  ├─ [5] to.matched.length > 0                  // 已匹配路由
  │     ├─ setWorktab(to)                        // 记录工作标签页
  │     ├─ setPageTitle(to)                      // 设置页面标题
  │     └─ next()                                // 放行
  │
  └─ [6] 兜底                                    // 未匹配任何路由
        └─ next({ name: 'Exception404' })
```

### 3.1 守卫状态变量（模块级）

| 变量                  | 类型      | 用途                           |
| --------------------- | --------- | ------------------------------ |
| `pendingLoading`      | `boolean` | 跟踪是否需要关闭全屏 loading   |
| `routeInitFailed`     | `boolean` | 路由初始化失败标记，防止死循环 |
| `routeInitInProgress` | `boolean` | 路由初始化进行中，防止并发请求 |

这些变量在 `setupBeforeEachGuard()` 被调用时重置（覆盖 HMR 热更新残留状态），且在 `auth:logout` 事件触发时通过 `resetRouterState()` 重置。

### 3.2 异常兜底

`handleRouteGuard()` 外层包裹 try-catch，任何未捕获异常统一跳转 `Exception500`：

```typescript
try {
  await handleRouteGuard(to, from, next, router)
} catch (error) {
  logger.error('[RouteGuard] 路由守卫处理失败:', error)
  closeLoading()
  next({ name: 'Exception500' })
}
```

---

## 4. afterEach 守卫

基于 `src/router/guards/afterEach.ts` 实际代码：

```
router.afterEach
  ├── scrollToTop()                    // 滚动到顶部
  ├── NProgress.done()                 // 关闭进度条（200ms 后 remove）
  │     └── 条件：settingStore.showNprogress === true
  └── 关闭 loading                     // 关闭全屏 loading 效果
        └── 条件：getPendingLoading() === true
```

**注意**：`afterEach` 中不包含路由权限校验——权限验证已在 `beforeEach` 的动态路由注册阶段（步骤 3）完成。

---

## 5. Token 过期处理

### 5.1 多层 Token 保障

项目采用 Supabase Auth，Token 过期处理分布在多个层级：

| 层级 | 文件 | 机制 |
| --- | --- | --- |
| **authFetch** | `src/utils/http/auth-fetch.ts` | 401 → refreshSession → 重试 1 次 |
| **axios 拦截器** | 全局 Axios 实例 | 401 → 清除 token → 跳转登录 |
| **beforeEach** | `src/router/guards/beforeEach.ts` | 动态路由注册阶段 401 → `next(false)` 取消导航 |

### 5.2 beforeEach 中的 401 处理

在 `handleDynamicRoutes()` 的 catch 块中：

```typescript
// 401 错误：axios 拦截器已处理退出登录，取消当前导航
if (isUnauthorizedError(error, isHttpError, ApiStatus)) {
  routeInitInProgress = false
  next(false) // 取消当前导航，不跳转（axios 拦截器已处理跳转）
  return
}
```

### 5.3 authFetch 中的 401 处理

```typescript
// src/utils/http/auth-fetch.ts
if (res.status === 401 && effectiveWithAuth && navigator.onLine !== false && hasSupabaseEnv) {
  const refreshed = await safeRefreshSession()
  const refreshedToken = refreshed?.session?.access_token ?? ''
  if (refreshedToken && refreshedToken !== token) {
    token = refreshedToken
    res = await doFetch(token) // 使用新 token 重试
  }
}
```

**关键约定**：

- 刷新失败时，由 Supabase `onAuthStateChange` 通知前端状态变更
- `auth:logout` 事件触发 → `resetRouterState(500)` 清理路由和菜单状态
- 登录页接收 `redirect` query 参数，登录成功后回跳

---

## 6. 403 降级策略

### 6.1 路由初始化阶段

动态路由注册过程中，任何非 401 错误（如后端菜单接口返回 403）统一跳转 403 页面：

```typescript
// 标记初始化失败，防止死循环
routeInitFailed = true
routeInitInProgress = false
// 跳转到 403 页面，使用 replace 避免产生历史记录
next({ name: 'Exception403', replace: true })
```

**设计意图**：用户需要明确知道自己被拒绝的原因，而非静默跳转首页。

### 6.2 目标路径无权限

动态路由注册成功后，如果用户直接访问的 URL 不在菜单权限内：

```typescript
const { path: validatedPath, hasPermission } = RoutePermissionValidator.validatePath(
  to.path,
  menuList,
  homePath.value || '/'
)

if (!hasPermission) {
  logger.warn(`[RouteGuard] 用户无权限访问路径: ${to.path}，已跳转到首页`)
  next({ path: validatedPath, replace: true }) // 跳转首页
}
```

**注意**：此场景跳转首页而非 403，因为该路径本身不在用户菜单中（可能是手动输入 URL），与"有路由但无按钮权限"的语义不同。

### 6.3 后端 API 返回 403

后端写接口使用 `@require_perm_async` 装饰器，无权限时返回 HTTP 403 + 业务错误码（2xxxx 段）。前端 `authFetch` 将错误抛出，由调用方 `createApi` / `createRawApi` 的 `parseResponse` 捕获并转换为 Error。

---

## 7. 参数校验失败处理

### 7.1 动态路由参数

对于 `detail/:id` 类型的路由参数，参数校验不在守卫层处理，而是：

1. **组件层校验**：在页面组件的 `onMounted` / `watch` 中校验 `route.params.id` 格式
2. **统一错误处理**：
   - 格式不合法 → 显示 `ElMessage.error('参数格式错误')` 并跳转列表页
   - 资源不存在（API 返回 404）→ 显示错误提示并跳转 404 页面

```typescript
// 推荐模式：在页面组件中校验路由参数
const route = useRoute()
const router = useRouter()

watch(
  () => route.params.id,
  (id) => {
    if (id && !isValidId(id as string)) {
      ElMessage.error('参数格式不合法')
      router.replace({ name: 'Exception404' })
    }
  },
  { immediate: true }
)
```

### 7.2 静态路由通配

`staticRoutes.ts` 中已注册 catch-all 路由：

```typescript
{
  path: '/:pathMatch(.*)*',
  name: 'Exception404',
  component: () => import('@views/exception/404/index.vue'),
  meta: { title: '404', isHideTab: true }
}
```

任何未匹配的路径都会被该路由捕获，无需在守卫中额外处理。

---

## 8. 导航取消机制

### 8.1 取消方式

| 方式 | 行为 | 使用场景 |
| --- | --- | --- |
| `next(false)` | 取消当前导航，停留在当前页面 | 并发初始化时等待、401 时取消 |
| `next({ name: 'Login' })` | 重定向到登录页 | 未登录访问需权限页面 |
| `next({ name: 'Exception403' })` | 重定向到 403 | 路由初始化失败（非 401） |
| `next({ name: 'Exception404' })` | 重定向到 404 | 路由未匹配 |
| `next({ name: 'Exception500' })` | 重定向到 500 | 守卫自身异常 |
| `next({ path: '...', replace: true })` | 替换当前历史记录 | 根路径重定向、权限跳转 |

### 8.2 禁止的行为

- **禁止在守卫中抛出未捕获的 Error**：会导致 Vue Router 进入错误状态，应统一 catch 后跳转 `Exception500`
- **禁止无限重定向循环**：`routeInitFailed` 标记确保初始化失败后不再重复尝试

---

## 9. 白名单路由（公开路由）

白名单路由定义在 `src/router/routes/staticRoutes.ts` 中，所有静态路由**无论是否登录都可以访问**。

### 9.1 当前白名单

| 路径                     | Name             | 说明                    |
| ------------------------ | ---------------- | ----------------------- |
| `/auth/login`            | `Login`          | 登录页                  |
| `/pages/login/scanLogin` | `ScanLogin`      | 牧集 APP 扫码登录回调   |
| `/auth/register`         | `Register`       | 注册页                  |
| `/auth/forget-password`  | `ForgetPassword` | 忘记密码                |
| `/privacy-policy`        | `PrivacyPolicy`  | 隐私政策                |
| `/403`                   | `Exception403`   | 403 错误页              |
| `/404` 或任意未匹配路径  | `Exception404`   | 404 错误页（catch-all） |
| `/500`                   | `Exception500`   | 500 错误页              |
| `/outside/**`            | `Outside`        | iframe 内嵌页面         |

### 9.2 白名单判定逻辑

```typescript
function isStaticRoute(path: string): boolean {
  // 遍历 staticRoutes，支持动态路由参数匹配（如 /:pathMatch(.*)*）
  // 将 :param 替换为正则 [^/]+，将 * 替换为 .*
}
```

在 `handleLoginStatus()` 中：

```typescript
const isPublicRoute = to.path === RoutesAlias.Login || isStaticRoute(to.path)
```

### 9.3 新增白名单规则

1. 在 `staticRoutes.ts` 中添加路由配置
2. 路由自动被 `isStaticRoute()` 识别为公开路由
3. **禁止**将包含敏感操作的页面加入白名单

---

## 10. 路由守卫性能优化

### 10.1 已登录快速路径

```typescript
// 已登录 + 本地有 userInfo → 跳过 session 网络校验
if (userStore.isLogin && userStore.getUserInfo?.userId) {
  return true // 快速通过，不发起网络请求
}
```

每次导航都调用 `getSession()` 会造成不必要的网络开销。只有在本地状态异常（`isLogin === true` 但 `userInfo.userId` 为空）时才进行兜底校验。

### 10.2 动态导入

守卫中所有核心模块均使用动态 `import()`，避免打入主 chunk：

- `RouteRegistry`、`MenuProcessor`、`IframeRouteManager`、`RoutePermissionValidator` → `import('../core')`
- `TreeUtils` → `import('@utils/tree')`
- `HttpError`、`ApiStatus` → 仅在 catch 块中动态导入
- `authEventBus` → `import('@/logic/authEventManager')`（监听 logout 事件）

### 10.3 菜单缓存

`MenuProcessor` 使用模块级 5 分钟缓存（`CACHE_TTL = 5 * 60 * 1000`），避免每次导航都重新请求菜单接口。

---

## 11. 与相关规范的联动

- **权限系统**：守卫中的权限校验依赖 `docs/guides/permissions.md` 定义的 RBAC 体系
- **路由配置**：静态路由和动态路由的 meta 属性定义见 `src/types/router/index.ts` 的 `RouteMeta` 接口
- **API 契约**：菜单接口的请求/响应格式见 `docs/guides/api-contract.md`
- **前端架构约定**：守卫是 Pinia Store（`userStore`、`menuStore`、`settingStore`）的主要消费者

---

## 12. 常见问题

### Q: 为什么 403 不是每次都跳转 403 页面？

A: 动态路由注册成功后，用户访问不在菜单中的路径跳转**首页**（因为该路径可能只是 URL 输入错误）。只有**路由初始化失败**（如后端拒绝返回菜单数据）时才跳转 403 页面，表示用户确实被拒绝访问系统。

### Q: `routeInitFailed` 什么时候重置？

A: 仅在以下两种情况：

1. 页面刷新（模块级变量自然重置）
2. `auth:logout` 事件触发 → `resetRouteInitState()` 显式重置

### Q: 如何在守卫中添加新的检查步骤？

A: 在 `handleRouteGuard()` 中按顺序插入新的检查函数，遵循"早返回"模式：

```typescript
// 新增步骤：在登录检查之后、路由初始化之前
if (!(await handleNewCheck(to, next))) {
  return // 返回 false 表示已处理跳转，不再继续
}
```
