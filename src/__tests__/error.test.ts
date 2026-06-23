import { describe, it, expect } from 'vitest'
import { getErrorMessage } from '@/utils/error'

describe('error', () => {
  describe('getErrorMessage', () => {
    it('should return message from Error instance', () => {
      const error = new Error('Test error message')
      expect(getErrorMessage(error)).toBe('Test error message')
    })

    it('should return string as-is', () => {
      expect(getErrorMessage('Simple string error')).toBe('Simple string error')
    })

    it('should stringify object', () => {
      const obj = { code: 400, message: 'Bad request' }
      expect(getErrorMessage(obj)).toBe(JSON.stringify(obj))
    })

    it('should return string representation of primitives', () => {
      expect(getErrorMessage(123)).toBe('123')
      expect(getErrorMessage(true)).toBe('true')
      expect(getErrorMessage(null)).toBe('null')
      // undefined returns undefined (JSON.stringify returns undefined, not string)
      expect(getErrorMessage(undefined)).toBeUndefined()
    })

    it('should handle circular reference in object', () => {
      const circular: Record<string, unknown> = { a: 1 }
      circular.self = circular
      expect(typeof getErrorMessage(circular)).toBe('string')
    })
  })
})
