/**
 * execution-helpers.ts — market-sktime 执行层纯工具函数
 *
 * 职责：
 *  - SktimeJsonValidation 类型
 *  - 外生变量解析/校验/模板生成
 *  - 时间步长计算（buildFutureTimestamp / resolveForecastHorizon）
 *
 * 这些函数全部无副作用，可独立测试，不依赖 Vue 响应式。
 */

import dayjs from 'dayjs'
import type { SktimeExogenousRow } from '@/api/market/market-sktime'

// ── 类型 ──────────────────────────────────────────────────────────

export interface SktimeJsonValidation {
  valid: boolean
  message: string
  rowCount: number
  warnings?: string[]
  blockingWarnings?: string[]
  advisoryWarnings?: string[]
  expectedRowCount?: number
  expectedColumns?: string[]
  detectedColumns?: string[]
  missingColumns?: string[]
  extraColumns?: string[]
  suggestedTemplate?: string
}

// ── 外生变量解析 ──────────────────────────────────────────────────

export const parseExogenousText = (value: string): SktimeExogenousRow[] | undefined => {
  const normalized = value.trim()
  if (!normalized) return undefined
  try {
    const parsed = JSON.parse(normalized)
    if (!Array.isArray(parsed)) {
      throw new Error('外生变量必须是 JSON 数组')
    }
    return parsed as SktimeExogenousRow[]
  } catch (error) {
    throw new Error(error instanceof Error ? error.message : '外生变量 JSON 解析失败')
  }
}

export const collectNumericExogenousColumns = (
  rows: SktimeExogenousRow[] | undefined
): string[] => {
  const keys = new Set<string>()
  ;(rows || []).forEach((row) => {
    Object.entries(row || {}).forEach(([key, value]) => {
      if (key !== 'timestamp' && typeof value === 'number' && Number.isFinite(value)) keys.add(key)
    })
  })
  return [...keys]
}

export const buildExogenousTemplate = (
  rowCount: number,
  columns: string[],
  startTimestamp?: string
): string => {
  const fallbackBase = startTimestamp ? new Date(startTimestamp) : new Date('2025-01-01')
  const templateRows = Array.from({ length: Math.max(1, rowCount) }, (_, index) => {
    const next = new Date(fallbackBase)
    next.setMonth(next.getMonth() + index)
    const row: Record<string, unknown> = {
      timestamp: Number.isNaN(next.getTime())
        ? `2025-${String(index + 1).padStart(2, '0')}-01`
        : next.toISOString().slice(0, 10)
    }
    columns.forEach((column) => {
      row[column] = 0
    })
    return row
  })
  return JSON.stringify(templateRows, null, 2)
}

