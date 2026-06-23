/**
 * 工作流节点端口类型系统
 * ========================
 * 定义每种节点的输入/输出端口类型，
 * 用于 onConnect 校验：防止逻辑错误的连接（如 backtest 输出直接连 stock_data 输入）。
 */

/** 端口数据类型枚举 */
export enum PortType {
  /** 股票/OHLCV 行情数据 */
  STOCK_DATA = 'stock_data',
  /** 加密货币行情数据 */
  CRYPTO_DATA = 'crypto_data',
  /** 技术因子数据 */
  FACTOR_DATA = 'factor_data',
  /** 基本面因子数据 */
  FUNDAMENTAL_DATA = 'fundamental_data',
  /** 策略配置 / 信号 */
  STRATEGY_CONFIG = 'strategy_config',
  /** 环境识别结果 */
  REGIME_RESULT = 'regime_result',
  /** 回测结果 */
  BACKTEST_RESULT = 'backtest_result',
  /** 评分结果 */
  SCORE_RESULT = 'score_result',
  /** 交易信号 */
  SIGNAL = 'signal',
  /** 投资组合 */
  PORTFOLIO = 'portfolio',
  /** 订单指令 */
  ORDER = 'order',
  /** 通知消息 */
  NOTIFICATION = 'notification',
  /** 通用数据（通配，可连接任何输入） */
  ANY = 'any'
}

/** 端口定义 */
export interface PortDef {
  /** 端口 ID（在 handle 中的标识） */
  id: string
  /** 端口显示名 */
  label: string
  /** 端口数据类型 */
  type: PortType
}

/** 节点端口映射 */
export interface NodePortDef {
  /** 节点类型（对应 nodeType 字段） */
  nodeType: string
  /** 输入端口 */
  inputs: PortDef[]
  /** 输出端口 */
  outputs: PortDef[]
}

/**
 * 各节点的端口定义表
 * ================
 * key = nodeType（与 workflow/index.vue 中的 STATIC_NODE_GROUPS 一致）
 */
export const NODE_PORT_MAP: Record<string, NodePortDef> = {
  stock_data: {
    nodeType: 'stock_data',
    inputs: [],
    outputs: [{ id: 'out', label: '股票数据', type: PortType.STOCK_DATA }]
  },
  crypto_data: {
    nodeType: 'crypto_data',
    inputs: [],
    outputs: [{ id: 'out', label: '加密货币数据', type: PortType.CRYPTO_DATA }]
  },
  technical_factor: {
    nodeType: 'technical_factor',
    inputs: [
      { id: 'stock_in', label: '行情数据', type: PortType.STOCK_DATA },
      { id: 'crypto_in', label: '行情数据(加密)', type: PortType.CRYPTO_DATA }
    ],
    outputs: [{ id: 'out', label: '技术因子', type: PortType.FACTOR_DATA }]
  },
  fundamental_factor: {
    nodeType: 'fundamental_factor',
    inputs: [{ id: 'stock_in', label: '行情数据', type: PortType.STOCK_DATA }],
    outputs: [{ id: 'out', label: '基本面因子', type: PortType.FUNDAMENTAL_DATA }]
  },
  strategy_node: {
    nodeType: 'strategy_node',
    inputs: [
      { id: 'factor_in', label: '因子数据', type: PortType.FACTOR_DATA },
      { id: 'fundamental_in', label: '基本面因子', type: PortType.FUNDAMENTAL_DATA },
      { id: 'signal_in', label: '信号', type: PortType.SIGNAL },
      { id: 'regime_in', label: '环境', type: PortType.REGIME_RESULT }
    ],
    outputs: [{ id: 'out', label: '策略信号', type: PortType.STRATEGY_CONFIG }]
  },
  regime_filter: {
    nodeType: 'regime_filter',
    inputs: [
      { id: 'stock_in', label: '行情数据', type: PortType.STOCK_DATA },
      { id: 'crypto_in', label: '行情数据(加密)', type: PortType.CRYPTO_DATA }
    ],
    outputs: [{ id: 'out', label: '环境识别', type: PortType.REGIME_RESULT }]
  },
  backtest_node: {
    nodeType: 'backtest_node',
    inputs: [
      { id: 'strategy_in', label: '策略配置', type: PortType.STRATEGY_CONFIG },
      { id: 'stock_in', label: '行情数据', type: PortType.STOCK_DATA }
    ],
    outputs: [{ id: 'out', label: '回测结果', type: PortType.BACKTEST_RESULT }]
  },
  scoring_node: {
    nodeType: 'scoring_node',
    inputs: [{ id: 'backtest_in', label: '回测结果', type: PortType.BACKTEST_RESULT }],
    outputs: [{ id: 'out', label: '评分结果', type: PortType.SCORE_RESULT }]
  },
  notification_node: {
    nodeType: 'notification_node',
    inputs: [
      { id: 'signal_in', label: '信号', type: PortType.SIGNAL },
      { id: 'strategy_in', label: '策略配置', type: PortType.STRATEGY_CONFIG },
      { id: 'order_in', label: '订单', type: PortType.ORDER },
      { id: 'any_in', label: '任意数据', type: PortType.ANY }
    ],
    outputs: []
  },
  order_node: {
    nodeType: 'order_node',
    inputs: [
      { id: 'signal_in', label: '交易信号', type: PortType.SIGNAL },
      { id: 'strategy_in', label: '策略配置', type: PortType.STRATEGY_CONFIG }
    ],
    outputs: [{ id: 'out', label: '订单', type: PortType.ORDER }]
  }
}

