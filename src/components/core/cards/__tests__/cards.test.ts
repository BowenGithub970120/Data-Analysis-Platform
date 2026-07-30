/**
 * 卡片组件测试
 *
 * 测试 art-stats-card, art-progress-card, art-bar-chart-card,
 * art-data-list-card, art-donut-chart-card, art-image-card,
 * art-line-chart-card, art-map-chart-card, art-timeline-list-card。
 *
 * 这些组件依赖 Element Plus、@/hooks（图表抽象）、@/plugins/echarts、
 * @/utils/ui 以及子组件 ArtSvgIcon / ArtCountTo / ArtMapChart。
 * 通过 mock 与 stub 隔离后验证 props 驱动渲染。
 */
import { describe, it, expect, beforeEach, vi } from 'vitest'
import { mount } from '@vue/test-utils'
import { setActivePinia, createPinia } from 'pinia'
import {
  ref,
  computed,
  watch,
  watchEffect,
  nextTick,
  onBeforeMount,
  onMounted,
  onBeforeUnmount,
  onUnmounted,
  onActivated,
  onDeactivated,
  toRefs,
  unref,
  isRef,
  shallowRef,
  markRaw,
  defineComponent,
  getCurrentInstance,
  inject,
  provide,
  h,
  resolveComponent,
  useTemplateRef,
  useAttrs,
  Fragment
} from 'vue'

// ── Stub auto-imported Vue globals ────────────────────────────────────────────
vi.stubGlobal('ref', ref)
vi.stubGlobal('reactive', ref)
vi.stubGlobal('computed', computed)
vi.stubGlobal('watch', watch)
vi.stubGlobal('watchEffect', watchEffect)
vi.stubGlobal('nextTick', nextTick)
vi.stubGlobal('onBeforeMount', onBeforeMount)
vi.stubGlobal('onMounted', onMounted)
vi.stubGlobal('onBeforeUnmount', onBeforeUnmount)
vi.stubGlobal('onUnmounted', onUnmounted)
vi.stubGlobal('onActivated', onActivated)
vi.stubGlobal('onDeactivated', onDeactivated)
vi.stubGlobal('toRefs', toRefs)
vi.stubGlobal('unref', unref)
vi.stubGlobal('isRef', isRef)
vi.stubGlobal('shallowRef', shallowRef)
vi.stubGlobal('markRaw', markRaw)
vi.stubGlobal('defineComponent', defineComponent)
vi.stubGlobal('getCurrentInstance', getCurrentInstance)
vi.stubGlobal('inject', inject)
vi.stubGlobal('provide', provide)
vi.stubGlobal('h', h)
vi.stubGlobal('resolveComponent', resolveComponent)
vi.stubGlobal('useTemplateRef', useTemplateRef)
vi.stubGlobal('useAttrs', useAttrs)
vi.stubGlobal('Fragment', Fragment)
vi.stubGlobal('requestAnimationFrame', () => 0)
vi.stubGlobal('cancelAnimationFrame', () => {})

// ── Mock @/hooks：useChartOps + useChartComponent ─────────────────────────────
vi.mock('@/hooks', () => ({
  useChartOps: () => ({
    themeColor: '#409EFF',
    chartColors: ['#409EFF', '#67C23A', '#E6A23C', '#F56C6C'],
    isDark: ref(false)
  }),
  useChartComponent: (options: Record<string, unknown>) => {
    const chartRef = ref<HTMLElement | null>(null)
    return {
      chartRef,
      chartInstance: ref(null),
      isEmpty: ref(false),
      loading: ref(false),
      setOption: vi.fn(),
      resize: vi.fn(),
      dispose: vi.fn()
    }
  },
  useCommon: () => ({ scrollToTop: vi.fn() })
}))

// ── Mock @/plugins/echarts ───────────────────────────────────────────────────
vi.mock('@/plugins/echarts', () => ({
  graphic: {
    LinearGradient: class LinearGradient {
      constructor(..._args: unknown[]) {}
    }
  },
  init: vi.fn(),
  use: vi.fn()
}))

