/**
 * cattle-global composables 单元测试
 *
 * 覆盖 composables/ 下的组合式函数纯逻辑：
 * - useMjoPhaseData: MJO 相位数据处理、buildOption、cloneOption
 * - use-midstream-shared: t 翻译、groupBy、groupStack
 * - use-export: buildExportFileName（通过 handleExportCommand 间接验证）
 */
import { describe, it, expect, vi, beforeEach } from 'vitest'
import { ref } from 'vue'

// ── Mock 依赖 ──────────────────────────────────────────────────────────────────
// Mock dayjs 以保证文件名时间戳稳定。
// 注意：@/utils/time/format.ts 在模块顶层调用 dayjs.extend(utc/timezone)，
// 桩必须带 extend 方法，否则该测试文件收集期即抛 "default.extend is not a function"。
vi.mock('dayjs', () => {
  const mockDayjs = Object.assign(
    () => ({
      format: (fmt: string) => {
        if (fmt === 'YYYY-MM-DD') return '2024-01-15'
        if (fmt === 'YYYYMMDD_HHmmss') return '20240115_120000'
        if (fmt === 'YYYY-MM-DD HH:mm:ss') return '2024-01-15 12:00:00'
        return '2024-01-15'
      }
    }),
    { extend: () => undefined }
  )
  return { default: mockDayjs }
})

// Mock html2canvas & jsPDF（use-export 依赖）
vi.mock('html2canvas', () => ({
  default: vi.fn(async () => ({
    width: 800,
    height: 600,
    toBlob: (cb: (b: Blob | null) => void) => cb(new Blob([''], { type: 'image/png' })),
    toDataURL: () => 'data:image/png;base64,mock'
  }))
}))

vi.mock('jspdf', () => ({
  jsPDF: vi.fn(() => ({
    internal: { pageSize: { getWidth: () => 210, getHeight: () => 297 } },
    addImage: vi.fn(),
    save: vi.fn()
  }))
}))

// Mock element-plus ElMessage
vi.mock('element-plus', () => ({
  ElMessage: { error: vi.fn(), success: vi.fn(), warning: vi.fn() }
}))

// Mock color-sanitize
vi.mock('../utils/color-sanitize', () => ({
  sanitizeClone: vi.fn()
}))

// ── 导入被测模块 ───────────────────────────────────────────────────────────────
import { useMjoPhaseData, MJO_PHASE_LABELS } from '../composables/use-mjo-phase-data'
import { t, groupBy, groupStack } from '../composables/use-midstream-shared'
import { useExport } from '../composables/use-export'
import type { ClimateData } from '@/types/cattle-global'

