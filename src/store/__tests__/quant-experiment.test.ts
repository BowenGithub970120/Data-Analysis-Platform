/**
 * quant-experiment Store 行为测试
 */
import { describe, it, expect, vi, beforeEach } from 'vitest'
import { setActivePinia, createPinia } from 'pinia'

const mockListExperiments = vi.fn()
const mockGetExperiment = vi.fn()
const mockRunExperiment = vi.fn()
const mockRunAiPipeline = vi.fn()
const mockDeleteExperiment = vi.fn()

vi.mock('@/utils/logger', () => ({
  log: vi.fn(),
  warn: vi.fn(),
  error: vi.fn()
}))
vi.mock('@/utils/element', () => ({
  ElMessage: { success: vi.fn(), error: vi.fn(), warning: vi.fn(), info: vi.fn() },
  ElNotification: { success: vi.fn(), error: vi.fn(), warning: vi.fn(), info: vi.fn() },
  ElMessageBox: { confirm: vi.fn(), alert: vi.fn() },
  ElLoading: { service: vi.fn(() => ({ close: vi.fn() })) }
}))
vi.mock('@/router', () => ({
  default: {
    push: vi.fn(),
    replace: vi.fn(),
    currentRoute: { value: { path: '/', query: {} } },
    getRoutes: vi.fn(() => []),
    hasRoute: vi.fn(() => false)
  }
}))

vi.mock('@/repositories/quant-experiment', () => ({
  useQuantExperimentRepository: () => ({
    listExperiments: mockListExperiments,
    getExperiment: mockGetExperiment,
    runExperiment: mockRunExperiment,
    runAiPipeline: mockRunAiPipeline,
    deleteExperiment: mockDeleteExperiment
  })
}))

describe('useQuantExperimentStore', () => {
  let store: ReturnType<
    (typeof import('@/store/modules/quant-experiment'))['useQuantExperimentStore'] // eslint-disable-line @typescript-eslint/consistent-type-imports -- typeof import() 模块类型惯用法
  >

  const mockExperiment = {
    id: 'exp-1',
    name: 'Test Experiment',
    status: 'completed',
    createdAt: '2024-01-01T00:00:00Z'
  }

  beforeEach(async () => {
    setActivePinia(createPinia())
    vi.clearAllMocks()
    mockListExperiments.mockResolvedValue([])
    mockGetExperiment.mockResolvedValue(null)
    mockRunExperiment.mockResolvedValue({})
    mockRunAiPipeline.mockResolvedValue({})
    mockDeleteExperiment.mockResolvedValue(undefined)

    const { useQuantExperimentStore } = await import('@/store/modules/quant-experiment')
    store = useQuantExperimentStore()
  })

  describe('initial state', () => {
    it('should have empty experimentList', () => {
      expect(store.experimentList).toEqual([])
    })

    it('should have null currentExperiment', () => {
      expect(store.currentExperiment).toBeNull()
    })

    it('should have loading as false', () => {
      expect(store.loading).toBe(false)
    })
  })

  describe('fetchExperiments', () => {
    it('should load experiments into state', async () => {
      const experiments = [mockExperiment]
      mockListExperiments.mockResolvedValue(experiments)

      await store.fetchExperiments()

      expect(store.experimentList).toEqual(experiments)
      expect(store.loading).toBe(false)
    })

    it('should set empty list on error', async () => {
      mockListExperiments.mockRejectedValue(new Error('API Error'))

      await store.fetchExperiments()

      expect(store.experimentList).toEqual([])
      expect(store.loading).toBe(false)
    })
  })

  describe('fetchExperiment', () => {
    it('should load single experiment into currentExperiment', async () => {
      mockGetExperiment.mockResolvedValue(mockExperiment)

      const result = await store.fetchExperiment('exp-1')

      expect(result).toEqual(mockExperiment)
      expect(store.currentExperiment).toEqual(mockExperiment)
      expect(store.loading).toBe(false)
    })

    it('should set null and return null on error', async () => {
      mockGetExperiment.mockRejectedValue(new Error('Not found'))

      const result = await store.fetchExperiment('exp-1')

      expect(result).toBeNull()
      expect(store.currentExperiment).toBeNull()
      expect(store.loading).toBe(false)
    })
  })

  describe('runExperiment', () => {
    it('should run experiment and refresh list', async () => {
      const experiments = [mockExperiment]
      mockRunExperiment.mockResolvedValue({ id: 'exp-1' })
      mockListExperiments.mockResolvedValue(experiments)

      const result = await store.runExperiment({ name: 'New Experiment' })

      expect(mockRunExperiment).toHaveBeenCalledWith({ name: 'New Experiment' })
      expect(store.experimentList).toEqual(experiments)
      expect(result).toEqual({ id: 'exp-1' })
    })
  })

  describe('runAiPipeline', () => {
    it('should run AI pipeline and refresh list', async () => {
      const experiments = [mockExperiment]
      mockRunAiPipeline.mockResolvedValue({ pipelineId: 'pipe-1' })
      mockListExperiments.mockResolvedValue(experiments)

      const result = await store.runAiPipeline({ model: 'gpt-4' })

      expect(mockRunAiPipeline).toHaveBeenCalledWith({ model: 'gpt-4' })
      expect(store.experimentList).toEqual(experiments)
      expect(result).toEqual({ pipelineId: 'pipe-1' })
    })
  })

  describe('deleteExperiment', () => {
    it('should delete experiment and refresh list', async () => {
      mockListExperiments.mockResolvedValue([])

      await store.deleteExperiment('exp-1')

      expect(mockDeleteExperiment).toHaveBeenCalledWith('exp-1')
      expect(store.loading).toBe(false)
    })
  })
})
