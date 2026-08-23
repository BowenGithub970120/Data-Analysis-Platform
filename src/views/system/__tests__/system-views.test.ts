/**
 * system 模块视图冒烟测试
 *
 * 验证用户管理、角色管理、菜单管理、部门管理等关键页面可挂载。
 * 使用 stubs 处理 Element Plus 组件和路由依赖，不测试复杂交互。
 */
import { describe, it, expect, vi, beforeEach } from 'vitest'
import { mount } from '@vue/test-utils'
import { setActivePinia, createPinia } from 'pinia'
import { ref, reactive, computed, watch, onMounted, nextTick } from 'vue'

// ── Stub auto-imported Vue globals ────────────────────────────────────────────
vi.stubGlobal('ref', ref)
vi.stubGlobal('reactive', reactive)
vi.stubGlobal('computed', computed)
vi.stubGlobal('watch', watch)
vi.stubGlobal('onMounted', onMounted)
vi.stubGlobal('nextTick', nextTick)
vi.stubGlobal('storeToRefs', () => ({}))
// defineStore 是 pinia 的 auto-import，vitest 配置中没有 unplugin-auto-import
// eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
vi.stubGlobal('defineStore', (id: string, setup: () => any) => {
  return () => (typeof setup === 'function' ? setup() : {})
})

// ── Mock @/hooks ──────────────────────────────────────────────────────────────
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
  useSupabase: () => ({ supabase: null, responseHandle: vi.fn() }),
  useTableColumns: () => ({
    columns: ref([]),
    columnChecks: ref([]),
    getAllColumns: () => [],
    resetColumns: vi.fn()
  }),
  useAppMode: () => ({
    isFrontendMode: ref(false),
    isBackendMode: ref(true),
    currentMode: ref('backend')
  })
}))

// ── Mock stores ───────────────────────────────────────────────────────────────
vi.mock('@/store/modules/user', () => ({
  useUserStore: () => ({
    permissions: ['iam:user:add', 'iam:role:add', 'iam:menu:add'],
    isLogin: true,
    getUserInfo: { userName: 'admin', nickName: 'Admin', email: 'admin@test.com' }
  })
}))

vi.mock('@/store/modules/setting', () => ({
  useSettingStore: () => ({ isDark: ref(false) })
}))

vi.mock('@/store/modules/table', () => ({
  useTableStore: () => ({
    size: 'default',
    refreshKey: 0,
    refresh: vi.fn()
  })
}))

// ── Mock i18n ─────────────────────────────────────────────────────────────────
// 使用 vi.hoisted 确保 mockT 在 vi.mock 工厂函数（会被提升到文件顶部）执行时可用
const { mockT } = vi.hoisted(() => ({
  mockT: vi.fn((key: string) => key)
}))
vi.mock('vue-i18n', () => ({
  useI18n: () => ({
    t: mockT,
    locale: ref('zh')
  }),
  createI18n: () => ({
    global: { t: mockT, locale: { value: 'zh' } },
    install: vi.fn()
  })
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
    back: vi.fn(),
    currentRoute: { value: { path: '/system/user', params: {}, query: {} } }
  }),
  useRoute: () => ({
    query: {},
    params: {},
    path: '/system/user',
    name: 'SystemUser'
  }),
  createRouter: vi.fn(() => ({ install: vi.fn(), push: vi.fn(), replace: vi.fn() })),
  createWebHistory: vi.fn(() => ({}))
}))

// ── Mock API ──────────────────────────────────────────────────────────────────
vi.mock('@/api/system/system-manage', () => ({
  fetchGetUserList: vi.fn(async () => ({ list: [], total: 0 })),
  deleteUser: vi.fn(),
  resetUser: vi.fn(),
  fetchGetRoleList: vi.fn(async () => ({ list: [], total: 0 })),
  deleteRole: vi.fn(),
  fetchGetMenuList: vi.fn(async () => []),
  deleteMenu: vi.fn(),
  fetchGetDepartmentList: vi.fn(async () => ({ list: [], total: 0 })),
  deleteDepartment: vi.fn()
}))

// 角色管理使用独立的 API 模块
vi.mock('@/api/system/system-manage-roles', () => ({
  fetchGetRoleList: vi.fn(async () => ({ list: [], total: 0 })),
  deleteRole: vi.fn()
}))

// 部门管理从 monitor API 导入
vi.mock('@/api/system/monitor', () => ({
  fetchDepartmentsList: vi.fn(async () => ({ list: [], total: 0 })),
  deleteDepartment: vi.fn(),
  fetchLoginLogs: vi.fn(async () => ({ list: [], total: 0 })),
  fetchOperationLogs: vi.fn(async () => ({ list: [], total: 0 })),
  fetchSystemLogs: vi.fn(async () => ({ list: [], total: 0 })),
  clearLoginLogs: vi.fn(),
  clearOperationLogs: vi.fn(),
  clearSystemLogs: vi.fn()
}))