export const validateExogenousText = (
  value: string,
  options?: {
    expectedRowCount?: number
    expectedColumns?: string[]
    label?: string
    lastTimestamp?: string
  }
): SktimeJsonValidation => {
  const normalized = value.trim()
  const expectedColumns = [...new Set((options?.expectedColumns || []).filter(Boolean))]
  const expectedRowCount = options?.expectedRowCount
  const template = buildExogenousTemplate(
    expectedRowCount || 1,
    expectedColumns,
    options?.lastTimestamp
  )
  if (!normalized) {
    return {
      valid: true,
      message: '未填写',
      rowCount: 0,
      warnings: [],
      blockingWarnings: [],
      advisoryWarnings: [],
      expectedRowCount,
      expectedColumns,
      detectedColumns: [],
      missingColumns: expectedColumns,
      extraColumns: [],
      suggestedTemplate: template
    }
  }
  try {
    const parsed = parseExogenousText(value)
    const advisoryWarnings: string[] = []
    const blockingWarnings: string[] = []
    const rows = parsed || []
    const detectedColumns = collectNumericExogenousColumns(rows)
    const missingColumns = expectedColumns.filter((column) => !detectedColumns.includes(column))
    const extraColumns = detectedColumns.filter((column) => !expectedColumns.includes(column))
    if (rows.length > 0) {
      const timestampMissing = rows.filter((item) => !item.timestamp).length
      if (timestampMissing > 0)
        advisoryWarnings.push(`有 ${timestampMissing} 行缺少 timestamp 字段`)
      const nonNumericRowCount = rows.filter((row) => {
        const entries = Object.entries(row).filter(([key]) => key !== 'timestamp')
        return (
          entries.length > 0 &&
          !entries.some(([, cell]) => typeof cell === 'number' && Number.isFinite(cell))
        )
      }).length
      if (nonNumericRowCount > 0)
        advisoryWarnings.push(`有 ${nonNumericRowCount} 行未包含可用数值型外生变量`)
    }
    if (
      typeof expectedRowCount === 'number' &&
      rows.length > 0 &&
      rows.length !== expectedRowCount
    ) {
      blockingWarnings.push(`行数应为 ${expectedRowCount}，当前为 ${rows.length}`)
    }
    if (expectedColumns.length > 0 && missingColumns.length > 0) {
      blockingWarnings.push(`缺少字段：${missingColumns.join('、')}`)
    }
    if (expectedColumns.length > 0 && extraColumns.length > 0) {
      advisoryWarnings.push(`存在额外字段：${extraColumns.join('、')}`)
    }
    const warnings = [...blockingWarnings, ...advisoryWarnings]
    return {
      valid: blockingWarnings.length === 0,
      message: warnings.length
        ? blockingWarnings.length
          ? 'JSON 校验未通过'
          : 'JSON 校验通过，但存在提示项'
        : 'JSON 校验通过',
      rowCount: parsed?.length || 0,
      warnings,
      blockingWarnings,
      advisoryWarnings,
      expectedRowCount,
      expectedColumns,
      detectedColumns,
      missingColumns,
      extraColumns,
      suggestedTemplate: template
    }
  } catch (error) {
    const blockingWarnings = [error instanceof Error ? error.message : 'JSON 校验失败']
    return {
      valid: false,
      message: blockingWarnings[0],
      rowCount: 0,
      warnings: blockingWarnings,
      blockingWarnings,
      advisoryWarnings: [],
      expectedRowCount,
      expectedColumns,
      detectedColumns: [],
      missingColumns: expectedColumns,
      extraColumns: [],
      suggestedTemplate: template
    }
  }
}

// ── 时间步长计算 ──────────────────────────────────────────────────

export const buildFutureTimestamp = (
  base: dayjs.Dayjs,
  step: number,
  frequency: string
): string => {
  const normalizedFrequency = String(frequency || 'M').toUpperCase()
  if (normalizedFrequency === 'D') return base.add(step, 'day').format('YYYY-MM-DD')
  if (normalizedFrequency === 'W') return base.add(step, 'week').format('YYYY-MM-DD')
  if (normalizedFrequency === 'Q')
    return base
      .add(step * 3, 'month')
      .startOf('month')
      .format('YYYY-MM-01')
  if (normalizedFrequency === 'Y')
    return base.add(step, 'year').startOf('year').format('YYYY-01-01')
  return base.add(step, 'month').startOf('month').format('YYYY-MM-01')
}

export const resolveForecastHorizon = (
  latestTimestamp: string,
  targetTimestamp: string,
  frequency: string
): number => {
  const latest = dayjs(latestTimestamp)
  const target = dayjs(targetTimestamp)
  if (!latest.isValid() || !target.isValid()) return 1
  const normalizedFrequency = String(frequency || 'M').toUpperCase()
  if (normalizedFrequency === 'D') return Math.max(1, target.diff(latest, 'day'))
  if (normalizedFrequency === 'W') return Math.max(1, target.diff(latest, 'week'))
  if (normalizedFrequency === 'Q')
    return Math.max(1, Math.ceil(target.diff(latest, 'month', true) / 3))
  if (normalizedFrequency === 'Y') return Math.max(1, target.diff(latest, 'year'))
  return Math.max(1, target.diff(latest, 'month'))
}
