/**
 * 节日庆祝配置
 *
 * 配置系统的节日烟花效果和祝福文本。
 * 支持单日节日和跨日期节日，可自定义烟花播放次数。
 *
 * ## 配置说明
 *
 * - name: 节日名称
 * - date: 节日开始日期（格式：YYYY-MM-DD）
 * - endDate: 节日结束日期（可选，用于跨日期节日）
 * - image: 烟花图片（需要预先导入）
 * - scrollText: 滚动显示的祝福文本
 * - count: 烟花播放次数（可选，默认为 3 次）
 *
 * ## 注意事项
 *
 * - 图片需要预先导入并在配置中引用
 * - 跨日期节日会在整个日期范围内生效
 * - 每个用户每天只会播放一次烟花效果
 */

import { type FestivalConfig } from '@/types/config'

export const festivalConfigList: FestivalConfig[] = [
  // 跨日期示例
  // {
  //   name: '系统升级',
  //   date: '2025-11-03',
  //   endDate: '2025-11-09',
  //   image: '',
  //   count: 3,
  //   scrollText: '🚀 系统升级测试阶段正式开启！'
  // }
  // 单日示例：圣诞节
  // {
  //   name: '圣诞节',
  //   date: '2024-12-25',
  //   image: '',
  //   count: 3,
  //   scrollText: 'Merry Christmas！祝您圣诞快乐！',
  // }
]
