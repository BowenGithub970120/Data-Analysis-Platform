/**
 * 量化分析模块共享工具函数
 * 消除各页面间 formatTime/formatPnl 等重复实现
 */

import { useUserStore } from '@/store/modules/user'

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

// ── 实盘执行组（交易管理 / 告警与通知）访问权限 ──────────────
// 单一真值：路由 meta.roles 与所有跳转入口共用此常量，避免门禁名单漂移。
// 实盘执行涉及真钱，整组仅管理员（R_ADMIN）可见；其他用户点击入口时应被拦截并提示。
export const QUANT_TRADING_ROLES: string[] = ['R_ADMIN']

/** 无权访问实盘执行组页面时的统一提示文案 */
export const QUANT_TRADING_DENIED_MSG = '实盘执行涉及模拟 / 实盘交易，仅管理员（R_ADMIN）可访问'

/**
 * 当前用户是否可访问「交易管理」页面
 * 角色来源与 v-roles 指令保持一致：userStore.getUserInfo.roles
 */
export function canAccessTrading(): boolean {
  const roles = useUserStore().getUserInfo?.roles
  if (!roles?.length) return false
  return QUANT_TRADING_ROLES.some((role) => roles.includes(role))
}
