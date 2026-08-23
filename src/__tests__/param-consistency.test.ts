import { describe, it, expect } from 'vitest'
import {
  normalizeParamKey,
  getMappedParamKeyByLabel,
  autoGenerateParamKey,
  normalizeStrategyParamField,
  normalizeStrategyParamFields
} from '@/strategies/param-consistency'

describe('normalizeParamKey', () => {
  it('should strip non-alphanumeric characters', () => {
    expect(normalizeParamKey('ATR 周期')).toBe('atr')
    expect(normalizeParamKey('Hello World!')).toBe('hello_world')
    expect(normalizeParamKey('price@#$%')).toBe('price')
  })

  it('should preserve hyphens but replace them with underscores', () => {
    expect(normalizeParamKey('test--spaces')).toBe('test_spaces')
  })

  it('should strip Chinese characters (kept but then removed by strip step)', () => {
    expect(normalizeParamKey('快线周期')).toBe('')
    expect(normalizeParamKey('中文参数')).toBe('')
  })

  it('should handle empty string', () => {
    expect(normalizeParamKey('')).toBe('')
  })

  it('should trim underscores from both ends', () => {
    expect(normalizeParamKey('___test___')).toBe('test')
    expect(normalizeParamKey('___')).toBe('')
  })

  it('should handle tabs and newlines', () => {
    expect(normalizeParamKey('\tTab\t')).toBe('tab')
  })
})

describe('getMappedParamKeyByLabel', () => {
  it('should return mapped key for known label', () => {
    expect(getMappedParamKeyByLabel('ATR 周期')).toBe('atr_period')
    expect(getMappedParamKeyByLabel('快线周期')).toBe('fast_period')
    expect(getMappedParamKeyByLabel('RSI周期')).toBe('rsi_period')
  })

  it('should return empty string for unknown label', () => {
    expect(getMappedParamKeyByLabel('Nonexistent Label')).toBe('')
  })

  it('should handle trimmed whitespace in label', () => {
    expect(getMappedParamKeyByLabel('  ATR 周期  ')).toBe('atr_period')
  })
})

describe('autoGenerateParamKey', () => {
  it('should return mapped key when label is in map', () => {
    // 'ATR 周期' strips Chinese, leaving 'atr' → but map lookup happens first
    expect(autoGenerateParamKey('ATR 周期')).toBe('atr_period')
    expect(autoGenerateParamKey('快线周期')).toBe('fast_period')
  })

  it('should return normalized key when no mapped key exists', () => {
    expect(autoGenerateParamKey('Custom Label')).toBe('custom_label')
  })

  it('should return empty string for empty label without fallback', () => {
    expect(autoGenerateParamKey('')).toBe('')
  })

  it('should use fallback index when label generates empty key', () => {
    expect(autoGenerateParamKey('', 3)).toBe('field_4')
    expect(autoGenerateParamKey('___', 0)).toBe('field_1')
  })

  it('should not use fallback when label is valid', () => {
    expect(autoGenerateParamKey('Valid', 5)).toBe('valid')
  })
})

describe('normalizeStrategyParamField', () => {
  it('should preserve existing key and trim label', () => {
    const result = normalizeStrategyParamField({ key: 'my_key', label: ' My Label ' })
    expect(result).toEqual({ key: 'my_key', label: 'My Label' })
  })

  it('should auto-generate key when key is empty', () => {
    const result = normalizeStrategyParamField({ key: '', label: 'Custom Param' })
    expect(result).toEqual({ key: 'custom_param', label: 'Custom Param' })
  })

  it('should use mapped key when label has mapping', () => {
    const result = normalizeStrategyParamField({ key: '', label: 'ATR 周期' })
    expect(result).toEqual({ key: 'atr_period', label: 'ATR 周期' })
  })

  it('should use fallback index when key and label are empty', () => {
    const result = normalizeStrategyParamField({ key: '', label: '' }, 2)
    expect(result).toEqual({ key: 'field_3', label: '' })
  })

  it('should preserve extra properties', () => {
    // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
    const result = normalizeStrategyParamField({ key: 'x', label: 'Y', extra: 'keep' } as any)
    expect(result).toHaveProperty('extra', 'keep')
  })
})

describe('normalizeStrategyParamFields', () => {
  it('should normalize all params in array', () => {
    const params = [
      { key: '', label: 'A' },
      { key: 'x', label: ' Y ' }
    ]
    const result = normalizeStrategyParamFields(params)
    expect(result).toEqual([
      { key: 'a', label: 'A' },
      { key: 'x', label: 'Y' }
    ])
  })

  it('should handle empty array', () => {
    expect(normalizeStrategyParamFields([])).toEqual([])
  })

  it('should assign fallback indices for params with empty keys', () => {
    const params = [
      { key: '', label: '' },
      { key: '', label: '' }
    ]
    const result = normalizeStrategyParamFields(params)
    expect(result[0].key).toBe('field_1')
    expect(result[1].key).toBe('field_2')
  })
})