// ═══════════════════════════════════════════════════════════════════════════════
// 1. useMjoPhaseData
// ═══════════════════════════════════════════════════════════════════════════════
describe('useMjoPhaseData', () => {
  describe('MJO_PHASE_LABELS 常量', () => {
    it('包含 8 个相位标签', () => {
      expect(Object.keys(MJO_PHASE_LABELS)).toHaveLength(8)
    })

    it('每个相位都有中文描述', () => {
      for (let i = 1; i <= 8; i++) {
        expect(MJO_PHASE_LABELS[i]).toBeTruthy()
        expect(typeof MJO_PHASE_LABELS[i]).toBe('string')
      }
    })

    it('相位 1 是西非/大西洋', () => {
      expect(MJO_PHASE_LABELS[1]).toBe('西非/大西洋')
    })

    it('相位 8 是东太平洋/南美', () => {
      expect(MJO_PHASE_LABELS[8]).toBe('东太平洋/南美')
    })
  })

  describe('hasData 计算属性', () => {
    it('无数据时返回 false', () => {
      const data = ref<ClimateData>({ mjoRmm: [] } as unknown as ClimateData)
      const { hasData } = useMjoPhaseData(() => data.value)
      expect(hasData.value).toBe(false)
    })

    it('有数据时返回 true', () => {
      const data = ref<ClimateData>({
        mjoRmm: [{ date: '2024-01-01', rmm1: 1, rmm2: 0.5, phase: 1, amplitude: 1.1 }]
      } as unknown as ClimateData)
      const { hasData } = useMjoPhaseData(() => data.value)
      expect(hasData.value).toBe(true)
    })

    it('mjoRmm 为 undefined 时返回 false', () => {
      const data = ref<ClimateData>({} as ClimateData)
      const { hasData } = useMjoPhaseData(() => data.value)
      expect(hasData.value).toBe(false)
    })
  })

  describe('latestAmplitude / latestPhase 计算属性', () => {
    it('空数据时返回 null', () => {
      const data = ref<ClimateData>({ mjoRmm: [] } as unknown as ClimateData)
      const { latestAmplitude, latestPhase } = useMjoPhaseData(() => data.value)
      expect(latestAmplitude.value).toBeNull()
      expect(latestPhase.value).toBeNull()
    })

    it('返回按日期排序后最后一个点的振幅和相位', () => {
      const data = ref<ClimateData>({
        mjoRmm: [
          { date: '2024-01-03', rmm1: 1, rmm2: 0.5, phase: 3, amplitude: 1.3 },
          { date: '2024-01-01', rmm1: 0.5, rmm2: 0.3, phase: 1, amplitude: 0.6 },
          { date: '2024-01-02', rmm1: 0.8, rmm2: 0.4, phase: 2, amplitude: 0.9 }
        ]
      } as unknown as ClimateData)
      const { latestAmplitude, latestPhase } = useMjoPhaseData(() => data.value)
      expect(latestAmplitude.value).toBe(1.3)
      expect(latestPhase.value).toBe(3)
    })
  })

  describe('buildOption', () => {
    it('空数据返回空对象', () => {
      const data = ref<ClimateData>({ mjoRmm: [] } as unknown as ClimateData)
      const { buildOption } = useMjoPhaseData(() => data.value)
      const opt = buildOption()
      expect(opt).toEqual({})
    })

    it('有数据时返回包含 series 的 ECharts option', () => {
      const data = ref<ClimateData>({
        mjoRmm: [{ date: '2024-01-01', rmm1: 1, rmm2: 0.5, phase: 1, amplitude: 1.1 }]
      } as unknown as ClimateData)
      const { buildOption } = useMjoPhaseData(() => data.value)
      const opt = buildOption()
      expect(opt).toHaveProperty('series')
      // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
      expect(Array.isArray((opt as any).series)).toBe(true)
      // series 应包含：单位圆、8条分区线、分区标签、散点、高亮点
      // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
      expect((opt as any).series.length).toBeGreaterThanOrEqual(4)
    })

    it('option 包含 xAxis 和 yAxis 配置', () => {
      const data = ref<ClimateData>({
        mjoRmm: [{ date: '2024-01-01', rmm1: 1, rmm2: 0.5, phase: 1, amplitude: 1.1 }]
      } as unknown as ClimateData)
      const { buildOption } = useMjoPhaseData(() => data.value)
      // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
      const opt = buildOption() as any
      expect(opt.xAxis).toBeDefined()
      expect(opt.yAxis).toBeDefined()
      expect(opt.xAxis.min).toBe(-3.5)
      expect(opt.xAxis.max).toBe(3.5)
    })

    it('tooltip formatter 返回格式化字符串', () => {
      const data = ref<ClimateData>({
        mjoRmm: [{ date: '2024-01-01', rmm1: 1, rmm2: 0.5, phase: 1, amplitude: 1.1 }]
      } as unknown as ClimateData)
      const { buildOption } = useMjoPhaseData(() => data.value)
      // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
      const opt = buildOption() as any
      const tooltipFormatter = opt.tooltip?.formatter
      expect(typeof tooltipFormatter).toBe('function')

      const result = tooltipFormatter({
        data: { date: '2024-01-01', phase: 1, amplitude: 1.1, value: [1, 0.5] }
      })
      expect(result).toContain('2024-01-01')
      expect(result).toContain('RMM1')
      expect(result).toContain('西非/大西洋')
    })
  })

  describe('cloneOption', () => {
    it('深拷贝 option 对象', () => {
      const data = ref<ClimateData>({ mjoRmm: [] } as unknown as ClimateData)
      const { cloneOption } = useMjoPhaseData(() => data.value)
      // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
      const original = { a: 1, b: { c: 2 } } as any
      const cloned = cloneOption(original)
      expect(cloned).toEqual(original)
      expect(cloned).not.toBe(original)
      expect(cloned.b).not.toBe(original.b)
    })

    it('null/非对象直接返回', () => {
      const data = ref<ClimateData>({ mjoRmm: [] } as unknown as ClimateData)
      const { cloneOption } = useMjoPhaseData(() => data.value)
      // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
      expect(cloneOption(null as any)).toBeNull()
      // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
      expect(cloneOption('string' as any)).toBe('string')
    })
  })

  describe('downloadCsv', () => {
    it('空数据时不执行下载', () => {
      const data = ref<ClimateData>({ mjoRmm: [] } as unknown as ClimateData)
      const { downloadCsv } = useMjoPhaseData(() => data.value)
      const createElementSpy = vi.spyOn(document, 'createElement')
      downloadCsv()
      expect(createElementSpy).not.toHaveBeenCalledWith('a')
      createElementSpy.mockRestore()
    })

    it('有数据时触发下载', () => {
      const data = ref<ClimateData>({
        mjoRmm: [{ date: '2024-01-01', rmm1: 1, rmm2: 0.5, phase: 1, amplitude: 1.1 }]
      } as unknown as ClimateData)
      const { downloadCsv } = useMjoPhaseData(() => data.value)
      const clickSpy = vi.fn()
      const createElementSpy = vi
        .spyOn(document, 'createElement')
        // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
        .mockReturnValue({ click: clickSpy, href: '', download: '' } as any)
      vi.spyOn(URL, 'createObjectURL').mockReturnValue('blob:url')
      vi.spyOn(URL, 'revokeObjectURL').mockImplementation(() => {})

      downloadCsv()
      expect(clickSpy).toHaveBeenCalled()
      createElementSpy.mockRestore()
    })
  })
})

