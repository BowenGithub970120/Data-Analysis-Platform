/**
 * useMultiModelVisibility
 * 多模型诊断 tab 的可见性 + 配色管理 composable
 *
 * 职责：
 *   1. 提供模型 chip 状态（哪些模型当前显示在叠加图上）
 *   2. 为每个 modelKey 分配稳定的配色（不同模型不同色，对比清晰）
 *   3. 持久化用户选择到 localStorage（按 modelKey 集合存）
 *   4. 提供 toggleModel / setVisibleModels / resetToDefault 操作
 *
 * 设计：
 *   - 与 store 解耦，仅依赖传入的 diagnosticsMap 派生「候选模型列表」
 *   - 默认全选
 *   - 当 modelKey 在 map 里新增或消失时，自动用「新增即勾选、消失即清理」策略
 */
import { computed, ref, watch, type ComputedRef } from 'vue'
import type { ModelDiagnosticsMap } from '@/api/market/market-insight'

// ── 调色板（与 ECharts 默认 palette 协调，但更鲜明以便在折线/柱状图区分）──
const PALETTE = [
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
  '#44546a' // 深蓝灰
] as const

const STORAGE_KEY = 'market-insight:diagnostic:visible-models'
const STORAGE_COLORS_KEY = 'market-insight:diagnostic:model-color-overrides'

export interface ModelVisibilityState {
  /** 当前可见的 modelKey 集合 */
  visibleModelKeys: ComputedRef<Set<string>>
  /** 候选 modelKey 列表（来自 diagnosticsMap 实际有的） */
  candidateModelKeys: ComputedRef<string[]>
  /** 每个 modelKey 对应的稳定颜色（无 hash 风险，重复进入保持同色） */
  colorOf: (modelKey: string) => string
  /** 每个 modelKey 对应的人类可读名称（默认 = modelKey，可被 labelResolver 覆盖） */
  labelOf: (modelKey: string) => string
  /** 切换单个 model 的可见性 */
  toggleModel: (modelKey: string) => void
  /** 全选 / 全不选 / 重置默认 */
  setAllVisible: (visible: boolean) => void
  resetToDefault: () => void
  /** 是否所有候选都可见（用于"全选"chip 的 indeterminate 状态） */
  isAllVisible: ComputedRef<boolean>
}

export function useMultiModelVisibility(
  diagnosticsMap: ComputedRef<ModelDiagnosticsMap>,
  options?: {
    /** 自定义 modelKey → 人类可读名称解析器（默认 = modelKey） */
    labelResolver?: (modelKey: string) => string
  }
): ModelVisibilityState {
  // ── 候选 modelKey 列表（排序以稳定） ─────────────────────
  const candidateModelKeys = computed<string[]>(() =>
    Object.keys(diagnosticsMap.value ?? {}).sort()
  )

  // ── 用户选择的可见 modelKey 集合（用 Set + ref 包裹） ─────
  // 内部用 array 存（Set 不能 JSON.stringify），用 ref 跟踪
  const _internal = ref<string[]>(loadVisibleFromStorage())

  // 用户自定义配色覆盖（modelKey → color）
  const _colorOverrides = ref<Record<string, string>>(loadColorOverridesFromStorage())

  /** 派生当前可见的 modelKey 集合（用 Set 暴露） */
  const visibleModelKeys = computed<Set<string>>(() => new Set(_internal.value))

  /** 判断是否全部候选都可见 */
  const isAllVisible = computed<boolean>(() => {
    const cands = candidateModelKeys.value
    if (cands.length === 0) return true
    const set = new Set(_internal.value)
    return cands.every((k) => set.has(k))
  })

  // ── 候选列表变化时自动同步 ──────────────────────────────
  //   规则：候选新增 → 自动勾选；候选消失 → 自动从 _internal 移除
  //   这样新训练的模型无需用户操作即可看到；下线的模型不会留下脏数据
  watch(candidateModelKeys, (newKeys, oldKeys) => {
    const oldSet = new Set(oldKeys ?? [])
    const newSet = new Set(newKeys)
    // 移除已消失的
    const filtered = _internal.value.filter((k) => newSet.has(k))
    let changed = filtered.length !== _internal.value.length
    // 新增的默认勾选
    for (const k of newKeys) {
      if (!oldSet.has(k) && !filtered.includes(k)) {
        filtered.push(k)
        changed = true
      }
    }
    if (changed) {
      _internal.value = filtered
      persistVisibleToStorage(filtered)
    }
  })

  /** 切换单个 model 的可见性 */
  function toggleModel(modelKey: string): void {
    const set = new Set(_internal.value)
    if (set.has(modelKey)) {
      set.delete(modelKey)
    } else {
      set.add(modelKey)
    }
    const next = Array.from(set)
    _internal.value = next
    persistVisibleToStorage(next)
  }

  /** 全选 / 全不选（仅对当前候选） */
  function setAllVisible(visible: boolean): void {
    const next = visible ? [...candidateModelKeys.value] : []
    _internal.value = next
    persistVisibleToStorage(next)
  }

  /** 重置为默认值（当前候选全部勾选） */
  function resetToDefault(): void {
    setAllVisible(true)
  }

  /** 为 modelKey 取稳定颜色（按 modelKey 字符做 djb2 hash 索引调色板） */
  function colorOf(modelKey: string): string {
    const override = _colorOverrides.value[modelKey]
    if (override) return override
    let hash = 5381
    for (let i = 0; i < modelKey.length; i++) {
      hash = ((hash << 5) + hash + modelKey.charCodeAt(i)) >>> 0
    }
    return PALETTE[hash % PALETTE.length]
  }

  /** 为 modelKey 取人类可读名称（来自 labelResolver 或 fallback 到 modelKey） */
  function labelOf(modelKey: string): string {
    if (options?.labelResolver) {
      try {
        const resolved = options.labelResolver(modelKey)
        if (resolved && typeof resolved === 'string') return resolved
      } catch {
        /* fallback */
      }
    }
    return modelKey
  }

  return {
    visibleModelKeys,
    candidateModelKeys,
    colorOf,
    labelOf,
    toggleModel,
    setAllVisible,
    resetToDefault,
    isAllVisible
  }
}

// ── localStorage 持久化 ────────────────────────────────────────
function loadVisibleFromStorage(): string[] {
  if (typeof localStorage === 'undefined') return []
  try {
    const raw = localStorage.getItem(STORAGE_KEY)
    if (!raw) return []
    const parsed = JSON.parse(raw)
    return Array.isArray(parsed) ? parsed.filter((x): x is string => typeof x === 'string') : []
  } catch {
    return []
  }
}

function persistVisibleToStorage(keys: string[]): void {
  if (typeof localStorage === 'undefined') return
  try {
    localStorage.setItem(STORAGE_KEY, JSON.stringify(keys))
  } catch {
    /* localStorage 满 / 隐私模式时静默忽略 */
  }
}

function loadColorOverridesFromStorage(): Record<string, string> {
  if (typeof localStorage === 'undefined') return {}
  try {
    const raw = localStorage.getItem(STORAGE_COLORS_KEY)
    if (!raw) return {}
    const parsed = JSON.parse(raw)
    return parsed && typeof parsed === 'object' && !Array.isArray(parsed)
      ? (parsed as Record<string, string>)
      : {}
  } catch {
    return {}
  }
}
