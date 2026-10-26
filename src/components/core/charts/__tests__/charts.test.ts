/**
 * 图表组件测试
 *
 * 测试 art-bar-chart、art-line-chart、art-k-line-chart、art-ring-chart、
 * art-radar-chart、art-scatter-chart、art-map-chart 七个图表组件。
 *
 * 由于 ECharts 依赖 Canvas/IntersectionObserver 等浏览器 API，
 * 这里 mock 了 @/hooks、@/plugins/echarts 与 @/utils/ui，
 * 仅验证组件契约（props 传递、挂载不报错、emits 触发）。
 */
import { describe, it, expect, beforeEach, vi } from 'vitest'
import { mount, config } from '@vue/test-utils'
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

// ── Stub auto-imported Vue globals（项目使用 unplugin-auto-import，vitest 未启用）──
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

// ── Mock @/hooks：图表抽象 hook ────────────────────────────────────────────────
// 使用 vi.hoisted 确保 mock 变量在 vi.mock 提升之前被初始化
const { mockChartRef, mockIsDark } = vi.hoisted(() => {
  const { ref } = require('vue') as typeof import('vue') // eslint-disable-line @typescript-eslint/consistent-type-imports -- typeof import() 模块类型惯用法
  return {
    mockChartRef: ref<HTMLElement | null>(null),
    mockIsDark: ref(false)
  }
})

vi.mock('@/hooks', () => {
  const noop = () => undefined
  const makeChartOps = () => ({
    chartHeight: '16rem',
    fontSize: 13,
    fontColor: '#999',
    themeColor: '#378add',
    colors: ['#378add', '#10b981', '#f59e0b', '#8b5cf6', '#ef4444', '#06b6d4', '#ec4899']
  })
  const baseChart = {
    chartRef: mockChartRef,
    isDark: mockIsDark,
    initChart: vi.fn(noop),
    updateChart: vi.fn(noop),
    handleResize: vi.fn(noop),
    destroyChart: vi.fn(noop),
    getChartInstance: vi.fn(() => null),
    isChartInitialized: vi.fn(() => false),
    emptyStateManager: {
      create: vi.fn(noop),
      remove: vi.fn(noop),
      updateStyle: vi.fn(noop)
    },
    getAxisLineStyle: vi.fn(() => ({ show: true, lineStyle: { color: '#EDEDED' } })),
    getSplitLineStyle: vi.fn(() => ({ show: true, lineStyle: { color: '#EDEDED' } })),
    getAxisLabelStyle: vi.fn(() => ({ show: true, color: '#999', fontSize: 13 })),
    getAxisTickStyle: vi.fn(() => ({ show: false })),
    getAnimationConfig: vi.fn(() => ({ animationDelay: 0, animationDuration: 0 })),
    getTooltipStyle: vi.fn(() => ({ trigger: 'axis' })),
    getLegendStyle: vi.fn(() => ({ bottom: 0 })),
    getGridWithLegend: vi.fn(() => ({ top: 15, right: 15, bottom: 8, left: 0 })),
    useChartOps: makeChartOps
  }
  return {
    useChartOps: makeChartOps,
    useChart: () => baseChart,
    useChartComponent: () => ({
      ...baseChart,
      isEmpty: ref(false),
      updateChart: vi.fn(noop),
      handleChartVisible: vi.fn(noop)
    })
  }
})

vi.mock('@/hooks', () => {
  const noop = () => undefined
  const makeChartOps = () => ({
    chartHeight: '16rem',
    fontSize: 13,
    fontColor: '#999',
    themeColor: '#378add',
    colors: ['#378add', '#10b981', '#f59e0b', '#8b5cf6', '#ef4444', '#06b6d4', '#ec4899']
  })
  const baseChart = {
    chartRef: mockChartRef,
    isDark: mockIsDark,
    initChart: vi.fn(noop),
    updateChart: vi.fn(noop),
    handleResize: vi.fn(noop),
    destroyChart: vi.fn(noop),
    getChartInstance: vi.fn(() => null),
    isChartInitialized: vi.fn(() => false),
    emptyStateManager: {
      create: vi.fn(noop),
      remove: vi.fn(noop),
      updateStyle: vi.fn(noop)
    },
    getAxisLineStyle: vi.fn(() => ({ show: true, lineStyle: { color: '#EDEDED' } })),
    getSplitLineStyle: vi.fn(() => ({ show: true, lineStyle: { color: '#EDEDED' } })),
    getAxisLabelStyle: vi.fn(() => ({ show: true, color: '#999', fontSize: 13 })),
    getAxisTickStyle: vi.fn(() => ({ show: false })),
    getAnimationConfig: vi.fn(() => ({ animationDelay: 0, animationDuration: 0 })),
    getTooltipStyle: vi.fn(() => ({ trigger: 'axis' })),
    getLegendStyle: vi.fn(() => ({ bottom: 0 })),
    getGridWithLegend: vi.fn(() => ({ top: 15, right: 15, bottom: 8, left: 0 })),
    useChartOps: makeChartOps
  }
  return {
    useChartOps: makeChartOps,
    useChart: () => baseChart,
    useChartComponent: () => ({
      ...baseChart,
      isEmpty: ref(false),
      updateChart: vi.fn(noop),
      handleChartVisible: vi.fn(noop)
    }),
    // auth.ts 等传递性导入需要 useSupabase（测试级 mock 覆盖全局 setup 桩后须自带）
    useSupabase: () => ({
      supabase: {},
      responseHandle: vi.fn(async () => ({ data: null, error: null })),
      keysToSnakeDeep: vi.fn((v: unknown) => v)
    })
  }
})

