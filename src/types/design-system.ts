/**
 * Art Design System - Component API Specifications
 * 设计系统组件 API 规范
 * @version 1.0.0
 *
 * 本文件定义了所有组件的通用 Props 接口和类型规范
 * 遵循统一的设计语言和命名约定
 */

/* ==================== 基础类型定义 ==================== */

/** 组件尺寸 */
export type ComponentSize = 'xs' | 'sm' | 'md' | 'lg' | 'xl'

/** 组件变体 */
export type ComponentVariant = 'default' | 'outline' | 'ghost' | 'filled'

/** 涨跌类型 */
export type TrendType = 'profit' | 'loss' | 'neutral'

/** 方向类型 */
export type Direction = 'top' | 'right' | 'bottom' | 'left'

/** 对齐方式 */
export type Align = 'left' | 'center' | 'right'

/* ==================== 通用 Props 接口 ==================== */

/**
 * 基础组件 Props
 * 所有组件都应该包含以下 Props
 */
export interface BaseComponentProps {
  /** 尺寸 */
  size?: ComponentSize
  /** 是否禁用 */
  disabled?: boolean
  /** 加载状态 */
  loading?: boolean
}

/**
 * 可点击组件 Props
 * 需要点击交互的组件应该包含此接口
 */
export interface ClickableComponentProps {
  /** 是否可点击 */
  clickable?: boolean
  /** 点击事件 */
  onClick?: () => void
}

/**
 * 带图标的组件 Props
 */
export interface IconableComponentProps {
  /** 是否显示图标 */
  showIcon?: boolean
  /** 自定义图标 */
  icon?: string
  /** 图标位置 */
  iconPosition?: 'left' | 'right'
}

/* ==================== 涨跌相关组件 Props ==================== */

/**
 * 涨跌相关组件通用 Props
 */
export interface TrendComponentProps {
  /** 数值，正数表示上涨，负数表示下跌 */
  value: number | string
  /** 后缀文字，如 "%"、"元" */
  suffix?: string
  /** 是否显示箭头图标 */
  showIcon?: boolean
  /** 强制指定类型（覆盖自动判断） */
  type?: TrendType
  /** 是否显示正负号 */
  showSign?: boolean
  /** 小数位数（仅对 number 类型生效） */
  decimals?: number
}

/**
 * 标签组件 Props
 */
export interface TagComponentProps extends BaseComponentProps {
  /** 标签文本 */
  text?: string
  /** 标签类型 */
  type?: 'primary' | 'success' | 'warning' | 'danger' | 'info'
  /** 是否可关闭 */
  closable?: boolean
  /** 是否圆角 */
  round?: boolean
}

/* ==================== 表格相关组件 Props ==================== */

/**
 * 表格列配置
 */
export interface TableColumnProps {
  /** 列标题 */
  title?: string
  /** 数据字段 */
  prop?: string
  /** 列宽度 */
  width?: number | string
  /** 最小宽度 */
  minWidth?: number | string
  /** 对齐方式 */
  align?: Align
  /** 是否可排序 */
  sortable?: boolean
  /** 是否固定 */
  fixed?: Direction | boolean
  /** 是否可点击 */
  clickable?: boolean
}

/* ==================== 状态组件 Props ==================== */

/**
 * 空状态组件 Props
 */
export interface EmptyStateProps {
  /** 空状态类型 */
  type?: 'no-data' | 'search-empty' | 'network-error' | 'custom'
  /** 自定义图标 */
  icon?: string
  /** 标题 */
  title?: string
  /** 描述文字 */
  description?: string
  /** 操作按钮配置 */
  actions?: ActionItem[]
  /** 是否居中显示 */
  centered?: boolean
}

/**
 * 骨架屏组件 Props
 */
export interface SkeletonProps extends BaseComponentProps {
  /** 骨架屏类型 */
  type?: 'text' | 'avatar' | 'image' | 'card' | 'table' | 'article' | 'list' | 'custom'
  /** 行数（用于 text、list 类型） */
  rows?: number
  /** 宽度 */
  width?: string | number
  /** 高度 */
  height?: string | number
  /** 是否圆形（用于 avatar 类型） */
  circle?: boolean
}

/**
 * 错误页面组件 Props
 */
export interface ErrorPageProps {
  /** HTTP 状态码或错误码 */
  status?: string | number
  /** 次要状态码 */
  subStatus?: string
  /** 自定义图标 */
  icon?: string
  /** 标题 */
  title?: string
  /** 描述 */
  description?: string
  /** 自定义操作 */
  customActions?: ActionItem[]
  /** 是否显示返回按钮 */
  showBack?: boolean
  /** 是否显示首页按钮 */
  showHome?: boolean
  /** 是否显示刷新按钮 */
  showRefresh?: boolean
}

/**
 * 操作按钮配置
 */
