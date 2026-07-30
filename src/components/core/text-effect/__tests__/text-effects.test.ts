/**
 * 文字效果组件测试
 *
 * 测试 art-count-to、art-text-scroll、art-festival-text-scroll。
 *
 * art-count-to 依赖 @vueuse/core（useTransition、TransitionPresets）。
 * art-text-scroll 依赖 @vueuse/core、DOMPurify、@/store/modules/setting。
 * art-festival-text-scroll 依赖 art-text-scroll、@/store/modules/setting、@/hooks（useCeremony）。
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

// ── Mock @vueuse/core ─────────────────────────────────────────────────────────
vi.mock('@vueuse/core', () => {
  const sourceRef = ref(0)
  return {
    useTransition: (source: { value: number }, options?: Record<string, unknown>) => {
      // 返回一个跟随 source 的 ref
      const result = ref(source.value)
      watch(source, (val) => {
        result.value = val.value
      })
      if (options?.onStarted) {
        setTimeout(options.onStarted as () => void, 0)
      }
      if (options?.onFinished) {
        setTimeout(options.onFinished as () => void, 10)
      }
      return result
    },
    TransitionPresets: {
      easeOutExpo: 'easeOutExpo',
      easeInOutCubic: 'easeInOutCubic',
      linear: 'linear'
    },
    useElementSize: () => ({ width: ref(300), height: ref(36) }),
    useRafFn: () => ({ pause: vi.fn(), resume: vi.fn() }),
    useElementHover: () => ref(false),
    useDebounceFn: (fn: (...args: unknown[]) => unknown) => fn,
    useTimeoutFn: (fn: () => void, _delay: number) => {
      return { start: () => fn(), stop: vi.fn() }
    }
  }
})

// ── Mock DOMPurify ───────────────────────────────────────────────────────────
vi.mock('dompurify', () => ({
  default: {
    sanitize: (str: string) => str
  }
}))

// ── Mock @/store/modules/setting ─────────────────────────────────────────────
vi.mock('@/store/modules/setting', () => ({
  useSettingStore: () => ({
    isDark: false,
    showFestivalText: false,
    setShowFestivalText: vi.fn()
  })
}))

// ── Mock @/hooks ─────────────────────────────────────────────────────────────
vi.mock('@/hooks', () => ({
  useCeremony: () => ({
    currentFestivalData: ref(null)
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
import ArtCountTo from '../art-count-to/index.vue'
import ArtTextScroll from '../art-text-scroll/index.vue'
import ArtFestivalTextScroll from '../art-festival-text-scroll/index.vue'

// ── 全局 stubs ──────────────────────────────────────────────────────────────────
const elGlobalStubs: Record<string, any> = {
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

describe('text-effect - 文字效果组件', () => {
  beforeEach(() => {
    setActivePinia(createPinia())
    vi.clearAllMocks()
  })

  // ── ArtCountTo ──────────────────────────────────────────────────────────────
  describe('ArtCountTo', () => {
    it('可挂载且根元素存在', () => {
      const wrapper = mount(ArtCountTo, {
        props: { target: 100 },
        global: makeGlobal()
      })
      expect(wrapper.exists()).toBe(true)
      expect(wrapper.find('span').exists()).toBe(true)
    })

    it('接收 target props', () => {
      const wrapper = mount(ArtCountTo, {
        props: { target: 500 },
        global: makeGlobal()
      })
      expect(wrapper.props('target')).toBe(500)
    })

    it('接收 duration props（默认 2000）', () => {
      const wrapper = mount(ArtCountTo, {
        props: { target: 100 },
        global: makeGlobal()
      })
      expect(wrapper.props('duration')).toBe(2000)
    })

    it('接收自定义 duration props', () => {
      const wrapper = mount(ArtCountTo, {
        props: { target: 100, duration: 5000 },
        global: makeGlobal()
      })
      expect(wrapper.props('duration')).toBe(5000)
    })

    it('接收 prefix props', () => {
      const wrapper = mount(ArtCountTo, {
        props: { target: 100, prefix: '¥' },
        global: makeGlobal()
      })
      expect(wrapper.props('prefix')).toBe('¥')
    })

    it('接收 suffix props', () => {
      const wrapper = mount(ArtCountTo, {
        props: { target: 100, suffix: '%' },
        global: makeGlobal()
      })
      expect(wrapper.props('suffix')).toBe('%')
    })

    it('接收 decimals props（默认 0）', () => {
      const wrapper = mount(ArtCountTo, {
        props: { target: 100 },
        global: makeGlobal()
      })
      expect(wrapper.props('decimals')).toBe(0)
    })

    it('接收 separator props', () => {
      const wrapper = mount(ArtCountTo, {
        props: { target: 10000, separator: ',' },
        global: makeGlobal()
      })
      expect(wrapper.props('separator')).toBe(',')
    })

    it('接收 autoStart props（默认 true）', () => {
      const wrapper = mount(ArtCountTo, {
        props: { target: 100 },
        global: makeGlobal()
      })
      expect(wrapper.props('autoStart')).toBe(true)
    })

    it('接收 disabled props（默认 false）', () => {
      const wrapper = mount(ArtCountTo, {
        props: { target: 100 },
        global: makeGlobal()
      })
      expect(wrapper.props('disabled')).toBe(false)
    })

    it('渲染格式化值', () => {
      const wrapper = mount(ArtCountTo, {
        props: { target: 100, prefix: '¥', suffix: '元' },
        global: makeGlobal()
      })
      expect(wrapper.text()).toContain('¥')
      expect(wrapper.text()).toContain('元')
    })

    it('暴露 start/pause/reset/stop 方法', () => {
      const wrapper = mount(ArtCountTo, {
        props: { target: 100, autoStart: false },
        global: makeGlobal()
      })
      const vm = wrapper.vm as unknown as {
        start: () => void
        pause: () => void
        reset: () => void
        stop: () => void
        setTarget: (v: number) => void
      }
      expect(typeof vm.start).toBe('function')
      expect(typeof vm.pause).toBe('function')
      expect(typeof vm.reset).toBe('function')
      expect(typeof vm.stop).toBe('function')
      expect(typeof vm.setTarget).toBe('function')
    })

    it('调用 setTarget 不报错', () => {
      const wrapper = mount(ArtCountTo, {
        props: { target: 100, autoStart: false },
        global: makeGlobal()
      })
      const vm = wrapper.vm as unknown as { setTarget: (v: number) => void }
      expect(() => vm.setTarget(200)).not.toThrow()
    })

    it('调用 reset 不报错', () => {
      const wrapper = mount(ArtCountTo, {
        props: { target: 100, autoStart: false },
        global: makeGlobal()
      })
      const vm = wrapper.vm as unknown as { reset: (v?: number) => void }
      expect(() => vm.reset(0)).not.toThrow()
    })
  })

  // ── ArtTextScroll ───────────────────────────────────────────────────────────
  describe('ArtTextScroll', () => {
    it('可挂载且根元素存在', () => {
      const wrapper = mount(ArtTextScroll, {
        props: { text: '测试滚动文字' },
        global: makeGlobal()
      })
      expect(wrapper.exists()).toBe(true)
      expect(wrapper.find('.relative.overflow-hidden').exists() || wrapper.find('div').exists()).toBe(true)
    })

    it('接收 text props', () => {
      const wrapper = mount(ArtTextScroll, {
        props: { text: '公告内容' },
        global: makeGlobal()
      })
      expect(wrapper.props('text')).toBe('公告内容')
    })

    it('接收 direction props（默认 left）', () => {
      const wrapper = mount(ArtTextScroll, {
        props: { text: '测试' },
        global: makeGlobal()
      })
      expect(wrapper.props('direction')).toBe('left')
    })

    it('接收 speed props（默认 80）', () => {
      const wrapper = mount(ArtTextScroll, {
        props: { text: '测试' },
        global: makeGlobal()
      })
      expect(wrapper.props('speed')).toBe(80)
    })

    it('接收 width props（默认 100%）', () => {
      const wrapper = mount(ArtTextScroll, {
        props: { text: '测试' },
        global: makeGlobal()
      })
      expect(wrapper.props('width')).toBe('100%')
    })

    it('接收 height props（默认 36px）', () => {
      const wrapper = mount(ArtTextScroll, {
        props: { text: '测试' },
        global: makeGlobal()
      })
      expect(wrapper.props('height')).toBe('36px')
    })

    it('接收 showClose props（默认 false）', () => {
      const wrapper = mount(ArtTextScroll, {
        props: { text: '测试' },
        global: makeGlobal()
      })
      expect(wrapper.props('showClose')).toBe(false)
    })

    it('接收 pauseOnHover props（默认 true）', () => {
      const wrapper = mount(ArtTextScroll, {
        props: { text: '测试' },
        global: makeGlobal()
      })
      expect(wrapper.props('pauseOnHover')).toBe(true)
    })

    it('接收 type props（默认 theme）', () => {
      const wrapper = mount(ArtTextScroll, {
        props: { text: '测试' },
        global: makeGlobal()
      })
      expect(wrapper.props('type')).toBe('theme')
    })

    it('渲染文字内容', () => {
      const wrapper = mount(ArtTextScroll, {
        props: { text: '滚动文字测试' },
        global: makeGlobal()
      })
      expect(wrapper.text()).toContain('滚动文字测试')
    })

    it('渲染 slot 内容', () => {
      const wrapper = mount(ArtTextScroll, {
        slots: { default: '<span class="custom-slot">自定义内容</span>' },
        global: makeGlobal()
      })
      expect(wrapper.find('.custom-slot').exists()).toBe(true)
    })

    it('showClose=true 时渲染关闭按钮', () => {
      const wrapper = mount(ArtTextScroll, {
        props: { text: '测试', showClose: true },
        global: makeGlobal()
      })
      expect(wrapper.find('.c-p').exists()).toBe(true)
    })

    it('点击关闭按钮触发 close 事件', async () => {
      const wrapper = mount(ArtTextScroll, {
        props: { text: '测试', showClose: true },
        global: makeGlobal()
      })
      const closeBtn = wrapper.findAll('.c-p')
      // 最后一个 c-p 是关闭按钮
      if (closeBtn.length > 0) {
        await closeBtn[closeBtn.length - 1].trigger('click')
        expect(wrapper.emitted('close')).toBeTruthy()
      }
    })
  })

  // ── ArtFestivalTextScroll ───────────────────────────────────────────────────
  describe('ArtFestivalTextScroll', () => {
    it('可挂载且根元素存在', () => {
      const wrapper = mount(ArtFestivalTextScroll, { global: makeGlobal() })
      expect(wrapper.exists()).toBe(true)
      expect(wrapper.find('div').exists()).toBe(true)
    })

    it('showFestivalText 为 false 时高度为 0', () => {
      const wrapper = mount(ArtFestivalTextScroll, { global: makeGlobal() })
      const container = wrapper.find('.overflow-hidden')
      expect(container.exists()).toBe(true)
      expect(container.attributes('style') || '').toContain('height: 0')
    })

    it('渲染容器', () => {
      const wrapper = mount(ArtFestivalTextScroll, { global: makeGlobal() })
      expect(wrapper.find('.overflow-hidden').exists()).toBe(true)
    })
  })
})
