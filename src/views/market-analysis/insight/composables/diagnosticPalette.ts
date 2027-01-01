/**
 * diagnosticPalette
 * 诊断图表多模型叠加的调色板 + 稳定 hash 工具
 *
 * 色值统一来自设计令牌 --chart-*，通过 chartToken 在渲染时解析，
 * 因此切换主题后色板会自动跟随。
 */
import { chartToken } from './chartTokens'

const PALETTE_TOKENS = [
  '--chart-1',
  '--chart-5',
  '--chart-2',
  '--chart-3',
  '--chart-6',
  '--chart-4',
  '--chart-2',
  '--chart-3',
  '--art-danger',
  '--art-gray-500',
  '--art-primary'
] as const

/** 取色板（每次调用都解析当前主题令牌） */
export function diagnosticPalette(): string[] {
  return PALETTE_TOKENS.map((token) => chartToken(token))
}

/**
 * djb2 字符串 hash → 色板索引
 * - 输入：模型 key（string）
 * - 输出：稳定的色相（同一 key 永远同一颜色）
 * - 不需要加密强度；唯一目的是「不撞色」
 */
export function djb2Color(key: string): string {
  let h = 5381
  for (let i = 0; i < key.length; i++) {
    h = (h << 5) + h + key.charCodeAt(i)
    h = h & 0x7fffffff
  }
  const palette = diagnosticPalette()
  return palette[h % palette.length]
}
