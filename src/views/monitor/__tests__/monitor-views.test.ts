/**
 * monitor 模块视图冒烟测试
 *
 * 验证缓存监控、日志查询、IP 白名单管理等页面可挂载。
 * 使用 stubs 处理 Element Plus 组件和路由依赖，不测试复杂交互。
 */
import { describe, it, expect, vi, beforeEach } from 'vitest'
import { mount } from '@vue/test-utils'
import { setActivePinia, createPinia } from 'pinia'
import { ref, reactive, computed, watch, onMounted, nextTick, h } from 'vue'

// ── Stub auto-imported Vue globals ────────────────────────────────────────────
vi.stubGlobal('ref', ref)
vi.stubGlobal('reactive', reactive)
vi.stubGlobal('computed', computed)
vi.stubGlobal('watch', watch)
vi.stubGlobal('onMounted', onMounted)
vi.stubGlobal('nextTick', nextTick)
vi.stubGlobal('h', h)
vi.stubGlobal('storeToRefs', () => ({}))

// ── Mock @/hooks ──────────────────────────────────────────────────────────────
// LogsView 实际从 @/composables 导入 useTable（非 @/hooks），挂同一受控桩
// （否则拿到全局 setup 桩，缺 columns/data/pagination 等字段，挂载即抛
//  "Cannot read properties of undefined (reading 'value')"）。
vi.mock('@/composables', () => ({
  useTable: () => ({
    columns: ref([]),
    columnChecks: ref([]),
    data: ref([]),
    loading: ref(false),
    pagination: ref({ current: 1, size: 10, total: 0 }),
    getData: vi.fn(),
    refreshData: vi.fn(),
    handleSizeChange: vi.fn(),
    handleCurrentChange: vi.fn(),
    handleSelectionChange: vi.fn()
  }),
  useAuth: () => ({
    isAdmin: ref(false),
    hasPerm: vi.fn(() => true)
  }),
  useSupabase: () => ({ supabase: null, responseHandle: vi.fn() })
}))

vi.mock('@/hooks', () => ({
  useTable: () => ({
    columns: ref([]),
    columnChecks: ref([]),
    data: ref([]),
    loading: ref(false),
    pagination: ref({ current: 1, size: 10, total: 0 }),
    getData: vi.fn(),
    refreshData: vi.fn(),
    handleSizeChange: vi.fn(),
    handleCurrentChange: vi.fn(),
    handleSelectionChange: vi.fn()
  }),
  useAuth: () => ({
    isAdmin: ref(false),
    hasPerm: vi.fn(() => true)
  }),
  useSupabase: () => ({ supabase: null, responseHandle: vi.fn() })
}))

// ── Mock stores ───────────────────────────────────────────────────────────────
vi.mock('@/store/modules/user', () => ({
  useUserStore: () => ({
    permissions: ['monitor:cache:view', 'monitor:logs:view', 'monitor:ip:add'],
    isLogin: true,
    getUserInfo: { userName: 'admin', nickName: 'Admin' }
  })
}))

vi.mock('@/store/modules/setting', () => ({
  useSettingStore: () => ({ isDark: ref(false) })
}))

vi.mock('@/store/modules/table', () => ({
  useTableStore: () => ({ size: 'default', refreshKey: 0, refresh: vi.fn() })
}))

// ── Mock i18n ─────────────────────────────────────────────────────────────────
const mockT = vi.fn((key: string) => key)
vi.mock('vue-i18n', () => ({
  useI18n: () => ({ t: mockT, locale: ref('zh') }),
  createI18n: () => ({ global: { t: mockT, locale: { value: 'zh' } }, install: vi.fn() })
}))

// ── Mock element-plus 服务 ────────────────────────────────────────────────────
vi.mock('@/utils/element', () => ({
  ElMessage: vi.fn(),
  ElMessageBox: { confirm: vi.fn(), alert: vi.fn() },
  ElNotification: vi.fn(),
  HttpError: class HttpError extends Error {
    constructor(message: string) {
      super(message)
      this.name = 'HttpError'
    }
  }
}))

vi.stubGlobal('ElMessage', { error: vi.fn(), success: vi.fn(), warning: vi.fn() })
vi.stubGlobal('ElNotification', vi.fn())
vi.stubGlobal('ElMessageBox', { confirm: vi.fn(), alert: vi.fn() })
vi.stubGlobal('ElLoading', { service: vi.fn(() => ({ close: vi.fn() })) })

