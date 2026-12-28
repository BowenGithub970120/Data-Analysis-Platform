/**
 * runtime-theme — 运行时主题令牌读取（JS 上下文专用）
 *
 * CSS 变量只能在样式表里用；ECharts 等图表配置是 JS 对象，
 * 无法直接引用 var(--el-color-primary)，此前只能硬编码 `#409EFF`，
 * 导致用户换主色后图表不变。
 *
 * 本模块提供零依赖的读取入口：
 *   primaryColor()     当前主色 hex（跟随设置面板 7 预设色）
 *   primaryColorRgb()  主色 rgb 三元组字符串 "93, 135, 255"
 *   primaryColorText() 主色文字色（已做 WCAG AA 校正）
 *   withAlpha()        给定颜色附加透明度 → rgba(...)
 *
 * 数据源优先级：
 *   1) documentElement 上的 inline style（setElementThemeColor 写入，最实时）
 *   2) Pinia settingStore.systemThemeColor（持久化的用户选择）
 *   3) 内置兜底默认主色
 */

const FALLBACK_PRIMARY = '#5D87FF'

function readCssVar(name: string): string {
  if (typeof window === 'undefined' || typeof document === 'undefined') return ''
  const v = getComputedStyle(document.documentElement).getPropertyValue(name)
  return v.trim()
}

/** 当前主色（hex）。优先读运行时 CSS 变量，回退到内置默认。 */
export function primaryColor(): string {
  const fromCss = readCssVar('--el-color-primary')
  if (fromCss) return fromCss
  return FALLBACK_PRIMARY
}

/** 当前主色的 rgb 三元组字符串（可直接喂给 rgba(var, a) 或拼 rgba()）。 */
export function primaryColorRgb(): string {
  const fromCss = readCssVar('--el-color-primary-rgb')
  if (fromCss) return fromCss
  const hex = primaryColor().replace('#', '')
  const full =
    hex.length === 3
      ? hex
          .split('')
          .map((c) => c + c)
          .join('')
      : hex
  const r = parseInt(full.slice(0, 2), 16)
  const g = parseInt(full.slice(2, 4), 16)
  const b = parseInt(full.slice(4, 6), 16)
  return `${r}, ${g}, ${b}`
}

/** 主色文字色（已做 WCAG AA 校正：浅底向黑混色，暗底用原色）。 */
export function primaryColorText(): string {
  const fromCss = readCssVar('--el-color-primary-text')
  if (fromCss) return fromCss
  return primaryColor()
}

/**
 * 给颜色附加透明度。
 * @param color hex 或 rgb 三元组字符串
 * @param alpha 0~1
 */
export function withAlpha(color: string, alpha: number): string {
  const a = Math.max(0, Math.min(1, alpha))
  const trimmed = color.trim()

  // rgb 三元组形式
  if (/^\d+\s*,\s*\d+\s*,\s*\d+$/.test(trimmed)) {
    return `rgba(${trimmed}, ${a})`
  }

  // hex 形式
  const hex = trimmed.replace('#', '')
  const full =
    hex.length === 3
      ? hex
          .split('')
          .map((c) => c + c)
          .join('')
      : hex
  if (!/^[0-9a-fA-F]{6}$/.test(full)) return trimmed
  const r = parseInt(full.slice(0, 2), 16)
  const g = parseInt(full.slice(2, 4), 16)
  const b = parseInt(full.slice(4, 6), 16)
  return `rgba(${r}, ${g}, ${b}, ${a})`
}
