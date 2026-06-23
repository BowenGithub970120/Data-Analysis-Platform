import { describe, it, expect } from 'vitest'
import { CONSTANTS_VERSION } from '@/utils/constants'

describe('utils/constants', () => {
  it('should export CONSTANTS_VERSION', () => {
    expect(CONSTANTS_VERSION).toBeDefined()
    expect(CONSTANTS_VERSION).toBe('1.0.0')
  })

  it('should be a string', () => {
    expect(typeof CONSTANTS_VERSION).toBe('string')
  })
})
