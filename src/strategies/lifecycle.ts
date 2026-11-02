/**
 * 策略生命周期状态机 —— 前后端唯一真源（前端侧）
 * ==================================================
 *
 * 背景（2026-11-02 审计发现）
 * --------------------------
 * 修复前，策略生命周期在**四个地方各有一套词汇**，彼此对不上：
 *
 *   ① 后端 `StrategyService._PROMOTE_TRANSITIONS`（9 态，唯一真正生效的状态机）
 *      draft → backtesting → pass/fail → paper → live_ready → active ↔ paused → archived
 *
 *   ② 前端 `src/strategies/types.ts` 的 `StrategyLifecycleStatus`（5 态）
 *      draft / ready_for_backtest / backtesting / backtest_passed / backtest_failed
 *
 *   ③ API 客户端 `StrategyUpdatePayload.status`（4 态）
 *      draft / testing / ready / archived
 *
 *   ④ `StrategyOverviewCard.vue` 的 `canPromote`（5 态，混用 ①②）
 *
 * 后果是可验证的功能断裂，不是风格问题：
 *   - `useStrategyCrud.saveStrategy()` 向后端写 `status: 'ready'`，
 *     而后端状态机里**根本没有 `ready` 这个状态** → 数据库出现非法状态。
 *   - `promote` 的 `targetMap` 只有 4 个键且语义与后端**相反**，
 *     导致 `draft`（新建策略的初始态）**永远无法推进**，推进按钮静默无反应。
 *   - 前端 `toResearchStatus()` 把后端的 `pass`/`fail` 原样透传，
 *     而前端类型里只有 `backtest_passed`/`backtest_failed` → 类型与运行时不一致。
 *
 * 处置
 * ----
 * 以**后端 9 态状态机为准**（SQLite 是唯一真相源，后端状态机是唯一裁决者）。
 * 前端统一使用这 9 个状态字符串；历史上前端自造的
 * `ready_for_backtest` / `backtest_passed` / `backtest_failed` 作为
 * **输入别名**保留（DB 里已有 121 条 `ready_for_backtest` 存量数据），
 * 通过 `normalizeStrategyStatus()` 归一，输出时一律使用后端词汇。
 */

/** 后端状态机的 9 个状态（与 `StrategyService._PROMOTE_TRANSITIONS` 对齐） */
export const STRATEGY_STATUSES = [
  'draft',
  'backtesting',
  'pass',
  'fail',
  'paper',
  'live_ready',
  'active',
  'paused',
  'archived'
] as const

export type StrategyStatus = (typeof STRATEGY_STATUSES)[number]

/**
 * 前端历史别名 → 后端状态词汇。
 *
 * - `ready_for_backtest`：DB 存量数据用词，等价于「尚未回测的草稿」→ `draft`。
 *   注意：它**不是**后端状态机的独立节点，后端无此状态。
 * - `backtest_passed` / `backtest_failed`：回测结论的旧称 → `pass` / `fail`。
 * - `testing` / `ready`：API payload 层的旧称 → `backtesting` / `draft`。
 */
const STATUS_ALIASES: Record<string, StrategyStatus> = {
  ready_for_backtest: 'draft',
  backtest_passed: 'pass',
  backtest_failed: 'fail',
  testing: 'backtesting',
  ready: 'draft'
}

/** 归一化任意来源的状态字符串 → 后端状态词汇（未知值降级为 draft） */
export const normalizeStrategyStatus = (status?: string | null): StrategyStatus => {
  if (!status) return 'draft'
  const raw = String(status).trim()
  if ((STRATEGY_STATUSES as readonly string[]).includes(raw)) return raw as StrategyStatus
  return STATUS_ALIASES[raw] ?? 'draft'
}

/**
 * 状态迁移表（源状态 → 允许的目标状态集合）。
 *
 * ⚠️ 必须与后端 `backend/src/apps/strategies/infrastructure/strategy_service.py`
 *    的 `_PROMOTE_TRANSITIONS` 严格一致（后端是「目标 → 允许来源」，
 *    此处是它的反向视图）。两侧均有测试锁定，任何一侧改动必须同步另一侧。
 */
export const STRATEGY_STATUS_TRANSITIONS: Record<StrategyStatus, StrategyStatus[]> = {
  draft: ['backtesting'],
  backtesting: ['draft', 'pass', 'fail'],
  fail: ['backtesting'],
  pass: ['paper'],
  paper: ['live_ready'],
  live_ready: ['active'],
  active: ['paused', 'archived'],
  paused: ['active', 'draft', 'archived'],
  archived: []
}

/** 该状态是否还能继续推进（终态 archived 不可推进） */
export const canPromoteFrom = (status?: string | null): boolean =>
  STRATEGY_STATUS_TRANSITIONS[normalizeStrategyStatus(status)].length > 0

/** 该状态下所有允许的目标状态 */
export const promoteTargetsOf = (status?: string | null): StrategyStatus[] =>
  STRATEGY_STATUS_TRANSITIONS[normalizeStrategyStatus(status)]

