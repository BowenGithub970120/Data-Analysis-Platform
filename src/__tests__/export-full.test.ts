/**
 * export.ts 补充测试 — 覆盖 exportToExcel / exportMultiSheetExcel 实际导出路径
 * mock xlsx 动态 import + Blob
 */
import { describe, it, expect, vi, beforeEach } from 'vitest'

// ── vi.hoisted ──────────────────────────────────────────────────────────────
const { mockXlsxUtils } = vi.hoisted(() => ({
  mockXlsxUtils: {
    json_to_sheet: vi.fn(() => ({}) as any),
    book_new: vi.fn(() => ({}) as any),
    book_append_sheet: vi.fn()
  }
}))

vi.mock('xlsx', () => ({
  utils: mockXlsxUtils,
  writeFile: vi.fn()
}))

// ── import 必须在 vi.mock 之后 ──────────────────────────────────────────────
import { exportToExcel, exportMultiSheetExcel } from '@/utils/export'

// 动态导入 xlsx 以获取 writeFile mock
let mockWriteFile: ReturnType<typeof vi.fn>
beforeEach(async () => {
  const xlsx = await import('xlsx')
  mockWriteFile = xlsx.writeFile as any
})

// ── helpers ─────────────────────────────────────────────────────────────────
function mockDom() {
  const clickSpy = vi.fn()
  const appendSpy = vi.fn()
  const removeSpy = vi.fn()
  const createElSpy = vi.fn((tag: string) => ({
    tag,
    style: { display: '' },
    href: '',
    download: '',
    click: clickSpy
  }))

  Object.defineProperty(global, 'document', {
    value: {
      body: { appendChild: appendSpy, removeChild: removeSpy },
      createElement: createElSpy
    },
    writable: true,
    configurable: true
  })

  const urlSpy = { createObjectURL: vi.fn(() => 'blob:test'), revokeObjectURL: vi.fn() }
  Object.defineProperty(global, 'URL', { value: urlSpy, writable: true, configurable: true })
  Object.defineProperty(global, 'window', {
    value: { URL: urlSpy },
    writable: true,
    configurable: true
  })

  return { clickSpy, appendSpy, removeSpy, createElSpy, urlSpy }
}

describe('exportToExcel — actual export', () => {
  beforeEach(() => {
    vi.clearAllMocks()
    mockDom()
  })

  it('should create workbook and write file', async () => {
    const data = [{ name: 'Alice', score: 95 }]
    await exportToExcel(data, 'results')

    expect(mockXlsxUtils.json_to_sheet).toHaveBeenCalledWith(data)
    expect(mockXlsxUtils.book_new).toHaveBeenCalled()
    expect(mockXlsxUtils.book_append_sheet).toHaveBeenCalledWith(
      expect.any(Object),
      expect.any(Object),
      'Sheet1'
    )
    expect(mockWriteFile).toHaveBeenCalledWith(expect.any(Object), 'results.xlsx')
  })

  it('should throw for empty data', async () => {
    await expect(exportToExcel([], 'test')).rejects.toThrow('没有数据可导出')
    await expect(exportToExcel(null as any, 'test')).rejects.toThrow('没有数据可导出')
  })
})

describe('exportMultiSheetExcel — actual export', () => {
  beforeEach(() => {
    vi.clearAllMocks()
  })

  it('should create workbook with multiple sheets', async () => {
    const sheets = [
      { name: 'Sheet1', data: [{ id: 1 }] },
      { name: 'Sheet2', data: [{ id: 2 }] }
    ]
    await exportMultiSheetExcel(sheets, 'multi')

    expect(mockXlsxUtils.json_to_sheet).toHaveBeenCalledTimes(2)
    expect(mockXlsxUtils.book_append_sheet).toHaveBeenCalledTimes(2)
    expect(mockWriteFile).toHaveBeenCalledWith(expect.any(Object), 'multi.xlsx')
  })

  it('should skip sheets with empty data array', async () => {
    const sheets = [
      { name: 'Empty', data: [] },
      { name: 'Full', data: [{ id: 99 }] }
    ]
    await exportMultiSheetExcel(sheets, 'filtered')

    expect(mockXlsxUtils.json_to_sheet).toHaveBeenCalledTimes(1)
    expect(mockXlsxUtils.book_append_sheet).toHaveBeenCalledTimes(1)
    expect(mockXlsxUtils.book_append_sheet).toHaveBeenCalledWith(
      expect.any(Object),
      expect.any(Object),
      'Full'
    )
  })

  it('should skip null/undefined data in sheets', async () => {
    const sheets = [
      { name: 'NullData', data: null as any },
      { name: 'Good', data: [{ x: 1 }] }
    ]
    await exportMultiSheetExcel(sheets, 'mixed')

    expect(mockXlsxUtils.json_to_sheet).toHaveBeenCalledTimes(1)
    expect(mockWriteFile).toHaveBeenCalledWith(expect.any(Object), 'mixed.xlsx')
  })

  it('should throw for empty sheets array', async () => {
    await expect(exportMultiSheetExcel([], 'test')).rejects.toThrow('没有数据可导出')
    await expect(exportMultiSheetExcel(null as any, 'test')).rejects.toThrow('没有数据可导出')
  })
})
