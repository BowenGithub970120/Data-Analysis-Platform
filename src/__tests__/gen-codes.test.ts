/**
 * genCodes.ts 纯函数测试
 * mock createApi 绕过顶层 api 实例化
 */
import { describe, it, expect, vi } from 'vitest'

vi.mock('@/utils/http/api-base', () => ({
  createApi: () => ({ get: vi.fn(), post: vi.fn(), req: vi.fn() })
}))

import {
  STATIC_SELECTS,
  STATIC_MENU_TREE,
  mapDbTypeToDesignType,
  transformColumnForFrontend,
  type ColumnItem
} from '@/api/backend/develop/gen-codes'

describe('api/backend/develop/genCodes', () => {
  describe('STATIC_SELECTS', () => {
    it('should define addonList with expected entries', () => {
      expect(STATIC_SELECTS.addonList).toBeDefined()
      expect(STATIC_SELECTS.addonList.length).toBeGreaterThanOrEqual(2)
      expect(STATIC_SELECTS.addonList[0]).toHaveProperty('value')
      expect(STATIC_SELECTS.addonList[0]).toHaveProperty('label')
    })

    it('should define designTypes with all UI types', () => {
      const values = STATIC_SELECTS.designTypes.map((d) => d.value)
      expect(values).toContain('pk')
      expect(values).toContain('string')
      expect(values).toContain('number')
      expect(values).toContain('switch')
      expect(values).toContain('textarea')
      expect(values).toContain('editor')
      expect(values).toContain('image')
    })

    it('should define queryType with 9 operators', () => {
      expect(STATIC_SELECTS.queryType).toHaveLength(9)
      const ops = STATIC_SELECTS.queryType.map((q) => q.value)
      expect(ops).toEqual(['eq', 'neq', 'like', 'gt', 'gte', 'lt', 'lte', 'between', 'in'])
    })

    it('should define genPaths with 6 keys', () => {
      expect(Object.keys(STATIC_SELECTS.genPaths)).toHaveLength(6)
      expect(STATIC_SELECTS.genPaths).toHaveProperty('apiPath')
      expect(STATIC_SELECTS.genPaths).toHaveProperty('webViewsPath')
    })
  })

  describe('STATIC_MENU_TREE', () => {
    it('should define menu tree with 2 top-level items', () => {
      expect(STATIC_MENU_TREE).toHaveLength(2)
    })

    it('each menu node should have id, title, path', () => {
      STATIC_MENU_TREE.forEach((node) => {
        expect(node).toHaveProperty('id')
        expect(node).toHaveProperty('title')
        expect(node).toHaveProperty('path')
      })
    })

    it('should have children under top-level nodes', () => {
      STATIC_MENU_TREE.forEach((node) => {
        expect(Array.isArray(node.children)).toBe(true)
      })
    })
  })

  describe('mapDbTypeToDesignType', () => {
    it('should map id column to pk', () => {
      expect(mapDbTypeToDesignType('bigint', 'id')).toEqual({ designType: 'pk', formType: 'input' })
    })

    it('should map primary key type to pk', () => {
      expect(mapDbTypeToDesignType('PRIMARY KEY', 'something')).toEqual({
        designType: 'pk',
        formType: 'input'
      })
    })

    it('should map timestamp to timestamp/datetime', () => {
      expect(mapDbTypeToDesignType('timestamp', 'created_at')).toEqual({
        designType: 'timestamp',
        formType: 'datetime'
      })
      expect(mapDbTypeToDesignType('DATETIME', 'updated_at')).toEqual({
        designType: 'timestamp',
        formType: 'datetime'
      })
    })

    it('should map date type to date', () => {
      expect(mapDbTypeToDesignType('date', 'birth_date')).toEqual({
        designType: 'date',
        formType: 'date'
      })
    })

    it('should map time type to time', () => {
      expect(mapDbTypeToDesignType('time', 'alarm_time')).toEqual({
        designType: 'time',
        formType: 'time'
      })
    })

    it('should map tinyint(1) / status column to switch', () => {
      expect(mapDbTypeToDesignType('tinyint(1)', 'status')).toEqual({
        designType: 'switch',
        formType: 'switch'
      })
      expect(mapDbTypeToDesignType('int', 'status')).toEqual({
        designType: 'switch',
        formType: 'switch'
      })
    })

    it('should map int/bigint/smallint to number', () => {
      expect(mapDbTypeToDesignType('int', 'age')).toEqual({
        designType: 'number',
        formType: 'inputNumber'
      })
      expect(mapDbTypeToDesignType('bigint', 'count')).toEqual({
        designType: 'number',
        formType: 'inputNumber'
      })
      expect(mapDbTypeToDesignType('smallint', 'rank')).toEqual({
        designType: 'number',
        formType: 'inputNumber'
      })
    })

    it('should map decimal/float/double to float', () => {
      expect(mapDbTypeToDesignType('decimal', 'price')).toEqual({
        designType: 'float',
        formType: 'inputNumber'
      })
      expect(mapDbTypeToDesignType('float', 'score')).toEqual({
        designType: 'float',
        formType: 'inputNumber'
      })
      expect(mapDbTypeToDesignType('double', 'ratio')).toEqual({
        designType: 'float',
        formType: 'inputNumber'
      })
    })

    it('should map text/longtext to textarea (except content/description/body → editor)', () => {
      expect(mapDbTypeToDesignType('text', 'note')).toEqual({
        designType: 'textarea',
        formType: 'textarea'
      })
      expect(mapDbTypeToDesignType('text', 'content')).toEqual({
        designType: 'editor',
        formType: 'richEditor'
      })
      expect(mapDbTypeToDesignType('longtext', 'description')).toEqual({
        designType: 'editor',
        formType: 'richEditor'
      })
    })

    it('should map varchar/char with image/avatar/cover to image', () => {
      expect(mapDbTypeToDesignType('varchar', 'avatar')).toEqual({
        designType: 'image',
        formType: 'imageUpload'
      })
      expect(mapDbTypeToDesignType('varchar', 'cover_image')).toEqual({
        designType: 'image',
        formType: 'imageUpload'
      })
    })

    it('should map varchar with icon to icon', () => {
      expect(mapDbTypeToDesignType('varchar', 'menu_icon')).toEqual({
        designType: 'icon',
        formType: 'input'
      })
    })

    it('should map varchar with color/colour to color', () => {
      expect(mapDbTypeToDesignType('varchar', 'bg_color')).toEqual({
        designType: 'color',
        formType: 'input'
      })
    })

    it('should map varchar with password/pwd to password', () => {
      expect(mapDbTypeToDesignType('varchar', 'password')).toEqual({
        designType: 'password',
        formType: 'input'
      })
    })

    it('should default to string/input for unknown varchar', () => {
      expect(mapDbTypeToDesignType('varchar', 'user_name')).toEqual({
        designType: 'string',
        formType: 'input'
      })
    })

    it('should default to string/input for unknown type', () => {
      expect(mapDbTypeToDesignType('geometry', 'location')).toEqual({
        designType: 'string',
        formType: 'input'
      })
    })

    it('should handle case-insensitive input', () => {
      expect(mapDbTypeToDesignType('VARCHAR', 'NAME')).toEqual({
        designType: 'string',
        formType: 'input'
      })
      expect(mapDbTypeToDesignType('INT', 'count')).toEqual({
        designType: 'number',
        formType: 'inputNumber'
      })
    })
  })

  describe('transformColumnForFrontend', () => {
    it('should transform ColumnItem with snake_case fields', () => {
      const input: ColumnItem = {
        name: 'user_name',
        db_type: 'varchar',
        comment: '用户名',
        ordinal_position: 2
      }
      const result = transformColumnForFrontend(input)
      expect(result.name).toBe('user_name')
      expect(result.comment).toBe('用户名')
      expect(result.dbType).toBe('varchar')
      expect(result.designType).toBe('string')
      expect(result.formType).toBe('input')
      expect(result.id).toBe(2)
    })

    it('should prefer camelCase fields over snake_case', () => {
      const input: ColumnItem = {
        name: 'price',
        dbType: 'decimal',
        column_comment: 'snake comment',
        comment: 'camel comment',
        designType: 'float',
        formType: 'inputNumber',
        ordinal_position: 3
      }
      const result = transformColumnForFrontend(input)
      expect(result.dbType).toBe('decimal')
      expect(result.comment).toBe('camel comment')
      expect(result.designType).toBe('float')
      expect(result.formType).toBe('inputNumber')
    })

    it('should default isList to 1, isQuery to 0, isRequired to 0', () => {
      const input: ColumnItem = { name: 'test', db_type: 'int' }
      const result = transformColumnForFrontend(input)
      expect(result.isList).toBe(1)
      expect(result.isEdit).toBe(1)
      expect(result.isQuery).toBe(0)
      expect(result.isRequired).toBe(0)
    })

    it('should preserve explicit is_* values', () => {
      const input: ColumnItem = { name: 't', is_list: 0, is_edit: 0, is_query: 1, is_required: 1 }
      const result = transformColumnForFrontend(input)
      expect(result.isList).toBe(0)
      expect(result.isEdit).toBe(0)
      expect(result.isQuery).toBe(1)
      expect(result.isRequired).toBe(1)
    })

    it('should set default _tableProps — render=none when designType not set', () => {
      const input: ColumnItem = { name: 'avatar', db_type: 'varchar' }
      const result = transformColumnForFrontend(input)
      expect(result._tableProps?.render).toBe('none')
      expect(result._tableProps?.operator).toBe('eq')
    })

    it('should set render=image when designType is image', () => {
      const input: ColumnItem = { name: 'avatar', db_type: 'varchar', designType: 'image' }
      const result = transformColumnForFrontend(input)
      expect(result._tableProps?.render).toBe('image')
      expect(result._tableProps?.operator).toBe('eq')
    })

    it('should preserve existing _tableProps', () => {
      const input: ColumnItem = {
        name: 'x',
        _tableProps: { render: 'custom', operator: 'like', sortable: 'true' }
      }
      const result = transformColumnForFrontend(input)
      expect(result._tableProps?.render).toBe('custom')
      expect(result._tableProps?.operator).toBe('like')
    })

    it('should handle empty column with defaults', () => {
      const result = transformColumnForFrontend({ name: '' })
      expect(result.id).toBe(1)
      expect(result.comment).toBe('')
      expect(result.dbType).toBe('')
      expect(result.goType).toBe('string')
      expect(result.tsType).toBe('string')
    })
  })
})
