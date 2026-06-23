/**
 * useWorkflowCanvas — 画布编排 Facade
 * 聚合 useWorkflowActions + useNodeDragDrop + useNodeOutput，
 * 并补充纯画布状态（连接校验、选中节点、快捷键等）
 */

import { ref, computed, onMounted, onBeforeUnmount } from 'vue'
import { useVueFlow } from '@vue-flow/core'
import { useQuantWorkflowStore } from '@/store/modules/quant-workflow'
import { useWorkflowActions } from './useWorkflowActions'
import { useNodeDragDrop } from './useNodeDragDrop'
import { useNodeOutput } from './useNodeOutput'

/** 连接端口类型 */
type PortType = 'data_out' | 'signal_out' | 'data_in' | 'signal_in'

interface PortInfo {
  id: string
  type: PortType
  label: string
}

interface NodePortInfo {
  inputs: PortInfo[]
  outputs: PortInfo[]
}

export function useWorkflowCanvas() {
  const store = useQuantWorkflowStore()
  const { removeNodes, onConnect, addEdges, getSelectedNodes } = useVueFlow()

  // ── 子 Composable ──
  const actions = useWorkflowActions()
  const dragDrop = useNodeDragDrop()
  const nodeOutput = useNodeOutput()

  // ── 画布状态 ──
  const expandedGroups = ref<string[]>(['data', 'factor', 'strategy', 'backtest'])
  const selectedFlowNode = computed(() => {
    const sel = getSelectedNodes.value
    return sel.length > 0 ? sel[0] : null
  })

  /** 节点端口信息 */
  function getNodePortInfo(_nodeType: string): NodePortInfo {
    return {
      inputs: [{ id: 'data_in', type: 'data_in', label: '数据输入' }],
      outputs: [{ id: 'data_out', type: 'data_out', label: '数据输出' }]
    }
  }

  /** 端口类型中文标签 */
  function getPortTypeLabel(portType: string): string {
    const map: Record<string, string> = {
      data_in: '数据输入',
      data_out: '数据输出',
      signal_in: '信号输入',
      signal_out: '信号输出'
    }
    return map[portType] || portType
  }

  /** 连接校验 */
  function onConnectHandler(params: {
    source: string
    target: string
    sourceHandle?: string | null
    targetHandle?: string | null
  }) {
    addEdges([
      {
        id: `e-${params.source}-${params.target}`,
        source: params.source,
        target: params.target,
        sourceHandle: params.sourceHandle,
        targetHandle: params.targetHandle,
        type: 'smoothstep',
        animated: true
      }
    ])
    store.markDirty()
  }

  // 注册连接事件
  onConnect(onConnectHandler)

  /** 选中节点点击 */
  function onNodeClick(_event: { node: unknown }) {
    // 由 VueFlow 自动处理选中
  }

  /** 删除选中节点 */
  function removeSelectedNode() {
    const sel = getSelectedNodes.value
    if (sel.length > 0) {
      removeNodes(sel)
      store.markDirty()
    }
  }

  /** 清空画布 */
  function clearCanvas() {
    store.flowNodes = []
    store.flowEdges = []
    store.markDirty()
  }

  // ── 快捷键 ──
  function handleKeydown(e: KeyboardEvent) {
    if ((e.ctrlKey || e.metaKey) && e.key === 's') {
      e.preventDefault()
      actions.saveCurrentWorkflow()
    }
    if (e.key === 'Delete' || e.key === 'Backspace') {
      if (selectedFlowNode.value) {
        removeSelectedNode()
      }
    }
  }

  function handleBeforeUnload(e: BeforeUnloadEvent) {
    if (store.isDirty) {
      e.preventDefault()
    }
  }

  onMounted(() => {
    document.addEventListener('keydown', handleKeydown)
    window.addEventListener('beforeunload', handleBeforeUnload)
  })

  onBeforeUnmount(() => {
    document.removeEventListener('keydown', handleKeydown)
    window.removeEventListener('beforeunload', handleBeforeUnload)
  })

  return {
    // 连接校验
    onConnectHandler,
    // 节点端口
    getNodePortInfo,
    getPortTypeLabel,
    getNodeParams: dragDrop.getNodeParams,
    // 节点分组
    nodeGroups: dragDrop.nodeGroups,
    expandedGroups,
    // 选中节点
    selectedFlowNode,
    onNodeClick,
    removeSelectedNode,
    // 拖拽
    onDragStart: dragDrop.onDragStart,
    onDragOver: dragDrop.onDragOver,
    onDrop: dragDrop.onDrop,
    // 画布
    clearCanvas,
    saveCurrentWorkflow: actions.saveCurrentWorkflow,
    // 校验
    validateResult: actions.validateResult,
    showValidateDialog: actions.showValidateDialog,
    isValidating: actions.isValidating,
    validateCurrentWorkflow: actions.validateCurrentWorkflow,
    // 快捷键
    handleKeydown,
    handleBeforeUnload,
    // 节点输出
    nodeOutputDrawerVisible: nodeOutput.nodeOutputDrawerVisible,
    nodeOutputData: nodeOutput.nodeOutputData,
    nodeOutputChartEls: nodeOutput.nodeOutputChartEls,
    nodeOutputItems: nodeOutput.nodeOutputItems,
    isObjectOutput: nodeOutput.isObjectOutput,
    flattenOutput: nodeOutput.flattenOutput,
    formatOutputValue: nodeOutput.formatOutputValue,
    formatJsonOutput: nodeOutput.formatJsonOutput,
    viewRunOutput: nodeOutput.viewRunOutput,
    viewLastRunOutput: nodeOutput.viewLastRunOutput,
    renderNodeOutputCharts: nodeOutput.renderNodeOutputCharts
  }
}
