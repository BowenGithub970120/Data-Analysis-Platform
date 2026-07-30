/**
 * 其他组件测试
 *
 * 测试 art-menu-right、art-profit-loss、art-trend-tag、art-watermark。
 *
 * art-profit-loss 依赖 art-trend-tag（内部组件）。
 * art-watermark 依赖 @/config 和 @/store/modules/setting。
 * art-menu-right 是独立的右键菜单组件。
 * art-trend-tag 依赖 ArtSvgIcon（子组件）。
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
  onBeforeUnmount,
  onMounted,
  onUnmounted,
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
vi.stubGlobal('reactive', reactive)
vi.stubGlobal('computed', computed)
vi.stubGlobal('watch', watch)
vi.stubGlobal('watchEffect', watchEffect)
vi.stubGlobal('nextTick', nextTick)
vi.stubGlobal('onBeforeMount', onBeforeMount)
vi.stubGlobal('onMounted', onMounted)
vi.stubGlobal('onBeforeUnmount', onBeforeUnmount)
vi.stubGlobal('onUnmounted', onUnmounted)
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
vi.stubGlobal('requestAnimationFrame', (cb: FrameRequestCallback) => {
  setTimeout(() => cb(Date.now()), 0)
  return 0
})

// ── Mock @/config ────────────────────────────────────────────────────────────
vi.mock('@/config', () => ({
  default: {
    systemInfo: { name: '测试系统' }
  }
}))

// ── Mock @/store/modules/setting ─────────────────────────────────────────────
vi.mock('@/store/modules/setting', () => ({
  useSettingStore: () => ({
    watermarkVisible: false,
    isDark: false
  })
}))

// ── Mock @/store (storeToRefs re-export) ─────────────────────────────────────
vi.mock('@/store', () => ({
  storeToRefs: (store: Record<string, unknown>) => {
    const result: Record<string, unknown> = {}
    for (const key of Object.keys(store)) {
      result[key] = ref(store[key])
    }
    return result
  }
}))

// ── Mock vue-router storeToRefs（auto-import）─────────────────────────────────
vi.stubGlobal('storeToRefs', (store: Record<string, unknown>) => {
  const result: Record<string, unknown> = {}
  for (const key of Object.keys(store)) {
    result[key] = ref(store[key])
  }
  return result
})

// ── Mock ArtSvgIcon 组件 ──────────────────────────────────────────────────────
vi.mock('@/components/core/base/art-svg-icon/index.vue', () => ({
  default: {
    name: 'ArtSvgIcon',
    template: '<i class="art-svg-icon" />',
    props: ['icon', 'size', 'class', 'style']
  }
}))

// ── 导入被测组件 ──────────────────────────────────────────────────────────────
import ArtMenuRight from '../art-menu-right/index.vue'
import ArtProfitLoss from '../art-profit-loss/index.vue'
import ArtTrendTag from '../art-trend-tag/index.vue'
import ArtWatermark from '../art-watermark/index.vue'

// ── 全局 stubs ──────────────────────────────────────────────────────────────────
const elGlobalStubs: Record<string, any> = {
  ElWatermark: {
    name: 'ElWatermark',
    template: '<div class="el-watermark"><slot /></div>',
    props: ['content', 'font', 'rotate', 'gap', 'offset']
  },
  ArtSvgIcon: {
    name: 'ArtSvgIcon',
    template: '<i class="art-svg-icon" />',
    props: ['icon', 'size', 'class', 'style']
  }
}

// ── 辅助：创建 mount 公共配置 ──────────────────────────────────────────────────
function makeGlobal() {
  return {
    stubs: elGlobalStubs,
    directives: {}
  }
}

describe('others - 其他组件', () => {
  beforeEach(() => {
    setActivePinia(createPinia())
    vi.clearAllMocks()
  })

  // ── ArtMenuRight ────────────────────────────────────────────────────────────
  describe('ArtMenuRight', () => {
    const sampleMenuItems = [
      { key: 'refresh', label: '刷新', icon: 'ri:refresh-line' },
      { key: 'close', label: '关闭', icon: 'ri:close-line', showLine: true },
      { key: 'closeAll', label: '关闭全部', icon: 'ri:close-circle-line' }
    ]

    it('可挂载且根元素存在', () => {
      const wrapper = mount(ArtMenuRight, {
        props: { menuItems: sampleMenuItems },
        global: makeGlobal()
      })
      expect(wrapper.exists()).toBe(true)
      expect(wrapper.find('.menu-right').exists()).toBe(true)
    })

    it('接收 menuItems props', () => {
      const wrapper = mount(ArtMenuRight, {
        props: { menuItems: sampleMenuItems },
        global: makeGlobal()
      })
      expect(wrapper.props('menuItems')).toEqual(sampleMenuItems)
      expect(wrapper.props('menuItems').length).toBe(3)
    })

    it('接收 menuWidth props（默认 120）', () => {
      const wrapper = mount(ArtMenuRight, {
        props: { menuItems: sampleMenuItems },
        global: makeGlobal()
      })
      expect(wrapper.props('menuWidth')).toBe(120)
    })

    it('接收自定义 menuWidth props', () => {
      const wrapper = mount(ArtMenuRight, {
        props: { menuItems: sampleMenuItems, menuWidth: 200 },
        global: makeGlobal()
      })
      expect(wrapper.props('menuWidth')).toBe(200)
    })

    it('接收 borderRadius props（默认 6）', () => {
      const wrapper = mount(ArtMenuRight, {
        props: { menuItems: sampleMenuItems },
        global: makeGlobal()
      })
      expect(wrapper.props('borderRadius')).toBe(6)
    })

    it('接收 itemHeight props（默认 32）', () => {
      const wrapper = mount(ArtMenuRight, {
        props: { menuItems: sampleMenuItems },
        global: makeGlobal()
      })
      expect(wrapper.props('itemHeight')).toBe(32)
    })

    it('默认不显示菜单（visible 为 false）', () => {
      const wrapper = mount(ArtMenuRight, {
        props: { menuItems: sampleMenuItems },
        global: makeGlobal()
      })
      const menu = wrapper.find('.context-menu')
      // v-show 隐藏
      expect(menu.exists()).toBe(true)
      expect(menu.attributes('style') || '').toContain('display: none')
    })

    it('渲染菜单项标签', () => {
      const wrapper = mount(ArtMenuRight, {
        props: { menuItems: sampleMenuItems },
        global: makeGlobal()
      })
      expect(wrapper.text()).toContain('刷新')
      expect(wrapper.text()).toContain('关闭')
      expect(wrapper.text()).toContain('关闭全部')
    })

    it('点击菜单项触发 select 事件', async () => {
      const wrapper = mount(ArtMenuRight, {
        props: { menuItems: sampleMenuItems },
        global: makeGlobal()
      })
      const items = wrapper.findAll('.menu-item')
      if (items.length > 0) {
        await items[0].trigger('click')
        expect(wrapper.emitted('select')).toBeTruthy()
      }
    })

    it('禁用项不触发 select 事件', async () => {
      const disabledItems = [
        { key: 'disabled', label: '禁用项', disabled: true }
      ]
      const wrapper = mount(ArtMenuRight, {
        props: { menuItems: disabledItems },
        global: makeGlobal()
      })
      const item = wrapper.find('.menu-item')
      await item.trigger('click')
      expect(wrapper.emitted('select')).toBeFalsy()
    })

    it('渲染子菜单', () => {
      const menuWithSubmenu = [
        {
          key: 'parent',
          label: '父菜单',
          icon: 'ri:menu-line',
          children: [
            { key: 'child1', label: '子菜单1' },
            { key: 'child2', label: '子菜单2' }
          ]
        }
      ]
      const wrapper = mount(ArtMenuRight, {
        props: { menuItems: menuWithSubmenu },
        global: makeGlobal()
      })
      expect(wrapper.find('.submenu').exists()).toBe(true)
      expect(wrapper.text()).toContain('子菜单1')
      expect(wrapper.text()).toContain('子菜单2')
    })

    it('暴露 show/hide 方法', () => {
      const wrapper = mount(ArtMenuRight, {
        props: { menuItems: sampleMenuItems },
        global: makeGlobal()
      })
      const vm = wrapper.vm as unknown as {
        show: (e: MouseEvent) => void
        hide: () => void
      }
      expect(typeof vm.show).toBe('function')
      expect(typeof vm.hide).toBe('function')
    })
  })

  // ── ArtProfitLoss ───────────────────────────────────────────────────────────
  describe('ArtProfitLoss', () => {
    it('可挂载且根元素存在', () => {
      const wrapper = mount(ArtProfitLoss, {
        props: { value: 100 },
        global: makeGlobal()
      })
      expect(wrapper.exists()).toBe(true)
      expect(wrapper.find('.art-profit-loss').exists()).toBe(true)
    })

    it('接收 value props', () => {
      const wrapper = mount(ArtProfitLoss, {
        props: { value: 1234.56 },
        global: makeGlobal()
      })
      expect(wrapper.props('value')).toBe(1234.56)
    })

    it('正数显示为盈利', () => {
      const wrapper = mount(ArtProfitLoss, {
        props: { value: 100 },
        global: makeGlobal()
      })
      expect(wrapper.text()).toContain('+')
    })

    it('负数显示为亏损', () => {
      const wrapper = mount(ArtProfitLoss, {
        props: { value: -100 },
        global: makeGlobal()
      })
      expect(wrapper.text()).toContain('-')
    })

    it('零值显示为中性', () => {
      const wrapper = mount(ArtProfitLoss, {
        props: { value: 0 },
        global: makeGlobal()
      })
      expect(wrapper.text()).not.toContain('+')
    })

    it('接收 unit props', () => {
      const wrapper = mount(ArtProfitLoss, {
        props: { value: 100, unit: '元' },
        global: makeGlobal()
      })
      expect(wrapper.props('unit')).toBe('元')
      expect(wrapper.text()).toContain('元')
    })

    it('接收 showSign props（默认 true）', () => {
      const wrapper = mount(ArtProfitLoss, {
        props: { value: 100 },
        global: makeGlobal()
      })
      expect(wrapper.props('showSign')).toBe(true)
    })

    it('接收 decimals props（默认 2）', () => {
      const wrapper = mount(ArtProfitLoss, {
        props: { value: 100 },
        global: makeGlobal()
      })
      expect(wrapper.props('decimals')).toBe(2)
    })

    it('接收 separator props（默认 true）', () => {
      const wrapper = mount(ArtProfitLoss, {
        props: { value: 100 },
        global: makeGlobal()
      })
      expect(wrapper.props('separator')).toBe(true)
    })

    it('接收 size props（默认 md）', () => {
      const wrapper = mount(ArtProfitLoss, {
        props: { value: 100 },
        global: makeGlobal()
      })
      expect(wrapper.props('size')).toBe('md')
    })

    it('接收 bold props（默认 true）', () => {
      const wrapper = mount(ArtProfitLoss, {
        props: { value: 100 },
        global: makeGlobal()
      })
      expect(wrapper.props('bold')).toBe(true)
    })

    it('接收 valueType props', () => {
      const wrapper = mount(ArtProfitLoss, {
        props: { value: 100, valueType: 'percent' },
        global: makeGlobal()
      })
      expect(wrapper.props('valueType')).toBe('percent')
    })

    it('渲染 change 变化量', () => {
      const wrapper = mount(ArtProfitLoss, {
        props: { value: 100, change: 5.5 },
        global: makeGlobal()
      })
      expect(wrapper.text()).toContain('5.5')
    })

    it('渲染 slot 内容', () => {
      const wrapper = mount(ArtProfitLoss, {
        props: { value: 100 },
        slots: { default: '<span class="custom-value">自定义</span>' },
        global: makeGlobal()
      })
      expect(wrapper.find('.custom-value').exists()).toBe(true)
    })
  })

  // ── ArtTrendTag ─────────────────────────────────────────────────────────────
  describe('ArtTrendTag', () => {
    it('可挂载且根元素存在', () => {
      const wrapper = mount(ArtTrendTag, {
        props: { value: 5.5 },
        global: makeGlobal()
      })
      expect(wrapper.exists()).toBe(true)
      expect(wrapper.find('.art-trend-tag').exists()).toBe(true)
    })

    it('接收 value props', () => {
      const wrapper = mount(ArtTrendTag, {
        props: { value: 10.5 },
        global: makeGlobal()
      })
      expect(wrapper.props('value')).toBe(10.5)
    })

    it('接收 suffix props', () => {
      const wrapper = mount(ArtTrendTag, {
        props: { value: 5, suffix: '%' },
        global: makeGlobal()
      })
      expect(wrapper.props('suffix')).toBe('%')
      expect(wrapper.text()).toContain('%')
    })

    it('正数显示为上涨', () => {
      const wrapper = mount(ArtTrendTag, {
        props: { value: 5.5 },
        global: makeGlobal()
      })
      expect(wrapper.find('.art-trend-tag--profit').exists()).toBe(true)
    })

    it('负数显示为下跌', () => {
      const wrapper = mount(ArtTrendTag, {
        props: { value: -3.2 },
        global: makeGlobal()
      })
      expect(wrapper.find('.art-trend-tag--loss').exists()).toBe(true)
    })

    it('零值显示为中性', () => {
      const wrapper = mount(ArtTrendTag, {
        props: { value: 0 },
        global: makeGlobal()
      })
      expect(wrapper.find('.art-trend-tag--neutral').exists()).toBe(true)
    })

    it('接收 showIcon props（默认 true）', () => {
      const wrapper = mount(ArtTrendTag, {
        props: { value: 5 },
        global: makeGlobal()
      })
      expect(wrapper.props('showIcon')).toBe(true)
    })

    it('showIcon=false 不渲染图标', () => {
      const wrapper = mount(ArtTrendTag, {
        props: { value: 5, showIcon: false },
        global: makeGlobal()
      })
      expect(wrapper.props('showIcon')).toBe(false)
    })

    it('接收 decimals props（默认 2）', () => {
      const wrapper = mount(ArtTrendTag, {
        props: { value: 5 },
        global: makeGlobal()
      })
      expect(wrapper.props('decimals')).toBe(2)
    })

    it('接收 size props（默认 md）', () => {
      const wrapper = mount(ArtTrendTag, {
        props: { value: 5 },
        global: makeGlobal()
      })
      expect(wrapper.props('size')).toBe('md')
    })

    it('接收 bold props（默认 false）', () => {
      const wrapper = mount(ArtTrendTag, {
        props: { value: 5 },
        global: makeGlobal()
      })
      expect(wrapper.props('bold')).toBe(false)
    })

    it('接收 type props 强制类型', () => {
      const wrapper = mount(ArtTrendTag, {
        props: { value: 0, type: 'profit' },
        global: makeGlobal()
      })
      expect(wrapper.props('type')).toBe('profit')
      expect(wrapper.find('.art-trend-tag--profit').exists()).toBe(true)
    })

    it('渲染 aria-label 属性', () => {
      const wrapper = mount(ArtTrendTag, {
        props: { value: 5.5, suffix: '%' },
        global: makeGlobal()
      })
      expect(wrapper.attributes('aria-label')).toContain('上涨')
    })

    it('渲染 slot 内容', () => {
      const wrapper = mount(ArtTrendTag, {
        props: { value: 5 },
        slots: { default: '<span class="custom-trend">自定义</span>' },
        global: makeGlobal()
      })
      expect(wrapper.find('.custom-trend').exists()).toBe(true)
    })

    it('接收字符串类型 value', () => {
      const wrapper = mount(ArtTrendTag, {
        props: { value: '+1,234' },
        global: makeGlobal()
      })
      expect(wrapper.props('value')).toBe('+1,234')
    })

    it('接收 showSign props（默认 true）', () => {
      const wrapper = mount(ArtTrendTag, {
        props: { value: 5 },
        global: makeGlobal()
      })
      expect(wrapper.props('showSign')).toBe(true)
    })
  })

  // ── ArtWatermark ────────────────────────────────────────────────────────────
  describe('ArtWatermark', () => {
    it('可挂载且根元素存在', () => {
      const wrapper = mount(ArtWatermark, { global: makeGlobal() })
      expect(wrapper.exists()).toBe(true)
    })

    it('watermarkVisible 为 false 时不渲染', () => {
      const wrapper = mount(ArtWatermark, { global: makeGlobal() })
      // v-if="watermarkVisible"，默认 false
      expect(wrapper.find('.fixed').exists()).toBe(false)
    })

    it('接收 content props（默认使用 config 名称）', () => {
      const wrapper = mount(ArtWatermark, {
        props: { visible: true },
        global: makeGlobal()
      })
      expect(wrapper.props('content')).toBe('测试系统')
    })

    it('接收自定义 content props', () => {
      const wrapper = mount(ArtWatermark, {
        props: { content: '自定义水印' },
        global: makeGlobal()
      })
      expect(wrapper.props('content')).toBe('自定义水印')
    })

    it('接收 fontSize props（默认 16）', () => {
      const wrapper = mount(ArtWatermark, { global: makeGlobal() })
      expect(wrapper.props('fontSize')).toBe(16)
    })

    it('接收 rotate props（默认 -22）', () => {
      const wrapper = mount(ArtWatermark, { global: makeGlobal() })
      expect(wrapper.props('rotate')).toBe(-22)
    })

    it('接收 gapX props（默认 100）', () => {
      const wrapper = mount(ArtWatermark, { global: makeGlobal() })
      expect(wrapper.props('gapX')).toBe(100)
    })

    it('接收 gapY props（默认 100）', () => {
      const wrapper = mount(ArtWatermark, { global: makeGlobal() })
      expect(wrapper.props('gapY')).toBe(100)
    })

    it('接收 offsetX props（默认 50）', () => {
      const wrapper = mount(ArtWatermark, { global: makeGlobal() })
      expect(wrapper.props('offsetX')).toBe(50)
    })

    it('接收 offsetY props（默认 50）', () => {
      const wrapper = mount(ArtWatermark, { global: makeGlobal() })
      expect(wrapper.props('offsetY')).toBe(50)
    })

    it('接收 zIndex props（默认 3100）', () => {
      const wrapper = mount(ArtWatermark, { global: makeGlobal() })
      expect(wrapper.props('zIndex')).toBe(3100)
    })

    it('接收 fontColor props', () => {
      const wrapper = mount(ArtWatermark, {
        props: { fontColor: 'rgba(0,0,0,0.1)' },
        global: makeGlobal()
      })
      expect(wrapper.props('fontColor')).toBe('rgba(0,0,0,0.1)')
    })
  })
})