// ── Mock resource store (art-resource-picker 间接依赖) ────────────────────────
vi.mock('@/store/modules/resource', () => ({
  useResourceStore: () => ({
    resourceButtons: ref([]),
    loadResourceButtons: vi.fn()
  })
}))

// ── Mock art-upload-image (打破 art-resource-picker 传递依赖) ──────────────────
vi.mock('@/components/core/forms/art-upload-image/index.vue', () => ({
  default: { template: '<div class="upload-image-stub"></div>', props: ['modelValue'] }
}))

// ── Mock art-resource-picker (防止传递依赖) ───────────────────────────────────
vi.mock('@/components/core/forms/art-resource-picker/panel.vue', () => ({
  default: { template: '<div class="resource-picker-stub"></div>' }
}))

// ── Mock DictTag / DictType / formatWithDayjs ─────────────────────────────────
vi.mock('@/components/common/DictTag.vue', () => ({
  default: { template: '<span class="dict-tag"></span>', props: ['type', 'value'] }
}))

vi.mock('@/enums/dictEnum', () => ({
  DictType: {}
}))

vi.mock('@/utils/time', () => ({
  formatWithDayjs: vi.fn((val: unknown) => String(val ?? ''))
}))

vi.mock('@/utils/table/table-utils', () => ({
  // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
  pageInfoHandler: vi.fn((res: any) => res ?? { list: [], total: 0 })
}))

vi.mock('@/utils/export', () => ({
  exportToExcel: vi.fn()
}))

// ── Mock menu 模块额外依赖 ────────────────────────────────────────────────────
vi.mock('@/router/modules', () => ({
  routeModules: []
}))

vi.mock('@/store/modules/menu', () => ({
  useMenuStore: () => ({
    menus: ref([]),
    setMenus: vi.fn(),
    generateRoutes: vi.fn(() => [])
  })
}))

vi.mock('@/utils/sync-routes', () => ({
  compareFrontendAndBackend: vi.fn(() => ({ added: [], removed: [], modified: [] }))
}))

vi.mock('@/utils/router', () => ({
  formatMenuTitle: vi.fn((title: string) => title ?? '')
}))

