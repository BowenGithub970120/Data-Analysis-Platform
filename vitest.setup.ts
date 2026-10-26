import { vi } from 'vitest'

// ─────────────────────────────────────────────────────────────────────────────
// 全局共享桩（vi.hoisted）
//
// 重要：vi.mock 的工厂函数会被 vitest **hoist 到文件顶部**，因此工厂内部
// 不能引用文件顶层的普通 const（会触发 TDZ → "There was an error when mocking
// a module ... make sure there are no top level variables inside"）。
//
// 解决方案：把所有 vi.mock 工厂需要引用的共享桩（supabaseMock、useSupabase 桩、
// i18n 桩）都放进 vi.hoisted(() => {...})，由 vitest 在 hoist 阶段一并提升，
// 保证工厂执行时这些引用已就绪。
// ─────────────────────────────────────────────────────────────────────────────
const { supabaseMock, useSupabaseStub, i18nGlobalStub } = vi.hoisted(() => {
  // supabase 查询构建器桩：支持链式调用 select/eq/single/update/insert/delete 等
  function createSupabaseQueryChain() {
    const chain: Record<string, unknown> = {}
    const methods = [
      'select',
      'eq',
      'neq',
      'gt',
      'gte',
      'lt',
      'lte',
      'like',
      'ilike',
      'in',
      'is',
      'not',
      'or',
      'order',
      'limit',
      'range',
      'single',
      'maybeSingle',
      'insert',
      'update',
      'delete',
      'upsert',
      'count',
      'returns',
      'then',
      'csv',
      'abortSignal',
      'rollback'
    ]
    for (const m of methods) {
      chain[m] = vi.fn().mockReturnThis()
    }
    // then —— 让 await 直接拿到 { data, error } 形态
    chain.then = (resolve: (v: unknown) => void) =>
      Promise.resolve({ data: null, error: null }).then(resolve)
    return chain
  }

  const supabaseMock = {
    auth: {
      getUser: vi.fn().mockResolvedValue({ data: { user: null }, error: null }),
      getSession: vi.fn().mockResolvedValue({ data: { session: null }, error: null }),
      signOut: vi.fn().mockResolvedValue({ error: null }),
      signInWithPassword: vi
        .fn()
        .mockResolvedValue({ data: { user: null, session: null }, error: null }),
      signUp: vi.fn().mockResolvedValue({ data: { user: null, session: null }, error: null }),
      refreshSession: vi.fn().mockResolvedValue({ data: { session: null }, error: null }),
      resetPasswordForEmail: vi.fn().mockResolvedValue({ data: {}, error: null }),
      updateUser: vi.fn().mockResolvedValue({ data: { user: null }, error: null }),
      onAuthStateChange: vi
        .fn()
        .mockReturnValue({ data: { subscription: { unsubscribe: vi.fn() } } })
    },
    from: vi.fn(() => createSupabaseQueryChain()),
    rpc: vi.fn().mockResolvedValue({ data: null, error: null }),
    functions: { invoke: vi.fn().mockResolvedValue({ data: null, error: null }) },
    channel: vi.fn(() => ({
      on: vi.fn().returnThis(),
      subscribe: vi.fn().mockReturnValue({ unsubscribe: vi.fn() }),
      unsubscribe: vi.fn()
    })),
    removeChannel: vi.fn(),
    getChannels: vi.fn().mockReturnValue([])
  }

  // useSupabase 桩：auth/api/system 多个模块在顶层解构 useSupabase()，
  // 统一通过此桩返回 supabaseMock，避免真实实现在导入期初始化失败。
  const useSupabaseStub = () => ({
    supabase: supabaseMock,
    responseHandle: vi.fn().mockResolvedValue({ data: null, error: null }),
    keysToSnakeDeep: vi.fn((v: unknown) => v)
  })

  const i18nGlobalStub = {
    t: (key: string) => key,
    te: () => false,
    tc: (key: string) => key,
    locale: 'zh',
    fallbackLocale: 'zh',
    availableLocales: ['zh', 'en']
  }

  return { supabaseMock, useSupabaseStub, i18nGlobalStub }
})

