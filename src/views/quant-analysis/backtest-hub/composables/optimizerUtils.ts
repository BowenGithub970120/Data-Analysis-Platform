// @ts-nocheck — FIXME: 移除 @ts-nocheck，修复类型错误（审计报告 #9）
/**
 * optimizerUtils — 参数优化纯工具函数（从 useBacktestOptimizer.ts 拆出）
 */
import type { StrategyParameterField } from '@/types/quant-analysis'

export type OptimizerRow = {
  key: string
  label: string
  type: StrategyParameterField['type']
  enabled: boolean
  optimizable: boolean
  start?: number
  end?: number
  step?: number
  options?: StrategyParameterField['options']
  candidates: Array<string | number | boolean>
  candidateText: string
}

export const createOptimizerRow = (field: StrategyParameterField): OptimizerRow => {
  const isNumeric = field.type === 'number' || field.type === 'integer'
  const defaultNumeric =
    typeof field.defaultValue === 'number' ? field.defaultValue : Number(field.defaultValue || 0)
  return {
    key: field.key,
    label: field.label,
    type: field.type,
    enabled: false,
    optimizable: field.type !== 'text',
    start: isNumeric ? Number(field.min ?? defaultNumeric) : undefined,
    end: isNumeric ? Number(field.max ?? defaultNumeric) : undefined,
    step: isNumeric ? Number(field.step ?? (field.type === 'integer' ? 1 : 0.1)) : undefined,
    options: field.options ? [...field.options] : undefined,
    candidates:
      field.type === 'boolean'
        ? [field.defaultValue as boolean]
        : field.type === 'select'
          ? [field.defaultValue]
          : [],
    candidateText: field.type === 'text' ? String(field.defaultValue ?? '') : ''
  }
}

export const estimateRowCount = (row: OptimizerRow) => {
  if (!row.enabled) return 1
  if (row.type === 'number' || row.type === 'integer') {
    const start = Number(row.start),
      end = Number(row.end),
      step = Number(row.step || 1)
    if (
      !Number.isFinite(start) ||
      !Number.isFinite(end) ||
      !Number.isFinite(step) ||
      step <= 0 ||
      end < start
    )
      return 0
    return Math.floor((end - start) / step) + 1
  }
  if (row.type === 'select' || row.type === 'boolean') return row.candidates.length
  if (row.type === 'text') {
    return (
      row.candidateText
        .split(/[，,]/)
        .map((item) => item.trim())
        .filter(Boolean).length || 1
    )
  }
  return 1
}

export const buildRowCandidates = (
  row: OptimizerRow,
  selectedStrategyParams: StrategyParameterField[]
): Array<string | number | boolean> => {
  if (!row.enabled) {
    const original = selectedStrategyParams.find((item) => item.key === row.key)
    return original ? [original.defaultValue] : []
  }
  if (row.type === 'number' || row.type === 'integer') {
    const start = Number(row.start),
      end = Number(row.end),
      step = Number(row.step || 1)
    if (
      !Number.isFinite(start) ||
      !Number.isFinite(end) ||
      !Number.isFinite(step) ||
      step <= 0 ||
      end < start
    )
      return []
    const values: number[] = []
    for (let current = start; current <= end + step / 1000; current += step) {
      values.push(row.type === 'integer' ? Math.round(current) : Number(current.toFixed(6)))
      if (values.length >= 20) break
    }
    return values
  }
  if (row.type === 'select' || row.type === 'boolean')
    return row.candidates.length ? row.candidates : []
  const texts = row.candidateText
    .split(/[，,]/)
    .map((item) => item.trim())
    .filter(Boolean)
  return texts.length ? texts : []
}