// ═══════════════════════════════════════════════════════════════════════════════
// 2. use-midstream-shared: t, groupBy, groupStack
// ═══════════════════════════════════════════════════════════════════════════════
describe('use-midstream-shared', () => {
  describe('t (翻译 helper)', () => {
    it('返回已知键的翻译', () => {
      expect(t('Beef')).toBe('牛肉')
      expect(t('Veal')).toBe('小牛肉')
    })

    it('未知键返回原值', () => {
      expect(t('UnknownKey')).toBe('UnknownKey')
    })

    it('中文键在映射表中返回翻译', () => {
      expect(t('牛肉总计')).toBe('牛肉总计')
    })
  })

  describe('groupBy', () => {
    it('按 key 函数分组', () => {
      const arr = [
        { cat: 'A', val: 1 },
        { cat: 'A', val: 2 },
        { cat: 'B', val: 3 }
      ]
      const result = groupBy(
        arr,
        (x) => x.cat,
        (x) => x.val
      )
      expect(result.get('A')).toEqual([1, 2])
      expect(result.get('B')).toEqual([3])
    })

    it('空数组返回空 Map', () => {
      const result = groupBy(
        [],
        () => '',
        () => 0
      )
      expect(result.size).toBe(0)
    })

    it('不同 key 分到不同组', () => {
      const arr = [
        { cat: 'X', val: 10 },
        { cat: 'Y', val: 20 },
        { cat: 'X', val: 30 }
      ]
      const result = groupBy(
        arr,
        (x) => x.cat,
        (x) => x.val
      )
      expect(result.size).toBe(2)
      expect(result.get('X')).toEqual([10, 30])
      expect(result.get('Y')).toEqual([20])
    })
  })

  describe('groupStack', () => {
    it('按日期和分类堆叠数值', () => {
      const arr = [
        { date: '2024-01', cat: 'A', val: 10 },
        { date: '2024-01', cat: 'B', val: 20 },
        { date: '2024-02', cat: 'A', val: 15 }
      ]
      const result = groupStack(
        // eslint-disable-next-line @typescript-eslint/no-explicit-any -- API 数据行（schema 未知，raw 行边界）
        arr as any[],
        // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
        (x: any) => x.cat,
        // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
        (x: any) => x.val
      )
      expect(result).toHaveLength(2)
      const jan = result.find((r) => r.date === '2024-01')
      expect(jan?.categories).toEqual({ A: 10, B: 20 })
      const feb = result.find((r) => r.date === '2024-02')
      expect(feb?.categories).toEqual({ A: 15 })
    })

    it('相同日期相同分类累加', () => {
      const arr = [
        { date: '2024-01', cat: 'A', val: 10 },
        { date: '2024-01', cat: 'A', val: 5 }
      ]
      const result = groupStack(
        // eslint-disable-next-line @typescript-eslint/no-explicit-any -- API 数据行（schema 未知，raw 行边界）
        arr as any[],
        // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
        (x: any) => x.cat,
        // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
        (x: any) => x.val
      )
      expect(result).toHaveLength(1)
      expect(result[0].categories.A).toBe(15)
    })

    it('空数组返回空数组', () => {
      const result = groupStack(
        [],
        () => '',
        () => 0
      )
      expect(result).toEqual([])
    })
  })
})

