/**
 * diagnosticPalette
 * 诊断图表多模型叠加的调色板 + 稳定 hash 工具
 *
 * 抽离到独立文件，便于：
 *  - 多处 composable / 组件共享
 *  - 后续若主题需要切换，修改一处即可
 */
export const PALETTE = [
  '#5470c6', // 蓝
  '#ee6666', // 红
  '#91cc75', // 绿
  '#fac858', // 黄
  '#73c0de', // 浅蓝
  '#9a60b4', // 紫
  '#3ba272', // 深绿
  '#f5994e', // 橙
  '#c23531', // 暗红
  '#6e7074', // 灰
  '#0066ff' // 高亮蓝
] as const

/**
 * djb2 字符串 hash → PALETTE 索引
 * - 输入：模型 key（string）
 * - 输出：稳定的色相（同一 key 永远同一颜色）
 * - 不需要加密强度；唯一目的是「不撞色」
 */
export function djb2Color(key: string): string {
  let h = 5381
  for (let i = 0; i < key.length; i++) {
    h = ((h << 5) + h) + key.charCodeAt(i)
    h = h & 0x7fffffff
  }
  return PALETTE[h % PALETTE.length]
}
