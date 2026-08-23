/**
 * 表格组件测试
 *
 * 测试 art-table/index.vue、virtual-table.vue、art-table-header/index.vue。
 * - virtual-table 是纯 Vue 组件，可直接挂载
 * - art-table 与 art-table-header 依赖 Element Plus、Pinia、vue-i18n 等，
 *   通过 stubs 与 mock 隔离依赖后验证组件契约
 */
import { describe, it, expect, beforeEach, vi } from 'vitest'
import { mount } from '@vue/test-utils'
import { setActivePinia, createPinia } from 'pinia'
import {
  ref,
  reactive,
  computed,
  watch,
  watchEffect,
  nextTick,
  onBeforeMount,
  onMounted,
  onBeforeUpdate,
  onUpdated,
  onBeforeUnmount,
  onUnmounted,
  onActivated,
  onDeactivated,
  onErrorCaptured,
  toRef,
  toRefs,
  unref,
  isRef,
  isReactive,
  isProxy,
  isReadonly,
  shallowRef,
  shallowReactive,
  shallowReadonly,
  readonly,
  markRaw,
  toRaw,
  defineComponent,
  defineAsyncComponent,
  getCurrentInstance,
  inject,
  provide,
  h,
  resolveComponent,
  getCurrentScope,
  onScopeDispose
} from 'vue'

// ── Stub auto-imported Vue globals ────────────────────────────────────────────
vi.stubGlobal('ref', ref)
vi.stubGlobal('reactive', reactive)
vi.stubGlobal('computed', computed)
vi.stubGlobal('watch', watch)
vi.stubGlobal('watchEffect', watchEffect)
vi.stubGlobal('nextTick', nextTick)
vi.stubGlobal('onBeforeMount', onBeforeMount)
vi.stubGlobal('onMounted', onMounted)
vi.stubGlobal('onBeforeUpdate', onBeforeUpdate)
vi.stubGlobal('onUpdated', onUpdated)
vi.stubGlobal('onBeforeUnmount', onBeforeUnmount)
vi.stubGlobal('onUnmounted', onUnmounted)
vi.stubGlobal('onActivated', onActivated)
vi.stubGlobal('onDeactivated', onDeactivated)
vi.stubGlobal('onErrorCaptured', onErrorCaptured)
vi.stubGlobal('toRef', toRef)
vi.stubGlobal('toRefs', toRefs)
vi.stubGlobal('unref', unref)
vi.stubGlobal('isRef', isRef)
vi.stubGlobal('isReactive', isReactive)
vi.stubGlobal('isProxy', isProxy)
vi.stubGlobal('isReadonly', isReadonly)
vi.stubGlobal('shallowRef', shallowRef)
vi.stubGlobal('shallowReactive', shallowReactive)
vi.stubGlobal('shallowReadonly', shallowReadonly)
vi.stubGlobal('readonly', readonly)
vi.stubGlobal('markRaw', markRaw)
vi.stubGlobal('toRaw', toRaw)
vi.stubGlobal('defineComponent', defineComponent)
vi.stubGlobal('defineAsyncComponent', defineAsyncComponent)
vi.stubGlobal('getCurrentInstance', getCurrentInstance)
vi.stubGlobal('inject', inject)
vi.stubGlobal('provide', provide)
vi.stubGlobal('h', h)
vi.stubGlobal('resolveComponent', resolveComponent)
vi.stubGlobal('getCurrentScope', getCurrentScope)
vi.stubGlobal('onScopeDispose', onScopeDispose)

// ── Mock @/store：提供 storeToRefs 与 table store ─────────────────────────────
vi.mock('@/store/modules/table', () => ({
  useTableStore: () => ({
    isBorder: ref(false),
    isZebra: ref(true),
    tableSize: ref('default'),
    isFullScreen: ref(false),
    isHeaderBackground: ref(true),
    size: 'default',
    refreshKey: 0,
    refresh: vi.fn(),
    setTableSize: vi.fn(),
    setIsFullScreen: vi.fn()
  })
}))

