import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest'
/* eslint-disable vue/one-component-per-file -- 测试桩组件（同文件多桩，测试挂载用） */

import { defineComponent, ref, h, createApp, nextTick } from 'vue'
import { useScrollHint } from '@/composables/useScrollHint'

const observeMock = vi.fn()
const disconnectMock = vi.fn()
const takeRecordsMock = vi.fn()

class MockResizeObserver {
  observe = observeMock
  unobserve = vi.fn()
  disconnect = disconnectMock
  takeRecords = takeRecordsMock
}

class MockMutationObserver {
  observe = vi.fn()
  disconnect = disconnectMock
  takeRecords = takeRecordsMock
}

describe('composables/useScrollHint', () => {
  beforeEach(() => {
    vi.stubGlobal('ResizeObserver', MockResizeObserver)
    vi.stubGlobal('MutationObserver', MockMutationObserver)
  })

  afterEach(() => {
    vi.unstubAllGlobals()
    vi.clearAllMocks()
  })

  function createScrollElement(
    width: number,
    height: number,
    scrollWidth: number,
    scrollHeight: number
  ) {
    const el = document.createElement('div')
    let _scrollLeft = 0
    let _scrollTop = 0
    let _scrollWidth = scrollWidth
    let _scrollHeight = scrollHeight

    Object.defineProperty(el, 'clientWidth', {
      configurable: true,
      get: () => width
    })
    Object.defineProperty(el, 'clientHeight', {
      configurable: true,
      get: () => height
    })
    Object.defineProperty(el, 'scrollWidth', {
      configurable: true,
      get: () => _scrollWidth,
      set: (v) => {
        _scrollWidth = v
      }
    })
    Object.defineProperty(el, 'scrollHeight', {
      configurable: true,
      get: () => _scrollHeight,
      set: (v) => {
        _scrollHeight = v
      }
    })
    Object.defineProperty(el, 'scrollLeft', {
      configurable: true,
      get: () => _scrollLeft,
      set: (v) => {
        _scrollLeft = v
      }
    })
    Object.defineProperty(el, 'scrollTop', {
      configurable: true,
      get: () => _scrollTop,
      set: (v) => {
        _scrollTop = v
      }
    })

    return el
  }

  function mountWithScrollHint(
    width: number,
    height: number,
    scrollWidth: number,
    scrollHeight: number
  ) {
    const el = createScrollElement(width, height, scrollWidth, scrollHeight)
    document.body.appendChild(el)

    const containerRef = ref<HTMLElement>()
    const TestComponent = defineComponent({
      setup() {
        const result = useScrollHint(containerRef)
        return { result }
      },
      render() {
        return h('div', {
          // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
          ref: (node: any) => {
            if (node) containerRef.value = el
          }
        })
      }
    })

    const app = createApp(TestComponent)
    const host = document.createElement('div')
    app.mount(host)
    return { el, host, app }
  }

  it('detects horizontal scrollable container', async () => {
    const { el, app } = mountWithScrollHint(100, 100, 300, 100)
    await nextTick()

    expect(el.classList.contains('is-scrollable')).toBe(true)
    expect(el.classList.contains('is-scrolled-end')).toBe(false)
    app.unmount()
  })

  it('detects scrolled end horizontally', async () => {
    const { el, app } = mountWithScrollHint(100, 100, 300, 100)
    el.scrollLeft = 190
    el.dispatchEvent(new Event('scroll'))
    await nextTick()

    expect(el.classList.contains('is-scrolled-end')).toBe(true)
    app.unmount()
  })

  it('detects vertical scrollable container', async () => {
    const containerRef = ref<HTMLElement>()
    const el = createScrollElement(100, 100, 100, 300)
    document.body.appendChild(el)

    const TestComponent = defineComponent({
      setup() {
        const result = useScrollHint(containerRef, { direction: 'vertical' })
        return { result }
      },
      render() {
        return h('div', {
          // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
          ref: (node: any) => {
            if (node) containerRef.value = el
          }
        })
      }
    })

    const app = createApp(TestComponent)
    const host = document.createElement('div')
    app.mount(host)
    await nextTick()

    expect(el.classList.contains('is-scrollable')).toBe(true)
    app.unmount()
  })

  it('does nothing when container is undefined', async () => {
    const containerRef = ref<HTMLElement>()
    const TestComponent = defineComponent({
      setup() {
        const result = useScrollHint(containerRef)
        return { result }
      },
      render() {
        return h('div')
      }
    })

    const app = createApp(TestComponent)
    app.mount(document.createElement('div'))
    await nextTick()
    app.unmount()
  })
})
