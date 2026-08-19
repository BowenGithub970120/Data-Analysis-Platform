# Store 初始化规范

> 制定时间：2026-05-24  
> 状态：**生效**

---

## 核心规则

### 认证前置数据 → Router Guard (beforeEach)

以下数据 **必须** 在 `router/guards/beforeEach.ts` 中初始化，确保在任何页面渲染前可用：

| 数据类型 | 负责 store                                | 当前实现                 |
| -------- | ----------------------------------------- | ------------------------ |
| 用户信息 | `useUserStore().fetchUserInfo()`          | ✅ `handleDynamicRoutes` |
| 按钮权限 | `useUserStore().fetchButtonPermissions()` | ✅ `handleDynamicRoutes` |
| 菜单列表 | `useMenuStore().setMenuList()`            | ✅ `handleDynamicRoutes` |
| 动态路由 | `RouteRegistry.register()`                | ✅ `handleDynamicRoutes` |

**规则：**

- 以上数据 **禁止** 在 `onMounted` 中初始化（会导致页面闪烁或权限丢失）
- 路由守卫采用 **懒加载** 模式：仅在 `routeRegistry.isRegistered() === false` 时执行
- 并行请求：`userInfo` 与 `buttonPermissions` 使用 `Promise.all` 并行获取（见 `beforeEach.ts:handleDynamicRoutes`）

---

### 页面级数据 → onMounted

以下数据在 **组件挂载后** 初始化，适用于：

- 不影响路由权限的业务数据
- 可以懒加载的图表/表格数据
- 用户操作触发的数据

```typescript
// ✅ 正确：页面表格数据在 onMounted / useTable(immediate: true) 中自动加载
const { data, loading } = useTable({ core: { apiFn: fetchList, immediate: true } })

// ✅ 正确：需要手动控制时
onMounted(async () => {
  await store.loadPageData()
})

// ❌ 错误：认证相关数据不应在 onMounted 中初始化
onMounted(async () => {
  await userStore.fetchUserInfo() // 太晚了，权限已经需要在路由守卫中确认
})
```

---

### 全局共享状态 → App 启动时 (main.ts / App.vue)

| 数据类型 | 初始化位置                                                 | 原因         |
| -------- | ---------------------------------------------------------- | ------------ |
| 主题设置 | `App.vue` setupTheme                                       | 防止主题闪烁 |
| 语言设置 | `main.ts` setupI18n                                        | 全局可用     |
| 菜单角标 | `App.vue onMounted` → `useMenuBadge().startBadgeRefresh()` | 非阻塞轮询   |

---

## Store 初始化模式速查

```
应用启动
  ├── main.ts       → 全局插件初始化（i18n, pinia, router）
  ├── App.vue       → 主题初始化、菜单角标轮询
  └── router.beforeEach
        └── 首次已登录访问
              ├── userStore.fetchUserInfo()       ← 并行
              ├── userStore.fetchButtonPermissions() ← 并行
              └── menuStore.setMenuList(menuList)
                    └── RouteRegistry.register()

页面组件
  └── onMounted / useTable(immediate) → 业务数据
```

---

## 已知反模式（需要修复）

| 位置 | 问题 | 建议 |
| --- | --- | --- |
| 各业务 vue 组件 | 在 `onMounted` 里调用 `userStore.fetchUserInfo()` | 删除，用 `storeToRefs(userStore)` 直接读取已加载的数据 |
| store action | 直接在 store `$state` 初始化时发请求 | 改为 action 方法，由守卫或组件按需调用 |

---

## 与 `useTable` 的配合

`useTable` 配置 `immediate: true`（默认值）会在 `onMounted` 自动调用 `getData()`，这是 **推荐模式**：

```typescript
// 页面数据 — 由 useTable 的 onMounted 钩子自动初始化
const { data, loading, pagination } = useTable({
  core: {
    apiFn: fetchUserList,
    immediate: true // 默认 true，onMounted 自动加载
  }
})
```

如需手动控制（如依赖其他数据加载完才请求），使用 `immediate: false` + 手动 `getData()`：

```typescript
const { data, getData } = useTable({ core: { apiFn: fetchList, immediate: false } })

onMounted(async () => {
  await otherStore.load() // 等待依赖
  await getData()
})
```