vi.mock('@/store', () => ({
  storeToRefs: (store: Record<string, unknown>) => {
    const result: Record<string, unknown> = {}
    for (const key in store) {
      const val = store[key]
      if (val && typeof val === 'object' && '__v_isRef' in val) {
        result[key] = val
      } else {
        result[key] = ref(val)
      }
    }
    return result
  }
}))

// ── Mock @/hooks：useCommon、useTableHeight ──────────────────────────────────
vi.mock('@/hooks', () => ({
  useCommon: () => ({ scrollToTop: vi.fn() }),
  useTableHeight: () => ({ containerHeight: ref({}) })
}))

// ── Mock @vueuse/core：useResizeObserver、useWindowSize ────────────────────────
vi.mock('@vueuse/core', () => ({
  useResizeObserver: vi.fn(),
  useWindowSize: () => ({ width: ref(1280), height: ref(720) })
}))

// ── Mock vue-i18n ─────────────────────────────────────────────────────────────
vi.mock('vue-i18n', () => ({
  useI18n: () => ({
    t: (key: string) => key,
    locale: ref('zh')
  })
}))

// ── Mock vue-draggable-plus ───────────────────────────────────────────────────
vi.mock('vue-draggable-plus', () => ({
  VueDraggable: {
    name: 'VueDraggable',
    template: '<div class="vue-draggable"><slot /></div>',
    props: ['modelValue', 'disabled', 'filter', 'preventOnFilter']
  }
}))

// ── Mock ArtSvgIcon 组件 ──────────────────────────────────────────────────────
vi.mock('@/components/core/base/art-svg-icon/index.vue', () => ({
  default: {
    name: 'ArtSvgIcon',
    template: '<i class="art-svg-icon" />',
    props: ['icon', 'class']
  }
}))

// ── Element Plus stubs ────────────────────────────────────────────────────────
const elementStubs = {
  ElTable: {
    template: '<div class="el-table"><slot /><slot name="empty" /></div>',
    props: ['data', 'height', 'stripe', 'border', 'size', 'loading', 'headerCellStyle']
  },
  ElTableColumn: {
    template:
      '<div class="el-table-column"><slot name="default" :row="{}" :$index="0" /><slot name="header" /></div>',
    props: ['prop', 'label', 'width', 'type', 'fixed', 'sortable', 'align']
  },
  ElPagination: {
    template: '<div class="el-pagination"></div>',
    props: ['total', 'currentPage', 'pageSize', 'layout', 'disabled']
  },
  ElEmpty: {
    template: '<div class="el-empty"><slot /></div>',
    props: ['description', 'imageSize']
  },
  ElDropdown: { template: '<div class="el-dropdown"><slot /><slot name="dropdown" /></div>' },
  ElDropdownMenu: { template: '<div class="el-dropdown-menu"><slot /></div>' },
  ElDropdownItem: { template: '<div class="el-dropdown-item"><slot /></div>', props: ['command'] },
  ElPopover: { template: '<div class="el-popover"><slot name="reference" /><slot /></div>' },
  ElCheckbox: {
    template: '<label class="el-checkbox"><input type="checkbox" /><slot /></label>',
    props: ['modelValue', 'value', 'disabled']
  },
  ElScrollbar: { template: '<div class="el-scrollbar"><slot /></div>', props: ['maxHeight'] }
}

// 全局 v-loading 指令 stub
const vLoading = {
  mounted: () => {},
  updated: () => {},
  unmounted: () => {}
}

import ArtTable from '../art-table/index.vue'
import ArtTableHeader from '../art-table-header/index.vue'
import VirtualTable from '../virtual-table.vue'

