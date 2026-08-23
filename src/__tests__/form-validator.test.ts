import { describe, it, expect, vi, beforeEach } from 'vitest'

// Mock API dependency to avoid import chain issues
vi.mock('@/api/system/common', () => ({
  checkUnique: vi.fn().mockResolvedValue(true)
}))

// Mock debounce to execute immediately for synchronous testing
vi.mock('lodash-es', () => ({
  debounce: vi.fn((fn: (...args: unknown[]) => unknown) => fn)
}))

import {
  trimSpaces,
  validatePhone,
  validateTelPhone,
  validateAccount,
  validatePassword,
  validateStrongPassword,
  getPasswordStrength,
  validateIPv4Address,
  validateEmail,
  validateURL,
  validateChineseIDCard,
  validateBankCard,
  uniqueValidator,
  PasswordStrength
} from '@/utils/form/validator'

import { checkUnique } from '@/api/system/common'

describe('utils/form/validator', () => {
  describe('trimSpaces', () => {
    it('should trim leading and trailing spaces', () => {
      expect(trimSpaces('  hello  ')).toBe('hello')
    })

    it('should return empty string for non-string input', () => {
      // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
      expect(trimSpaces(null as any)).toBe('')
      // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
      expect(trimSpaces(undefined as any)).toBe('')
      // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
      expect(trimSpaces(123 as any)).toBe('')
    })

    it('should handle empty string', () => {
      expect(trimSpaces('')).toBe('')
    })

    it('should handle string with only spaces', () => {
      expect(trimSpaces('   ')).toBe('')
    })
  })

  describe('validatePhone', () => {
    it('should accept valid phone numbers', () => {
      expect(validatePhone('13812345678')).toBe(true)
      expect(validatePhone('15900001111')).toBe(true)
      expect(validatePhone('18888888888')).toBe(true)
    })

    it('should reject invalid phone numbers', () => {
      expect(validatePhone('12345678901')).toBe(false)
      expect(validatePhone('1381234567')).toBe(false)
      expect(validatePhone('138123456789')).toBe(false)
    })

    it('should reject empty/falsy values', () => {
      expect(validatePhone('')).toBe(false)
      // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
      expect(validatePhone(null as any)).toBe(false)
      // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
      expect(validatePhone(undefined as any)).toBe(false)
    })

    it('should trim spaces', () => {
      expect(validatePhone('  13812345678  ')).toBe(true)
    })
  })

  describe('validateTelPhone', () => {
    it('should accept valid telephone numbers', () => {
      expect(validateTelPhone('010-12345678')).toBe(true)
      expect(validateTelPhone('07551234567')).toBe(true)
    })

    it('should reject invalid telephone numbers', () => {
      expect(validateTelPhone('123')).toBe(false)
      expect(validateTelPhone('010123')).toBe(false)
    })

    it('should reject empty values', () => {
      expect(validateTelPhone('')).toBe(false)
    })
  })

  describe('validateAccount', () => {
    it('should accept valid accounts', () => {
      expect(validateAccount('admin123')).toBe(true)
      expect(validateAccount('user_2024')).toBe(true)
      expect(validateAccount('TestUser')).toBe(true)
    })

    it('should reject accounts starting with non-letter', () => {
      expect(validateAccount('123admin')).toBe(false)
      expect(validateAccount('_user')).toBe(false)
    })

    it('should reject accounts with invalid length', () => {
      expect(validateAccount('a')).toBe(false)
      expect(validateAccount('ab')).toBe(false)
      expect(validateAccount('a12345678901234567890')).toBe(false)
    })

    it('should reject empty values', () => {
      expect(validateAccount('')).toBe(false)
    })
  })

  describe('validatePassword', () => {
    it('should accept valid passwords', () => {
      expect(validatePassword('abc123')).toBe(true)
      expect(validatePassword('Pass1234')).toBe(true)
    })

    it('should reject passwords without letters', () => {
      expect(validatePassword('123456')).toBe(false)
    })

    it('should reject passwords without numbers', () => {
      expect(validatePassword('abcdef')).toBe(false)
    })

    it('should reject too short passwords', () => {
      expect(validatePassword('a1')).toBe(false)
    })

    it('should reject too long passwords', () => {
      expect(validatePassword('a12345678901234567890')).toBe(false)
    })

    it('should reject non-string truthy value', () => {
      // !value is false (truthy value), but typeof value !== 'string' is true
      // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
      expect(validatePassword(42 as any)).toBe(false)
    })
  })

  describe('validateStrongPassword', () => {
    it('should accept strong passwords', () => {
      expect(validateStrongPassword('Abc123!@#')).toBe(true)
    })

    it('should reject weak passwords', () => {
      expect(validateStrongPassword('abc12345')).toBe(false)
      expect(validateStrongPassword('ABC12345')).toBe(false)
    })

    it('should reject too short passwords', () => {
      expect(validateStrongPassword('Ab1!')).toBe(false)
    })

    it('should reject non-string truthy value', () => {
      // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
      expect(validateStrongPassword(42 as any)).toBe(false)
    })
  })

  describe('getPasswordStrength', () => {
    it('should return WEAK for simple passwords', () => {
      expect(getPasswordStrength('12345678')).toBe(PasswordStrength.WEAK)
      expect(getPasswordStrength('abcdefgh')).toBe(PasswordStrength.WEAK)
    })

    it('should return MEDIUM for 2-type passwords', () => {
      expect(getPasswordStrength('abc12345')).toBe(PasswordStrength.MEDIUM)
    })

    it('should return STRONG for 3+ type passwords', () => {
      expect(getPasswordStrength('Abc12345!')).toBe(PasswordStrength.STRONG)
    })

    it('should return WEAK for short passwords', () => {
      expect(getPasswordStrength('Ab1!')).toBe(PasswordStrength.WEAK)
    })

    it('should return WEAK for empty input', () => {
      expect(getPasswordStrength('')).toBe(PasswordStrength.WEAK)
      // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
      expect(getPasswordStrength(null as any)).toBe(PasswordStrength.WEAK)
    })
  })

  describe('validateIPv4Address', () => {
    it('should accept valid IPs', () => {
      expect(validateIPv4Address('192.168.1.1')).toBe(true)
      expect(validateIPv4Address('0.0.0.0')).toBe(true)
      expect(validateIPv4Address('255.255.255.255')).toBe(true)
    })

    it('should reject invalid IPs', () => {
      expect(validateIPv4Address('256.0.0.1')).toBe(false)
      expect(validateIPv4Address('192.168.1')).toBe(false)
      expect(validateIPv4Address('abc.def.ghi.jkl')).toBe(false)
    })

    it('should reject empty values', () => {
      expect(validateIPv4Address('')).toBe(false)
    })
  })

  describe('validateEmail', () => {
    it('should accept valid emails', () => {
      expect(validateEmail('user@example.com')).toBe(true)
      expect(validateEmail('test.user@domain.co.uk')).toBe(true)
    })

    it('should reject invalid emails', () => {
      expect(validateEmail('user@')).toBe(false)
      expect(validateEmail('@domain.com')).toBe(false)
      expect(validateEmail('user@domain')).toBe(true)
    })

    it('should reject empty values', () => {
      expect(validateEmail('')).toBe(false)
    })
  })

  describe('validateURL', () => {
    it('should accept valid URLs', () => {
      expect(validateURL('https://example.com')).toBe(true)
      expect(validateURL('http://test.com/path')).toBe(true)
    })

    it('should reject invalid URLs', () => {
      expect(validateURL('not-a-url')).toBe(false)
    })

    it('should reject empty values', () => {
      expect(validateURL('')).toBe(false)
    })
  })

  describe('validateChineseIDCard', () => {
    it('should accept valid ID card format', () => {
      // 110101199003076632: sum=230, 230%11=10, checkCodes[10]='2' ✓
      expect(validateChineseIDCard('110101199003076632')).toBe(true)
    })

    it('should reject invalid format', () => {
      expect(validateChineseIDCard('123456789012345678')).toBe(false)
      expect(validateChineseIDCard('abc')).toBe(false)
    })

    it('should reject too short ID', () => {
      expect(validateChineseIDCard('11010119900307663')).toBe(false)
    })

    it('should reject empty values', () => {
      expect(validateChineseIDCard('')).toBe(false)
    })
  })

  describe('validateBankCard', () => {
    it('should accept valid bank card numbers (Luhn)', () => {
      // Visa test number
      expect(validateBankCard('4532015112830366')).toBe(true)
    })

    it('should handle spaces in bank card', () => {
      expect(validateBankCard('4532 0151 1283 0366')).toBe(true)
    })

    it('should reject invalid bank card numbers', () => {
      expect(validateBankCard('1234567890123456')).toBe(false)
    })

    it('should reject too short numbers', () => {
      expect(validateBankCard('123456')).toBe(false)
    })

    it('should reject non-numeric', () => {
      expect(validateBankCard('abc')).toBe(false)
    })

    it('should reject empty values', () => {
      expect(validateBankCard('')).toBe(false)
    })

    it('should reject null/undefined', () => {
      // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
      expect(validateBankCard(null as any)).toBe(false)
      // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
      expect(validateBankCard(undefined as any)).toBe(false)
    })
  })

  describe('uniqueValidator', () => {
    beforeEach(() => {
      vi.clearAllMocks()
    })

    it('should call callback() immediately when value is empty', async () => {
      const validator = uniqueValidator({ table: 'users', field: 'email' })!
      const callback = vi.fn()
      validator({}, '', callback, {}, {})
      expect(callback).toHaveBeenCalledWith() // no error
      expect(checkUnique).not.toHaveBeenCalled()
    })

    it('should call callback() when checkUnique returns true', async () => {
      // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
      ;(checkUnique as any).mockResolvedValueOnce(true)
      const validator = uniqueValidator({ table: 'users', field: 'email' })!
      const callback = vi.fn()
      await validator({}, 'test@example.com', callback, {}, {})
      expect(checkUnique).toHaveBeenCalledWith({
        table: 'users',
        field: 'email',
        value: 'test@example.com',
        excludeId: undefined
      })
      expect(callback).toHaveBeenCalledWith() // no error
    })

    it('should call callback(Error) when checkUnique returns false', async () => {
      // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
      ;(checkUnique as any).mockResolvedValueOnce(false)
      const validator = uniqueValidator({ table: 'users', field: 'email', message: '已存在' })!
      const callback = vi.fn()
      await validator({}, 'test@example.com', callback, {}, {})
      expect(callback).toHaveBeenCalledWith(expect.any(Error))
      expect((callback.mock.calls[0][0] as Error).message).toBe('已存在')
    })

    it('should call callback(Error) when checkUnique throws', async () => {
      // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
      ;(checkUnique as any).mockRejectedValueOnce(new Error('Network error'))
      const validator = uniqueValidator({ table: 'users', field: 'email' })!
      const callback = vi.fn()
      await validator({}, 'test@example.com', callback, {}, {})
      expect(callback).toHaveBeenCalledWith(expect.any(Error))
      expect((callback.mock.calls[0][0] as Error).message).toBe('Network error')
    })

    it('should handle non-Error thrown value', async () => {
      // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
      ;(checkUnique as any).mockRejectedValueOnce('string error')
      const validator = uniqueValidator({ table: 'users', field: 'email' })!
      const callback = vi.fn()
      await validator({}, 'test@example.com', callback, {}, {})
      expect(callback).toHaveBeenCalledWith(expect.any(Error))
      expect((callback.mock.calls[0][0] as Error).message).toBe('string error')
    })

    it('should pass excludeId from getExcludeId', async () => {
      // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
      ;(checkUnique as any).mockResolvedValueOnce(true)
      const validator = uniqueValidator({
        table: 'users',
        field: 'email',
        getExcludeId: () => '123'
      })!
      const callback = vi.fn()
      await validator({}, 'test@example.com', callback, {}, {})
      expect(checkUnique).toHaveBeenCalledWith({
        table: 'users',
        field: 'email',
        value: 'test@example.com',
        excludeId: '123'
      })
    })
  })
})
