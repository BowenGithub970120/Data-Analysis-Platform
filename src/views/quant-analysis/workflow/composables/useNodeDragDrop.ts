/**
 * useNodeDragDrop — 节点拖拽创建 + 参数定义表
 * 从 workflow/index.vue 巨石组件拆分
 */

import { computed } from 'vue'
import { useVueFlow } from '@vue-flow/core'
import { useQuantWorkflowStore } from '@/store/modules/quant-workflow'
import type { ParamDef, NodeTypeDefinition } from '../types'

/** 节点参数配置表 */
const nodeParamDefs: Record<string, Record<string, ParamDef>> = {
  stock_data: {
    symbol: { label: '股票代码', type: 'string', placeholder: '000001.SZ' },
    start_date: { label: '开始日期', type: 'string', placeholder: '2024-01-01' },
    end_date: { label: '结束日期', type: 'string', placeholder: '2024-12-31' }
  },
  crypto_data: {
    symbol: { label: '交易对', type: 'string', placeholder: 'BTC/USDT' },
    exchange: { label: '交易所', type: 'select', options: ['binance', 'okx'] }
  },
  technical_factor: {
    indicators: { label: '指标', type: 'string', placeholder: 'SMA,RSI,MACD' }
  },
  fundamental_factor: {
    metrics: { label: '财务指标', type: 'string', placeholder: 'PE,PB,ROE' }
  },
  strategy_node: {
    strategy_id: { label: '策略 ID', type: 'string', placeholder: '输入策略 ID' },
    params: { label: '参数 JSON', type: 'string', placeholder: '{}' }
  },
  regime_filter: {
    method: { label: '识别方法', type: 'select', options: ['hmm', 'rolling'] }
  },
  backtest_node: {
    initial_cash: { label: '初始资金', type: 'number', step: 10000, default: 1000000 },
    commission: { label: '手续费率', type: 'number', step: 0.0001, default: 0.0003 }
  },
  scoring_node: {
    model: { label: '评分模型', type: 'select', options: ['default', 'advanced'] }
  },
  notification_node: {
    channel: { label: '通知渠道', type: 'select', options: ['webhook', 'email', 'telegram'] }
  },
  order_node: {
    exchange: { label: '交易所', type: 'select', options: ['binance', 'okx'] },
    side: { label: '方向', type: 'select', options: ['buy', 'sell'] }
  }
}

/** 静态节点分组（兜底，后端未返回时使用） */
const STATIC_NODE_GROUPS = [
  {
    key: 'data',
    label: '数据源',
    nodes: [
      { type: 'stock_data', label: '股票数据', icon: 'ri-database-2-line' },
      { type: 'crypto_data', label: '加密货币数据', icon: 'ri-bit-coin-line' }
    ]
  },
  {
    key: 'factor',
    label: '因子',
    nodes: [
      { type: 'technical_factor', label: '技术因子', icon: 'ri-flashlight-line' },
      { type: 'fundamental_factor', label: '基本面因子', icon: 'ri-funds-line' }
    ]
  },
  {
    key: 'strategy',
    label: '策略',
    nodes: [
      { type: 'strategy_node', label: '策略执行', icon: 'ri-code-box-line' },
      { type: 'regime_filter', label: '环境过滤', icon: 'ri-pulse-line' }
    ]
  },
  {
    key: 'backtest',
    label: '回测',
    nodes: [
      { type: 'backtest_node', label: '回测引擎', icon: 'ri-flask-line' },
      { type: 'scoring_node', label: '评分引擎', icon: 'ri-trophy-line' }
    ]
  },
  {
    key: 'common',
    label: '通用',
    nodes: [
      { type: 'notification_node', label: '通知', icon: 'ri-notification-3-line' },
      { type: 'order_node', label: '下单', icon: 'ri-shopping-cart-line' }
    ]
  }
] as const