/** 推进按钮文案 */
export const PROMOTE_ACTION_LABEL: Record<StrategyStatus, string> = {
  draft: '发起回测',
  backtesting: '标记回测结果',
  pass: '启动模拟交易',
  fail: '重新发起回测',
  paper: '标记实盘就绪',
  live_ready: '激活实盘',
  active: '暂停实盘',
  paused: '恢复运行',
  archived: '已归档'
}

/** 状态展示元数据 */
export interface StrategyStatusMeta {
  label: string
  type: 'info' | 'success' | 'warning' | 'danger'
  description: string
  color: string
  icon: string
}

export const STRATEGY_STATUS_META: Record<StrategyStatus, StrategyStatusMeta> = {
  draft: {
    label: '草稿',
    type: 'info',
    description: '策略草稿阶段：完成代码与参数后可发起回测。',
    color: '#909399',
    icon: 'ri-draft-line'
  },
  backtesting: {
    label: '回测中',
    type: 'warning',
    description: '策略正在执行回测，请等待任务结果与门槛判定。',
    color: '#e6a23c',
    icon: 'ri-loader-4-line'
  },
  pass: {
    label: '回测通过',
    type: 'success',
    description: '最近一次回测满足收益、回撤、夏普与样本门槛。',
    color: '#67c23a',
    icon: 'ri-checkbox-circle-line'
  },
  fail: {
    label: '回测未通过',
    type: 'danger',
    description: '最近一次回测执行完成，但未通过质量门槛。',
    color: '#f56c6c',
    icon: 'ri-close-circle-line'
  },
  paper: {
    label: '模拟交易',
    type: 'info',
    description: '策略已进入模拟交易阶段，验证实盘表现。',
    color: '#409eff',
    icon: 'ri-play-circle-line'
  },
  live_ready: {
    label: '实盘就绪',
    type: 'success',
    description: '模拟交易达标，可激活进入实盘。',
    color: '#67c23a',
    icon: 'ri-shield-check-line'
  },
  active: {
    label: '实盘运行中',
    type: 'success',
    description: '策略正在实盘运行。',
    color: '#67c23a',
    icon: 'ri-play-circle-fill'
  },
  paused: {
    label: '已暂停',
    type: 'warning',
    description: '实盘已暂停，可恢复运行或撤回为草稿。',
    color: '#e6a23c',
    icon: 'ri-pause-circle-line'
  },
  archived: {
    label: '已归档',
    type: 'info',
    description: '策略已归档，不再参与推进流程。',
    color: '#909399',
    icon: 'ri-archive-line'
  }
}

/** 取状态展示元数据（未知状态降级为草稿） */
export const getStrategyStatusMeta = (status?: string | null): StrategyStatusMeta =>
  STRATEGY_STATUS_META[normalizeStrategyStatus(status)]

/**
 * 策略内容完备性 —— 与生命周期**正交**的第二个维度。
 *
 * 背景（2026-11-02）
 * ------------------
 * 修复前，前端把两个正交维度塞进了同一个 `status` 字段：
 *   - 生命周期位置：draft → backtesting → pass → …
 *   - 内容完备性：名称/说明/代码/参数是否齐全（前端自造词 `ready_for_backtest`）
 *
 * 后果是回测闸门（`useBacktestConfigActions.runBacktest`）用状态词判断
 * 「内容是否完备」，而 DB 里 121 条预置库策略的状态恰好是 `ready_for_backtest`。
 * 一旦把该词归一成 `draft`，**所有库策略都会被误判为草稿而无法发起回测**。
 *
 * 因此这里把「内容完备性」从状态里剥离出来，改为**从内容本身推导**。
 * 状态归生命周期，内容归内容，两者不再互相污染。
 */
export interface StrategyContentCompleteness {
  /** 名称 */
  hasName: boolean
  /** 说明 */
  hasSummary: boolean
  /** 代码 */
  hasCode: boolean
  /** 参数：至少一个，且每个参数的键名与标签都齐全 */
  hasParams: boolean
}

export const checkStrategyContent = (strategy?: {
  name?: string
  summary?: string
  code?: string
  params?: unknown
}): StrategyContentCompleteness => {
  const params = Array.isArray(strategy?.params) ? strategy?.params : []
  const paramFields = params as Array<{ key?: string; label?: string }>
  return {
    hasName: !!strategy?.name?.trim(),
    hasSummary: !!strategy?.summary?.trim(),
    hasCode: !!strategy?.code?.trim(),
    hasParams:
      paramFields.length > 0 && paramFields.every((p) => !!p?.key?.trim() && !!p?.label?.trim())
  }
}

/** 内容是否完备到可以发起回测（名称/说明/代码/参数齐全） */
export const isStrategyContentReady = (strategy?: {
  name?: string
  summary?: string
  code?: string
  params?: unknown
}): boolean => {
  const c = checkStrategyContent(strategy)
  return c.hasName && c.hasSummary && c.hasCode && c.hasParams
}
