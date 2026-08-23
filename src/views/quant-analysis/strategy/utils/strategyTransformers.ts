/**
 * 策略研究页面 - 纯函数工具集
 * 无响应式依赖，可安全复用
 */

import type { StrategyParameterField } from '@/strategies'
import type { StrategyLifecycleStatus } from '@/strategies'
import type { QuantStrategy } from '@/api/quant/strategy'
import { getStrategyCategoryLabel } from '@/constants/strategy-categories'

// ─── 资产类型转换 ────────────────────────────────────────────

export const toStoreStrategyAssetType = (asset?: string): '股票' | '期权' | '期货' => {
  if (asset === 'options') return '期权'
  if (asset === 'futures') return '期货'
  return '股票'
}

export const toStoreStrategyCategory = (category: string) => getStrategyCategoryLabel(category)

export const toApiAssetClass = (assetType: '股票' | '期权' | '期货') => {
  if (assetType === '期货') return 'futures'
  if (assetType === '期权') return 'options'
  return 'stock'
}

// ─── 策略状态转换 ────────────────────────────────────────────

export const toResearchStatus = (status?: string): StrategyLifecycleStatus => {
  if (status === 'archived') return 'draft'
  if (status === 'ready') return 'ready_for_backtest'
  if (status === 'testing') return 'backtesting'
  return (status as StrategyLifecycleStatus) || 'draft'
}

export const strategyStatusMeta = (status?: StrategyLifecycleStatus) => {
  switch (status) {
    case 'ready_for_backtest':
      return {
        label: '可进入回测',
        type: 'success' as const,
        description: '名称、说明、代码与参数已完整，可直接进入策略回测。',
        color: '#67c23a',
        icon: 'ri-play-circle-line'
      }
    case 'backtesting':
      return {
        label: '回测中',
        type: 'warning' as const,
        description: '策略正在执行回测，请等待任务结果与门槛判定。',
        color: '#e6a23c',
        icon: 'ri-loader-4-line'
      }
    case 'backtest_passed':
      return {
        label: '回测通过',
        type: 'success' as const,
        description: '最近一次回测满足收益、回撤、夏普与样本门槛。',
        color: '#67c23a',
        icon: 'ri-checkbox-circle-line'
      }
    case 'backtest_failed':
      return {
        label: '回测未通过',
        type: 'danger' as const,
        description: '最近一次回测执行完成，但未通过质量门槛。',
        color: '#f56c6c',
        icon: 'ri-close-circle-line'
      }
    default:
      return {
        label: '草稿',
        type: 'info' as const,
        description: '仍需补充说明、代码或参数后，才可进入正式回测。',
        color: '#909399',
        icon: 'ri-draft-line'
      }
  }
}

// ─── 参数类型元数据 ──────────────────────────────────────────

export const paramTypeMeta = (type?: StrategyParameterField['type']) => {
  switch (type) {
    case 'integer':
      return { label: '整数参数', short: 'INT' }
    case 'number':
      return { label: '数值参数', short: 'NUM' }
    case 'boolean':
      return { label: '布尔参数', short: 'BOOL' }
    case 'select':
      return { label: '枚举参数', short: 'SEL' }
    case 'text':
      return { label: '文本参数', short: 'TXT' }
    default:
      return { label: '参数', short: 'CFG' }
  }
}

// ─── 字符串人类化 ────────────────────────────────────────────

export const humanizeStrategyName = (className: string) =>
  className
    .replace(/Strategy$/i, '')
    .replace(/([a-z\d])([A-Z])/g, '$1 $2')
    .replace(/_/g, ' ')
    .trim()

export const humanizeParamLabel = (key: string) =>
  key
    .replace(/_/g, ' ')
    .replace(/\b\w/g, (char) => char.toUpperCase())
    .trim()

// ─── 代码解析 ────────────────────────────────────────────────

