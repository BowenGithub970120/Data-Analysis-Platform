/**
 * 进口牛肉「每日涨跌统计」视图的主题常量
 *
 * 集中管理颜色、持平阈值、次坐标轴配置等，确保图表与汇总表配色、口径一致，
 * 后续若做预警高亮也沿用本板。
 */

/** 涨：绿（对齐 Element Plus 成功色） */
export const UPTICK_UP_COLOR = '#67C23A'

/** 跌：红（对齐 Element Plus 危险色） */
export const UPTICK_DOWN_COLOR = '#F56C6C'

/** 平：灰（对齐 Element Plus 信息/占位色） */
export const UPTICK_FLAT_COLOR = '#C0C4CC'

/**
 * 持平阈值（元/公斤，两位小数口径）。
 *
 * 涨跌绝对金额统一保留 2 位小数；当 round 后差值为 0 即判为「平」。
 * 阈值取 0.005 使得 ±0.01 的差值被识别为涨/跌，±0.00 为平。
 */
export const UPTICK_EPSILON = 0.005

/** 次坐标轴（上涨比例 %）配置：独立右轴，范围 0~100 */
export const UPTICK_SECONDARY_AXIS = {
  type: 'value' as const,
  name: '上涨比例(%)',
  position: 'right' as const,
  min: 0,
  max: 100,
  axisLine: {
    show: true,
    lineStyle: { color: UPTICK_UP_COLOR }
  },
  axisLabel: {
    formatter: '{value}%',
    fontSize: 10
  },
  splitLine: { show: false }
}
