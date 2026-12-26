/**
 * console-state-map — 数据源状态词与语义色的唯一映射（单一真源）
 *
 * 状态表状态列与工作区源块状态标记共用本映射；任何页面都不得再各自写一份
 * stateLabel（迁移来源：ConsoleSourceTable.vue 与 ConsoleRuntimeSummary.vue）。
 *
 * 颜色规则（VISUAL-SPEC §5）：
 * - 文字色一律 --state-*（AA 校正值），disabled 用 --art-gray-600（文案自带语义，豁免 1.4.3）
 * - 2px 左细条仅出现在「异常 / 待授权」，细条色 = currentColor（不另给令牌）
 * - 状态永不只靠颜色表达：每种状态都有中文文案
 */

import type { ConsoleSourceState } from './composables/console-source-registry'

/** 状态枚举：注册表 7 态 + 运行摘要里的 paused */
export type ConsoleStateKey = ConsoleSourceState | 'paused'

export type ConsoleStateTone = 'info' | 'success' | 'warning' | 'error' | 'muted'

/** 状态词唯一映射：全项目只允许这一份 */
export const STATE_LABEL: Record<ConsoleStateKey, string> = {
  idle: '空闲',
  starting: '启动中',
  running: '运行中',
  stopping: '停止中',
  paused: '已暂停',
  error: '异常',
  warn_auth: '待授权',
  disabled: '已禁用'
}

/** 状态语义色槽位：idle/starting/stopping/paused → info；running → success；error → error；warn_auth → warning；disabled → muted */
export const STATE_TONE: Record<ConsoleStateKey, ConsoleStateTone> = {
  idle: 'info',
  starting: 'info',
  running: 'success',
  stopping: 'info',
  paused: 'info',
  error: 'error',
  warn_auth: 'warning',
  disabled: 'muted'
}

/** 仅「异常 / 待授权」带 2px 左细条，其余状态给条会让整列变成彩条墙 */
export function stateShowsBar(state: ConsoleStateKey): boolean {
  const tone = STATE_TONE[state]
  return tone === 'error' || tone === 'warning'
}

/** 状态词读取；未知枚举回落「空闲」，不抛错 */
export function stateLabel(state: ConsoleStateKey | string): string {
  return STATE_LABEL[state as ConsoleStateKey] ?? STATE_LABEL.idle
}

/** 语义色槽位读取；未知枚举回落 info */
export function stateTone(state: ConsoleStateKey | string): ConsoleStateTone {
  return STATE_TONE[state as ConsoleStateKey] ?? 'info'
}
