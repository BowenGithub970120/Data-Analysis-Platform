import { describe, it, expect, vi } from 'vitest'
import {
  camelToSnake,
  convertKeysToSnake,
  buildSpecsFromMap,
  applyEqFilters,
  applyFilters,
  type Op,
  type FilterSpec
} from '@/utils/supabase-filters'

// 创建 mock Supabase query builder
function createMockQuery() {
  // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
  const spyMethods: Record<string, any> = {}
  // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
  const query: Record<string, any> = {}
  for (const op of [
    'eq',
    'neq',
    'gt',
    'gte',
    'lt',
    'lte',
    'like',
    'ilike',
    'is',
    'in',
    'contains',
    'containedBy',
    'overlaps',
    'textSearch'
  ]) {
    spyMethods[op] = vi.fn().mockReturnValue(query)
  }
  Object.assign(query, spyMethods)
  return { query, spyMethods }
}

describe('utils/supabase-filters', () => {
  describe('camelToSnake', () => {
    it('should convert camelCase to snake_case', () => {
      expect(camelToSnake('camelCase')).toBe('camel_case')
    })

    it('should handle single word', () => {
      expect(camelToSnake('word')).toBe('word')
    })

    it('should handle multiple capitals', () => {
      // regex matches each capital including leading X → _x_m_l_http_request
      expect(camelToSnake('XMLHttpRequest')).toBe('_x_m_l_http_request')
    })

    it('should handle already snake_case', () => {
      expect(camelToSnake('already_snake')).toBe('already_snake')
    })

    it('should handle empty string', () => {
      expect(camelToSnake('')).toBe('')
    })
  })

  describe('convertKeysToSnake', () => {
    it('should convert object keys to snake_case', () => {
      const input = { firstName: 'John', lastName: 'Doe' }
      const result = convertKeysToSnake(input)
      expect(result).toEqual({ first_name: 'John', last_name: 'Doe' })
    })

    it('should be shallow - only converts top-level keys', () => {
      const input = { userProfile: { dateOfBirth: '2000-01-01' } }
      const result = convertKeysToSnake(input)
      expect(result).toEqual({ user_profile: { dateOfBirth: '2000-01-01' } })
    })

    it('should handle empty object', () => {
      expect(convertKeysToSnake({})).toEqual({})
    })

    it('should handle null/undefined by returning empty object', () => {
      // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
      expect(convertKeysToSnake(null as any)).toEqual({})
      // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
      expect(convertKeysToSnake(undefined as any)).toEqual({})
    })
  })

  describe('buildSpecsFromMap', () => {
    it('should build FilterSpec[] from filters map', () => {
      const filters = { name: 'John', age: 30 }
      // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
      const specs = buildSpecsFromMap(filters as Record<string, any>)

      expect(specs).toHaveLength(2)
      expect(specs[0]).toHaveProperty('col')
      expect(specs[0]).toHaveProperty('op', 'eq')
      expect(specs[0]).toHaveProperty('val')
    })

    it('should use custom ops when provided', () => {
      const filters = { name: 'John', age: 30 }
      const ops: Record<string, Op> = { name: 'like', age: 'gt' }
      // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
      const specs = buildSpecsFromMap(filters as Record<string, any>, ops)

      const nameSpec = specs.find((s) => s.col === 'name')
      const ageSpec = specs.find((s) => s.col === 'age')
      expect(nameSpec?.op).toBe('like')
      expect(ageSpec?.op).toBe('gt')
    })

    it('should convert camelCase keys by default', () => {
      const filters = { firstName: 'John' }
      // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
      const specs = buildSpecsFromMap(filters as Record<string, any>)
      expect(specs[0].col).toBe('first_name')
    })

    it('should skip camelToSnake when false', () => {
      const filters = { first_name: 'John' }
      // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
      const specs = buildSpecsFromMap(filters as Record<string, any>, undefined, false)
      expect(specs[0].col).toBe('first_name')
    })

    it('should handle empty filters', () => {
      const specs = buildSpecsFromMap({})
      expect(specs).toEqual([])
    })
  })

  describe('applyEqFilters', () => {
    it('should apply eq for each non-empty filter value', () => {
      const { query, spyMethods } = createMockQuery()
      applyEqFilters(query, { name: 'John', age: 30 })
      expect(spyMethods.eq).toHaveBeenCalledTimes(2)
      expect(spyMethods.eq).toHaveBeenCalledWith('name', 'John')
      expect(spyMethods.eq).toHaveBeenCalledWith('age', 30)
    })

    it('should skip undefined and null values', () => {
      const { query, spyMethods } = createMockQuery()
      applyEqFilters(query, { name: undefined, age: null })
      expect(spyMethods.eq).not.toHaveBeenCalled()
    })

    it('should skip empty strings when skipEmpty is true', () => {
      const { query, spyMethods } = createMockQuery()
      applyEqFilters(query, { name: '  ' })
      expect(spyMethods.eq).not.toHaveBeenCalled()
    })

    it('should keep empty strings when skipEmpty is false', () => {
      const { query, spyMethods } = createMockQuery()
      applyEqFilters(query, { name: '  ' }, { skipEmpty: false })
      expect(spyMethods.eq).toHaveBeenCalledWith('name', '  ')
    })

    it('should convert camelCase to snake_case by default', () => {
      const { query, spyMethods } = createMockQuery()
      applyEqFilters(query, { firstName: 'John' })
      expect(spyMethods.eq).toHaveBeenCalledWith('first_name', 'John')
    })

    it('should keep camelCase when camelToSnake is false', () => {
      const { query, spyMethods } = createMockQuery()
      applyEqFilters(query, { firstName: 'John' }, { camelToSnake: false })
      expect(spyMethods.eq).toHaveBeenCalledWith('firstName', 'John')
    })
  })

  describe('applyFilters', () => {
    it('should apply filters from FilterSpec array', () => {
      const { query, spyMethods } = createMockQuery()
      const specs: FilterSpec[] = [
        { col: 'name', op: 'eq', val: 'John' },
        { col: 'age', op: 'gt', val: 18 }
      ]
      applyFilters(query, specs)
      expect(spyMethods.eq).toHaveBeenCalledWith('name', 'John')
      expect(spyMethods.gt).toHaveBeenCalledWith('age', 18)
    })

    it('should apply filters from object map (auto-generate spec)', () => {
      const { query, spyMethods } = createMockQuery()
      applyFilters(query, { name: 'John', age: 18 })
      expect(spyMethods.eq).toHaveBeenCalledTimes(2)
      expect(spyMethods.eq).toHaveBeenCalledWith('name', 'John')
      expect(spyMethods.eq).toHaveBeenCalledWith('age', 18)
    })

    it('should apply filters from object with {op, val} entries', () => {
      const { query, spyMethods } = createMockQuery()
      applyFilters(query, {
        name: { op: 'ilike' as Op, val: '%john%' },
        age: { op: 'gte' as Op, val: 18 }
      })
      expect(spyMethods.ilike).toHaveBeenCalledWith('name', '%john%')
      expect(spyMethods.gte).toHaveBeenCalledWith('age', 18)
    })

    it('should skip null/undefined values', () => {
      const { query, spyMethods } = createMockQuery()
      applyFilters(query, [{ col: 'x', op: 'eq', val: null }])
      expect(spyMethods.eq).not.toHaveBeenCalled()
    })

    it('should skip empty strings when skipEmpty is true', () => {
      const { query, spyMethods } = createMockQuery()
      applyFilters(query, [{ col: 'x', val: '  ' }])
      expect(spyMethods.eq).not.toHaveBeenCalled()
    })

    it('should not skip empty strings when skipEmpty is false', () => {
      const { query, spyMethods } = createMockQuery()
      applyFilters(query, [{ col: 'x', val: '  ' }], { skipEmpty: false })
      expect(spyMethods.eq).toHaveBeenCalledWith('x', '  ')
    })

    it('should fallback to eq for unknown op', () => {
      const { query, spyMethods } = createMockQuery()
      applyFilters(query, [{ col: 'x', op: 'unknown' as Op, val: 1 }])
      expect(spyMethods.eq).toHaveBeenCalledWith('x', 1)
    })

    it('should convert camelCase cols in array specs', () => {
      const { query, spyMethods } = createMockQuery()
      applyFilters(query, [{ col: 'firstName', op: 'eq', val: 'A' }])
      expect(spyMethods.eq).toHaveBeenCalledWith('first_name', 'A')
    })

    it('should not convert cols when camelToSnake is false', () => {
      const { query, spyMethods } = createMockQuery()
      applyFilters(query, [{ col: 'firstName', op: 'eq', val: 'A' }], { camelToSnake: false })
      expect(spyMethods.eq).toHaveBeenCalledWith('firstName', 'A')
    })
  })
})
