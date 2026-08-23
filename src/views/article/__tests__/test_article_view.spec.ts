/**
 * article/list & article/detail 模块视图冒烟测试
 * 验证 ArticleList 和 ArticleDetail 组件可以挂载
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

// ── Common mocks ──────────────────────────────────────────────────────────────

// Mock @/hooks
vi.mock('@/hooks', () => ({
  useSupabase: () => ({ supabase: null })
}))

// Mock stores
vi.mock('@/store/modules/table', () => ({
  useTableStore: () => ({
    size: 'default',
    refreshKey: 0,
    refresh: vi.fn()
  })
}))

vi.mock('@/store/modules/user', () => ({
  useUserStore: () => ({
    permissions: ['article:add', 'article:edit', 'article:export'],
    isLogin: true,
    getUserInfo: { userName: 'testUser', nickName: 'Test User', email: 'test@test.com' }
  })
}))

// Mock i18n — must include createI18n because locales/index.ts calls it
vi.mock('vue-i18n', () => {
  const mockT = vi.fn((key: string) => key)
  return {
    useI18n: () => ({
      t: mockT,
      locale: ref('zh')
    }),
    createI18n: () => ({
      global: {
        t: mockT,
        locale: { value: 'zh' },
        setLocaleMessage: vi.fn(),
        mergeLocaleMessage: vi.fn()
      },
      install: vi.fn()
    })
  }
})

// Mock element
vi.mock('@/utils/element', () => ({
  ElMessage: vi.fn(),
  ElMessageBox: { confirm: vi.fn(), alert: vi.fn() },
  ElNotification: vi.fn()
}))

// Stub auto-imported globals
vi.stubGlobal('ElMessage', { error: vi.fn(), success: vi.fn(), warning: vi.fn() })
vi.stubGlobal('ElNotification', vi.fn())
vi.stubGlobal('ElMessageBox', { confirm: vi.fn(), alert: vi.fn() })
vi.stubGlobal('ElLoading', { service: vi.fn(() => ({ close: vi.fn() })) })

// Mock router
vi.mock('vue-router', () => ({
  useRouter: () => ({
    push: vi.fn(),
    replace: vi.fn(),
    back: vi.fn()
  }),
  useRoute: () => ({
    query: {},
    params: { id: '1' },
    path: '/article/list',
    name: 'ArticleList'
  }),
  createRouter: vi.fn(() => ({
    install: vi.fn(),
    push: vi.fn(),
    replace: vi.fn()
  })),
  createWebHistory: vi.fn(() => ({}))
}))

// Mock @vueuse/core
vi.mock('@vueuse/core', () => ({
  useDateFormat: (val: unknown) => val
}))

// Mock emojo util
vi.mock('@/utils/ui/emojo', () => ({
  default: {
    template: '<span></span>',
    props: ['text']
  }
}))

// Mock element-plus icons
vi.mock('@element-plus/icons-vue', () => ({
  Search: { template: '<svg></svg>' },
  Back: { template: '<svg></svg>' }
}))

// Mock DOM purify
vi.mock('dompurify', () => ({
  default: {
    sanitize: (html: string) => html
  }
}))

// Mock AuthButton component
vi.mock('@/components/AuthButton.vue', () => ({
  default: {
    template: '<button><slot /></button>',
    props: ['perm', 'loading']
  }
}))

// Mock ArticleComments
vi.mock('@/views/article/detail/components/ArticleComments.vue', () => ({
  default: { template: '<div class="mock-comments"></div>' }
}))

// Mock composables for article list
const mockArticles = ref<Array<Record<string, unknown>>>([])
const mockIsLoading = ref(false)

vi.mock('@/views/article/list/composables/useArticleList', () => ({
  useArticleList: () => ({
    articleList: mockArticles,
    isLoading: mockIsLoading,
    currentPage: ref(1),
    pageSize: ref(40),
    total: ref(0),
    categories: ref([]),
    categoryMap: computed(() => ({})),
    getCategoryName: () => null,
    loadCategories: vi.fn(),
    getArticleList: vi.fn(),
    handleCurrentChange: vi.fn(),
    fetchArticles: vi.fn(),
    handleSizeChange: vi.fn()
  })
}))

vi.mock('@/views/article/list/composables/useArticleFilters', () => ({
  useArticleFilters: () => ({
    filterForm: { years: [], authors: [], tags: [], sources: [], categories: [], categoryId: null },
    showFilters: false,
    allYears: [],
    allAuthors: [],
    allSources: [],
    loadFilterOptions: vi.fn(),
    resetFilters: vi.fn(),
    clearYears: vi.fn(),
    clearAuthors: vi.fn(),
    clearSources: vi.fn(),
    clearCategories: vi.fn(),
    applyFilters: vi.fn(),
    getSourceBadgeClass: () => '',
    getCategoryBadgeClass: () => ''
  })
}))

vi.mock('@/views/article/list/composables/useArticleActions', () => ({
  useArticleActions: () => ({
    exportingBatch: false,
    selectedArticles: [],
    preloadPdfDeps: vi.fn(),
    statusLabel: () => '',
    statusTagType: () => '',
    toEdit: vi.fn(),
    toAddArticle: vi.fn(),
    handleRowClick: vi.fn(),
    handleSelectionChange: vi.fn(),
    handleStatusChange: vi.fn(),
    handleDelete: vi.fn(),
    handleBatchExportPDF: vi.fn()
  })
}))

// Mock composables for article detail
vi.mock('@/views/article/detail/composables/useArticleDetail', () => ({
  useArticleDetail: () => ({
    article: { id: 1, title: 'Test Article', status: 'published', author: 'Test', viewCount: 0 },
    loading: false,
    canEdit: true,
    exporting: false,
    categoryName: '测试分类',
    sanitizedContent: '<p>测试内容</p>',
    sanitizedSummary: '<p>测试摘要</p>',
    handleBack: vi.fn(),
    handleEdit: vi.fn(),
    handleExportPDF: vi.fn(),
    formatDate: vi.fn(() => '2024-01-01')
  })
}))

// Mock article API (called in onMounted)
vi.mock('@/api/beef/article-sqlite', () => ({
  fetchArticleDetail: vi.fn(async () => ({
    id: 1,
    title: '测试文章',
    author: '测试作者',
    status: 'published',
    viewCount: 100,
    publishTime: '2024-01-01',
    content: '<p>测试内容</p>',
    summary: '测试摘要'
  })),
  fetchArticleCategories: vi.fn(async () => []),
  fetchArticleComments: vi.fn(async () => []),
  createComment: vi.fn(),
  deleteComment: vi.fn()
}))

// ── Import after mocks ────────────────────────────────────────────────────────
import ArticleList from '@/views/article/list/index.vue'
import ArticleDetail from '@/views/article/detail/index.vue'

// ── Common element-plus stubs ─────────────────────────────────────────────────
const elementStubs = {
  RouterLink: { template: '<a><slot /></a>', props: ['to'] },
  ElRow: { template: '<div><slot /></div>' },
  ElCol: { template: '<div><slot /></div>' },
  ElButton: {
    template: '<button><slot /></button>',
    props: ['type', 'loading', 'disabled', 'circle', 'class']
  },
  ElInput: {
    template: '<input />',
    props: ['modelValue', 'placeholder', 'clearable', 'prefixIcon']
  },
  ElSelect: {
    template: '<select><slot /></select>',
    props: ['modelValue', 'placeholder', 'multiple', 'clearable', 'filterable', 'collapseTags']
  },
  ElOption: { template: '<option><slot /></option>', props: ['key', 'label', 'value'] },
  ElForm: { template: '<form><slot /></form>', props: ['model', 'labelWidth'] },
  ElFormItem: { template: '<div><slot /></div>', props: ['label'] },
  ElTag: { template: '<span><slot /></span>', props: ['type', 'size'] },
  ElCard: { template: '<div><slot /></div>', props: ['shadow', 'class'] },
  ElDivider: { template: '<hr />' },
  ElIcon: { template: '<span><slot /></span>' },
  ElEmpty: { template: '<div class="el-empty"><slot /></div>', props: ['description'] },
  ElTable: {
    template: '<div class="el-table"><slot /></div>',
    props: [
      'data',
      'rowKey',
      'vLoading',
      'size',
      'class',
      'style',
      'stripe',
      'border',
      'headerCellStyle'
    ]
  },
  ElTableColumn: {
    template: '<div class="el-table-column"><slot name="default" :row="{}" :$index="0" /></div>',
    props: [
      'prop',
      'label',
      'width',
      'minWidth',
      'fixed',
      'sortable',
      'align',
      'type',
      'showOverflowTooltip'
    ]
  },
  ElPagination: { template: '<div></div>', props: ['currentPage', 'pageSize', 'total', 'layout'] },
  ElTooltip: { template: '<div><slot /></div>' },
  ElPopconfirm: { template: '<div><slot /></div>' },
  ElImage: { template: '<img />', props: ['src', 'previewSrcList'] },
  ElDialog: { template: '<div><slot /></div>', props: ['modelValue'] },
  ElDropdown: { template: '<div><slot /></div>' },
  ElDropdownMenu: { template: '<div><slot /></div>' },
  ElDropdownItem: { template: '<div><slot /></div>' },
  ElCheckbox: {
    template: '<label><input type="checkbox" /><slot /></label>',
    props: ['modelValue', 'label']
  },
  ElAvatar: { template: '<div class="el-avatar"></div>' },
  ElTextarea: { template: '<textarea></textarea>', props: ['modelValue', 'placeholder'] },
  ArtSvgIcon: { template: '<i></i>', props: ['icon', 'class'] },
  ArtTableHeader: { template: '<div><slot /></div>', props: ['columns', 'loading', 'layout'] },
  ArtButtonTable: { template: '<div><slot /></div>' }
}

describe('article/list', () => {
  beforeEach(() => {
    setActivePinia(createPinia())
    vi.clearAllMocks()
  })

  describe('ArticleList 组件', () => {
    it('应该可以挂载（不抛异常）', () => {
      const wrapper = mount(ArticleList, {
        global: { stubs: elementStubs }
      })
      expect(wrapper.exists()).toBe(true)
    })

    it('应该包含新增文章按钮', () => {
      const wrapper = mount(ArticleList, {
        global: { stubs: elementStubs }
      })
      const html = wrapper.html()
      expect(html).toContain('新增文章')
    })
  })
})

describe('article/detail', () => {
  beforeEach(() => {
    setActivePinia(createPinia())
    vi.clearAllMocks()
  })

  describe('ArticleDetail 组件', () => {
    it('应该可以挂载（不抛异常）', async () => {
      const wrapper = mount(ArticleDetail, {
        global: { stubs: elementStubs }
      })
      // Wait for all pending promises (onMounted async API calls)
      await new Promise((resolve) => setTimeout(resolve, 50))
      await nextTick()
      expect(wrapper.exists()).toBe(true)
    })

    it('应该显示文章详情标题', async () => {
      const wrapper = mount(ArticleDetail, {
        global: { stubs: elementStubs }
      })
      // Wait for onMounted async API calls to resolve
      await new Promise((resolve) => setTimeout(resolve, 50))
      await nextTick()
      const html = wrapper.html()
      // ElCard header stub doesn't render slot, but article content should show the title
      expect(html).toContain('测试文章')
    })
  })
})
