import { vi } from 'vitest'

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
    onAuthStateChange: vi.fn().mockReturnValue({ data: { subscription: { unsubscribe: vi.fn() } } })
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

vi.mock('@/hooks', () => ({
  useSupabase: () => ({
    supabase: supabaseMock,
    responseHandle: vi.fn().mockResolvedValue({ data: null, error: null }),
    keysToSnakeDeep: vi.fn((v: unknown) => v)
  }),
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
const i18nGlobalStub = {
  t: (key: string) => key,
  te: () => false,
  tc: (key: string) => key,
  locale: 'zh',
  fallbackLocale: 'zh',
  availableLocales: ['zh', 'en']
}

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