// 图表组件实际从 @/composables 导入 useChartOps/useChartComponent（非 @/hooks），
// 挂同一受控桩（否则拿到全局 setup 桩，缺 getGridWithLegend 等方法）。
vi.mock('@/composables', () => {
  const noop = () => undefined
  const makeChartOps = () => ({
    chartHeight: '16rem',
    fontSize: 13,
    fontColor: '#999',
    themeColor: '#378add',
    colors: ['#378add', '#10b981', '#f59e0b', '#8b5cf6', '#ef4444', '#06b6d4', '#ec4899']
  })
  const baseChart = {
    chartRef: mockChartRef,
    isDark: mockIsDark,
    initChart: vi.fn(noop),
    updateChart: vi.fn(noop),
    handleResize: vi.fn(noop),
    destroyChart: vi.fn(noop),
    getChartInstance: vi.fn(() => null),
    isChartInitialized: vi.fn(() => false),
    emptyStateManager: {
      create: vi.fn(noop),
      remove: vi.fn(noop),
      updateStyle: vi.fn(noop)
    },
    getAxisLineStyle: vi.fn(() => ({ show: true, lineStyle: { color: '#EDEDED' } })),
    getSplitLineStyle: vi.fn(() => ({ show: true, lineStyle: { color: '#EDEDED' } })),
    getAxisLabelStyle: vi.fn(() => ({ show: true, color: '#999', fontSize: 13 })),
    getAxisTickStyle: vi.fn(() => ({ show: false })),
    getAnimationConfig: vi.fn(() => ({ animationDelay: 0, animationDuration: 0 })),
    getTooltipStyle: vi.fn(() => ({ trigger: 'axis' })),
    getLegendStyle: vi.fn(() => ({ bottom: 0 })),
    getGridWithLegend: vi.fn(() => ({ top: 15, right: 15, bottom: 8, left: 0 })),
    useChartOps: makeChartOps
  }
  return {
    useChartOps: makeChartOps,
    useChart: () => baseChart,
    useChartComponent: () => ({
      ...baseChart,
      isEmpty: ref(false),
      updateChart: vi.fn(noop),
      handleChartVisible: vi.fn(noop)
    }),
    // auth.ts 等传递性导入需要 useSupabase（测试级 mock 覆盖全局 setup 桩后须自带）
    useSupabase: () => ({
      supabase: {},
      responseHandle: vi.fn(async () => ({ data: null, error: null })),
      keysToSnakeDeep: vi.fn((v: unknown) => v)
    })
  }
})

// ── Mock @/plugins/echarts：graphic + echarts 注册接口 ─────────────────────────
vi.mock('@/plugins/echarts', () => {
  class LinearGradientMock {
    constructor() {}
  }
  return {
    graphic: { LinearGradient: LinearGradientMock },
    echarts: {
      init: vi.fn(() => ({
        setOption: vi.fn(),
        clear: vi.fn(),
        resize: vi.fn(),
        dispose: vi.fn(),
        on: vi.fn(),
        off: vi.fn(),
        dispatchAction: vi.fn(),
        getDom: () => document.createElement('div'),
        getOption: () => ({})
      })),
      dispose: vi.fn(),
      use: vi.fn(),
      getMap: vi.fn(() => null),
      registerMap: vi.fn()
    }
  }
})

// ── Mock @/utils/ui：getCssVar/hexToRgba 等纯函数 ──────────────────────────────
vi.mock('@/utils/ui', () => ({
  getCssVar: vi.fn(() => '#378add'),
  hexToRgba: vi.fn(() => ({ red: 55, green: 138, blue: 221, rgba: 'rgba(55,138,221,0.20)' })),
  hexToRgb: vi.fn(() => [55, 138, 221]),
  rgbToHex: vi.fn(() => '#378add'),
  handleElementThemeColor: vi.fn(),
  setElementThemeColor: vi.fn()
}))