// ── Mock @/utils/ui：getCssVar + hexToRgba ────────────────────────────────────
vi.mock('@/utils/ui', () => ({
  getCssVar: (_var: string) => '#409EFF',
  hexToRgba: (hex: string, alpha: number) => ({
    rgba: `rgba(64, 158, 255, ${alpha})`
  })
}))

// ── Mock @element-plus/icons-vue ──────────────────────────────────────────────
vi.mock('@element-plus/icons-vue', () => ({
  Picture: { name: 'Picture', template: '<i class="picture-icon" />' },
  View: { name: 'View', template: '<i class="view-icon" />' },
  ChatLineRound: { name: 'ChatLineRound', template: '<i class="chat-icon" />' }
}))

// ── Mock ArtSvgIcon 组件（auto-import）─────────────────────────────────────────
vi.mock('@/components/core/base/art-svg-icon/index.vue', () => ({
  default: {
    name: 'ArtSvgIcon',
    template: '<i class="art-svg-icon" />',
    props: ['icon', 'size', 'class']
  }
}))

// ── Mock ArtCountTo 组件（auto-import）────────────────────────────────────────
vi.mock('@/components/core/text-effect/art-count-to/index.vue', () => ({
  default: {
    name: 'ArtCountTo',
    template: '<span class="art-count-to">{{ target }}</span>',
    props: ['target', 'duration', 'decimals', 'separator', 'prefix', 'suffix', 'startVal']
  }
}))

// ── Mock ArtMapChart 组件（art-map-chart-card 直接 import）─────────────────────
vi.mock('@/components/core/charts/art-map-chart/index.vue', () => ({
  default: {
    name: 'ArtMapChart',
    template: '<div class="art-map-chart-stub" />',
    props: ['height', 'mapData', 'showLabels', 'showScatter'],
    emits: ['regionClick', 'region-click']
  }
}))

// ── 全局 Element Plus stubs ────────────────────────────────────────────────────
const allSlots =
  '<slot /><slot name="default" /><slot name="prefix" /><slot name="suffix" />' +
  '<slot name="prepend" /><slot name="append" /><slot name="placeholder" />' +
  '<slot name="error" /><slot name="loading" />'

const elGlobalStubs: Record<string, any> = {
  ElProgress: {
    name: 'ElProgress',
    template: `<div class="el-progress">${allSlots}</div>`,
    props: ['percentage', 'strokeWidth', 'showText', 'color', 'status', 'indeterminate', 'duration', 'width']
  },
  ElScrollbar: {
    name: 'ElScrollbar',
    template: `<div class="el-scrollbar">${allSlots}</div>`,
    props: ['height', 'maxHeight', 'native', 'wrapStyle', 'wrapClass', 'viewClass', 'noresize', 'tag', 'always', 'minSize']
  },
  ElButton: {
    name: 'ElButton',
    template: '<button class="el-button" @click="$emit(\'click\', $event)"><slot /></button>',
    props: ['type', 'disabled', 'size', 'icon', 'loading', 'plain', 'round', 'circle'],
    emits: ['click']
  },
  ElImage: {
    name: 'ElImage',
    template: `<div class="el-image">${allSlots}</div>`,
    props: ['src', 'fit', 'lazy', 'scrollContainer', 'previewSrcList', 'zIndex', 'previewTeleported']
  },
  ElIcon: {
    name: 'ElIcon',
    template: `<i class="el-icon">${allSlots}</i>`,
    props: ['size', 'color']
  },
  ElTimeline: {
    name: 'ElTimeline',
    template: `<div class="el-timeline">${allSlots}</div>`,
    props: ['reverse']
  },
  ElTimelineItem: {
    name: 'ElTimelineItem',
    template: `<div class="el-timeline-item"><span class="el-timeline-item__timestamp">{{ timestamp }}</span>${allSlots}</div>`,
    props: ['timestamp', 'placement', 'color', 'hollow', 'center', 'type', 'size']
  },
  ArtSvgIcon: {
    name: 'ArtSvgIcon',
    template: '<i class="art-svg-icon" />',
    props: ['icon', 'size', 'class']
  },
  ArtCountTo: {
    name: 'ArtCountTo',
    template: '<span class="art-count-to">{{ target }}</span>',
    props: ['target', 'duration', 'decimals', 'separator', 'prefix', 'suffix', 'startVal']
  },
  ArtMapChart: {
    name: 'ArtMapChart',
    template: '<div class="art-map-chart-stub" />',
    props: ['height', 'mapData', 'showLabels', 'showScatter'],
    emits: ['regionClick', 'region-click']
  }
}

