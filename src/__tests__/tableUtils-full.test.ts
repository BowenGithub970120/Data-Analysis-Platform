/**
 * tableUtils - 表格工具函数单元测试
 *
 * 测试覆盖：
 * - defaultResponseAdapter 的多种响应格式
 * - extractTableData
 * - updatePaginationFromResponse 分页更新
 */
import { describe, it, expect } from 'vitest'
import {
  defaultResponseAdapter,
  extractTableData,
  updatePaginationFromResponse
} from '@/utils/table/tableUtils'
import type { ApiResponse } from '@/utils/table/tableCache'

// ─── defaultResponseAdapter ───────────────────────────────────
describe('defaultResponseAdapter', () => {
  it('null/undefined → 空 records', () => {
    expect(defaultResponseAdapter(null)).toEqual({ records: [], total: 0 })
    expect(defaultResponseAdapter(undefined)).toEqual({ records: [], total: 0 })
  })

  it('非对象非数组 → 空 records', () => {
    expect(defaultResponseAdapter(42)).toEqual({ records: [], total: 0 })
    expect(defaultResponseAdapter('str')).toEqual({ records: [], total: 0 })
  })

  it('直接数组 → records = 该数组，total = 数组长度', () => {
    const arr = [{ id: 1 }, { id: 2 }]
    const result = defaultResponseAdapter(arr)
    expect(result.records).toEqual(arr)
    expect(result.total).toBe(2)
  })

  it('标准 { records, total } 格式', () => {
    const response = { records: [{ id: 1 }], total: 99 }
    const result = defaultResponseAdapter(response)
    expect(result.records).toEqual([{ id: 1 }])
    expect(result.total).toBe(99)
  })

  it('{ list, total } 格式', () => {
    const response = { list: [{ id: 2 }], total: 50, current: 2, size: 10 }
    const result = defaultResponseAdapter(response)
    expect(result.records).toEqual([{ id: 2 }])
    expect(result.total).toBe(50)
    expect(result.current).toBe(2)
    expect(result.size).toBe(10)
  })

  it('嵌套 data.list 格式', () => {
    const response = { data: { list: [{ id: 3 }], total: 30 } }
    const result = defaultResponseAdapter(response)
    expect(result.records).toEqual([{ id: 3 }])
    expect(result.total).toBe(30)
  })

  it('嵌套 data 为数组格式', () => {
    const response = { data: [{ id: 4 }, { id: 5 }] }
    const result = defaultResponseAdapter(response)
    expect(result.records).toEqual([{ id: 4 }, { id: 5 }])
  })

  it('空 records 时 total 默认为 0', () => {
    const response = { records: [], total: 0 }
    const result = defaultResponseAdapter(response)
    expect(result.total).toBe(0)
  })

  it('保留分页参数 current/size', () => {
    const response = { records: [], total: 0, current: 3, size: 20 }
    const result = defaultResponseAdapter(response)
    expect(result.current).toBe(3)
    expect(result.size).toBe(20)
  })
})

// ─── extractTableData ─────────────────────────────────────────
describe('extractTableData', () => {
  it('records 字段存在时返回 records', () => {
    const resp: ApiResponse<{ id: number }> = { records: [{ id: 1 }], total: 1 }
    expect(extractTableData(resp)).toEqual([{ id: 1 }])
  })

  it('records 为空数组时返回空数组', () => {
    expect(extractTableData({ records: [], total: 0 })).toEqual([])
  })
})

// ─── updatePaginationFromResponse ─────────────────────────────
describe('updatePaginationFromResponse', () => {
  it('更新 total', () => {
    const pagination = { current: 1, size: 10, total: 0 }
    updatePaginationFromResponse(pagination, { records: [], total: 55 })
    expect(pagination.total).toBe(55)
  })

  it('更新 current（当 response 包含 current）', () => {
    const pagination = { current: 1, size: 10, total: 100 }
    updatePaginationFromResponse(pagination, { records: [], total: 100, current: 3, size: 10 })
    expect(pagination.current).toBe(3)
  })

  it('current 超过最大页时重置到最大页', () => {
    const pagination = { current: 10, size: 10, total: 20 }
    // 总数20，每页10 → maxPage=2，current=10超了
    updatePaginationFromResponse(pagination, { records: [], total: 20 })
    expect(pagination.current).toBe(2)
  })

  it('total 为0时 maxPage=1，current 不超过1', () => {
    const pagination = { current: 3, size: 10, total: 0 }
    updatePaginationFromResponse(pagination, { records: [], total: 0 })
    expect(pagination.current).toBe(1)
  })
})