/** 节点分组项 */
export interface NodeGroupItem {
  key: string
  label: string
  nodes: Array<{ type: string; label: string; icon: string }>
}

/** 拖拽数据格式 */
interface DragPayload {
  type: string
  label: string
}

export function useNodeDragDrop() {
  const store = useQuantWorkflowStore()
  const { addNodes, screenToFlowCoordinate } = useVueFlow()

  /** 获取节点参数定义 */
  function getNodeParams(nodeType: string): Record<string, ParamDef> {
    return nodeParamDefs[nodeType] || {}
  }

  /** 合并静态+动态节点分组 */
  const nodeGroups = computed<NodeGroupItem[]>(() => {
    const dynamic = store.nodeTypes
    if (!Array.isArray(dynamic) || dynamic.length === 0) {
      return STATIC_NODE_GROUPS as unknown as NodeGroupItem[]
    }

    const groupMap = new Map<string, NodeGroupItem>()
    // 先填入静态
    for (const g of STATIC_NODE_GROUPS) {
      groupMap.set(g.key, { key: g.key, label: g.label, nodes: [...g.nodes] })
    }

    // 分类标签映射
    const categoryLabelMap: Record<string, string> = {
      data: '数据源',
      factor: '因子',
      strategy: '策略',
      backtest: '回测',
      common: '通用',
      ml: '机器学习',
      dl: '深度学习',
      adapter: '适配器'
    }

    // 再覆盖/追加动态
    for (const n of dynamic) {
      const cat = n.category || 'common'
      if (!groupMap.has(cat)) {
        groupMap.set(cat, { key: cat, label: categoryLabelMap[cat] || cat, nodes: [] })
      }
      const group = groupMap.get(cat)!
      // 避免重复
      if (!group.nodes.some((x) => x.type === n.type)) {
        group.nodes.push({
          type: n.type,
          label: n.label || n.name || n.type,
          icon: n.icon || 'ri-flashlight-line'
        })
      }
    }
    return Array.from(groupMap.values())
  })

  /** 获取节点显示名 */
  function getNodeLabel(type: string): string {
    for (const g of nodeGroups.value) {
      const found = g.nodes.find((n) => n.type === type)
      if (found) return found.label
    }
    return type
  }

  /** 拖拽开始 */
  function onDragStart(event: DragEvent, node: { type: string; label: string; icon: string }) {
    if (!event.dataTransfer) return
    event.dataTransfer.setData(
      'application/vueflow',
      JSON.stringify({ type: node.type, label: node.label })
    )
    event.dataTransfer.effectAllowed = 'move'
  }

  /** 拖拽经过 */
  function onDragOver(event: DragEvent) {
    event.preventDefault()
    if (event.dataTransfer) {
      event.dataTransfer.dropEffect = 'move'
    }
  }

  /** 拖拽放下：创建新节点 */
  function onDrop(event: DragEvent) {
    event.preventDefault()
    const raw = event.dataTransfer?.getData('application/vueflow')
    if (!raw) return

    let parsed: DragPayload
    try {
      parsed = JSON.parse(raw) as DragPayload
    } catch (error: unknown) {
      console.error('[useNodeDragDrop->raw] error:', error)
      return
    }

    const { type, label } = parsed
    const position = screenToFlowCoordinate({ x: event.clientX, y: event.clientY })

    // 初始化节点参数默认值
    const defaultData: Record<string, unknown> = { label, nodeType: type }
    const params = nodeParamDefs[type]
    if (params) {
      for (const [key, def] of Object.entries(params)) {
        defaultData[key] = def.default ?? ''
      }
    }

    const newNode = {
      id: `${Date.now()}-${Math.random().toString(36).slice(2, 7)}`,
      type: 'default',
      position,
      label: label,
      data: defaultData
    }

    addNodes([newNode])
  }

  return {
    nodeGroups,
    getNodeParams,
    getNodeLabel,
    onDragStart,
    onDragOver,
    onDrop
  }
}
