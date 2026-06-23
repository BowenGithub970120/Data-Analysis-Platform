/**
 * Art Data Platform - Design Tokens
 * UI 设计令牌 - 类型安全的 CSS 变量引用
 * @version 1.1.0
 * @note 使用 OKLCH 格式，与 tailwind.css 保持同步
 */

// ============================================================
// 色彩系统 Colors (OKLCH 格式)
// ============================================================

export const Colors = {
  // 主色 Primary (蓝色系 - 金融专业感)
  primary: {
    light: 'oklch(0.72 0.19 231.6)',
    main: 'oklch(0.7 0.23 260)',
    dark: 'oklch(0.58 0.23 260)'
  },

  // 成功/上涨 Success / Profit
  success: {
    light: 'oklch(0.88 0.17 166.1)',
    main: 'oklch(0.78 0.17 166.1)',
    dark: 'oklch(0.58 0.15 166.1)'
  },

  // 警告 Warning
  warning: {
    light: 'oklch(0.88 0.14 75.5)',
    main: 'oklch(0.78 0.14 75.5)',
    dark: 'oklch(0.58 0.12 75.5)'
  },

  // 错误/下跌 Error / Loss
  error: {
    light: 'oklch(0.83 0.15 25.3)',
    main: 'oklch(0.73 0.15 25.3)',
    dark: 'oklch(0.53 0.15 25.3)'
  },

  // 信息 Info
  info: {
    light: 'oklch(0.68 0.03 254.1)',
    main: 'oklch(0.58 0.03 254.1)',
    dark: 'oklch(0.45 0.03 254.1)'
  },

  // 灰阶 Grays (对应 art-gray-* 变量)
  gray: {
    50: '#f9fafb',
    100: '#f2f4f5',
    200: '#e6eaeb',
    300: '#dbdfe1',
    400: '#949eb7',
    500: '#7987a1',
    600: '#4d5875',
    700: '#383853',
    800: '#323251',
    900: '#323251'
  },

  // 图表配色 Chart Palette (同步自 tailwind.css $chart-* 变量)
  chart: {
    1: '#378add', // 蓝   → CSS: var(--chart-1)
    2: '#10b981', // 绿   → CSS: var(--chart-2)
    3: '#f59e0b', // 橙   → CSS: var(--chart-3)
    4: '#8b5cf6', // 紫   → CSS: var(--chart-4)
    5: '#ef4444', // 红   → CSS: var(--chart-5)
    6: '#06b6d4', // 青   → CSS: var(--chart-6)
    7: '#ec4899', // 粉   → CSS: var(--chart-7)
    8: '#6366f1' // 靛   → CSS: var(--chart-8)
  }
} as const

// ============================================================
// 字体系统 Typography
// ============================================================

export const Typography = {
  // 字体家族
  fontFamily: {
    sans: "'Inter', -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif",
    mono: "'JetBrains Mono', 'Fira Code', Consolas, monospace",
    chinese: "'PingFang SC', 'Microsoft YaHei', 'Noto Sans SC', sans-serif"
  },

  // 字号
  fontSize: {
    xs: '0.75rem', // 12px
    sm: '0.875rem', // 14px
    base: '1rem', // 16px
    lg: '1.125rem', // 18px
    xl: '1.25rem', // 20px
    '2xl': '1.5rem', // 24px
    '3xl': '1.875rem' // 30px
  },

  // 数据专用字号
  dataFontSize: {
    xs: '0.625rem', // 10px
    sm: '0.75rem', // 12px
    base: '0.875rem', // 14px
    lg: '1rem', // 16px
    xl: '1.25rem', // 20px
    '2xl': '1.5rem' // 24px
  },

  // 字重
  fontWeight: {
    normal: 400,
    medium: 500,
    semibold: 600,
    bold: 700
  },

  // 行高
  lineHeight: {
    tight: 1.25,
    normal: 1.5,
    relaxed: 1.75
  }
} as const

// ============================================================
// 间距系统 Spacing
// ============================================================

export const Spacing = {
  0: '0',
  1: '0.25rem', // 4px
  2: '0.5rem', // 8px
  3: '0.75rem', // 12px
  4: '1rem', // 16px
  5: '1.25rem', // 20px
  6: '1.5rem', // 24px
  8: '2rem', // 32px
  10: '2.5rem', // 40px
  12: '3rem', // 48px
  16: '4rem' // 64px
} as const

