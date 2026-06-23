/**
 * 资产类型映射工具（P3-5 统一）
 *
 * 前后端资产类型命名差异：
 * - 前端使用单数形式：future / option
 * - 后端使用复数形式：futures / options
 *
 * 统一在此处理映射，避免在多处手动维护。
 */

/** 后端复数 -> 前端单数 */
export function normalizeAssetClass(value?: string): string | undefined {
  if (!value) return value
  if (value === 'future') return 'futures'
  if (value === 'option') return 'options'
  return value
}

/** 前端单数 -> 后端复数 */
export function denormalizeAssetClass(value?: string): string | undefined {
  if (!value) return value
  if (value === 'futures') return 'future'
  if (value === 'options') return 'option'
  return value
}

/** 资产类型枚举值（后端标准格式） */
export const ASSET_CLASS_VALUES = [
  'stock',
  'futures',
  'options',
  'crypto',
  'forex',
  'bond'
] as const
export type AssetClass = (typeof ASSET_CLASS_VALUES)[number]

/** 资产类型中文标签映射 */
export const ASSET_CLASS_LABELS: Record<AssetClass, string> = {
  stock: '股票',
  futures: '期货',
  options: '期权',
  crypto: '加密货币',
  forex: '外汇',
  bond: '债券'
}
