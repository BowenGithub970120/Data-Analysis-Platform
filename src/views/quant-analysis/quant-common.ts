/**
 * 量化分析模块共享工具函数
 * 消除各页面间 formatTime/formatPnl 等重复实现
 */

/** 格式化时间戳为本地可读字符串 */
export function formatQuantTime(ts: string | null | undefined): string {
  if (!ts) return '—'
  try {
    return new Date(ts).toLocaleString('zh-CN', { hour12: false })
  } catch (error: unknown) {
    console.error('[quant-common->formatQuantTime] error:', error)
    return ts
  }
}

/** 格式化盈亏数值（红涨绿跌） */
export function formatQuantPnl(v: number | null | undefined): string {
  if (v == null) return '-'
  return `${v >= 0 ? '+' : ''}${v.toFixed(2)}`
}

/** 格式化运行时间（秒 → 可读字符串） */
export function formatQuantUptime(sec: number | undefined): string {
  if (sec == null || sec < 0) return '-'
  const h = Math.floor(sec / 3600)
  const m = Math.floor((sec % 3600) / 60)
  if (h > 0) return `${h}h${m}m`
  return `${m}m`
}
