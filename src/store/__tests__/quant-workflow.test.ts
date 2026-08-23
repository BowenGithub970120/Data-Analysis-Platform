/**
 * quant-workflow Store 行为测试
 */
import { describe, it, expect, vi, beforeEach } from 'vitest'
import { setActivePinia, createPinia } from 'pinia'

const mockListWorkflows = vi.fn()
const mockCreateWorkflow = vi.fn()
const mockUpdateWorkflow = vi.fn()
const mockRunWorkflow = vi.fn()
const mockGetWorkflowRun = vi.fn()
const mockListNodeTypes = vi.fn()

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

vi.mock('@/repositories/quant-workflow', () => ({
  useQuantWorkflowRepository: () => ({
    listWorkflows: mockListWorkflows,
    createWorkflow: mockCreateWorkflow,
    updateWorkflow: mockUpdateWorkflow,
    runWorkflow: mockRunWorkflow,
    getWorkflowRun: mockGetWorkflowRun,
    listNodeTypes: mockListNodeTypes
  })
}))

describe('useQuantWorkflowStore', () => {
  let store: ReturnType<(typeof import('@/store/modules/quant-workflow'))['useQuantWorkflowStore']> // eslint-disable-line @typescript-eslint/consistent-type-imports -- typeof import() 模块类型惯用法

  const mockWorkflow = {
    id: 'wf-1',
    name: 'Test Workflow',
    nodes: [],
    edges: [],
    createdAt: '2024-01-01T00:00:00Z'
  }

  const mockWorkflowRun = {
    id: 'run-1',
    workflowId: 'wf-1',
    status: 'running' as const,
    createdAt: '2024-01-01T00:00:00Z'
  }

  beforeEach(async () => {
    setActivePinia(createPinia())
    vi.clearAllMocks()
    mockListWorkflows.mockResolvedValue([])
    mockCreateWorkflow.mockResolvedValue(null)
    mockUpdateWorkflow.mockResolvedValue(null)
    mockRunWorkflow.mockResolvedValue(null)
    mockGetWorkflowRun.mockResolvedValue(null)
    mockListNodeTypes.mockResolvedValue([])

    const { useQuantWorkflowStore } = await import('@/store/modules/quant-workflow')
    store = useQuantWorkflowStore()
  })

  describe('initial state', () => {
    it('should have empty workflowList', () => {
      expect(store.workflowList).toEqual([])
    })

    it('should have null currentWorkflow', () => {
      expect(store.currentWorkflow).toBeNull()
    })

    it('should have null runStatus', () => {
      expect(store.runStatus).toBeNull()
    })

    it('should have loading as false', () => {
      expect(store.loading).toBe(false)
    })

    it('should have empty flowNodes', () => {
      expect(store.flowNodes).toEqual([])
    })

    it('should have empty flowEdges', () => {
      expect(store.flowEdges).toEqual([])
    })

    it('should have empty nodeTypes', () => {
      expect(store.nodeTypes).toEqual([])
    })

    it('should have isDirty as false', () => {
      expect(store.isDirty).toBe(false)
    })
  })

  describe('dirty tracking', () => {
    it('should mark dirty', () => {
      store.markDirty()
      expect(store.isDirty).toBe(true)
    })

    it('should mark clean', () => {
      store.markDirty()
      store.markClean()
      expect(store.isDirty).toBe(false)
    })
  })

  describe('fetchWorkflows', () => {
    it('should load workflows into state', async () => {
      const workflows = [mockWorkflow]
      mockListWorkflows.mockResolvedValue(workflows)

      await store.fetchWorkflows()

      expect(store.workflowList).toEqual(workflows)
      expect(store.loading).toBe(false)
    })

    it('should set empty list on error', async () => {
      mockListWorkflows.mockRejectedValue(new Error('API Error'))

      await store.fetchWorkflows()

      expect(store.workflowList).toEqual([])
      expect(store.loading).toBe(false)
    })
  })

  describe('saveWorkflow', () => {
    it('should create a new workflow (no id)', async () => {
      mockCreateWorkflow.mockResolvedValue({ ...mockWorkflow, id: 'wf-new' })
      mockListWorkflows.mockResolvedValue([{ ...mockWorkflow, id: 'wf-new' }])

      await store.saveWorkflow({ name: 'New Workflow' })

      expect(mockCreateWorkflow).toHaveBeenCalled()
      expect(store.currentWorkflow).toEqual({ ...mockWorkflow, id: 'wf-new' })
      expect(store.isDirty).toBe(false)
    })

    it('should update existing workflow (with id)', async () => {
      mockUpdateWorkflow.mockResolvedValue({ ...mockWorkflow, name: 'Updated' })
      mockListWorkflows.mockResolvedValue([{ ...mockWorkflow, name: 'Updated' }])

      await store.saveWorkflow({ id: 'wf-1', name: 'Updated Workflow' })

      expect(mockUpdateWorkflow).toHaveBeenCalledWith('wf-1', expect.any(Object))
      expect(store.isDirty).toBe(false)
    })
  })

  describe('runWorkflow', () => {
    it('should run current workflow', async () => {
      // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
      store.currentWorkflow = { ...mockWorkflow } as any
      mockRunWorkflow.mockResolvedValue(mockWorkflowRun)

      await store.runWorkflow()

      expect(mockRunWorkflow).toHaveBeenCalledWith('wf-1')
      expect(store.runStatus).toEqual(mockWorkflowRun)
    })

    it('should not run if no current workflow', async () => {
      store.currentWorkflow = null

      await store.runWorkflow()

      expect(mockRunWorkflow).not.toHaveBeenCalled()
    })
  })

  describe('fetchWorkflowRun', () => {
    it('should fetch run status', async () => {
      mockGetWorkflowRun.mockResolvedValue(mockWorkflowRun)

      await store.fetchWorkflowRun('run-1')

      expect(mockGetWorkflowRun).toHaveBeenCalledWith('run-1')
      expect(store.runStatus).toEqual(mockWorkflowRun)
    })

    it('should set null on error', async () => {
      mockGetWorkflowRun.mockRejectedValue(new Error('Not found'))

      await store.fetchWorkflowRun('run-1')

      expect(store.runStatus).toBeNull()
    })
  })

  describe('loadNodeTypes', () => {
    it('should load node types', async () => {
      const types = [
        { type: 'dataSource', label: '数据源', category: 'input' },
        { type: 'indicator', label: '指标', category: 'compute' }
      ]
      mockListNodeTypes.mockResolvedValue(types)

      await store.loadNodeTypes()

      expect(store.nodeTypes).toEqual(types)
    })

    it('should set empty on error', async () => {
      mockListNodeTypes.mockRejectedValue(new Error('Not implemented'))

      await store.loadNodeTypes()

      expect(store.nodeTypes).toEqual([])
    })
  })

  describe('loadFromWorkflow', () => {
    it('should load nodes and edges from currentWorkflow', () => {
      const node1 = { id: 'n1', type: 'dataSource', position: { x: 0, y: 0 }, data: {} }
      const edge1 = { id: 'e1', source: 'n1', target: 'n2' }

      store.currentWorkflow = {
        ...mockWorkflow,
        nodes: [node1],
        edges: [edge1]
        // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
      } as any

      store.loadFromWorkflow()

      expect(store.flowNodes).toEqual([node1])
      expect(store.flowEdges).toEqual([edge1])
    })

    it('should clear flowNodes/flowEdges when currentWorkflow is null', () => {
      store.flowNodes = [{ id: 'n1', type: 'test', position: { x: 0, y: 0 }, data: {} }]
      store.flowEdges = [{ id: 'e1', source: 'n1', target: 'n2' }]
      store.currentWorkflow = null

      store.loadFromWorkflow()

      expect(store.flowNodes).toEqual([])
      expect(store.flowEdges).toEqual([])
    })

    it('should handle missing nodes/edges gracefully', () => {
      // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
      store.currentWorkflow = { ...mockWorkflow } as any
      store.flowNodes = [{ id: 'old', type: 'test', position: { x: 0, y: 0 }, data: {} }]

      store.loadFromWorkflow()

      expect(store.flowNodes).toEqual([])
      expect(store.flowEdges).toEqual([])
    })
  })
})