// ── Mock router ───────────────────────────────────────────────────────────────
vi.mock('vue-router', () => ({
  useRouter: () => ({
    push: vi.fn(),
    replace: vi.fn(),
    currentRoute: { value: { path: '/monitor/cache' } }
  }),
  useRoute: () => ({ query: {}, params: {}, path: '/monitor/cache', name: 'MonitorCache' }),
  createRouter: vi.fn(() => ({ install: vi.fn(), push: vi.fn(), replace: vi.fn() })),
  createWebHistory: vi.fn(() => ({}))
}))

// ── Mock API ──────────────────────────────────────────────────────────────────
vi.mock('@/api/monitor/ip-whitelist', () => ({
  ipWhitelistApi: {
    fetchConfig: vi.fn(async () => ({ enabled: false })),
    fetchList: vi.fn(async () => ({ records: [], total: 0 })),
    setConfig: vi.fn(async () => ({ enabled: false })),
    add: vi.fn(async () => ({})),
    update: vi.fn(async () => ({})),
    delete: vi.fn(async () => undefined),
    batchDelete: vi.fn(async () => undefined),
    check: vi.fn(async () => ({ allowed: true }))
  }
}))

vi.mock('@/api/monitor/cache', () => ({
  default: {
    fetchStats: vi.fn(async () => ({
      enabled: true,
      l1: { size: 100, max_size: 1000, hit_count: 950, miss_count: 50, hit_rate: 95 },
      l2: { available: true, size: 200, hit_count: 180, miss_count: 20, fresh_fills: 10 }
    })),
    fetchKeys: vi.fn(async () => ({
      items: [{ key: 'test:key1', type: 'str', value: 'hello', size: 5 }],
      total: 1,
      page: 1,
      page_size: 50
    })),
    deleteKey: vi.fn(),
    clearAll: vi.fn(),
    deleteNamespace: vi.fn(),
    fetchKeyValue: vi.fn(async () => ({ key: 'test', type: 'str', value: 'data' })),
    setKeyValue: vi.fn()
  },
  CacheStats: {},
  CacheKeyItem: {}
}))

vi.mock('@/services/auth/ip-whitelist-service', () => ({
  ipWhitelistService: {
    getList: vi.fn(async () => ({ list: [], total: 0 })),
    isEnabled: vi.fn(async () => false),
    setEnabled: vi.fn(async () => undefined),
    add: vi.fn(async () => undefined),
    update: vi.fn(async () => undefined),
    delete: vi.fn(async () => undefined)
  },
  IPWhitelistItem: {}
}))

vi.mock('@/api/system/monitor', () => ({
  fetchLoginLogs: vi.fn(async () => ({ list: [], total: 0 })),
  fetchOperationLogs: vi.fn(async () => ({ list: [], total: 0 })),
  fetchSystemLogs: vi.fn(async () => ({ list: [], total: 0 })),
  clearLoginLogs: vi.fn(),
  clearOperationLogs: vi.fn(),
  clearSystemLogs: vi.fn()
}))

vi.mock('@/utils/export', () => ({
  exportToExcel: vi.fn()
}))

vi.mock('@/enums/dictEnum', () => ({
  DictType: {}
}))

vi.mock('@/utils/time', () => ({
  formatWithDayjs: vi.fn((val: unknown) => String(val ?? ''))
}))

vi.mock('@/components/common/DictTag.vue', () => ({
  default: { template: '<span class="dict-tag"></span>', props: ['type', 'value'] }
}))

// ── Mock @vueuse/core ─────────────────────────────────────────────────────────
vi.mock('@vueuse/core', () => ({
  useDateFormat: (val: unknown) => val
}))

// ── Mock element-plus icons ───────────────────────────────────────────────────
vi.mock('@element-plus/icons-vue', () => ({
  Search: { template: '<svg></svg>' },
  Plus: { template: '<svg></svg>' },
  Edit: { template: '<svg></svg>' },
  Delete: { template: '<svg></svg>' },
  Refresh: { template: '<svg></svg>' }
}))

