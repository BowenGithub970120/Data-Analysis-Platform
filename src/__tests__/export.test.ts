import { describe, it, expect, vi, beforeEach } from 'vitest'

// ── xlsx mock (hoisted) ──────────────────────────────────────────────────────
const { mockXlsxUtils } = vi.hoisted(() => ({
  mockXlsxUtils: {
    // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
    json_to_sheet: vi.fn(() => ({}) as any),
    // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
    book_new: vi.fn(() => ({}) as any),
    book_append_sheet: vi.fn()
  }
}))

vi.mock('xlsx', () => ({
  utils: mockXlsxUtils,
  writeFile: vi.fn()
}))

import { exportToCSV, exportToExcel, exportMultiSheetExcel } from '@/utils/export'

// Mock document methods
const mockDocument = {
  body: {
    appendChild: vi.fn(),
    removeChild: vi.fn()
  },
  createElement: vi.fn((tag: string) => {
    // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
    const elem: Record<string, any> = {
      tag,
      style: { display: '' },
      href: '',
      download: '',
      click: vi.fn()
    }
    return elem
  })
}

Object.defineProperty(global, 'document', {
  value: mockDocument,
  writable: true,
  configurable: true
})

// Mock URL methods
const mockURL = {
  createObjectURL: vi.fn(() => 'blob:test-url'),
  revokeObjectURL: vi.fn()
}
Object.defineProperty(global, 'URL', {
  value: mockURL,
  writable: true,
  configurable: true
})

// Mock window
const mockWindow = { URL: mockURL }
Object.defineProperty(global, 'window', {
  value: mockWindow,
  writable: true,
  configurable: true
})

describe('export', () => {
  beforeEach(() => {
    vi.clearAllMocks()
  })

  describe('exportToCSV', () => {
    it('should export data to CSV format', () => {
      const data = [
        { name: '张三', age: 25 },
        { name: '李四', age: 30 }
      ]

      exportToCSV(data, 'test')

      expect(mockDocument.createElement).toHaveBeenCalledWith('a')
      expect(mockDocument.body.appendChild).toHaveBeenCalled()
      expect(mockDocument.body.removeChild).toHaveBeenCalled()
      expect(mockURL.createObjectURL).toHaveBeenCalled()
      expect(mockURL.revokeObjectURL).toHaveBeenCalled()
    })

    it('should throw error for empty data', () => {
      expect(() => exportToCSV([], 'test')).toThrow('没有数据可导出')
      // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
      expect(() => exportToCSV(null as any, 'test')).toThrow('没有数据可导出')
    })

    it('should handle special characters in values', () => {
      const data = [{ name: '测试,含逗号', desc: '包含"引号"' }]

      // Capture the Blob to inspect content
      const OriginalBlob = global.Blob
      let blobContent = ''
      global.Blob = class extends OriginalBlob {
        constructor(parts: BlobPart[], options?: BlobPropertyBag) {
          super(parts, options)
          blobContent = parts.join('')
        }
      } as unknown as typeof Blob

      try {
        exportToCSV(data, 'test')
        // Check that comma values are quoted and escaped
        expect(blobContent).toContain('"测试,含逗号"')
        expect(blobContent).toContain('"包含""引号"""')
      } finally {
        global.Blob = OriginalBlob
      }
    })

    it('should handle null and undefined values in cells', () => {
      const data = [{ name: 'A', extra: null, missing: undefined }]
      const OriginalBlob = global.Blob
      let blobContent = ''
      global.Blob = class extends OriginalBlob {
        constructor(parts: BlobPart[], options?: BlobPropertyBag) {
          super(parts, options)
          blobContent = parts.join('')
        }
      } as unknown as typeof Blob

      try {
        exportToCSV(data, 'test')
        // null and undefined should produce empty strings
        expect(blobContent).toContain('A,,')
      } finally {
        global.Blob = OriginalBlob
      }
    })

    it('should handle values with newlines', () => {
      const data = [{ note: '行1\n行2' }]
      const OriginalBlob = global.Blob
      let blobContent = ''
      global.Blob = class extends OriginalBlob {
        constructor(parts: BlobPart[], options?: BlobPropertyBag) {
          super(parts, options)
          blobContent = parts.join('')
        }
      } as unknown as typeof Blob

      try {
        exportToCSV(data, 'test')
        expect(blobContent).toContain('"行1\n行2"')
      } finally {
        global.Blob = OriginalBlob
      }
    })

    it('should use default filename', () => {
      const data = [{ id: 1 }]
      expect(() => exportToCSV(data)).not.toThrow()
    })
  })

  describe('exportToExcel', () => {
    it('should throw error for empty data', async () => {
      await expect(exportToExcel([], 'test')).rejects.toThrow('没有数据可导出')
      // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
      await expect(exportToExcel(null as any, 'test')).rejects.toThrow('没有数据可导出')
    })

    it('should create workbook and write file', async () => {
      const xlsx = await import('xlsx')
      // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
      const mockWriteFile: ReturnType<typeof vi.fn> = xlsx.writeFile as any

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
  })

  describe('exportMultiSheetExcel', () => {
    it('should throw error for empty sheets', async () => {
      await expect(exportMultiSheetExcel([], 'test')).rejects.toThrow('没有数据可导出')
      // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
      await expect(exportMultiSheetExcel(null as any, 'test')).rejects.toThrow('没有数据可导出')
    })

    it('should create workbook with multiple sheets', async () => {
      const xlsx = await import('xlsx')
      // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
      const mockWriteFile: ReturnType<typeof vi.fn> = xlsx.writeFile as any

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
      const xlsx = await import('xlsx')
      // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
      const _mockWriteFile: ReturnType<typeof vi.fn> = xlsx.writeFile as any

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
      const xlsx = await import('xlsx')
      // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
      const mockWriteFile: ReturnType<typeof vi.fn> = xlsx.writeFile as any

      const sheets = [
        // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
        { name: 'NullData', data: null as any },
        { name: 'Good', data: [{ x: 1 }] }
      ]
      await exportMultiSheetExcel(sheets, 'mixed')

      expect(mockXlsxUtils.json_to_sheet).toHaveBeenCalledTimes(1)
      expect(mockWriteFile).toHaveBeenCalledWith(expect.any(Object), 'mixed.xlsx')
    })
  })
})