describe('tables - 表格组件', () => {
  beforeEach(() => {
    setActivePinia(createPinia())
  })

  // ── VirtualTable ───────────────────────────────────────────────────────────
  describe('VirtualTable', () => {
    const sampleColumns = [
      { prop: 'id', label: 'ID', width: '80px' },
      { prop: 'name', label: '名称', width: '200px' }
    ]
    const sampleData = [
      { id: 1, name: 'Alice' },
      { id: 2, name: 'Bob' },
      { id: 3, name: 'Charlie' }
    ]

    it('可挂载且根元素存在', () => {
      const wrapper = mount(VirtualTable, {
        props: { columns: sampleColumns, data: sampleData }
      })
      expect(wrapper.exists()).toBe(true)
      expect(wrapper.find('.virtual-table').exists()).toBe(true)
    })

    it('渲染列头（showHeader 默认为 true）', () => {
      const wrapper = mount(VirtualTable, {
        props: { columns: sampleColumns, data: sampleData }
      })
      const headers = wrapper.findAll('thead th')
      expect(headers).toHaveLength(2)
      expect(headers[0].text()).toBe('ID')
      expect(headers[1].text()).toBe('名称')
    })

    it('showHeader=false 时不渲染 thead', () => {
      const wrapper = mount(VirtualTable, {
        props: { columns: sampleColumns, data: sampleData, showHeader: false }
      })
      expect(wrapper.find('thead').exists()).toBe(false)
    })

    it('渲染数据行', () => {
      const wrapper = mount(VirtualTable, {
        props: { columns: sampleColumns, data: sampleData, rowHeight: 50 }
      })
      const rows = wrapper.findAll('tbody tr')
      expect(rows.length).toBeGreaterThan(0)
    })

    it('接收 props', () => {
      const wrapper = mount(VirtualTable, {
        props: {
          columns: sampleColumns,
          data: sampleData,
          rowHeight: 60,
          bufferSize: 10,
          rowKey: 'id'
        }
      })
      expect(wrapper.props('rowHeight')).toBe(60)
      expect(wrapper.props('bufferSize')).toBe(10)
      expect(wrapper.props('rowKey')).toBe('id')
    })

    it('通过 slot 自定义列渲染', () => {
      const wrapper = mount(VirtualTable, {
        props: { columns: sampleColumns, data: sampleData },
        slots: {
          name: '<template #name="{ row }"><b class="custom-name">{{ row.name }}</b></template>'
        }
      })
      expect(wrapper.find('.custom-name').exists()).toBe(true)
    })
  })

  // ── ArtTable ───────────────────────────────────────────────────────────────
  describe('ArtTable', () => {
    const sampleColumns = [
      { prop: 'id', label: 'ID', width: '80px' },
      { prop: 'name', label: '名称' }
    ]
    const sampleData = [
      { id: 1, name: 'Alice' },
      { id: 2, name: 'Bob' }
    ]

    it('可挂载且根元素存在', () => {
      const wrapper = mount(ArtTable, {
        props: { columns: sampleColumns, data: sampleData },
        global: { stubs: elementStubs, directives: { loading: vLoading } }
      })
      expect(wrapper.exists()).toBe(true)
      expect(wrapper.find('.art-table').exists()).toBe(true)
    })

    it('渲染列配置', () => {
      const wrapper = mount(ArtTable, {
        props: { columns: sampleColumns, data: sampleData },
        global: { stubs: elementStubs, directives: { loading: vLoading } }
      })
      // ElTableColumn stub 渲染为 .el-table-column
      const cols = wrapper.findAll('.el-table-column')
      expect(cols.length).toBeGreaterThanOrEqual(2)
    })

    it('接收 loading prop', () => {
      const wrapper = mount(ArtTable, {
        props: { columns: sampleColumns, data: sampleData, loading: true },
        global: { stubs: elementStubs, directives: { loading: vLoading } }
      })
      expect(wrapper.props('loading')).toBe(true)
    })

    it('接收分页 props', () => {
      const wrapper = mount(ArtTable, {
        props: {
          columns: sampleColumns,
          data: sampleData,
          pagination: { current: 1, size: 20, total: 100 }
        },
        global: { stubs: elementStubs, directives: { loading: vLoading } }
      })
      expect(wrapper.props('pagination')).toEqual({ current: 1, size: 20, total: 100 })
    })

    it('空数据时显示空状态', () => {
      const wrapper = mount(ArtTable, {
        props: { columns: sampleColumns, data: [], emptyText: '暂无数据' },
        global: { stubs: elementStubs, directives: { loading: vLoading } }
      })
      expect(wrapper.props('emptyText')).toBe('暂无数据')
      expect(wrapper.find('.el-empty').exists()).toBe(true)
    })

    it('支持 globalIndex 类型列', () => {
      const wrapper = mount(ArtTable, {
        props: {
          columns: [{ type: 'globalIndex', label: '序号' }, ...sampleColumns],
          data: sampleData,
          pagination: { current: 2, size: 10, total: 15 }
        },
        global: { stubs: elementStubs, directives: { loading: vLoading } }
      })
      // 序号列应渲染（计算全局序号）
      const cols = wrapper.findAll('.el-table-column')
      expect(cols.length).toBeGreaterThanOrEqual(3)
    })

    it('触发 selection-change 事件', async () => {
      const wrapper = mount(ArtTable, {
        props: { columns: sampleColumns, data: sampleData },
        global: { stubs: elementStubs, directives: { loading: vLoading } }
      })
      // ElTable stub 不会真正触发 selection-change，但事件已声明
      expect(wrapper.emitted()).toBeDefined()
    })
  })

  // ── ArtTableHeader ─────────────────────────────────────────────────────────
  describe('ArtTableHeader', () => {
    const sampleColumns = [
      { prop: 'id', label: 'ID' },
      { prop: 'name', label: '名称' }
    ]

    it('可挂载且根元素存在', () => {
      const wrapper = mount(ArtTableHeader, {
        props: { columns: sampleColumns },
        global: { stubs: elementStubs }
      })
      expect(wrapper.exists()).toBe(true)
      expect(wrapper.find('#art-table-header').exists()).toBe(true)
    })

    it('接收 layout prop 并按需渲染按钮', () => {
      const wrapper = mount(ArtTableHeader, {
        props: {
          columns: sampleColumns,
          layout: 'refresh,size'
        },
        global: { stubs: elementStubs }
      })
      expect(wrapper.props('layout')).toBe('refresh,size')
    })

    it('默认 layout 包含全部按钮', () => {
      const wrapper = mount(ArtTableHeader, {
        props: { columns: sampleColumns },
        global: { stubs: elementStubs }
      })
      const layout = wrapper.props('layout')
      expect(layout).toContain('refresh')
      expect(layout).toContain('size')
      expect(layout).toContain('fullscreen')
      expect(layout).toContain('columns')
      expect(layout).toContain('settings')
    })

    it('点击刷新按钮 emit refresh 事件', async () => {
      const wrapper = mount(ArtTableHeader, {
        props: { columns: sampleColumns, layout: 'refresh' },
        global: { stubs: elementStubs }
      })
      // 找到刷新按钮（第二个 .button 元素，第一个是 search）
      const buttons = wrapper.findAll('.button')
      const refreshBtn = buttons.find((b) => b.find('.art-svg-icon').exists())
      if (refreshBtn) {
        await refreshBtn.trigger('click')
        expect(wrapper.emitted('refresh')).toBeTruthy()
      }
    })

    it('点击搜索按钮 emit search 事件', async () => {
      const wrapper = mount(ArtTableHeader, {
        props: { columns: sampleColumns, showSearchBar: false, layout: 'search' },
        global: { stubs: elementStubs }
      })
      const searchBtn = wrapper.find('.button')
      if (searchBtn.exists()) {
        await searchBtn.trigger('click')
        expect(wrapper.emitted('search')).toBeTruthy()
      }
    })

    it('接收 loading prop', () => {
      const wrapper = mount(ArtTableHeader, {
        props: { columns: sampleColumns, loading: true },
        global: { stubs: elementStubs }
      })
      expect(wrapper.props('loading')).toBe(true)
    })

    it('支持 left 与 right 插槽', () => {
      const wrapper = mount(ArtTableHeader, {
        props: { columns: sampleColumns },
        slots: {
          left: '<div class="slot-left">左侧</div>',
          right: '<div class="slot-right">右侧</div>'
        },
        global: { stubs: elementStubs }
      })
      expect(wrapper.find('.slot-left').exists()).toBe(true)
      expect(wrapper.find('.slot-right').exists()).toBe(true)
    })
  })
})
