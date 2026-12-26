/**
 * console-row-actions — 行内动作集的可见性 / 禁用判定（纯函数，表驱动可单测）
 *
 * 迁移来源：ConsoleSourceTable.vue 的 `visibleActions`(388-395) /
 * `actionTooltip`(397-408) / `isActionDisabled`(410-417) **整段搬入，判定条件不改**。
 *
 * 边界继承清单（UX-SPEC §3.3 B1~B12，每条都有单测断言）：
 * - B1  !row.enabledKnown || !row.enabled → 全禁 + 「该数据源已禁用，请在设置中启用」
 * - B2  warn_auth 且动作是 start/retry     → 禁 + 「需先完成授权」
 * - B3  !row.vAuth[action]                 → 禁 + 「暂无操作权限」
 * - B4  stop && !supportsIndividualStop    → 禁 + 「该数据源不支持单独停止」
 * - B5  config && !row.settingsDomain      → 禁 + 「该数据源暂不支持可视化配置」
 * - B6  idle | disabled → 追加 start
 * - B7  running | starting → 追加 stop
 * - B8  warn_auth → 追加 auth
 * - B9  error → 追加 retry
 * - B10 动作必须落在 row.actions 白名单内（交集过滤）
 * - B11 牧集源追加 auth 入口（授权与配置分离）
 * - B12 config 的目标域由呈现层覆盖表决定（牧集 → core-price + 牧集子源，不得开 mooket-auth）
 *
 * 判定顺序：先 B1（整源禁用）→ 再 B2/B3/B4/B5（单动作禁用）→ 可见性由 B6~B11 决定。
 */

import { supportsIndividualStop } from './composables/useConsoleSourceActions'
import type { ConsoleActionKey, ConsoleTableRow } from './composables/console-source-registry'
import {
  resolveAuthTarget,
  resolveConfigTarget,
  type ConsoleConfigTarget
} from './console-price-sub'

export const ACTION_LABELS: Record<ConsoleActionKey, string> = {
  start: '启动',
  stop: '停止',
  auth: '授权',
  retry: '重试',
  locate: '定位',
  log: '日志',
  config: '配置'
}

/** 展示顺序：定位 → 日志 → 配置 → 主操作 → 授权（UX-SPEC §4.2，DOM 顺序即视觉顺序） */
export const ACTION_ORDER: ConsoleActionKey[] = [
  'locate',
  'log',
  'config',
  'start',
  'stop',
  'retry',
  'auth'
]

/** 牧集源 nativeKey：需要独立「授权」入口 */
export const MOOKET_NATIVE_KEY = 'mooket'

export function isMooketRow(row: ConsoleTableRow): boolean {
  return (row.nativeKey ?? row.key) === MOOKET_NATIVE_KEY
}

export function actionLabel(action: ConsoleActionKey): string {
  return ACTION_LABELS[action]
}

/** 动作对应的权限键（v-auth 用）；源未声明该动作权限时返回 undefined */
export function actionAuthKey(row: ConsoleTableRow, action: ConsoleActionKey): string | undefined {
  return row.vAuth[action]
}

/**
 * 可见动作集：状态决定「主操作」，`row.actions` 白名单做交集过滤（B10）。
 * 牧集源额外追加 auth 入口（B11），使授权与配置彻底分开。
 */
export function visibleActions(row: ConsoleTableRow): ConsoleActionKey[] {
  const stateActions: ConsoleActionKey[] = ['locate', 'log', 'config']
  if (row.state === 'idle' || row.state === 'disabled') stateActions.push('start')
  if (row.state === 'running' || row.state === 'starting') stateActions.push('stop')
  if (row.state === 'warn_auth') stateActions.push('auth')
  if (row.state === 'error') stateActions.push('retry')
  if (isMooketRow(row) && !stateActions.includes('auth')) stateActions.push('auth')
  return ACTION_ORDER.filter(
    (action) => stateActions.includes(action) && row.actions.includes(action)
  )
}

/** 禁用原因（空串 = 可用）；tooltip 文案逐字保留，不得改写 */
export function actionTooltip(row: ConsoleTableRow, action: ConsoleActionKey): string {
  if (!row.enabledKnown || !row.enabled) return '该数据源已禁用，请在设置中启用'
  if (row.state === 'warn_auth' && (action === 'start' || action === 'retry')) {
    return '需先完成授权'
  }
  if (!row.vAuth[action]) return '暂无操作权限'
  if (action === 'stop' && !supportsIndividualStop(row)) {
    return '该数据源不支持单独停止'
  }
  if (action === 'config' && !row.settingsDomain) return '该数据源暂不支持可视化配置'
  return ''
}

export function isActionDisabled(row: ConsoleTableRow, action: ConsoleActionKey): boolean {
  if (!row.enabledKnown || !row.enabled) return true
  if (row.state === 'warn_auth' && (action === 'start' || action === 'retry')) return true
  if (!row.vAuth[action]) return true
  if (action === 'stop' && !supportsIndividualStop(row)) return true
  if (action === 'config' && !row.settingsDomain) return true
  return false
}

/**
 * 动作的目标落点（B12）。
 * - config → 呈现层覆盖表优先（牧集 → core-price + 牧集子源）
 * - auth   → 固定 mooket-auth 域，不受覆盖表污染
 * - 其它   → null（无落点，由父级按原路径处理）
 */
export function resolveActionTarget(
  row: ConsoleTableRow,
  action: ConsoleActionKey
): ConsoleConfigTarget | null {
  if (action === 'config') return resolveConfigTarget(row.nativeKey ?? row.key, row.settingsDomain)
  if (action === 'auth') return resolveAuthTarget()
  return null
}