export interface ActionItem {
  /** 按钮文本 */
  label: string
  /** 点击回调 */
  onClick?: () => void
  /** 路由路径 */
  to?: string
  /** 图标 */
  icon?: string
  /** 自定义样式类 */
  class?: string
  /** 按钮类型 */
  type?: 'primary' | 'default'
}

/* ==================== 金融数据组件 Props ==================== */

/**
 * 股票代码组件 Props
 */
export interface StockCodeProps {
  /** 股票/基金代码 */
  code: string
  /** 证券名称 */
  name?: string
  /** 市场类型 */
  market?: 'CN' | 'HK' | 'US' | 'SH' | 'SZ'
  /** 证券类型 */
  type?: 'stock' | 'fund' | 'bond' | 'index'
  /** 是否可点击 */
  clickable?: boolean
  /** 是否禁用 */
  disabled?: boolean
  /** 是否显示市场标识 */
  showMarket?: boolean
  /** 尺寸 */
  size?: ComponentSize
}

/**
 * 实时报价组件 Props
 */
export interface PriceTickerProps {
  /** 当前价格 */
  value: number
  /** 前缀符号 */
  prefix?: string
  /** 小数位数 */
  decimals?: number
  /** 是否显示变化量 */
  showChange?: boolean
  /** 变化量 */
  change?: number
  /** 变化前价格 */
  previousValue?: number
  /** 是否显示变化百分比 */
  showPercent?: boolean
  /** 是否显示变化图标 */
  showChangeIcon?: boolean
  /** 是否启用动画 */
  animated?: boolean
  /** 尺寸 */
  size?: ComponentSize
}

/**
 * 多空对比组件 Props
 */
export interface MultiPositionProps {
  /** 多头数值 */
  long: number
  /** 空头数值 */
  short: number
  /** 数值类型 */
  type?: 'number' | 'percent'
  /** 单位 */
  unit?: string
  /** 是否显示具体数值 */
  showValue?: boolean
  /** 多头标签 */
  longLabel?: string
  /** 空头标签 */
  shortLabel?: string
  /** 尺寸 */
  size?: ComponentSize
}

/**
 * 资金流向组件 Props
 */
export interface FundFlowProps {
  /** 资金数值，正数表示流入，负数表示流出 */
  value: number
  /** 标签文字 */
  label?: string
  /** 单位 */
  unit?: '元' | '万' | '亿'
  /** 是否显示流向条 */
  showBar?: boolean
  /** 最大值 */
  maxValue?: number
  /** 对比值 */
  compareValue?: number
  /** 是否显示对比 */
  showCompare?: boolean
  /** 尺寸 */
  size?: ComponentSize
  /** 是否垂直排列 */
  vertical?: boolean
}

/**
 * 缩略图组件 Props
 */
export interface MiniChartProps {
  /** 数据数组 */
  data: number[]
  /** 线条颜色 */
  color?: string
  /** 高度 */
  height?: number | string
  /** 宽度 */
  width?: number | string
  /** 是否显示面积填充 */
  showArea?: boolean
  /** 是否显示端点 */
  showDot?: boolean
  /** 是否显示最高最低点 */
  showHighLow?: boolean
  /** 是否显示当前值 */
  showValue?: boolean
  /** 是否启用动画 */
  animated?: boolean
  /** 边框圆角 */
  rounded?: boolean
}

/* ==================== 组件事件 ==================== */

/**
 * 通用事件类型
 */
export type ComponentEvent = {
  click: [event: MouseEvent]
  focus: [event: FocusEvent]
  blur: [event: FocusEvent]
  change: [value: unknown]
}

/**
 * 涨跌事件类型
 */
export type TrendEvent = {
  change: [value: number, direction: 'up' | 'down' | 'none']
}

/* ==================== 辅助函数 ==================== */

/**
 * 获取尺寸对应的 Tailwind 类
 */
export function getSizeClass(size: ComponentSize, prefix: string = 'text-'): string {
  const sizeMap: Record<ComponentSize, string> = {
    xs: `${prefix}xs`,
    sm: `${prefix}sm`,
    md: `${prefix}base`,
    lg: `${prefix}lg`,
    xl: `${prefix}xl`
  }
  return sizeMap[size] || sizeMap.md
}

/**
 * 获取涨跌类型对应的颜色类
 */
export function getTrendColorClass(type: TrendType, prefix: string = 'text-'): string {
  const colorMap: Record<TrendType, string> = {
    profit: `${prefix}profit`,
    loss: `${prefix}loss`,
    neutral: 'text-g-500'
  }
  return colorMap[type]
}

/**
 * 格式化涨跌数值
 */
export function formatTrendValue(
  value: number | string,
  decimals: number = 2,
  showSign: boolean = true
): string {
  const numValue = typeof value === 'number' ? value : parseFloat(value)
  if (isNaN(numValue)) return '0'

  const absValue = Math.abs(numValue)
  const formatted = absValue.toFixed(decimals)
  const sign = showSign && numValue !== 0 ? (numValue > 0 ? '+' : '-') : ''

  return `${sign}${formatted}`
}
