/**
 * macro-analysis 模块视图 & 组合式函数测试
 *
 * 覆盖：
 * - useMacroState: 外生变量选项、标签查找、颜色映射
 * - usePartNameMap: 品名归一化、批量归一化、标准名判断、选项提取
 *
 * 注：useMacroChartOptions 已有独立测试文件 composables/__tests__/useMacroChartOptions.test.ts
 */
import { describe, it, expect } from 'vitest'

// ── 导入被测模块 ───────────────────────────────────────────────────────────────
import {
  FOOD_EXOG_OPTIONS,
  NONFOOD_EXOG_OPTIONS,
  getExogOptionLabel,
  EXOG_COLORS
} from '../composables/useMacroState'
import {
  normalizePartName,
  normalizePartNameList,
  isStandardPartName,
  extractOptions,
  STANDARD_PART_NAMES,
  PART_NAME_MAP
} from '../composables/usePartNameMap'

// ═══════════════════════════════════════════════════════════════════════════════
// 1. useMacroState
// ═══════════════════════════════════════════════════════════════════════════════
describe('useMacroState', () => {
  describe('FOOD_EXOG_OPTIONS', () => {
    it('包含食品类外生变量选项', () => {
      expect(FOOD_EXOG_OPTIONS.length).toBeGreaterThan(0)
    })

    it('每个选项有 label 和 value', () => {
      for (const opt of FOOD_EXOG_OPTIONS) {
        expect(opt).toHaveProperty('label')
        expect(opt).toHaveProperty('value')
        expect(typeof opt.label).toBe('string')
        expect(typeof opt.value).toBe('string')
      }
    })

    it('包含春节相关选项', () => {
      const values = FOOD_EXOG_OPTIONS.map((o) => o.value)
      expect(values).toContain('spring_pre')
      expect(values).toContain('spring_dur')
      expect(values).toContain('spring_post')
    })

    it('包含蔬菜滞后选项', () => {
      const values = FOOD_EXOG_OPTIONS.map((o) => o.value)
      expect(values).toContain('veg_l1')
      expect(values).toContain('veg_l3')
    })

    it('包含猪肉滞后选项', () => {
      const values = FOOD_EXOG_OPTIONS.map((o) => o.value)
      expect(values).toContain('pork_l1')
      expect(values).toContain('pork_l3')
    })
  })

  describe('NONFOOD_EXOG_OPTIONS', () => {
    it('包含非食品类外生变量选项', () => {
      expect(NONFOOD_EXOG_OPTIONS.length).toBeGreaterThan(0)
    })

    it('每个选项有 label 和 value', () => {
      for (const opt of NONFOOD_EXOG_OPTIONS) {
        expect(opt).toHaveProperty('label')
        expect(opt).toHaveProperty('value')
      }
    })

    it('包含 CRB 和原油选项', () => {
      const values = NONFOOD_EXOG_OPTIONS.map((o) => o.value)
      expect(values).toContain('crb_l1')
      expect(values).toContain('crude_l1')
    })

    it('包含 PMI 和 M1 选项', () => {
      const values = NONFOOD_EXOG_OPTIONS.map((o) => o.value)
      expect(values).toContain('pmi_l1')
      expect(values).toContain('m1_l6')
    })
  })

  describe('getExogOptionLabel', () => {
    it('返回已知食品外生变量的标签', () => {
      const label = getExogOptionLabel('spring_pre')
      expect(label).toContain('春节前')
    })

    it('返回已知非食品外生变量的标签', () => {
      const label = getExogOptionLabel('crude_l1')
      expect(label).toContain('原油')
    })

    it('未知值返回原值', () => {
      expect(getExogOptionLabel('unknown_var')).toBe('unknown_var')
    })

    it('空字符串返回空字符串', () => {
      expect(getExogOptionLabel('')).toBe('')
    })
  })

  describe('EXOG_COLORS', () => {
    it('为每个食品外生变量提供颜色', () => {
      for (const opt of FOOD_EXOG_OPTIONS) {
        expect(EXOG_COLORS[opt.value]).toBeDefined()
        expect(typeof EXOG_COLORS[opt.value]).toBe('string')
        expect(EXOG_COLORS[opt.value]).toMatch(/^#[0-9A-Fa-f]{6}$/)
      }
    })

    it('为每个非食品外生变量提供颜色', () => {
      for (const opt of NONFOOD_EXOG_OPTIONS) {
        expect(EXOG_COLORS[opt.value]).toBeDefined()
        expect(EXOG_COLORS[opt.value]).toMatch(/^#[0-9A-Fa-f]{6}$/)
      }
    })

    it('spring_pre 颜色为绿色系', () => {
      expect(EXOG_COLORS.spring_pre).toBe('#67C23A')
    })
  })
})

// ═══════════════════════════════════════════════════════════════════════════════
// 2. usePartNameMap
// ═══════════════════════════════════════════════════════════════════════════════
describe('usePartNameMap', () => {
  describe('PART_NAME_MAP 常量', () => {
    it('是只读冻结数组', () => {
      expect(Object.isFrozen(PART_NAME_MAP)).toBe(true)
    })

    it('包含大量映射条目', () => {
      expect(PART_NAME_MAP.length).toBeGreaterThan(100)
    })

    it('每条映射是 [原始名, 标准名] 二元组', () => {
      for (const entry of PART_NAME_MAP) {
        expect(Array.isArray(entry)).toBe(true)
        expect(entry).toHaveLength(2)
        expect(typeof entry[0]).toBe('string')
        expect(typeof entry[1]).toBe('string')
      }
    })
  })

  describe('normalizePartName', () => {
    it('眼肉芯 映射为 眼肉心', () => {
      expect(normalizePartName('眼肉芯')).toBe('眼肉心')
    })

    it('眼肉 / 眼肉心 映射为 眼肉', () => {
      expect(normalizePartName('眼肉 / 眼肉心')).toBe('眼肉')
    })

    it('西冷 3.5KG+西冷 映射为 西冷', () => {
      expect(normalizePartName('西冷 3.5KG+西冷')).toBe('西冷')
    })

    it('精修小米龙 映射为 小米龙', () => {
      expect(normalizePartName('精修小米龙')).toBe('小米龙')
    })

    it('小米龙 97VL 映射为 小米龙', () => {
      expect(normalizePartName('小米龙 97VL')).toBe('小米龙')
    })

    it('去盖针趴 映射为 去盖臀肉', () => {
      expect(normalizePartName('去盖针趴')).toBe('去盖臀肉')
    })

    it('大小写不敏感：小写输入也能匹配', () => {
      expect(normalizePartName('西冷3.5kg+')).toBe('西冷3.5KG+')
    })

    it('空白不影响匹配', () => {
      expect(normalizePartName('  眼肉芯  ')).toBe('眼肉心')
    })

    it('未命中的名称保留原值（trim 后）', () => {
      expect(normalizePartName('完全不存在的部位')).toBe('完全不存在的部位')
    })

    it('空字符串返回空字符串', () => {
      expect(normalizePartName('')).toBe('')
    })

    it('只有空白的字符串返回空字符串', () => {
      expect(normalizePartName('   ')).toBe('')
    })

    it('排腱 映射为 龟排腱', () => {
      expect(normalizePartName('排腱')).toBe('龟排腱')
    })

    it('脐橙板 映射为 胸肉', () => {
      expect(normalizePartName('脐橙板')).toBe('胸肉')
    })
  })

  describe('normalizePartNameList', () => {
    it('批量归一化并去重', () => {
      const result = normalizePartNameList(['眼肉芯', '眼肉心', '眼肉'])
      // 眼肉芯 → 眼肉心, 眼肉心 → 眼肉心, 眼肉 → 眼肉
      expect(result).toContain('眼肉心')
      expect(result).toContain('眼肉')
      expect(result.filter((n) => n === '眼肉心')).toHaveLength(1)
    })

    it('结果已排序', () => {
      const result = normalizePartNameList(['牛腩', '眼肉', '西冷'])
      const sorted = [...result].sort()
      expect(result).toEqual(sorted)
    })

    it('空数组返回空数组', () => {
      expect(normalizePartNameList([])).toEqual([])
    })

    it('过滤掉空字符串', () => {
      const result = normalizePartNameList(['', '眼肉', ''])
      expect(result).toEqual(['眼肉'])
    })
  })

  describe('isStandardPartName', () => {
    it('已知标准名返回 true', () => {
      expect(isStandardPartName('眼肉')).toBe(true)
      expect(isStandardPartName('西冷')).toBe(true)
      expect(isStandardPartName('小米龙')).toBe(true)
    })

    it('未知名返回 false', () => {
      expect(isStandardPartName('完全不存在的部位')).toBe(false)
    })

    it('原始变体名（非标准名）返回 false', () => {
      // 眼肉芯 是原始名，标准名是 眼肉心
      expect(isStandardPartName('眼肉芯')).toBe(false)
    })
  })

  describe('STANDARD_PART_NAMES', () => {
    it('是已排序的数组', () => {
      const sorted = [...STANDARD_PART_NAMES].sort()
      expect(STANDARD_PART_NAMES).toEqual(sorted)
    })

    it('包含主要部位名', () => {
      expect(STANDARD_PART_NAMES).toContain('眼肉')
      expect(STANDARD_PART_NAMES).toContain('西冷')
      expect(STANDARD_PART_NAMES).toContain('牛腩')
    })

    it('无重复项', () => {
      const set = new Set(STANDARD_PART_NAMES)
      expect(set.size).toBe(STANDARD_PART_NAMES.length)
    })
  })

  describe('extractOptions', () => {
    it('从记录数组提取去重选项', () => {
      const records = [
        { dataSource: 'A', origin: 'US' },
        { dataSource: 'B', origin: 'BR' },
        { dataSource: 'A', origin: 'AR' }
      ]
      const result = extractOptions(records, 'dataSource')
      expect(result).toEqual(['A', 'B'])
    })

    it('结果已排序', () => {
      const records = [{ dataSource: 'C' }, { dataSource: 'A' }, { dataSource: 'B' }]
      const result = extractOptions(records, 'dataSource')
      expect(result).toEqual(['A', 'B', 'C'])
    })

    it('跳过 null/undefined/空字符串', () => {
      const records = [
        { dataSource: 'A' },
        { dataSource: null },
        { dataSource: undefined },
        { dataSource: '' },
        { dataSource: 'B' }
      ]
      // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
      const result = extractOptions(records as any, 'dataSource')
      expect(result).toEqual(['A', 'B'])
    })

    it('多字段时取第一个非空值', () => {
      const records = [
        { dataSource: 'A', origin: 'US' },
        { dataSource: '', origin: 'BR' },
        { dataSource: null, origin: 'AR' }
      ]
      // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
      const result = extractOptions(records as any, ['dataSource', 'origin'])
      expect(result).toContain('A')
      expect(result).toContain('BR')
      expect(result).toContain('AR')
    })

    it('空数组返回空数组', () => {
      expect(extractOptions([], 'dataSource')).toEqual([])
    })
  })
})