// ─────────────────────────────────────────────────────────────────────────────
// 全局 mock：@/plugins/supabase（根因修复）
//
// 根因：src/plugins/supabase.ts 在模块顶层调用
//   `createClient(SUPABASE_CONFIG.url, SUPABASE_CONFIG.anonKey, ...)`
// 测试环境（DEV 且无 VITE_SUPABASE_URL/KEY）下这两个值为空，createClient 抛错，
// 导致该模块 import 期失败。任何传递性导入它的模块（首当其冲是
// src/composables/useSupabase.ts，其 `import { supabase } from '@/plugins/supabase'`）
// 随之加载失败 → `useSupabase` 导出为 undefined →
// `security.ts:9`/`auth.ts:21` 顶层 `useSupabase()` 抛 "useSupabase is not a function"，
// 连锁拖垮所有传递性导入 auth/api/system 的测试（"There was an error when mocking a module"）。
//
// 修复：全局 mock @/plugins/supabase，提供 supabaseMock 客户端桩。这样真实
// useSupabase.ts（以及 auth/security 顶层 useSupabase()）能正常加载并返回 supabaseMock，
// 无需再从索引层伪造 @/composables 的整体导出，保留其余 composable 真实实现。
// ─────────────────────────────────────────────────────────────────────────────
vi.mock('@/plugins/supabase', () => ({
  supabase: supabaseMock,
  // 兼容可能存在的默认导出引用
  default: { supabase: supabaseMock }
}))

// ─────────────────────────────────────────────────────────────────────────────
// 全局 mock：@/hooks
//
// 根因：src/api/auth/auth.ts:20 在模块顶层调用 `const { supabase } = useSupabase()`，
// 其他多个 api/system/* 模块同样在顶层解构 useSupabase()。
// 在测试环境中 @/plugins/supabase 可能未初始化或存在循环依赖，导致 useSupabase
// 为 undefined，所有传递性导入 auth 模块的测试都会失败（TypeError: useSupabase is not a function）。
//
// 解决方案：在全局 setup 中 mock @/hooks，提供 useSupabase 的桩实现，
// 同时为其他 hook 提供合理桩，避免传递性导入链断裂。
// ─────────────────────────────────────────────────────────────────────────────
vi.mock('@/hooks', () => ({
  useSupabase: useSupabaseStub,
  useCommon: () => ({
    scrollToTop: vi.fn(),
    throttle: vi.fn(),
    debounce: vi.fn()
  }),
  useChartOps: () => ({
    themeColor: '#409EFF',
    chartColors: ['#409EFF', '#67C23A', '#E6A23C', '#F56C6C'],
    isDark: { value: false }
  }),
  useChartComponent: () => ({
    chartRef: { value: null },
    chartInstance: { value: null },
    isEmpty: { value: false },
    loading: { value: false },
    setOption: vi.fn(),
    resize: vi.fn(),
    dispose: vi.fn(),
    clear: vi.fn()
  }),
  useChart: () => ({
    chartRef: { value: null },
    chartInstance: { value: null },
    isEmpty: { value: false },
    loading: { value: false },
    setOption: vi.fn(),
    resize: vi.fn(),
    dispose: vi.fn(),
    clear: vi.fn()
  }),
  useLogin: () => ({
    loginForm: { value: {} },
    loginLoading: { value: false },
    handleLogin: vi.fn(),
    handleReset: vi.fn()
  }),
  usePermission: () => ({
    permissions: { value: [] },
    hasPermission: vi.fn(() => true),
    hasRole: vi.fn(() => false),
    isSuperAdmin: { value: false },
    isAdmin: { value: false },
    fetchCurrentUser: vi.fn().mockResolvedValue(undefined),
    currentUser: { value: null },
    currentRole: { value: null },
    userPermissions: { value: [] },
    userMenus: { value: [] }
  }),
  useAppMode: () => ({
    isDark: { value: false },
    toggleDark: vi.fn(),
    mode: { value: 'light' }
  }),
  useAuth: () => ({
    isLogin: { value: false },
    token: { value: '' },
    login: vi.fn(),
    logout: vi.fn()
  }),
  useTable: () => ({
    tableData: { value: [] },
    loading: { value: false },
    pagination: { value: { page: 1, pageSize: 10, total: 0 } }
  }),
  useTableColumns: () => ({
    columns: { value: [] },
    setColumns: vi.fn()
  }),
  useTheme: () => ({
    theme: { value: 'light' },
    setTheme: vi.fn()
  }),
  useCeremony: () => ({
    showFireworks: { value: false },
    showFestival: { value: false }
  }),
  useFastEnter: () => ({
    fastEnterList: { value: [] }
  }),
  useHeaderBar: () => ({
    headerBarList: { value: [] }
  }),
  useLayoutHeight: () => ({
    layoutHeight: { value: 0 }
  }),
  useAutoLayoutHeight: () => ({
    layoutHeight: { value: 0 }
  }),
  useImageViewer: () => ({
    showViewer: { value: false },
    viewerList: { value: [] },
    open: vi.fn(),
    close: vi.fn()
  }),
  useMultiChart: () => ({
    chartRefs: { value: [] },
    resizeAll: vi.fn(),
    disposeAll: vi.fn()
  }),
  useInventoryChart: () => ({
    chartRef: { value: null },
    setOption: vi.fn(),
    resize: vi.fn(),
    dispose: vi.fn()
  }),
  useTableHeight: () => ({
    tableHeight: { value: 400 }
  }),
  useButtonPermission: () => ({
    hasButtonPermission: vi.fn(() => true),
    buttonPermissions: { value: [] }
  }),
  useFieldPerm: () => ({
    hasFieldPerm: vi.fn(() => true),
    fieldPerms: { value: [] }
  }),
  useFormFieldPerm: () => ({
    hasFieldPerm: vi.fn(() => true),
    fieldPerms: { value: [] }
  })
}))