// ── Mock AuthButton ───────────────────────────────────────────────────────────
vi.mock('@/components/AuthButton.vue', () => ({
  default: {
    template: '<button class="auth-btn"><slot /></button>',
    props: ['perm', 'type', 'link', 'loading', 'disabled', 'plain', 'size', 'text']
  }
}))

// ── Mock v-ripple directive ───────────────────────────────────────────────────
const vRipple = { mounted: () => {}, updated: () => {} }

// ── Import after mocks ────────────────────────────────────────────────────────
import CacheView from '@/views/monitor/cache/index.vue'
import LogsView from '@/views/monitor/logs/index.vue'
import IPWhitelistView from '@/views/monitor/ip-whitelist/index.vue'

// ── Common element-plus stubs ─────────────────────────────────────────────────
const elementStubs = {
  RouterLink: { template: '<a><slot /></a>', props: ['to'] },
  ElCard: { template: '<div class="el-card"><slot /></div>', props: ['shadow', 'class'] },
  ElButton: {
    template: '<button><slot /></button>',
    props: ['type', 'loading', 'disabled', 'circle', 'class', 'plain', 'size', 'link', 'text']
  },
  ElInput: {
    template: '<input />',
    props: ['modelValue', 'placeholder', 'clearable', 'prefixIcon']
  },
  ElSelect: {
    template: '<select><slot /></select>',
    props: ['modelValue', 'placeholder', 'multiple', 'clearable', 'filterable', 'size']
  },
  ElOption: { template: '<option><slot /></option>', props: ['key', 'label', 'value'] },
  ElForm: { template: '<form><slot /></form>', props: ['model', 'labelWidth'] },
  ElFormItem: { template: '<div><slot /></div>', props: ['label'] },
  ElTag: { template: '<span class="el-tag"><slot /></span>', props: ['type', 'size'] },
  ElSpace: { template: '<div><slot /></div>' },
  ElDivider: { template: '<hr />', props: ['direction'] },
  ElIcon: { template: '<span><slot /></span>' },
  ElEmpty: { template: '<div class="el-empty"><slot /></div>', props: ['description'] },
  ElTable: {
    template: '<div class="el-table"><slot /></div>',
    props: ['data', 'rowKey', 'size', 'class', 'stripe', 'border', 'tableLayout']
  },
  ElTableColumn: {
    template: '<div class="el-table-column"><slot name="default" :row="{}" :$index="0" /></div>',
    props: ['prop', 'label', 'width', 'minWidth', 'fixed', 'sortable', 'align', 'type']
  },
  ElPagination: { template: '<div></div>', props: ['currentPage', 'pageSize', 'total', 'layout'] },
  ElTooltip: { template: '<div><slot /></div>' },
  ElPopconfirm: { template: '<div><slot /></div>' },
  ElDialog: {
    template: '<div class="el-dialog" v-if="modelValue"><slot /></div>',
    props: ['modelValue', 'title', 'width', 'destroyOnClose']
  },
  ElDescriptions: {
    template: '<div class="el-descriptions"><slot /></div>',
    props: ['column', 'border']
  },
  ElDescriptionsItem: {
    template: '<div class="el-desc-item"><slot /></div>',
    props: ['label', 'span']
  },
  ElSwitch: { template: '<input type="checkbox" />', props: ['modelValue', 'loading'] },
  ElRadioGroup: { template: '<div><slot /></div>', props: ['modelValue', 'size'] },
  ElRadioButton: {
    template: '<label><input type="radio" /><slot /></label>',
    props: ['value', 'label']
  },
  ElCheckbox: {
    template: '<label><input type="checkbox" /><slot /></label>',
    props: ['modelValue', 'label']
  },
  // 自定义组件 stubs
  ArtTableHeader: {
    template: '<div class="art-table-header"><slot name="left" /><slot /></div>',
    props: ['columns', 'loading', 'layout']
  },
  ArtTable: {
    template: '<div class="art-table"><slot /></div>',
    props: ['data', 'columns', 'loading', 'pagination', 'tableLayout', 'rowKey']
  },
  ArtSearchBar: {
    template: '<div class="art-search-bar"><slot /></div>',
    props: ['modelValue', 'items', 'showExpand']
  },
  ArtButtonTable: { template: '<div><slot /></div>' },
  ArtSvgIcon: { template: '<i></i>', props: ['icon', 'class'] },
  // 子组件 stubs
  IPWhitelistSearch: { template: '<div class="ip-search"></div>', props: ['modelValue'] },
  IPWhitelistDialog: { template: '<div class="ip-dialog"></div>' },
  LoginLogsSearch: { template: '<div class="login-logs-search"></div>', props: ['modelValue'] },
  OperationLogSearch: { template: '<div class="op-log-search"></div>', props: ['modelValue'] },
  SystemLogSearch: { template: '<div class="sys-log-search"></div>', props: ['modelValue'] }
}

