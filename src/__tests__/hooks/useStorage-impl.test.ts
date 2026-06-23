/**
 * useStorage composable - 端到端功能测试
 *
 * 测试 @/composables/useStorage 的实际行为
 * 环境：vitest + jsdom（自动提供 localStorage/sessionStorage）
 */
import { describe, it, expect, beforeEach } from 'vitest'
import { useStorage } from '@/composables/useStorage'

beforeEach(() => {
  localStorage.clear()
  sessionStorage.clear()
})

describe('useStorage — 基础读写', () => {
  it('key 不存在时返回字符串 defaultValue', () => {
    const { value } = useStorage<string>('s1', 'hello')
    expect(value.value).toBe('hello')
  })

  it('key 不存在时返回数字 defaultValue', () => {
    const { value } = useStorage<number>('n1', 100)
    expect(value.value).toBe(100)
  })

  it('key 不存在时返回对象 defaultValue', () => {
    const { value } = useStorage<{ x: number }>('o1', { x: 5 })
    expect(value.value).toEqual({ x: 5 })
  })

  it('set 后 value.value 立即更新', () => {
    const { value, set } = useStorage<string>('rw1', 'old')
    set('new')
    expect(value.value).toBe('new')
  })

  it('set 后数据持久化到 localStorage', () => {
    const { set } = useStorage<number>('persist1', 0)
    set(77)
    const raw = localStorage.getItem('persist1')
    expect(raw).not.toBeNull()
    expect(JSON.parse(raw!)).toBe(77)
  })
})

describe('useStorage — 已有数据读取', () => {
  it('已有数据时正确反序列化字符串', () => {
    localStorage.setItem('existing-str', JSON.stringify('stored'))
    const { value } = useStorage<string>('existing-str', 'default')
    expect(value.value).toBe('stored')
  })

  it('已有数据时正确反序列化对象', () => {
    localStorage.setItem('existing-obj', JSON.stringify({ name: 'art', ver: 2 }))
    const { value } = useStorage<{ name: string; ver: number }>('existing-obj', {
      name: '',
      ver: 0
    })
    expect(value.value.name).toBe('art')
    expect(value.value.ver).toBe(2)
  })
})

describe('useStorage — remove', () => {
  it('remove 后 value 回到 defaultValue', () => {
    const { value, set, remove } = useStorage<string>('rm1', 'init')
    set('changed')
    remove()
    expect(value.value).toBe('init')
  })

  it('remove 后 localStorage 中无该 key', () => {
    const { set, remove } = useStorage<string>('rm2', 'x')
    set('y')
    remove()
    expect(localStorage.getItem('rm2')).toBeNull()
  })
})

describe('useStorage — 错误容错', () => {
  it('JSON 损坏时回退到 defaultValue', () => {
    localStorage.setItem('bad-json', 'NOT_JSON')
    const { value } = useStorage<string>('bad-json', 'fallback')
    expect(value.value).toBe('fallback')
  })
})

describe('useStorage — key 隔离', () => {
  it('两个不同 key 互不干扰', () => {
    const a = useStorage<string>('iso-a', 'a')
    const b = useStorage<string>('iso-b', 'b')
    a.set('A')
    expect(b.value.value).toBe('b')
  })
})

describe('useStorage — sessionStorage 模式', () => {
  it('session:true 时写入 sessionStorage', () => {
    const { set } = useStorage<string>('sess1', '', { session: true })
    set('sess-val')
    expect(sessionStorage.getItem('sess1')).not.toBeNull()
    expect(localStorage.getItem('sess1')).toBeNull()
  })

  it('session:true 时读取 sessionStorage', () => {
    sessionStorage.setItem('sess2', JSON.stringify('from-session'))
    const { value } = useStorage<string>('sess2', 'def', { session: true })
    expect(value.value).toBe('from-session')
  })
})