// ═══════════════════════════════════════════════════════════════════════════════
// 3. useExport: buildExportFileName（通过 handleExportCommand 间接验证）
// ═══════════════════════════════════════════════════════════════════════════════
describe('useExport', () => {
  beforeEach(() => {
    vi.clearAllMocks()
  })

  it('返回 isExporting 初始值 false', () => {
    const exportRef = ref<HTMLElement | null>(null)
    const { isExporting } = useExport(exportRef, () => '测试标签')
    expect(isExporting.value).toBe(false)
  })

  it('handleExportCommand 对未知格式调用 ElMessage.warning', async () => {
    const exportRef = ref<HTMLElement | null>(null)
    const { handleExportCommand } = useExport(exportRef, () => '测试标签')
    await handleExportCommand('unknown')
    const { ElMessage } = await import('element-plus')
    expect(ElMessage.warning).toHaveBeenCalledWith('未知导出格式：unknown')
  })

  it('handleExportCommand 导出 html 时数据区域不存在则报错', async () => {
    const exportRef = ref<HTMLElement | null>(null)
    // Mock querySelector 返回 null
    const querySpy = vi.spyOn(document, 'querySelector').mockReturnValue(null)
    const { handleExportCommand } = useExport(exportRef, () => '测试标签')
    await handleExportCommand('html')
    const { ElMessage } = await import('element-plus')
    expect(ElMessage.error).toHaveBeenCalled()
    querySpy.mockRestore()
  })

  it('handleExportCommand 重复调用时跳过（isExporting 锁）', async () => {
    const exportRef = ref<HTMLElement | null>(null)
    const querySpy = vi.spyOn(document, 'querySelector').mockReturnValue(null)
    const { handleExportCommand, isExporting } = useExport(exportRef, () => '测试标签')
    // 手动设置锁
    isExporting.value = true
    await handleExportCommand('html')
    const { ElMessage } = await import('element-plus')
    // warning 不应被调用（因为直接 return 了）
    expect(ElMessage.warning).not.toHaveBeenCalled()
    querySpy.mockRestore()
  })
})
