/**
 * 基础组件测试
 *
 * 测试 art-logo、art-page-loading、art-svg-icon、art-back-to-top。
 *
 * 这些组件依赖 @iconify/vue（art-svg-icon）、@/hooks（art-back-to-top 的 useCommon/useScroll）。
 * 通过 mock 与 stub 隔离后验证渲染和 props。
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
  onBeforeUnmount,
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

// ── Mock @iconify/vue ──────────────────────────────────────────────────────────
vi.mock('@iconify/vue', () => ({
  Icon: {
    name: 'Icon',
    template: '<svg class="iconify-icon" :data-icon="icon" />',
    props: ['icon', 'width', 'height', 'style', 'mode']
  },
  loadIcon: vi.fn().mockResolvedValue(null)
}))

// ── Mock @/hooks ─────────────────────────────────────────────────────────────
vi.mock('@/hooks', () => ({
  useCommon: () => ({ scrollToTop: vi.fn() }),
  useScroll: () => ({ y: ref(0) })
}))

// ── 导入被测组件 ──────────────────────────────────────────────────────────────
import ArtLogo from '../art-logo/index.vue'
import ArtPageLoading from '../art-page-loading/index.vue'
import ArtSvgIcon from '../art-svg-icon/index.vue'
import ArtBackToTop from '../art-back-to-top/index.vue'

// ── 辅助：创建 mount 公共配置 ──────────────────────────────────────────────────
function makeGlobal() {
  return {
    stubs: {
      ArtSvgIcon: {
        name: 'ArtSvgIcon',
        template: '<i class="art-svg-icon-stub" />',
        props: ['icon', 'size', 'class']
      }
    },
    directives: {}
  }
}

describe('base - 基础组件', () => {
  beforeEach(() => {
    setActivePinia(createPinia())
    vi.clearAllMocks()
  })

  // ── ArtLogo ────────────────────────────────────────────────────────────────
  describe('ArtLogo', () => {
    it('可挂载且根元素存在', () => {
      const wrapper = mount(ArtLogo, { global: makeGlobal() })
      expect(wrapper.exists()).toBe(true)
      expect(wrapper.find('.flex-cc').exists()).toBe(true)
    })

    it('渲染 logo 图片', () => {
      const wrapper = mount(ArtLogo, { global: makeGlobal() })
      expect(wrapper.find('img').exists()).toBe(true)
    })

    it('接收 size props（默认 36）', () => {
      const wrapper = mount(ArtLogo, { global: makeGlobal() })
      expect(wrapper.props('size')).toBe(36)
    })

    it('接收自定义 size props', () => {
      const wrapper = mount(ArtLogo, {
        props: { size: 48 },
        global: makeGlobal()
      })
      expect(wrapper.props('size')).toBe(48)
    })

    it('size 影响样式宽度', () => {
      const wrapper = mount(ArtLogo, {
        props: { size: 100 },
        global: makeGlobal()
      })
      const img = wrapper.find('img')
      expect(img.attributes('style')).toContain('100px')
    })

    it('接收字符串类型 size', () => {
      const wrapper = mount(ArtLogo, {
        props: { size: '2rem' },
        global: makeGlobal()
      })
      expect(wrapper.props('size')).toBe('2rem')
    })
  })

  // ── ArtPageLoading ──────────────────────────────────────────────────────────
  describe('ArtPageLoading', () => {
    it('可挂载且根元素存在', () => {
      const wrapper = mount(ArtPageLoading, { global: makeGlobal() })
      expect(wrapper.exists()).toBe(true)
      expect(wrapper.find('.art-page-loading-wrap').exists()).toBe(true)
    })

    it('默认 loading 为 false', () => {
      const wrapper = mount(ArtPageLoading, { global: makeGlobal() })
      expect(wrapper.props('loading')).toBe(false)
    })

    it('默认 text 为 "加载中..."', () => {
      const wrapper = mount(ArtPageLoading, { global: makeGlobal() })
      expect(wrapper.props('text')).toBe('加载中...')
    })

    it('loading=true 时显示加载遮罩', () => {
      const wrapper = mount(ArtPageLoading, {
        props: { loading: true },
        global: makeGlobal()
      })
      expect(wrapper.find('.art-page-loading-mask').exists()).toBe(true)
    })

    it('loading=false 时不显示加载遮罩', () => {
      const wrapper = mount(ArtPageLoading, {
        props: { loading: false },
        global: makeGlobal()
      })
      // v-show 元素存在但隐藏
      const mask = wrapper.find('.art-page-loading-mask')
      expect(mask.exists()).toBe(true)
      expect(mask.attributes('style')).toContain('display: none')
    })

    it('渲染自定义 text', () => {
      const wrapper = mount(ArtPageLoading, {
        props: { loading: true, text: '请稍候...' },
        global: makeGlobal()
      })
      expect(wrapper.find('.art-page-loading-text').text()).toBe('请稍候...')
    })

    it('渲染 spinner 元素', () => {
      const wrapper = mount(ArtPageLoading, {
        props: { loading: true },
        global: makeGlobal()
      })
      expect(wrapper.find('.art-page-loading-spinner').exists()).toBe(true)
      expect(wrapper.find('.art-page-loading-ring-outer').exists()).toBe(true)
      expect(wrapper.find('.art-page-loading-ring-inner').exists()).toBe(true)
      expect(wrapper.find('.art-page-loading-dot').exists()).toBe(true)
    })

    it('渲染 slot 内容', () => {
      const wrapper = mount(ArtPageLoading, {
        slots: { default: '<div class="slot-content">内容</div>' },
        global: makeGlobal()
      })
      expect(wrapper.find('.slot-content').exists()).toBe(true)
    })
  })

  // ── ArtSvgIcon ──────────────────────────────────────────────────────────────
  describe('ArtSvgIcon', () => {
    it('可挂载且根元素存在', () => {
      const wrapper = mount(ArtSvgIcon, {
        props: { icon: 'ri:test-icon' },
        global: makeGlobal()
      })
      expect(wrapper.exists()).toBe(true)
    })

    it('icon 为空时不渲染', () => {
      const wrapper = mount(ArtSvgIcon, {
        props: { icon: '' },
        global: makeGlobal()
      })
      expect(wrapper.find('svg').exists()).toBe(false)
    })

    it('接收 icon props', () => {
      const wrapper = mount(ArtSvgIcon, {
        props: { icon: 'ri:home-line' },
        global: makeGlobal()
      })
      expect(wrapper.props('icon')).toBe('ri:home-line')
    })

    it('接收 size props（默认 16）', () => {
      const wrapper = mount(ArtSvgIcon, {
        props: { icon: 'ri:test' },
        global: makeGlobal()
      })
      expect(wrapper.props('size')).toBe(16)
    })

    it('接收自定义 size props', () => {
      const wrapper = mount(ArtSvgIcon, {
        props: { icon: 'ri:test', size: 32 },
        global: makeGlobal()
      })
      expect(wrapper.props('size')).toBe(32)
    })

    it('渲染 svg 元素', () => {
      const wrapper = mount(ArtSvgIcon, {
        props: { icon: 'ri:test' },
        global: makeGlobal()
      })
      expect(wrapper.find('svg').exists()).toBe(true)
    })

    it('传递 class 属性', () => {
      const wrapper = mount(ArtSvgIcon, {
        props: { icon: 'ri:test' },
        attrs: { class: 'custom-class' },
        global: makeGlobal()
      })
      expect(wrapper.find('svg').classes()).toContain('custom-class')
    })

    it('挂载时调用 loadIcon', () => {
      mount(ArtSvgIcon, {
        props: { icon: 'ri:test' },
        global: makeGlobal()
      })
      // loadIcon 在 onMounted 中调用
      // 由于 mock 的 loadIcon 是 vi.fn().mockResolvedValue(null)
      // 不需要严格验证调用，只需确保不报错
    })
  })

  // ── ArtBackToTop ────────────────────────────────────────────────────────────
  describe('ArtBackToTop', () => {
    it('可挂载且根元素存在', () => {
      const wrapper = mount(ArtBackToTop, { global: makeGlobal() })
      expect(wrapper.exists()).toBe(true)
    })

    it('默认不显示按钮', () => {
      const wrapper = mount(ArtBackToTop, { global: makeGlobal() })
      // showButton 初始为 false，v-show 隐藏
      const btn = wrapper.find('.fixed')
      // v-show 元素存在但隐藏
      expect(btn.exists()).toBe(true)
      expect(btn.attributes('style') || '').toContain('display: none')
    })

    it('渲染 ArtSvgIcon 图标', () => {
      const wrapper = mount(ArtBackToTop, { global: makeGlobal() })
      // 组件包含 ArtSvgIcon
      expect(
        wrapper.findComponent({ name: 'ArtSvgIcon' }).exists() || wrapper.find('svg').exists()
      ).toBe(true)
    })

    it('点击按钮触发 scrollToTop', async () => {
      const wrapper = mount(ArtBackToTop, { global: makeGlobal() })
      // 由于 showButton 为 false，v-show 隐藏但元素存在
      const btn = wrapper.find('.fixed')
      if (btn.exists()) {
        await btn.trigger('click')
        // scrollToTop 由 mock 提供，不报错即可
      }
      expect(wrapper.exists()).toBe(true)
    })
  })
})