export const parseCodeLiteralValue = (rawValue: string): string | number | boolean => {
  const value = rawValue.trim()
  if (!value) return ''
  if (/^(True|False)$/i.test(value)) return /^True$/i.test(value)
  if (/^-?\d+$/.test(value)) return Number(value)
  if (/^-?\d*\.\d+$/.test(value)) return Number(value)
  const quoted = value.match(/^['"]([\s\S]*)['"]$/)
  if (quoted) return quoted[1]
  return value
}

export const inferParamTypeFromValue = (
  value: string | number | boolean
): StrategyParameterField['type'] => {
  if (typeof value === 'boolean') return 'boolean'
  if (typeof value === 'number') return Number.isInteger(value) ? 'integer' : 'number'
  return 'text'
}

export const inferAssetTypeFromCode = (code: string): '股票' | '期权' | '期货' | null => {
  if (/margin_ratio|contract_multiplier|futures|IF\d|IC\d|IH\d|rb\d|au\d/i.test(code)) {
    return '期货'
  }
  if (/option|strike_price|expiry_date|risk_free_rate|call|put/i.test(code)) {
    return '期权'
  }
  return null
}

export const inferParamDescription = (key: string, type: StrategyParameterField['type']) => {
  if (type === 'boolean') return `控制是否启用 ${humanizeParamLabel(key)}`
  return `从代码自动识别参数 ${key}`
}

export const getCodeParamTupleKeys = (code: string) => {
  const match = code.match(/params\s*=\s*\(([\s\S]*?)\n\s*\)/)
  if (!match?.[1]) return []
  return Array.from(match[1].matchAll(/\(\s*['"]([a-zA-Z_][\w]*)['"]\s*,/g)).map((item) => item[1])
}

export const getCodeParamTuples = (code: string) => {
  const match = code.match(/params\s*=\s*\(([\s\S]*?)\n\s*\)/)
  if (!match?.[1]) return [] as Array<{ key: string; rawValue: string }>

  return Array.from(
    match[1].matchAll(/\(\s*['"]([a-zA-Z_][\w]*)['"]\s*,\s*([^\n\r)]*?)\s*\)\s*,?/g)
  ).map((item) => ({
    key: item[1],
    rawValue: item[2]?.trim() || ''
  }))
}

export const getCodeParamReferenceKeys = (code: string) =>
  Array.from(code.matchAll(/self\.p\.([a-zA-Z_][\w]*)/g)).map((item) => item[1])

export const getCodeParamKeys = (code: string) =>
  Array.from(new Set([...getCodeParamTupleKeys(code), ...getCodeParamReferenceKeys(code)]))

export const extractStrategyClassName = (code: string) => {
  const strategyMatch = code.match(
    /class\s+([A-Za-z_][\w]*)\s*\(([^)]*bt\.Strategy[^)]*|[^)]*Strategy[^)]*)\)\s*:/
  )
  if (strategyMatch?.[1]) return strategyMatch[1]
  const fallbackMatch = code.match(/class\s+([A-Za-z_][\w]*)\s*\([^)]*\)\s*:/)
  return fallbackMatch?.[1] || ''
}

// ─── QuantStrategy → ResearchStrategy 转换 ─────────────────

import { normalizeStrategyParamField, normalizeStrategyParamFields } from '@/strategies'
import type { ResearchStrategy } from '@/strategies'

export const toResearchStrategy = (strategy: QuantStrategy): ResearchStrategy => ({
  id: strategy.id,
  originStrategyId: strategy.id,
  name: strategy.name,
  category: toStoreStrategyCategory(
    String((strategy as QuantStrategy & { category?: string }).category || '趋势')
  ),
  assetType: toStoreStrategyAssetType(strategy.asset_class),
  version: 'v1.0.0',
  summary: strategy.description || '',
  params: normalizeStrategyParamFields(
    Object.entries(strategy.params || {}).map(([key, value], index) => {
      const parsedValue =
        value !== null && typeof value === 'object' && !Array.isArray(value)
          ? (value as Record<string, unknown>)
          : null

      if (
        parsedValue &&
        ('key' in parsedValue || 'label' in parsedValue || 'type' in parsedValue)
      ) {
        return {
          ...createParamField(),
          ...normalizeStrategyParamField(
            {
              ...parsedValue,
              key: String(parsedValue.key || key),
              label: String(parsedValue.label || humanizeParamLabel(String(parsedValue.key || key)))
            },
            index
          )
        }
      }

      return {
        ...createParamFieldFromCode(key, JSON.stringify(value), index),
        key,
        label: humanizeParamLabel(key),
        defaultValue:
          typeof value === 'string' || typeof value === 'number' || typeof value === 'boolean'
            ? value
            : JSON.stringify(value)
      }
    })
  ) as StrategyParameterField[],
  code: strategy.code || '',
  updatedAt: String(strategy.updated_at || '').slice(0, 10),
  tags: Array.isArray(strategy.tags) ? strategy.tags : [],
  status: toResearchStatus(strategy.status),
  templateSource: strategy.template_id,
  latestEvaluation:
    strategy.latest_evaluation === 'pending' ? 'warning' : strategy.latest_evaluation,
  latestBacktestScore: strategy.score,
  advancedConfig: {
    useMultiTimeframe: false,
    referencePeriod: '1d'
  },
  source: 'research',
  sourceLabel: '我的策略',
  versionHistory: []
})

// ─── 参数字段构造 ────────────────────────────────────────────

export const createParamField = (): StrategyParameterField => ({
  key: '',
  label: '',
  type: 'number',
  defaultValue: 0,
  required: false,
  description: '',
  placeholder: ''
})

export const createParamFieldFromCode = (
  key: string,
  rawValue?: string,
  _index = 0
): StrategyParameterField => {
  const defaultValue = rawValue !== undefined ? parseCodeLiteralValue(rawValue) : ''
  const normalizedType = rawValue !== undefined ? inferParamTypeFromValue(defaultValue) : 'text'
  const baseField: StrategyParameterField = {
    ...createParamField(),
    key,
    label: humanizeParamLabel(key),
    type: normalizedType,
    defaultValue,
    description: inferParamDescription(key, normalizedType),
    required: false
  }

  if (normalizedType === 'integer') {
    return { ...baseField, step: 1, min: typeof defaultValue === 'number' ? 0 : undefined }
  }
  if (normalizedType === 'number') {
    return { ...baseField, step: 0.1, min: typeof defaultValue === 'number' ? 0 : undefined }
  }
  if (normalizedType === 'text') {
    return { ...baseField, placeholder: `请输入 ${humanizeParamLabel(key)}` }
  }
  return baseField
}

export type { StrategyParameterField }