vi.mock('@/utils/tree', () => ({
  default: class MockTreeUtils {
    constructor(_opts?: unknown) {}
    listToTree = () => []
    treeToList = () => []
    findNode = () => null
    updateNode = () => ({ tree: [], updatedNode: null })
    addNode = () => []
    removeNode = () => ({ tree: [], removed: null })
    isRootParent = () => true
  }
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

// ── Mock AuthButton component ─────────────────────────────────────────────────
vi.mock('@/components/AuthButton.vue', () => ({
  default: {
    template: '<button class="auth-btn"><slot /></button>',
    props: ['perm', 'type', 'link', 'loading', 'disabled', 'plain', 'size', 'text', 'action']
  }
}))

// ── Mock v-ripple directive ───────────────────────────────────────────────────
const vRipple = {
  mounted: () => {},
  updated: () => {}
}

// ── Import after mocks ────────────────────────────────────────────────────────
import UserView from '@/views/system/user/index.vue'
import RoleView from '@/views/system/role/index.vue'
import MenuView from '@/views/system/menu/index.vue'
import DepartmentsView from '@/views/system/departments/index.vue'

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
    props: [
      'modelValue',
      'placeholder',
      'multiple',
      'clearable',
      'filterable',
      'collapseTags',
      'size'
    ]
  },
  ElOption: { template: '<option><slot /></option>', props: ['key', 'label', 'value'] },
  ElForm: { template: '<form><slot /></form>', props: ['model', 'labelWidth'] },
  ElFormItem: { template: '<div><slot /></div>', props: ['label'] },
  ElTag: { template: '<span><slot /></span>', props: ['type', 'size'] },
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
  ElImage: { template: '<img />', props: ['src', 'previewSrcList'] },
  ElDialog: {
    template: '<div class="el-dialog"><slot /></div>',
    props: ['modelValue', 'title', 'width']
  },
  ElDropdown: { template: '<div><slot /></div>' },
  ElDropdownMenu: { template: '<div><slot /></div>' },
  ElDropdownItem: { template: '<div><slot /></div>' },
  ElCheckbox: {
    template: '<label><input type="checkbox" /><slot /></label>',
    props: ['modelValue', 'label']
  },
  ElRadioGroup: { template: '<div><slot /></div>', props: ['modelValue', 'size'] },
  ElRadioButton: {
    template: '<label><input type="radio" /><slot /></label>',
    props: ['value', 'label']
  },
  ElTree: { template: '<div class="el-tree"><slot /></div>', props: ['data', 'props', 'nodeKey'] },
  ElAvatar: { template: '<div class="el-avatar"></div>' },
  // 自定义组件 stubs
  ArtTableHeader: {
    template: '<div class="art-table-header"><slot name="left" /><slot /></div>',
    props: ['columns', 'loading', 'layout']
  },
  ArtTable: {
    template: '<div class="art-table"><slot /></div>',
    props: ['data', 'columns', 'loading', 'pagination', 'tableLayout']
  },
  ArtSearchBar: {
    template: '<div class="art-search-bar"><slot /></div>',
    props: ['modelValue', 'items', 'showExpand']
  },
  ArtButtonTable: { template: '<div><slot /></div>' },
  ArtButtonMore: { template: '<div><slot /></div>' },
  ArtDictTag: { template: '<span class="dict-tag"></span>', props: ['type', 'value'] },
  ArtSvgIcon: { template: '<i></i>', props: ['icon', 'class'] },
  // 子组件 stubs
  UserSearch: { template: '<div class="user-search"></div>', props: ['modelValue'] },
  UserDialog: {
    template: '<div class="user-dialog"></div>',
    props: ['visible', 'type', 'userData']
  },
  UserRoleDialog: { template: '<div class="user-role-dialog"></div>' },
  RoleEditDialog: {
    template: '<div class="role-edit-dialog"></div>',
    props: ['modelValue', 'role']
  },
  RolePermissionDialog: {
    template: '<div class="role-perm-dialog"></div>',
    props: ['modelValue', 'roleId']
  },
  RoleButtonPermissionDialog: {
    template: '<div class="role-btn-perm-dialog"></div>',
    props: ['modelValue', 'roleId', 'roleCode']
  },
  RoleAssignUsersDialog: {
    template: '<div class="role-assign-users-dialog"></div>',
    props: ['modelValue', 'mode', 'roleId', 'roleCode']
  },
  MenuList: {
    template: '<div class="menu-list"><slot /></div>',
    props: [
      'isFromFrontendRoutes',
      'loading',
      'syncing',
      'loadingDatabase',
      'isExpanded',
      'columnChecks',
      'columns',
      'filteredTableData',
      'diffDialogVisible',
      'diffData'
    ]
  },
  MenuDialog: {
    template: '<div class="menu-dialog"></div>',
    props: ['visible', 'editData', 'lockType']
  },
  DepartmentDialog: { template: '<div class="dept-dialog"></div>', props: ['modelValue'] },
  DepartmentSearch: { template: '<div class="dept-search"></div>', props: ['modelValue'] }
}

// ── 全局 directives ───────────────────────────────────────────────────────────
const globalDirectives = {
  ripple: vRipple,
  auth: {
    mounted: () => {},
    updated: () => {}
  }
}

// ═══════════════════════════════════════════════════════════════════════════════
// 测试
// ═══════════════════════════════════════════════════════════════════════════════
describe('system 模块视图', () => {
  beforeEach(() => {
    setActivePinia(createPinia())
    vi.clearAllMocks()
  })

  describe('UserView 用户管理', () => {
    it('应该可以挂载（不抛异常）', () => {
      const wrapper = mount(UserView, {
        global: {
          stubs: elementStubs,
          directives: globalDirectives,
          mocks: { $t: mockT }
        }
      })
      expect(wrapper.exists()).toBe(true)
    })

    it('渲染后包含 user-page 容器', () => {
      const wrapper = mount(UserView, {
        global: {
          stubs: elementStubs,
          directives: globalDirectives,
          mocks: { $t: mockT }
        }
      })
      expect(wrapper.find('.user-page').exists()).toBe(true)
    })
  })

  describe('RoleView 角色管理', () => {
    it('应该可以挂载（不抛异常）', () => {
      const wrapper = mount(RoleView, {
        global: {
          stubs: elementStubs,
          directives: globalDirectives,
          mocks: { $t: mockT }
        }
      })
      expect(wrapper.exists()).toBe(true)
    })

    it('渲染后包含 art-page 容器', () => {
      const wrapper = mount(RoleView, {
        global: {
          stubs: elementStubs,
          directives: globalDirectives,
          mocks: { $t: mockT }
        }
      })
      expect(wrapper.find('.art-page').exists()).toBe(true)
    })
  })

  describe('MenuView 菜单管理', () => {
    it('应该可以挂载（不抛异常）', () => {
      const wrapper = mount(MenuView, {
        global: {
          stubs: elementStubs,
          directives: globalDirectives,
          mocks: { $t: mockT }
        }
      })
      expect(wrapper.exists()).toBe(true)
    })

    it('渲染后包含 menu-page 容器', () => {
      const wrapper = mount(MenuView, {
        global: {
          stubs: elementStubs,
          directives: globalDirectives,
          mocks: { $t: mockT }
        }
      })
      expect(wrapper.find('.menu-page').exists()).toBe(true)
    })

    it('包含菜单管理标题', () => {
      const wrapper = mount(MenuView, {
        global: {
          stubs: elementStubs,
          directives: globalDirectives,
          mocks: { $t: mockT }
        }
      })
      expect(wrapper.html()).toContain('菜单管理')
    })
  })

  describe('DepartmentsView 部门管理', () => {
    it('应该可以挂载（不抛异常）', () => {
      const wrapper = mount(DepartmentsView, {
        global: {
          stubs: elementStubs,
          directives: globalDirectives,
          mocks: { $t: mockT }
        }
      })
      expect(wrapper.exists()).toBe(true)
    })
  })
})