// ─────────────────────────────────────────────────────────────────────────────
// 全局 mock：@/composables（索引整体桩）
//
// 根因（循环依赖，两次误诊后实证）：
//   @/composables/index.ts → usePermission.ts（顶层 `useSupabase()` 且 import
//   @/services/auth/auth-service）→ auth-service → api/auth/auth.ts（顶层
//   `useSupabase()`）→ 回到 @/composables（尚在加载中，导出未就绪）
//   → auth.ts:21 拿到 undefined → "useSupabase is not a function"。
//   该循环在测试环境的任何「真实索引求值」路径上都会触发（含 importOriginal）。
//
// 修复：整体桩化 @/composables 索引（打破循环），覆盖 index.ts 全部运行时导出，
// useSupabase 用共享 useSupabaseStub（返回 supabaseMock）。仅 mock 子模块
// @/composables/useSupabase 不够 —— 索引的 re-export 不会继承子模块 mock（实证）。
// 若后续新增索引导出而未在此登记，会在测试中表现为 "xxx is not a function"，
// 届时在此补桩即可。
// ─────────────────────────────────────────────────────────────────────────────
vi.mock('@/composables', () => ({
  // 认证与权限
  useSupabase: useSupabaseStub,
  useLogin: () => ({
    loginForm: { value: {} },
    loginLoading: { value: false },
    handleLogin: vi.fn(),
    handleReset: vi.fn()
  }),
  usePermission: () => ({
    permissions: { value: [] },
    hasPermission: vi.fn(() => true),
    hasRole: vi.fn(() => false),
    isSuperAdmin: { value: false },
    isAdmin: { value: false },
    fetchCurrentUser: vi.fn().mockResolvedValue(undefined),
    currentUser: { value: null },
    currentRole: { value: null },
    userPermissions: { value: [] },
    userMenus: { value: [] }
  }),
  useAuth: () => ({
    isLogin: { value: false },
    token: { value: '' },
    login: vi.fn(),
    logout: vi.fn()
  }),
  useButtonPermission: () => ({
    hasButtonPermission: vi.fn(() => true),
    buttonPermissions: { value: [] }
  }),
  useFieldPerm: () => ({
    hasFieldPerm: vi.fn(() => true),
    fieldPerms: { value: [] }
  }),
  useFormFieldPerm: () => ({
    hasFieldPerm: vi.fn(() => true),
    fieldPerms: { value: [] }
  }),
  useAppMode: () => ({
    isDark: { value: false },
    toggleDark: vi.fn(),
    mode: { value: 'light' }
  }),
  // 表格与数据
  useTable: () => ({
    tableData: { value: [] },
    loading: { value: false },
    pagination: { value: { page: 1, pageSize: 10, total: 0 } }
  }),
  useTableColumns: () => ({ columns: { value: [] }, setColumns: vi.fn() }),
  useTableHeight: () => ({ tableHeight: { value: 400 } }),
  // 图表
  useChart: () => ({
    chartRef: { value: null },
    chartInstance: { value: null },
    isEmpty: { value: false },
    loading: { value: false },
    setOption: vi.fn(),
    resize: vi.fn(),
    dispose: vi.fn(),
    clear: vi.fn()
  }),
  useChartComponent: () => ({
    chartRef: { value: null },
    chartInstance: { value: null },
    isEmpty: { value: false },
    loading: { value: false },
    setOption: vi.fn(),
    resize: vi.fn(),
    dispose: vi.fn(),
    clear: vi.fn()
  }),
  useChartOps: () => ({
    themeColor: '#409EFF',
    chartColors: ['#409EFF', '#67C23A', '#E6A23C', '#F56C6C'],
    isDark: { value: false }
  }),
  useMultiChart: () => ({ chartRefs: { value: [] }, resizeAll: vi.fn(), disposeAll: vi.fn() }),
  useInventoryChart: () => ({
    chartRef: { value: null },
    setOption: vi.fn(),
    resize: vi.fn(),
    dispose: vi.fn()
  }),
  useECharts: () => ({
    chartRef: { value: null },
    setOption: vi.fn(),
    resize: vi.fn(),
    dispose: vi.fn()
  }),
  // 布局与 UI
  useTheme: () => ({ theme: { value: 'light' }, setTheme: vi.fn() }),
  initializeTheme: vi.fn(),
  useLayoutHeight: () => ({ layoutHeight: { value: 0 } }),
  useAutoLayoutHeight: () => ({ layoutHeight: { value: 0 } }),
  useBreakpoints: () => ({ isMobile: { value: false } }),
  useResponsive: () => ({ isMobile: { value: false } }),
  isMobileDevice: false,
  RESPONSIVE_BREAKPOINTS: {},
  useCommon: () => ({ scrollToTop: vi.fn(), throttle: vi.fn(), debounce: vi.fn() }),
  useCeremony: () => ({ showFireworks: { value: false }, showFestival: { value: false } }),
  useFastEnter: () => ({ fastEnterList: { value: [] } }),
  useHeaderBar: () => ({ headerBarList: { value: [] } }),
  useImageViewer: () => ({
    showViewer: { value: false },
    viewerList: { value: [] },
    open: vi.fn(),
    close: vi.fn()
  }),
  useScrollHint: () => ({ showHint: { value: false } }),
  // 数据存储
  useStorage: () => ({ get: vi.fn(), set: vi.fn(), remove: vi.fn() }),
  // 业务级共享
  useMenuBadge: () => ({ badge: { value: 0 } }),
  useCrawlProgress: () => ({ progressList: { value: [] }, visibleItems: { value: [] } }),
  useCrawlerPolling: () => ({ startPolling: vi.fn(), stopPolling: vi.fn() }),
  CRAWLER_POLL_INTERVAL_MS: 5000,
  calcDuration: vi.fn((start: number, end: number) => Math.max(0, end - start)),
  formatDuration: vi.fn((ms: number) => `${ms}ms`),
  useMarketFilters: () => ({ filterOptions: { value: {} } }),
  useQuantDataSource: () => ({ dataSource: { value: null } })
}))

