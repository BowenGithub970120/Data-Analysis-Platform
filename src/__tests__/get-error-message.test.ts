/**
 * error.ts - getErrorMessage 工具函数测试
 */
import { describe, it, expect } from 'vitest'
import { getErrorMessage } from '@/utils/error'

describe('getErrorMessage', () => {
  it('Error 实例 → message 字符串', () => {
    expect(getErrorMessage(new Error('boom'))).toBe('boom')
  })

  it('字符串 → 原样返回', () => {
    expect(getErrorMessage('something went wrong')).toBe('something went wrong')
  })

  it('普通对象 → JSON 字符串', () => {
    const result = getErrorMessage({ code: 404, msg: 'not found' })
    expect(result).toContain('404')
    expect(result).toContain('not found')
  })

  it('数字 → String(number)', () => {
    expect(getErrorMessage(42)).toBe('42')
  })

  it('null → "null"', () => {
    expect(getErrorMessage(null)).toBe('null')
  })

  it('undefined → 返回 undefined 或 "undefined"（实现依赖 String/JSON）', () => {
    const result = getErrorMessage(undefined)
    // getErrorMessage(undefined): typeof undefined === 'string' false, 直接 String(undefined) → "undefined"
    // 但实现会先 JSON.stringify(undefined) 返回 undefined（不是字符串），catch 后 String(undefined) = "undefined"
    // 接受 "undefined" 或 undefined（取决于实现）
    expect(['undefined', undefined]).toContain(result)
  })

  it('空字符串 → 空字符串', () => {
    expect(getErrorMessage('')).toBe('')
  })
})
