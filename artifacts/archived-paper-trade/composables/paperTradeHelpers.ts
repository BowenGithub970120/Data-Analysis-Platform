/**
 * paper-trade 格式化与工具函数
 */
import type { PaperAccount, PaperOrder } from '@/api/quant/paper-trade'

export function formatNumber(n: number | null | undefined): string {
  if (n == null) return '—'
  return n.toLocaleString('zh-CN', {
    minimumFractionDigits: 2,
    maximumFractionDigits: 2
  })
}

export function safeAccountName(name: string): string {
  if (!name) return '模拟账户'
  if (name.includes('\ufffd')) return '模拟账户'
  if (/^[A-Za-z0-9._\- ]+$/.test(name)) return name
  const suspiciousMojibake = /[ÃÄÅÆÇÈÉÊËÌÍÎÏÐÑÒÓÔÕÖØÙÚÛÜÝÞßàáâãäåæçèéêëìíîïðñòóôõöøùúûüýþÿ]/
  if (suspiciousMojibake.test(name)) return '模拟账户'
  return name
}

export function formatPercentValue(value: number | null | undefined): string {
  const num = Number(value)
  if (!Number.isFinite(num)) return '—'
  return `${num >= 0 ? '+' : ''}${num.toFixed(2)}%`
}

export function formatMetricValue(value: number | null | undefined, digits = 2): string {
  const num = Number(value)
  if (!Number.isFinite(num)) return '—'
  return num.toFixed(digits)
}

export function formatTimeShort(ts?: string): string {
  if (!ts) return '—'
  try {
    const d = new Date(ts)
    return `${d.getMonth() + 1}/${d.getDate()} ${String(d.getHours()).padStart(2, '0')}:${String(d.getMinutes()).padStart(2, '0')}`
  } catch {
    return ts
  }
}

export function orderTypeLabel(t: string): string {
  const m: Record<string, string> = { market: '市价', limit: '限价', stop: '止损' }
  return m[t] || t
}

export function statusLabel(s: string): string {
  const m: Record<string, string> = {
    created: '待处理',
    pending: '待成交',
    partially_filled: '部分成交',
    filled: '已成交',
    cancelled: '已撤销',
    rejected: '已拒绝'
  }
  return m[s] || s
}

export function statusTagType(s: string): 'success' | 'warning' | 'danger' | 'info' {
  const m: Record<string, 'success' | 'warning' | 'danger' | 'info'> = {
    created: 'warning',
    pending: 'warning',
    partially_filled: 'warning',
    filled: 'success',
    cancelled: 'info',
    rejected: 'danger'
  }
  return m[s] || 'info'
}

export function emptySnapshot(
  account: PaperAccount | null,
  accountId = ''
): import('@/api/quant/paper-trade').AccountSnapshot {
  return {
    account_id: accountId || account?.id || '',
    cash: account?.current_cash ?? 0,
    initial_cash: account?.initial_cash ?? 0,
    total_position_value: 0,
    total_equity: account?.current_cash ?? account?.initial_cash ?? 0,
    total_pnl: 0,
    total_return: 0,
    positions: [],
    timestamp: ''
  }
}