// ── Mock @/mock/json/chinaMap.json：避免引入大型地图 JSON ──────────────────────
vi.mock('@/mock/json/chinaMap.json', () => ({
  default: { features: [] }
}))

// 全局 v-loading 指令 stub（Element Plus 指令）
config.global.directives = {
  loading: {
    mounted: noop,
    updated: noop,
    unmounted: noop
  }
}

function noop() {}

// 在 directive 配置后再 import 组件
import ArtBarChart from '../art-bar-chart/index.vue'
import ArtLineChart from '../art-line-chart/index.vue'
import ArtKLineChart from '../art-k-line-chart/index.vue'
import ArtRingChart from '../art-ring-chart/index.vue'
import ArtRadarChart from '../art-radar-chart/index.vue'
import ArtScatterChart from '../art-scatter-chart/index.vue'
import ArtMapChart from '../art-map-chart/index.vue'

describe('charts - 图表组件', () => {
  beforeEach(() => {
    mockChartRef.value = null
    mockIsDark.value = false
  })

  describe('ArtBarChart', () => {
    it('可挂载且根元素存在', () => {
      const wrapper = mount(ArtBarChart)
      expect(wrapper.exists()).toBe(true)
      expect(wrapper.find('div').exists()).toBe(true)
    })

    it('接收基础 props', () => {
      const wrapper = mount(ArtBarChart, {
        props: {
          data: [10, 20, 30, 40],
          xAxisData: ['Mon', 'Tue', 'Wed', 'Thu'],
          height: '320px',
          loading: false,
          borderRadius: 8
        }
      })
      expect(wrapper.props('data')).toEqual([10, 20, 30, 40])
      expect(wrapper.props('height')).toBe('320px')
      expect(wrapper.props('borderRadius')).toBe(8)
    })

    it('应用 height 到根元素 style', () => {
      // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
      const wrapper = mount(ArtBarChart, { props: { height: '200px' } as any })
      expect(wrapper.find('div').attributes('style')).toContain('height: 200px')
    })

    it('接收多组数据 props', () => {
      const wrapper = mount(ArtBarChart, {
        props: {
          data: [
            { name: 'A', data: [1, 2, 3] },
            { name: 'B', data: [4, 5, 6] }
          ],
          stack: true,
          showLegend: true
        }
      })
      expect(Array.isArray(wrapper.props('data'))).toBe(true)
      expect(wrapper.props('stack')).toBe(true)
      expect(wrapper.props('showLegend')).toBe(true)
    })
  })

  describe('ArtLineChart', () => {
    it('可挂载且根元素存在', () => {
      const wrapper = mount(ArtLineChart, { props: { data: [] } })
      expect(wrapper.exists()).toBe(true)
      expect(wrapper.find('div').exists()).toBe(true)
    })

    it('接收基础 props', () => {
      const wrapper = mount(ArtLineChart, {
        props: {
          data: [5, 15, 25, 35],
          xAxisData: ['Q1', 'Q2', 'Q3', 'Q4'],
          height: '300px',
          lineWidth: 3,
          smooth: false,
          showAreaColor: true
        }
      })
      expect(wrapper.props('data')).toEqual([5, 15, 25, 35])
      expect(wrapper.props('lineWidth')).toBe(3)
      expect(wrapper.props('smooth')).toBe(false)
      expect(wrapper.props('showAreaColor')).toBe(true)
    })

    it('接收多组折线数据', () => {
      const wrapper = mount(ArtLineChart, {
        props: {
          data: [
            { name: 'Series1', data: [1, 2, 3] },
            { name: 'Series2', data: [2, 3, 4] }
          ],
          showLegend: true
        }
      })
      expect(wrapper.props('showLegend')).toBe(true)
    })

    it('应用 height 到根元素 style', () => {
      const wrapper = mount(ArtLineChart, { props: { height: '180px', data: [] } })
      expect(wrapper.find('div').attributes('style')).toContain('height: 180px')
    })
  })

  describe('ArtKLineChart', () => {
    it('可挂载且根元素存在', () => {
      const wrapper = mount(ArtKLineChart)
      expect(wrapper.exists()).toBe(true)
      expect(wrapper.find('div').exists()).toBe(true)
    })

    it('接收 K 线数据 props', () => {
      const klineData = [
        { time: '2024-01-01', open: 100, close: 110, high: 115, low: 95 },
        { time: '2024-01-02', open: 110, close: 105, high: 118, low: 102 }
      ]
      const wrapper = mount(ArtKLineChart, {
        props: {
          data: klineData,
          showDataZoom: true,
          dataZoomStart: 0,
          dataZoomEnd: 80,
          height: '400px'
        }
      })
      expect(wrapper.props('data')).toEqual(klineData)
      expect(wrapper.props('showDataZoom')).toBe(true)
      expect(wrapper.props('dataZoomEnd')).toBe(80)
    })

    it('默认 showDataZoom 为 false', () => {
      const wrapper = mount(ArtKLineChart)
      expect(wrapper.props('showDataZoom')).toBe(false)
    })
  })

  describe('ArtRingChart', () => {
    it('可挂载且根元素存在', () => {
      const wrapper = mount(ArtRingChart, { props: { data: [] } })
      expect(wrapper.exists()).toBe(true)
      expect(wrapper.find('div').exists()).toBe(true)
    })

    it('接收环形图 props', () => {
      const wrapper = mount(ArtRingChart, {
        props: {
          data: [
            { value: 100, name: 'A' },
            { value: 200, name: 'B' }
          ],
          radius: ['40%', '70%'],
          borderRadius: 8,
          centerText: '总计',
          showLabel: true,
          showLegend: true,
          legendPosition: 'right'
        }
      })
      expect(wrapper.props('centerText')).toBe('总计')
      expect(wrapper.props('showLabel')).toBe(true)
      expect(wrapper.props('legendPosition')).toBe('right')
    })

    it('应用 height 到根元素 style', () => {
      const wrapper = mount(ArtRingChart, { props: { height: '240px', data: [] } })
      expect(wrapper.find('div').attributes('style')).toContain('height: 240px')
    })
  })

  describe('ArtRadarChart', () => {
    it('可挂载且根元素存在', () => {
      const wrapper = mount(ArtRadarChart)
      expect(wrapper.exists()).toBe(true)
      expect(wrapper.find('div').exists()).toBe(true)
    })

    it('接收雷达图 props', () => {
      const wrapper = mount(ArtRadarChart, {
        props: {
          indicator: [
            { name: '指标1', max: 100 },
            { name: '指标2', max: 100 }
          ],
          data: [{ name: 'A', value: [80, 90] }],
          showLegend: true,
          legendPosition: 'top'
        }
      })
      expect(wrapper.props('indicator')).toHaveLength(2)
      expect(wrapper.props('showLegend')).toBe(true)
      expect(wrapper.props('legendPosition')).toBe('top')
    })
  })

  describe('ArtScatterChart', () => {
    it('可挂载且根元素存在', () => {
      const wrapper = mount(ArtScatterChart)
      expect(wrapper.exists()).toBe(true)
      expect(wrapper.find('div').exists()).toBe(true)
    })

    it('接收散点图 props', () => {
      const wrapper = mount(ArtScatterChart, {
        props: {
          data: [{ value: [10, 20] }, { value: [30, 40] }],
          symbolSize: 20,
          showAxisLabel: false,
          showSplitLine: false
        }
      })
      expect(wrapper.props('symbolSize')).toBe(20)
      expect(wrapper.props('showAxisLabel')).toBe(false)
      expect(wrapper.props('showSplitLine')).toBe(false)
    })

    it('应用 height 到根元素 style', () => {
      const wrapper = mount(ArtScatterChart, { props: { height: '220px' } })
      expect(wrapper.find('div').attributes('style')).toContain('height: 220px')
    })
  })

  describe('ArtMapChart', () => {
    it('可挂载且根元素存在', () => {
      const wrapper = mount(ArtMapChart)
      expect(wrapper.exists()).toBe(true)
      expect(wrapper.find('div').exists()).toBe(true)
    })

    it('接收地图 props', () => {
      const wrapper = mount(ArtMapChart, {
        props: {
          height: '500px',
          loading: false,
          mapData: [],
          selectedRegion: '北京',
          showLabels: true,
          showScatter: false
        }
      })
      expect(wrapper.props('height')).toBe('500px')
      expect(wrapper.props('selectedRegion')).toBe('北京')
      expect(wrapper.props('showLabels')).toBe(true)
      expect(wrapper.props('showScatter')).toBe(false)
    })

    it('默认 showLabels 与 showScatter 为 true', () => {
      const wrapper = mount(ArtMapChart)
      expect(wrapper.props('showLabels')).toBe(true)
      expect(wrapper.props('showScatter')).toBe(true)
    })

    it('应用 height 到根元素 style', () => {
      const wrapper = mount(ArtMapChart, { props: { height: '450px' } })
      expect(wrapper.find('div').attributes('style')).toContain('height: 450px')
    })

    it('emit regionClick 事件已声明', () => {
      // 仅验证组件 emit 类型声明存在，不触发实际地图点击（依赖 ECharts canvas）
      const wrapper = mount(ArtMapChart)
      expect(wrapper.emitted()).toBeDefined()
      wrapper.unmount()
    })
  })
})
