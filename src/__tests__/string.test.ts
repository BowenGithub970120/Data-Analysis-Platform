import { describe, it, expect } from 'vitest'
import { toCamelCase, toSnakeCase, keysToCamelCaseDeep, keysToSnakeCaseDeep } from '@/utils/string'

describe('utils/string', () => {
  describe('toCamelCase', () => {
    it('should convert snake_case to camelCase', () => {
      expect(toCamelCase('hello_world')).toBe('helloWorld')
      expect(toCamelCase('foo_bar_baz')).toBe('fooBarBaz')
      expect(toCamelCase('user_id')).toBe('userId')
    })

    it('should handle single word', () => {
      expect(toCamelCase('hello')).toBe('hello')
    })

    it('should handle numbers', () => {
      expect(toCamelCase('item_2_name')).toBe('item2Name')
    })

    it('should handle empty string', () => {
      expect(toCamelCase('')).toBe('')
    })

    it('should handle already camelCase string', () => {
      // No underscores, so no transformation
      expect(toCamelCase('alreadyCamel')).toBe('alreadyCamel')
    })
  })

  describe('toSnakeCase', () => {
    it('should convert camelCase to snake_case', () => {
      expect(toSnakeCase('helloWorld')).toBe('hello_world')
      expect(toSnakeCase('fooBarBaz')).toBe('foo_bar_baz')
      expect(toSnakeCase('userId')).toBe('user_id')
    })

    it('should handle single word', () => {
      expect(toSnakeCase('hello')).toBe('hello')
    })

    it('should handle consecutive caps', () => {
      // toSnakeCase treats each capital as word boundary: X-M-L-Http-Request → x_m_l_http_request
      expect(toSnakeCase('XMLHttpRequest')).toBe('x_m_l_http_request')
    })

    it('should handle empty string', () => {
      expect(toSnakeCase('')).toBe('')
    })

    it('should handle already snake_case string', () => {
      expect(toSnakeCase('already_snake')).toBe('already_snake')
    })
  })

  describe('keysToCamelCaseDeep', () => {
    it('should convert object keys to camelCase', () => {
      const input = { first_name: 'John', last_name: 'Doe' }
      const result = keysToCamelCaseDeep(input)
      expect(result).toEqual({ firstName: 'John', lastName: 'Doe' })
    })

    it('should convert nested object keys', () => {
      const input = { user_info: { first_name: 'John', address_list: [{ street_name: 'Main' }] } }
      const result = keysToCamelCaseDeep(input)
      expect(result).toEqual({
        userInfo: { firstName: 'John', addressList: [{ streetName: 'Main' }] }
      })
    })

    it('should convert array of objects', () => {
      const input = [{ item_id: 1, item_name: 'Test' }]
      const result = keysToCamelCaseDeep(input)
      expect(result).toEqual([{ itemId: 1, itemName: 'Test' }])
    })

    it('should handle primitive values', () => {
      expect(keysToCamelCaseDeep('string')).toBe('string')
      expect(keysToCamelCaseDeep(123)).toBe(123)
      expect(keysToCamelCaseDeep(null)).toBeNull()
      expect(keysToCamelCaseDeep(undefined)).toBeUndefined()
    })

    it('should handle empty objects and arrays', () => {
      expect(keysToCamelCaseDeep({})).toEqual({})
      expect(keysToCamelCaseDeep([])).toEqual([])
    })

    it('should handle mixed nested structures', () => {
      const input = {
        user_id: 1,
        profiles: [
          { profile_id: 'a', settings: { theme_name: 'dark' } },
          { profile_id: 'b', settings: { theme_name: 'light' } }
        ]
      }
      const result = keysToCamelCaseDeep(input)
      expect(result).toEqual({
        userId: 1,
        profiles: [
          { profileId: 'a', settings: { themeName: 'dark' } },
          { profileId: 'b', settings: { themeName: 'light' } }
        ]
      })
    })
  })

  describe('keysToSnakeCaseDeep', () => {
    it('should convert object keys to snake_case', () => {
      const input = { firstName: 'John', lastName: 'Doe' }
      const result = keysToSnakeCaseDeep(input)
      expect(result).toEqual({ first_name: 'John', last_name: 'Doe' })
    })

    it('should convert nested object keys', () => {
      const input = { userInfo: { firstName: 'John', addressList: [{ streetName: 'Main' }] } }
      const result = keysToSnakeCaseDeep(input)
      expect(result).toEqual({
        user_info: { first_name: 'John', address_list: [{ street_name: 'Main' }] }
      })
    })

    it('should convert array of objects', () => {
      const input = [{ itemId: 1, itemName: 'Test' }]
      const result = keysToSnakeCaseDeep(input)
      expect(result).toEqual([{ item_id: 1, item_name: 'Test' }])
    })

    it('should handle primitive values', () => {
      expect(keysToSnakeCaseDeep('string')).toBe('string')
      expect(keysToSnakeCaseDeep(123)).toBe(123)
      expect(keysToSnakeCaseDeep(null)).toBeNull()
      expect(keysToSnakeCaseDeep(undefined)).toBeUndefined()
    })

    it('should handle consecutive caps', () => {
      const input = { XMLHttpRequest: true, userId: 1 }
      const result = keysToSnakeCaseDeep(input)
      expect(result).toEqual({ x_m_l_http_request: true, user_id: 1 })
    })
  })
})
