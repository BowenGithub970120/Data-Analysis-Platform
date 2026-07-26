/**
 * utils/sys/mittBus.ts 测试
 *
 * 基于 mitt 的全局事件总线，测试事件订阅/发布/取消订阅
 */
import { describe, it, expect, vi, beforeEach } from 'vitest'
import mittBus from '@/utils/sys/mitt-bus'

describe('mittBus - 全局事件总线', () => {
  beforeEach(() => {
    // 每次测试前清空所有事件监听
    mittBus.all.clear()
  })

  describe('基础事件（无参数）', () => {
    it('openSetting：订阅后 emit 应触发回调', () => {
      const fn = vi.fn()
      mittBus.on('openSetting', fn)
      mittBus.emit('openSetting')
      expect(fn).toHaveBeenCalledOnce()
    })

    it('openSetting：emit 多次应触发多次回调', () => {
      const fn = vi.fn()
      mittBus.on('openSetting', fn)
      mittBus.emit('openSetting')
      mittBus.emit('openSetting')
      expect(fn).toHaveBeenCalledTimes(2)
    })

    it('openSetting：off 后 emit 不应触发回调', () => {
      const fn = vi.fn()
      mittBus.on('openSetting', fn)
      mittBus.off('openSetting', fn)
      mittBus.emit('openSetting')
      expect(fn).not.toHaveBeenCalled()
    })

    it('openSearchDialog：应正常触发', () => {
      const fn = vi.fn()
      mittBus.on('openSearchDialog', fn)
      mittBus.emit('openSearchDialog')
      expect(fn).toHaveBeenCalledOnce()
    })

    it('openChat：应正常触发', () => {
      const fn = vi.fn()
      mittBus.on('openChat', fn)
      mittBus.emit('openChat')
      expect(fn).toHaveBeenCalledOnce()
    })

    it('openLockScreen：应正常触发', () => {
      const fn = vi.fn()
      mittBus.on('openLockScreen', fn)
      mittBus.emit('openLockScreen')
      expect(fn).toHaveBeenCalledOnce()
    })
  })

  describe('带参数事件', () => {
    it('triggerFireworks：传递 string 参数应正确接收', () => {
      const fn = vi.fn()
      mittBus.on('triggerFireworks', fn)
      mittBus.emit('triggerFireworks', 'https://example.com/img.png')
      expect(fn).toHaveBeenCalledWith('https://example.com/img.png')
    })

    it('triggerFireworks：传递 undefined 参数应正确接收', () => {
      const fn = vi.fn()
      mittBus.on('triggerFireworks', fn)
      mittBus.emit('triggerFireworks', undefined)
      expect(fn).toHaveBeenCalledWith(undefined)
    })

    it('triggerFireworks：不传参数时应为 undefined', () => {
      const fn = vi.fn()
      mittBus.on('triggerFireworks', fn)
      mittBus.emit('triggerFireworks')
      expect(fn).toHaveBeenCalledWith(undefined)
    })
  })

  describe('多订阅者', () => {
    it('同一事件多个订阅者均应触发', () => {
      const fn1 = vi.fn()
      const fn2 = vi.fn()
      mittBus.on('openSetting', fn1)
      mittBus.on('openSetting', fn2)
      mittBus.emit('openSetting')
      expect(fn1).toHaveBeenCalledOnce()
      expect(fn2).toHaveBeenCalledOnce()
    })

    it('移除其中一个订阅者，另一个仍应触发', () => {
      const fn1 = vi.fn()
      const fn2 = vi.fn()
      mittBus.on('openSetting', fn1)
      mittBus.on('openSetting', fn2)
      mittBus.off('openSetting', fn1)
      mittBus.emit('openSetting')
      expect(fn1).not.toHaveBeenCalled()
      expect(fn2).toHaveBeenCalledOnce()
    })
  })
})