const globalDirectives = {
  ripple: vRipple,
  auth: { mounted: () => {}, updated: () => {} }
}

// ═══════════════════════════════════════════════════════════════════════════════
// 测试
// ═══════════════════════════════════════════════════════════════════════════════
describe('monitor 模块视图', () => {
  beforeEach(() => {
    setActivePinia(createPinia())
    vi.clearAllMocks()
  })

  describe('CacheView 缓存监控', () => {
    it('应该可以挂载（不抛异常）', () => {
      const wrapper = mount(CacheView, {
        global: {
          stubs: elementStubs,
          directives: globalDirectives,
          mocks: { $t: mockT }
        }
      })
      expect(wrapper.exists()).toBe(true)
    })

    it('渲染后包含统计卡片区域', () => {
      const wrapper = mount(CacheView, {
        global: {
          stubs: elementStubs,
          directives: globalDirectives,
          mocks: { $t: mockT }
        }
      })
      expect(wrapper.find('.stats-grid').exists()).toBe(true)
    })

    it('包含搜索栏', () => {
      const wrapper = mount(CacheView, {
        global: {
          stubs: elementStubs,
          directives: globalDirectives,
          mocks: { $t: mockT }
        }
      })
      expect(wrapper.find('.search-bar').exists()).toBe(true)
    })

    it('统计卡片包含缓存 Key 总数', () => {
      const wrapper = mount(CacheView, {
        global: {
          stubs: elementStubs,
          directives: globalDirectives,
          mocks: { $t: mockT }
        }
      })
      expect(wrapper.html()).toContain('缓存 Key 总数')
    })

    it('统计卡片包含 L1 命中率', () => {
      const wrapper = mount(CacheView, {
        global: {
          stubs: elementStubs,
          directives: globalDirectives,
          mocks: { $t: mockT }
        }
      })
      expect(wrapper.html()).toContain('L1 命中率')
    })
  })

  describe('LogsView 日志查询', () => {
    it('应该可以挂载（不抛异常）', () => {
      const wrapper = mount(LogsView, {
        global: {
          stubs: elementStubs,
          directives: globalDirectives,
          mocks: { $t: mockT }
        }
      })
      expect(wrapper.exists()).toBe(true)
    })

    it('渲染后包含 logs-page 容器', () => {
      const wrapper = mount(LogsView, {
        global: {
          stubs: elementStubs,
          directives: globalDirectives,
          mocks: { $t: mockT }
        }
      })
      expect(wrapper.find('.logs-page').exists()).toBe(true)
    })

    it('包含日志类型切换按钮', () => {
      const wrapper = mount(LogsView, {
        global: {
          stubs: elementStubs,
          directives: globalDirectives,
          mocks: { $t: mockT }
        }
      })
      expect(wrapper.html()).toContain('登录日志')
      expect(wrapper.html()).toContain('操作日志')
      expect(wrapper.html()).toContain('系统日志')
    })
  })

  describe('IPWhitelistView IP 白名单管理', () => {
    it('应该可以挂载（不抛异常）', () => {
      const wrapper = mount(IPWhitelistView, {
        global: {
          stubs: elementStubs,
          directives: globalDirectives,
          mocks: { $t: mockT }
        }
      })
      expect(wrapper.exists()).toBe(true)
    })

    it('包含 IP 白名单功能开关', () => {
      const wrapper = mount(IPWhitelistView, {
        global: {
          stubs: elementStubs,
          directives: globalDirectives,
          mocks: { $t: mockT }
        }
      })
      expect(wrapper.html()).toContain('IP 白名单功能')
    })

    it('包含添加 IP 按钮', () => {
      const wrapper = mount(IPWhitelistView, {
        global: {
          stubs: elementStubs,
          directives: globalDirectives,
          mocks: { $t: mockT }
        }
      })
      expect(wrapper.html()).toContain('添加 IP')
    })
  })
})