// ─────────────────────────────────────────────────────────────────────────────
// 全局 mock：@/locales
//
// 根因：@/utils/http/api-base 顶层 `import { $t } from '@/locales'`，
// 而 @/locales → @/utils/storage → @/router → @/api/system/system-manage
// → system-manage-roles → createRawApi()（来自 api-base）形成循环依赖。
// 加载 api-base 时 createRawApi 尚未定义，导致 TypeError: createRawApi is not a function。
//
// 解决方案：全局 mock @/locales，提供 $t 桩函数，截断循环依赖链。
// 测试文件中如需自定义 i18n 行为，可用 vi.mock('@/locales') 覆盖（测试级 mock 优先）。
// ─────────────────────────────────────────────────────────────────────────────
vi.mock('@/locales', () => ({
  default: { global: i18nGlobalStub },
  i18n: { global: i18nGlobalStub },
  $t: (key: string) => key,
  languageOptions: [
    { value: 'zh', label: '简体中文' },
    { value: 'en', label: 'English' }
  ]
}))

// ─────────────────────────────────────────────────────────────────────────────
// 全局 mock：fetch
//
// 根因：部分 store 模块（如 quant-strategy）在顶层初始化时调用 fetch 请求
// localhost:3000，并行测试时会导致 ECONNREFUSED 错误并使测试偶发失败。
//
// 解决方案：全局 mock fetch，返回空的 JSON 响应。测试文件如需自定义
// fetch 行为，可用 vi.spyOn(global, 'fetch') 或 vi.unmock 覆盖。
// ─────────────────────────────────────────────────────────────────────────────
global.fetch = vi.fn().mockImplementation(() =>
  Promise.resolve({
    ok: true,
    status: 200,
    json: () => Promise.resolve({ data: [], success: true }),
    text: () => Promise.resolve(''),
    headers: new Headers(),
    clone: function () {
      return this
    }
  } as Response)
)