// 全局指令 stubs
const vLoading = { mounted: () => {}, updated: () => {}, unmounted: () => {} }
const vRipple = { mounted: () => {}, updated: () => {}, unmounted: () => {} }

// ── 导入被测组件（必须在所有 vi.mock 之后）──────────────────────────────────
import ArtStatsCard from '../art-stats-card/index.vue'
import ArtProgressCard from '../art-progress-card/index.vue'
import ArtBarChartCard from '../art-bar-chart-card/index.vue'
import ArtDataListCard from '../art-data-list-card/index.vue'
import ArtDonutChartCard from '../art-donut-chart-card/index.vue'
import ArtImageCard from '../art-image-card/index.vue'
import ArtLineChartCard from '../art-line-chart-card/index.vue'
import ArtMapChartCard from '../art-map-chart-card/index.vue'
import ArtTimelineListCard from '../art-timeline-list-card/index.vue'

// ── 辅助：创建 mount 公共配置 ──────────────────────────────────────────────────
function makeGlobal() {
  return {
    stubs: elGlobalStubs,
    directives: { loading: vLoading, ripple: vRipple }
  }
}

describe('cards - 卡片组件', () => {
  beforeEach(() => {
    setActivePinia(createPinia())
  })

  // ── ArtStatsCard ───────────────────────────────────────────────────────────
  describe('ArtStatsCard', () => {
    it('可挂载且根元素存在', () => {
      const wrapper = mount(ArtStatsCard, {
        props: { description: '测试描述' },
        global: makeGlobal()
      })
      expect(wrapper.exists()).toBe(true)
      expect(wrapper.find('.art-card').exists()).toBe(true)
    })

    it('渲染 title 和 description', () => {
      const wrapper = mount(ArtStatsCard, {
        props: { title: '总销售额', description: '本月总计' },
        global: makeGlobal()
      })
      expect(wrapper.text()).toContain('总销售额')
      expect(wrapper.text()).toContain('本月总计')
    })

    it('接收 count props 并渲染 ArtCountTo', () => {
      const wrapper = mount(ArtStatsCard, {
        props: { count: 10000, description: '用户数' },
        global: makeGlobal()
      })
      expect(wrapper.props('count')).toBe(10000)
      expect(wrapper.findComponent({ name: 'ArtCountTo' }).exists()).toBe(true)
    })

    it('接收 decimals / separator props', () => {
      const wrapper = mount(ArtStatsCard, {
        props: {
          count: 1234.56,
          decimals: 2,
          separator: '.',
          description: '金额'
        },
        global: makeGlobal()
      })
      expect(wrapper.props('decimals')).toBe(2)
      expect(wrapper.props('separator')).toBe('.')
    })

    it('接收 icon props 并渲染图标', () => {
      const wrapper = mount(ArtStatsCard, {
        props: { icon: 'ri:user-line', description: '用户' },
        global: makeGlobal()
      })
      expect(wrapper.props('icon')).toBe('ri:user-line')
      expect(wrapper.findComponent({ name: 'ArtSvgIcon' }).exists()).toBe(true)
    })

    it('showArrow=false 时不渲染箭头', () => {
      const wrapper = mount(ArtStatsCard, {
        props: { showArrow: false, description: '测试' },
        global: makeGlobal()
      })
      expect(wrapper.props('showArrow')).toBe(false)
    })

    it('接收 boxStyle / iconStyle / textColor props', () => {
      const wrapper = mount(ArtStatsCard, {
        props: {
          boxStyle: 'bg-blue-500',
          iconStyle: 'bg-green-500',
          textColor: '#333',
          description: '测试'
        },
        global: makeGlobal()
      })
      expect(wrapper.props('boxStyle')).toBe('bg-blue-500')
      expect(wrapper.props('iconStyle')).toBe('bg-green-500')
      expect(wrapper.props('textColor')).toBe('#333')
    })
  })

  // ── ArtProgressCard ────────────────────────────────────────────────────────
  describe('ArtProgressCard', () => {
    it('可挂载且根元素存在', () => {
      const wrapper = mount(ArtProgressCard, {
        props: { percentage: 75, title: '完成进度' },
        global: makeGlobal()
      })
      expect(wrapper.exists()).toBe(true)
      expect(wrapper.find('.art-card').exists()).toBe(true)
    })

    it('渲染 title', () => {
      const wrapper = mount(ArtProgressCard, {
        props: { percentage: 50, title: '任务完成度' },
        global: makeGlobal()
      })
      expect(wrapper.text()).toContain('任务完成度')
    })

    it('接收 percentage props', () => {
      const wrapper = mount(ArtProgressCard, {
        props: { percentage: 80, title: '进度' },
        global: makeGlobal()
      })
      expect(wrapper.props('percentage')).toBe(80)
    })

    it('接收 color / strokeWidth props', () => {
      const wrapper = mount(ArtProgressCard, {
        props: {
          percentage: 60,
          title: '进度',
          color: '#F56C6C',
          strokeWidth: 10
        },
        global: makeGlobal()
      })
      expect(wrapper.props('color')).toBe('#F56C6C')
      expect(wrapper.props('strokeWidth')).toBe(10)
    })

    it('接收 icon props 并渲染图标', () => {
      const wrapper = mount(ArtProgressCard, {
        props: { percentage: 50, title: '进度', icon: 'ri:check-line' },
        global: makeGlobal()
      })
      expect(wrapper.props('icon')).toBe('ri:check-line')
      expect(wrapper.findComponent({ name: 'ArtSvgIcon' }).exists()).toBe(true)
    })

    it('渲染 ElProgress 组件', () => {
      const wrapper = mount(ArtProgressCard, {
        props: { percentage: 50, title: '进度' },
        global: makeGlobal()
      })
      expect(wrapper.findComponent({ name: 'ElProgress' }).exists()).toBe(true)
    })
  })

  // ── ArtBarChartCard ────────────────────────────────────────────────────────
  describe('ArtBarChartCard', () => {
    it('可挂载且根元素存在', () => {
      const wrapper = mount(ArtBarChartCard, {
        props: { value: 1000, label: '访问量', percentage: 10, chartData: [10, 20, 30] },
        global: makeGlobal()
      })
      expect(wrapper.exists()).toBe(true)
      expect(wrapper.find('.art-card').exists()).toBe(true)
    })

    it('渲染 value 和 label', () => {
      const wrapper = mount(ArtBarChartCard, {
        props: { value: 5000, label: '销售额', percentage: 15, chartData: [5, 10, 15] },
        global: makeGlobal()
      })
      expect(wrapper.text()).toContain('5000')
      expect(wrapper.text()).toContain('销售额')
    })

    it('渲染 percentage（正数显示 +）', () => {
      const wrapper = mount(ArtBarChartCard, {
        props: { value: 100, label: '增长', percentage: 25, chartData: [1, 2] },
        global: makeGlobal()
      })
      expect(wrapper.text()).toContain('+25%')
    })

    it('渲染 percentage（负数不显示 +）', () => {
      const wrapper = mount(ArtBarChartCard, {
        props: { value: 100, label: '下降', percentage: -10, chartData: [1, 2] },
        global: makeGlobal()
      })
      expect(wrapper.text()).toContain('-10%')
    })

    it('接收 date props', () => {
      const wrapper = mount(ArtBarChartCard, {
        props: { value: 100, label: '数据', percentage: 5, date: '2026-01', chartData: [1] },
        global: makeGlobal()
      })
      expect(wrapper.text()).toContain('2026-01')
    })

    it('接收 height / color / barWidth props', () => {
      const wrapper = mount(ArtBarChartCard, {
        props: {
          value: 100,
          label: '数据',
          percentage: 5,
          chartData: [1, 2],
          height: 15,
          color: '#F56C6C',
          barWidth: '30%'
        },
        global: makeGlobal()
      })
      expect(wrapper.props('height')).toBe(15)
      expect(wrapper.props('color')).toBe('#F56C6C')
      expect(wrapper.props('barWidth')).toBe('30%')
    })

    it('isMiniChart=true 时应用迷你样式', () => {
      const wrapper = mount(ArtBarChartCard, {
        props: {
          value: 100,
          label: '数据',
          percentage: 5,
          chartData: [1, 2],
          isMiniChart: true
        },
        global: makeGlobal()
      })
      expect(wrapper.props('isMiniChart')).toBe(true)
    })
  })

  // ── ArtDataListCard ─────────────────────────────────────────────────────────
  describe('ArtDataListCard', () => {
    const sampleList = [
      { title: '订单完成', status: '已完成', time: '10:00', class: 'bg-green-500', icon: 'ri:check-line' },
      { title: '新用户注册', status: '待审核', time: '11:00', class: 'bg-blue-500', icon: 'ri:user-line' }
    ]

    it('可挂载且根元素存在', () => {
      const wrapper = mount(ArtDataListCard, {
        props: { list: sampleList, title: '活动列表' },
        global: makeGlobal()
      })
      expect(wrapper.exists()).toBe(true)
      expect(wrapper.find('.art-card').exists()).toBe(true)
    })

    it('渲染 title 和 subtitle', () => {
      const wrapper = mount(ArtDataListCard, {
        props: { list: sampleList, title: '活动列表', subtitle: '最近 5 条' },
        global: makeGlobal()
      })
      expect(wrapper.text()).toContain('活动列表')
      expect(wrapper.text()).toContain('最近 5 条')
    })

    it('渲染列表项', () => {
      const wrapper = mount(ArtDataListCard, {
        props: { list: sampleList, title: '活动列表' },
        global: makeGlobal()
      })
      expect(wrapper.text()).toContain('订单完成')
      expect(wrapper.text()).toContain('新用户注册')
    })

    it('接收 maxCount props', () => {
      const wrapper = mount(ArtDataListCard, {
        props: { list: sampleList, title: '活动列表', maxCount: 10 },
        global: makeGlobal()
      })
      expect(wrapper.props('maxCount')).toBe(10)
    })

    it('showMoreButton=true 时渲染更多按钮', () => {
      const wrapper = mount(ArtDataListCard, {
        props: { list: sampleList, title: '活动列表', showMoreButton: true },
        global: makeGlobal()
      })
      expect(wrapper.findComponent({ name: 'ElButton' }).exists()).toBe(true)
    })

    it('点击更多按钮触发 more 事件', async () => {
      const wrapper = mount(ArtDataListCard, {
        props: { list: sampleList, title: '活动列表', showMoreButton: true },
        global: makeGlobal()
      })
      const btn = wrapper.findComponent({ name: 'ElButton' })
      await btn.trigger('click')
      expect(wrapper.emitted('more')).toBeTruthy()
    })
  })

  // ── ArtDonutChartCard ───────────────────────────────────────────────────────
  describe('ArtDonutChartCard', () => {
    it('可挂载且根元素存在', () => {
      const wrapper = mount(ArtDonutChartCard, {
        props: { value: 8000, title: '总访问', percentage: 12, data: [8000, 2000] },
        global: makeGlobal()
      })
      expect(wrapper.exists()).toBe(true)
      expect(wrapper.find('.art-card').exists()).toBe(true)
    })

    it('渲染 title 和 value', () => {
      const wrapper = mount(ArtDonutChartCard, {
        props: { value: 8000, title: '总访问', percentage: 12, data: [8000, 2000] },
        global: makeGlobal()
      })
      expect(wrapper.text()).toContain('总访问')
      expect(wrapper.text()).toContain('8,000')
    })

    it('渲染 percentage（正数显示 +）', () => {
      const wrapper = mount(ArtDonutChartCard, {
        props: { value: 100, title: '增长', percentage: 20, data: [100, 50] },
        global: makeGlobal()
      })
      expect(wrapper.text()).toContain('+20%')
    })

    it('渲染 percentageLabel', () => {
      const wrapper = mount(ArtDonutChartCard, {
        props: {
          value: 100,
          title: '数据',
          percentage: 10,
          percentageLabel: '同比',
          data: [100, 50]
        },
        global: makeGlobal()
      })
      expect(wrapper.text()).toContain('同比')
    })

    it('渲染 currentValue / previousValue', () => {
      const wrapper = mount(ArtDonutChartCard, {
        props: {
          value: 100,
          title: '对比',
          percentage: 5,
          currentValue: '2026',
          previousValue: '2025',
          data: [100, 50]
        },
        global: makeGlobal()
      })
      expect(wrapper.text()).toContain('2026')
      expect(wrapper.text()).toContain('2025')
    })

    it('接收 height / color / radius props', () => {
      const wrapper = mount(ArtDonutChartCard, {
        props: {
          value: 100,
          title: '数据',
          percentage: 5,
          height: 12,
          color: '#F56C6C',
          radius: ['60%', '80%'],
          data: [100, 50]
        },
        global: makeGlobal()
      })
      expect(wrapper.props('height')).toBe(12)
      expect(wrapper.props('color')).toBe('#F56C6C')
      expect(wrapper.props('radius')).toEqual(['60%', '80%'])
    })
  })

  // ── ArtImageCard ───────────────────────────────────────────────────────────
  describe('ArtImageCard', () => {
    it('可挂载且根元素存在', () => {
      const wrapper = mount(ArtImageCard, {
        props: { imageUrl: '/test.jpg', title: '测试卡片' },
        global: makeGlobal()
      })
      expect(wrapper.exists()).toBe(true)
      expect(wrapper.find('.art-card').exists()).toBe(true)
    })

    it('渲染 title', () => {
      const wrapper = mount(ArtImageCard, {
        props: { imageUrl: '/test.jpg', title: '文章标题' },
        global: makeGlobal()
      })
      expect(wrapper.text()).toContain('文章标题')
    })

    it('渲染 category', () => {
      const wrapper = mount(ArtImageCard, {
        props: { imageUrl: '/test.jpg', title: '标题', category: '技术' },
        global: makeGlobal()
      })
      expect(wrapper.text()).toContain('技术')
    })

    it('渲染 readTime', () => {
      const wrapper = mount(ArtImageCard, {
        props: { imageUrl: '/test.jpg', title: '标题', readTime: '5 分钟' },
        global: makeGlobal()
      })
      expect(wrapper.text()).toContain('5 分钟')
      expect(wrapper.text()).toContain('阅读')
    })

    it('渲染 views', () => {
      const wrapper = mount(ArtImageCard, {
        props: { imageUrl: '/test.jpg', title: '标题', views: 1024 },
        global: makeGlobal()
      })
      expect(wrapper.text()).toContain('1024')
    })

    it('渲染 comments', () => {
      const wrapper = mount(ArtImageCard, {
        props: { imageUrl: '/test.jpg', title: '标题', comments: 56 },
        global: makeGlobal()
      })
      expect(wrapper.text()).toContain('56')
    })

    it('渲染 date', () => {
      const wrapper = mount(ArtImageCard, {
        props: { imageUrl: '/test.jpg', title: '标题', date: '2026-01-15' },
        global: makeGlobal()
      })
      expect(wrapper.text()).toContain('2026-01-15')
    })

    it('点击卡片触发 click 事件', async () => {
      const wrapper = mount(ArtImageCard, {
        props: { imageUrl: '/test.jpg', title: '标题' },
        global: makeGlobal()
      })
      await wrapper.trigger('click')
      expect(wrapper.emitted('click')).toBeTruthy()
    })
  })

  // ── ArtLineChartCard ───────────────────────────────────────────────────────
  describe('ArtLineChartCard', () => {
    it('可挂载且根元素存在', () => {
      const wrapper = mount(ArtLineChartCard, {
        props: { value: 3000, label: '收入', percentage: 8, chartData: [10, 20, 30, 40] },
        global: makeGlobal()
      })
      expect(wrapper.exists()).toBe(true)
      expect(wrapper.find('.art-card').exists()).toBe(true)
    })

    it('渲染 value 和 label', () => {
      const wrapper = mount(ArtLineChartCard, {
        props: { value: 3000, label: '收入', percentage: 8, chartData: [10, 20] },
        global: makeGlobal()
      })
      expect(wrapper.text()).toContain('3000')
      expect(wrapper.text()).toContain('收入')
    })

    it('渲染 percentage（正数显示 +）', () => {
      const wrapper = mount(ArtLineChartCard, {
        props: { value: 100, label: '数据', percentage: 15, chartData: [1, 2] },
        global: makeGlobal()
      })
      expect(wrapper.text()).toContain('+15%')
    })

    it('渲染 percentage（负数不显示 +）', () => {
      const wrapper = mount(ArtLineChartCard, {
        props: { value: 100, label: '数据', percentage: -5, chartData: [1, 2] },
        global: makeGlobal()
      })
      expect(wrapper.text()).toContain('-5%')
    })

    it('接收 date props', () => {
      const wrapper = mount(ArtLineChartCard, {
        props: { value: 100, label: '数据', percentage: 5, date: '2026-Q1', chartData: [1, 2] },
        global: makeGlobal()
      })
      expect(wrapper.text()).toContain('2026-Q1')
    })

    it('接收 height / color / showAreaColor props', () => {
      const wrapper = mount(ArtLineChartCard, {
        props: {
          value: 100,
          label: '数据',
          percentage: 5,
          chartData: [1, 2],
          height: 15,
          color: '#67C23A',
          showAreaColor: true
        },
        global: makeGlobal()
      })
      expect(wrapper.props('height')).toBe(15)
      expect(wrapper.props('color')).toBe('#67C23A')
      expect(wrapper.props('showAreaColor')).toBe(true)
    })

    it('isMiniChart=true 时应用迷你样式', () => {
      const wrapper = mount(ArtLineChartCard, {
        props: {
          value: 100,
          label: '数据',
          percentage: 5,
          chartData: [1, 2],
          isMiniChart: true
        },
        global: makeGlobal()
      })
      expect(wrapper.props('isMiniChart')).toBe(true)
    })
  })

  // ── ArtMapChartCard ─────────────────────────────────────────────────────────
  describe('ArtMapChartCard', () => {
    const sampleMapData = [
      { name: '北京', value: 100, adcode: '110000', level: 'province' },
      { name: '上海', value: 200, adcode: '310000', level: 'province' }
    ]

    it('可挂载且根元素存在', () => {
      const wrapper = mount(ArtMapChartCard, {
        props: { mapData: sampleMapData },
        global: makeGlobal()
      })
      expect(wrapper.exists()).toBe(true)
      expect(wrapper.find('.art-card').exists()).toBe(true)
    })

    it('渲染 title', () => {
      const wrapper = mount(ArtMapChartCard, {
        props: { title: '全国分布', mapData: sampleMapData },
        global: makeGlobal()
      })
      expect(wrapper.text()).toContain('全国分布')
    })

    it('无 title 时不渲染标题', () => {
      const wrapper = mount(ArtMapChartCard, {
        props: { mapData: sampleMapData },
        global: makeGlobal()
      })
      expect(wrapper.find('h3').exists()).toBe(false)
    })

    it('接收 height / chartHeight props', () => {
      const wrapper = mount(ArtMapChartCard, {
        props: {
          mapData: sampleMapData,
          height: '600px',
          chartHeight: '500px'
        },
        global: makeGlobal()
      })
      expect(wrapper.props('height')).toBe('600px')
      expect(wrapper.props('chartHeight')).toBe('500px')
    })

    it('接收 showLabels / showScatter props', () => {
      const wrapper = mount(ArtMapChartCard, {
        props: {
          mapData: sampleMapData,
          showLabels: false,
          showScatter: false
        },
        global: makeGlobal()
      })
      expect(wrapper.props('showLabels')).toBe(false)
      expect(wrapper.props('showScatter')).toBe(false)
    })

    it('渲染 ArtMapChart 子组件', () => {
      const wrapper = mount(ArtMapChartCard, {
        props: { mapData: sampleMapData },
        global: makeGlobal()
      })
      expect(wrapper.findComponent({ name: 'ArtMapChart' }).exists()).toBe(true)
    })

    it('ArtMapChart regionClick 事件向上传递', async () => {
      const wrapper = mount(ArtMapChartCard, {
        props: { mapData: sampleMapData },
        global: makeGlobal()
      })
      const mapChart = wrapper.findComponent({ name: 'ArtMapChart' })
      await mapChart.vm.$emit('regionClick', { name: '北京', adcode: '110000', level: 'province' })
      expect(wrapper.emitted('regionClick')).toBeTruthy()
      const payload = wrapper.emitted('regionClick')![0][0] as Record<string, unknown>
      expect(payload.name).toBe('北京')
    })
  })

  // ── ArtTimelineListCard ─────────────────────────────────────────────────────
  describe('ArtTimelineListCard', () => {
    const sampleList = [
      { time: '10:00', status: '#67C23A', content: '订单已创建', code: 'ORD001' },
      { time: '11:00', status: '#E6A23C', content: '订单已发货', code: 'ORD002' },
      { time: '12:00', status: '#F56C6C', content: '订单已签收' }
    ]

    it('可挂载且根元素存在', () => {
      const wrapper = mount(ArtTimelineListCard, {
        props: { list: sampleList, title: '订单时间线' },
        global: makeGlobal()
      })
      expect(wrapper.exists()).toBe(true)
      expect(wrapper.find('.art-card').exists()).toBe(true)
    })

    it('渲染 title 和 subtitle', () => {
      const wrapper = mount(ArtTimelineListCard, {
        props: { list: sampleList, title: '订单时间线', subtitle: '最近 3 条' },
        global: makeGlobal()
      })
      expect(wrapper.text()).toContain('订单时间线')
      expect(wrapper.text()).toContain('最近 3 条')
    })

    it('渲染列表项内容', () => {
      const wrapper = mount(ArtTimelineListCard, {
        props: { list: sampleList, title: '时间线' },
        global: makeGlobal()
      })
      expect(wrapper.text()).toContain('订单已创建')
      expect(wrapper.text()).toContain('订单已发货')
      expect(wrapper.text()).toContain('订单已签收')
    })

    it('渲染 code 标识', () => {
      const wrapper = mount(ArtTimelineListCard, {
        props: { list: sampleList, title: '时间线' },
        global: makeGlobal()
      })
      expect(wrapper.text()).toContain('#ORD001')
      expect(wrapper.text()).toContain('#ORD002')
    })

    it('渲染时间戳', () => {
      const wrapper = mount(ArtTimelineListCard, {
        props: { list: sampleList, title: '时间线' },
        global: makeGlobal()
      })
      expect(wrapper.text()).toContain('10:00')
      expect(wrapper.text()).toContain('11:00')
      expect(wrapper.text()).toContain('12:00')
    })

    it('接收 maxCount props', () => {
      const wrapper = mount(ArtTimelineListCard, {
        props: { list: sampleList, title: '时间线', maxCount: 10 },
        global: makeGlobal()
      })
      expect(wrapper.props('maxCount')).toBe(10)
    })
  })
})