// ============================================================
// 圆角系统 Border Radius
// ============================================================

export const BorderRadius = {
  none: '0',
  sm: '0.25rem', // 4px
  base: '0.375rem', // 6px
  md: '0.5rem', // 8px
  lg: '0.75rem', // 12px
  xl: '1rem', // 16px
  full: '9999px'
} as const

// ============================================================
// 阴影系统 Shadows
// ============================================================

export const Shadows = {
  sm: '0 1px 2px 0 rgb(0 0 0 / 0.05)',
  base: '0 1px 3px 0 rgb(0 0 0 / 0.1), 0 1px 2px -1px rgb(0 0 0 / 0.1)',
  md: '0 4px 6px -1px rgb(0 0 0 / 0.1), 0 2px 4px -2px rgb(0 0 0 / 0.1)',
  lg: '0 10px 15px -3px rgb(0 0 0 / 0.1), 0 4px 6px -4px rgb(0 0 0 / 0.1)'
} as const

// ============================================================
// 过渡动画 Transitions
// ============================================================

export const Transitions = {
  fast: '150ms ease',
  normal: '300ms ease',
  slow: '500ms ease'
} as const

// ============================================================
// 响应式断点 Breakpoints
// ============================================================

export const Breakpoints = {
  sm: '640px',
  md: '768px',
  lg: '1024px',
  xl: '1280px',
  '2xl': '1536px'
} as const

// ============================================================
// Z-Index 层级
// ============================================================

export const ZIndex = {
  dropdown: 1000,
  sticky: 1020,
  fixed: 1030,
  modalBackdrop: 1040,
  modal: 1050,
  popover: 1060,
  tooltip: 1070
} as const

// ============================================================
// 语义化别名 Semantic Aliases
// ============================================================

/** 上涨/盈利颜色 - 绿色 */
export const ProfitColor = Colors.success.main

/** 下跌/亏损颜色 - 红色 */
export const LossColor = Colors.error.main

/** 主要操作按钮颜色 - 蓝色 */
export const PrimaryColor = Colors.primary.main

/** 正文文字颜色 */
export const TextPrimary = Colors.gray[700]

/** 辅助文字颜色 */
export const TextSecondary = Colors.gray[500]

/** 边框颜色 */
export const BorderColor = Colors.gray[200]

// ============================================================
// 工具函数 Utilities
// ============================================================

/**
 * 获取涨跌样式类
 * @param value 数值，正数表示上涨，负数表示下跌
 * @returns CSS 类名
 */
export function getTrendClass(value: number): 'profit' | 'loss' | 'neutral' {
  if (value > 0) return 'profit'
  if (value < 0) return 'loss'
  return 'neutral'
}

/**
 * 获取涨跌颜色
 * @param value 数值
 * @returns 十六进制颜色
 */
export function getTrendColor(value: number): string {
  if (value > 0) return ProfitColor
  if (value < 0) return LossColor
  return TextSecondary
}

/**
 * 格式化货币
 * @param value 数值
 * @param currency 货币类型
 * @returns 格式化后的字符串
 */
export function formatCurrency(value: number, currency = 'CNY'): string {
  return new Intl.NumberFormat('zh-CN', {
    style: 'currency',
    currency,
    minimumFractionDigits: 2
  }).format(value)
}

/**
 * 格式化百分比（带正负号）
 * @param value 数值
 * @param decimals 小数位数
 * @returns 格式化后的百分比字符串
 */
export function formatPercent(value: number, decimals = 2): string {
  const sign = value >= 0 ? '+' : ''
  return `${sign}${value.toFixed(decimals)}%`
}

/**
 * 格式化数字（千分位）
 * @param value 数值
 * @returns 格式化后的字符串
 */
export function formatNumber(value: number): string {
  return new Intl.NumberFormat('zh-CN').format(value)
}

/**
 * 格式化大数字（K/M/B）
 * @param value 数值
 * @returns 简化后的字符串
 */
export function formatCompactNumber(value: number): string {
  return new Intl.NumberFormat('zh-CN', {
    notation: 'compact',
    compactDisplay: 'short'
  }).format(value)
}