// ─────────────────────────────────────────────────────────────────────────────
// 全局 stub：IntersectionObserver
//
// 根因：ChainNavBar.vue 在挂载时实例化 IntersectionObserver 用于滚动监听，
// 而测试运行环境（happy-dom 基底）默认未提供该全局对象，导致 ChainNavBar 相关
// 测试在控制台抛出 `ReferenceError: IntersectionObserver is not defined`。
// 该错误是非致命的（不计入 failed），但会污染测试输出、干扰结果判读。
//
// 解决方案：在全局 setup 中提供一个最小的 IntersectionObserver 桩实现，
// 暴露 observe/disconnect/unobserve/takeRecords 等必需方法，使其可被安全调用。
// 测试文件如需自定义交叉观察行为，可用 vi.stubGlobal('IntersectionObserver', ...)
// 覆盖本桩。
// ─────────────────────────────────────────────────────────────────────────────
class IntersectionObserverStub {
  constructor(_cb: IntersectionObserverCallback) {}
  readonly root: Element | Document | null = null
  readonly rootMargin: string = ''
  readonly thresholds: ReadonlyArray<number> = []
  observe(): void {}
  unobserve(): void {}
  disconnect(): void {}
  takeRecords(): IntersectionObserverEntry[] {
    return []
  }
}

globalThis.IntersectionObserver = IntersectionObserverStub as unknown as typeof IntersectionObserver

// ─────────────────────────────────────────────────────────────────────────────
// 全局 stub：indexedDB
//
// 根因：src/utils/storage/notification-storage.ts 的 NotificationStorage.init()
// 在 L29 直接调用全局 `indexedDB.open(...)` 打开 IndexedDB 数据库。测试运行环境
// （happy-dom 基底）默认未提供该全局对象，导致相关模块被导入/触发时抛出
// `ReferenceError: indexedDB is not defined`，污染测试输出、干扰结果判读
// （与上方 IntersectionObserver 桩同源：测试环境缺浏览器全局对象）。
//
// 解决方案：提供一个最小的 indexedDB fake，使 init() 返回的 Promise 能正常
// resolve（避免挂起），同时消除 ReferenceError 告警。该 fake 不模拟真实
// IndexedDB 行为（相关测试未断言存储结果）：open 返回的 request 在微任务中
// 直接触发 onsuccess，使 init() 走 success 分支（this.db = request.result）。
// 测试文件如需自定义 indexedDB 行为，可用 vi.stubGlobal('indexedDB', ...) 覆盖本桩。
// ─────────────────────────────────────────────────────────────────────────────
class FakeIDBRequest {
  result: unknown = null
  onsuccess: ((e: unknown) => void) | null = null
  onerror: ((e: unknown) => void) | null = null
  onupgradeneeded: ((e: unknown) => void) | null = null
  constructor() {
    queueMicrotask(() => this.onsuccess?.({ target: this }))
  }
}

class FakeIDBFactory {
  open(): FakeIDBRequest {
    return new FakeIDBRequest()
  }
  deleteDatabase(): FakeIDBRequest {
    return new FakeIDBRequest()
  }
}

globalThis.indexedDB = new FakeIDBFactory() as unknown as IDBFactory