/**
 * 端口兼容性规则
 * ==============
 * 定义哪些输出端口类型可以连接到哪些输入端口类型。
 * key = 输出端口类型, value = 兼容的输入端口类型集合
 */
export const PORT_COMPATIBILITY: Record<PortType, PortType[]> = {
  [PortType.STOCK_DATA]: [PortType.STOCK_DATA, PortType.ANY],
  [PortType.CRYPTO_DATA]: [PortType.CRYPTO_DATA, PortType.ANY],
  [PortType.FACTOR_DATA]: [PortType.FACTOR_DATA, PortType.ANY],
  [PortType.FUNDAMENTAL_DATA]: [PortType.FUNDAMENTAL_DATA, PortType.ANY],
  [PortType.STRATEGY_CONFIG]: [PortType.STRATEGY_CONFIG, PortType.ANY],
  [PortType.REGIME_RESULT]: [PortType.REGIME_RESULT, PortType.ANY],
  [PortType.BACKTEST_RESULT]: [PortType.BACKTEST_RESULT, PortType.SCORE_RESULT, PortType.ANY],
  [PortType.SCORE_RESULT]: [PortType.SCORE_RESULT, PortType.ANY],
  [PortType.SIGNAL]: [PortType.SIGNAL, PortType.ANY],
  [PortType.PORTFOLIO]: [PortType.PORTFOLIO, PortType.ANY],
  [PortType.ORDER]: [PortType.ORDER, PortType.ANY],
  [PortType.NOTIFICATION]: [PortType.NOTIFICATION, PortType.ANY],
  [PortType.ANY]: Object.values(PortType) // ANY 输出可连任何输入
}

/** 端口类型显示名映射 */
export const PORT_TYPE_LABELS: Record<PortType, string> = {
  [PortType.STOCK_DATA]: '股票数据',
  [PortType.CRYPTO_DATA]: '加密货币数据',
  [PortType.FACTOR_DATA]: '因子数据',
  [PortType.FUNDAMENTAL_DATA]: '基本面因子',
  [PortType.STRATEGY_CONFIG]: '策略配置',
  [PortType.REGIME_RESULT]: '环境识别',
  [PortType.BACKTEST_RESULT]: '回测结果',
  [PortType.SCORE_RESULT]: '评分结果',
  [PortType.SIGNAL]: '交易信号',
  [PortType.PORTFOLIO]: '投资组合',
  [PortType.ORDER]: '订单',
  [PortType.NOTIFICATION]: '通知',
  [PortType.ANY]: '任意'
}

/**
 * 校验连接是否合法
 * @param sourceNodeType 源节点类型
 * @param sourceHandleId 源端口 ID（handle id）
 * @param targetNodeType 目标节点类型
 * @param targetHandleId 目标端口 ID（handle id）
 * @returns { valid: boolean; reason?: string }
 */
export function validateConnection(
  sourceNodeType: string,
  sourceHandleId: string | null,
  targetNodeType: string,
  targetHandleId: string | null
): { valid: boolean; reason?: string } {
  // 不允许自连接
  if (sourceNodeType === targetNodeType) {
    return { valid: false, reason: '不允许连接到同类型节点' }
  }

  const sourceDef = NODE_PORT_MAP[sourceNodeType]
  const targetDef = NODE_PORT_MAP[targetNodeType]

  // 未知节点类型，放行（兼容动态节点）
  if (!sourceDef || !targetDef) {
    return { valid: true }
  }

  // 查找源输出端口
  const sourcePort = sourceHandleId
    ? sourceDef.outputs.find((p) => p.id === sourceHandleId)
    : sourceDef.outputs[0] // 无指定 handle 时取第一个输出

  // 查找目标输入端口
  const targetPort = targetHandleId
    ? targetDef.inputs.find((p) => p.id === targetHandleId)
    : targetDef.inputs[0] // 无指定 handle 时取第一个输入

  // 源没有输出端口
  if (!sourcePort) {
    return { valid: false, reason: `节点「${sourceNodeType}」没有输出端口` }
  }

  // 目标没有输入端口
  if (!targetPort) {
    return { valid: false, reason: `节点「${targetNodeType}」没有输入端口` }
  }

  // 检查端口类型兼容性
  const allowedTargetTypes = PORT_COMPATIBILITY[sourcePort.type]
  if (!allowedTargetTypes || !allowedTargetTypes.includes(targetPort.type)) {
    return {
      valid: false,
      reason: `端口类型不匹配：输出「${PORT_TYPE_LABELS[sourcePort.type]}」不能连接到输入「${PORT_TYPE_LABELS[targetPort.type]}」`
    }
  }

  return { valid: true }
}

/**
 * 获取节点的所有输入端口类型
 */
export function getNodeInputTypes(nodeType: string): PortType[] {
  const def = NODE_PORT_MAP[nodeType]
  if (!def) return []
  return def.inputs.map((p) => p.type)
}

/**
 * 获取节点的所有输出端口类型
 */
export function getNodeOutputTypes(nodeType: string): PortType[] {
  const def = NODE_PORT_MAP[nodeType]
  if (!def) return []
  return def.outputs.map((p) => p.type)
}
