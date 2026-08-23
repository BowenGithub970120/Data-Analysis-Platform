/**
 * useStrategyParams.ts
 * 策略参数构建器逻辑（StrategyParamsBuilder + index.vue 共享）
 * 修复：移除 deep watcher，改用受控同步，根治递归更新
 */
import { computed, nextTick, ref, watch } from 'vue'
import { ElMessage } from '@/utils/element'
import { type StrategyParameterField } from '@/strategies'
import { createParamField, getCodeParamKeys } from '../utils/strategyTransformers'
import { mergeParamsWithCode } from './useDraftSync'

type StrategyParameterFieldWithUiId = StrategyParameterField & { __uiId?: string }

export interface ParamEntry {
  param: StrategyParameterField
  index: number
}

export function useStrategyParams(options: {
  /** 草稿参数数组（直接修改） */
  getParams: () => StrategyParameterField[]
  /** 草稿代码（用于按代码同步） */
  getCode: () => string
  /** 滚动到参数构建器 */
  scrollToBuilder?: () => void
}) {
  // ── 本地状态 ────────────────────────────────────────────────────
  const paramOptionsText = ref<string[]>([])
  const collapsedParamIds = ref<string[]>([])
  const _collapsedParamsByStrategy = ref<Record<string, string[]>>({})

  // ── 初始化：从 params 同步 optionsText（单向，仅执行一次）────────────
  const syncParamOptionsTextFromParams = () => {
    const params = options.getParams()
    const newText: string[] = []
    params.forEach((param) => {
      if (param.type === 'select' && Array.isArray(param.options)) {
        newText.push(
          param.options
            .map((opt: { value?: unknown; label?: string }) => `${opt.value ?? opt.label ?? ''}`)
            .join('\n')
        )
      } else {
        newText.push('')
      }
    })
    paramOptionsText.value = newText
  }

  // 初始化
  syncParamOptionsTextFromParams()

  // ── 监听 params 数组长度变化，同步 optionsText 长度（不触发递归）────
  watch(
    () => options.getParams().length,
    () => {
      const params = options.getParams()
      // 只处理长度不一致的情况
      if (paramOptionsText.value.length !== params.length) {
        const newText = [...paramOptionsText.value]
        while (newText.length < params.length) newText.push('')
        while (newText.length > params.length) newText.pop()
        paramOptionsText.value = newText
      }
      // 同时修正每个 select 参数的 options（单向：text -> options）
      syncOptionsFromText()
    }
  )

  // ── 从 text 同步到 param.options（用户编辑 textarea 后调用）──────────
  const syncOptionsFromText = () => {
    const params = options.getParams()
    params.forEach((param, index) => {
      if (param.type === 'select') {
        const raw = paramOptionsText.value[index] || ''
        const newOptions = raw
          .split(/\r?\n/)
          .map((item) => item.trim())
          .filter(Boolean)
          .map((value) => ({ label: value, value }))
        // 仅在内容真正变化时赋值，避免触发无谓的响应式更新
        const currentStr = JSON.stringify(param.options)
        const newStr = JSON.stringify(newOptions)
        if (currentStr !== newStr) {
          param.options = newOptions
        }
      } else if (param.type === 'integer' || param.type === 'number') {
        // 确保 step 存在
        // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
        if (typeof (param as any).step !== 'number') {
          // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
          ;(param as any).step = param.type === 'integer' ? 1 : 0.1
        }
      } else if (param.options?.length) {
        param.options = []
      }
    })
  }

  // ── 暴露方法：当用户编辑 textarea 后调用 ─────────────────────────────
  const onOptionsTextChange = (index: number) => {
    const params = options.getParams()
    const param = params[index]
    if (!param || param.type !== 'select') return
    syncOptionsFromText()
  }

  // ── UI ID 管理 ──────────────────────────────────────────────────────────
  const getParamUiId = (param: StrategyParameterField, index: number) => {
    if (!(param as StrategyParameterFieldWithUiId).__uiId) {
      ;(param as StrategyParameterFieldWithUiId).__uiId =
        `param-${Date.now()}-${index}-${Math.random().toString(36).slice(2, 8)}`
    }
    return (param as StrategyParameterFieldWithUiId).__uiId as string
  }

  const isParamCollapsed = (param: StrategyParameterField, index: number) =>
    collapsedParamIds.value.includes(getParamUiId(param, index))

  const toggleParamCollapsed = (param: StrategyParameterField, index: number) => {
    const id = getParamUiId(param, index)
    if (collapsedParamIds.value.includes(id)) {
      collapsedParamIds.value = collapsedParamIds.value.filter((item) => item !== id)
    } else {
      collapsedParamIds.value.push(id)
    }
  }

  const collapseAllParams = () => {
    if (!options.getParams().length) {
      ElMessage.info('当前还没有可折叠的参数')
      return
    }
    collapsedParamIds.value = options.getParams().map((param, index) => getParamUiId(param, index))
    ElMessage.success('已折叠全部参数')
  }

  const expandAllParams = () => {
    if (!options.getParams().length) {
      ElMessage.info('当前还没有可展开的参数')
      return
    }
    collapsedParamIds.value = []
    ElMessage.success('已展开全部参数')
  }

  // ── 参数对（双列布局） ─────────────────────────────────────────────────
  const paramPairs = computed(() => {
    const pairs: Array<ParamEntry[]> = []
    const params = options.getParams()
    for (let index = 0; index < params.length; index += 2) {
      pairs.push(
        params.slice(index, index + 2).map((param, offset) => ({
          param,
          index: index + offset
        }))
      )
    }
    return pairs
  })

  // ── 添加参数 ────────────────────────────────────────────────────────────
  const addParam = () => {
    options.getParams().push({
      ...createParamField(),
      __uiId: `param-${Date.now()}-${options.getParams().length}`
    } as StrategyParameterFieldWithUiId)
    paramOptionsText.value.push('')
    const index = options.getParams().length - 1
    const param = options.getParams()[index]
    if (param) {
      const id = getParamUiId(param, index)
      collapsedParamIds.value = collapsedParamIds.value.filter((item) => item !== id)
    }
    nextTick(() => {
      options.scrollToBuilder?.()
    })
    ElMessage.success(`已添加参数，当前共 ${options.getParams().length} 项`)
  }

  // ── 删除参数 ────────────────────────────────────────────────────────────
  const removeParam = (index: number) => {
    const param = options.getParams()[index]
    if (param) {
      const id = getParamUiId(param, index)
      collapsedParamIds.value = collapsedParamIds.value.filter((item) => item !== id)
    }
    options.getParams().splice(index, 1)
    paramOptionsText.value.splice(index, 1)
  }

  // ── 复制参数 ───────────────────────────────────────────────────────────
  const duplicateParam = (index: number) => {
    const target = options.getParams()[index]
    if (!target) return
    options.getParams().splice(index + 1, 0, {
      ...target,
      key: target.key ? `${target.key}_copy` : '',
      options: target.options ? [...target.options] : undefined,
      __uiId: undefined
    } as StrategyParameterFieldWithUiId)
    paramOptionsText.value.splice(index + 1, 0, paramOptionsText.value[index] || '')
  }

  // ── 按代码同步键名（mergeParamsWithCode 统一使用 useDraftSync 导出版本）────
  const syncParamKeysFromCode = (showSuccess = true) => {
    const code = options.getCode() || ''
    const codeKeys = getCodeParamKeys(code)
    if (!codeKeys.length) {
      if (showSuccess) ElMessage.warning('未从策略代码中识别到 params 或 self.p.xxx，无法同步键名')
      return
    }
    const params = options.getParams()
    const newParams = mergeParamsWithCode([...params], code)
    params.length = 0
    params.push(...newParams)
    // 同步 optionsText
    syncParamOptionsTextFromParams()
    if (showSuccess) ElMessage.success(`已按策略代码同步 ${codeKeys.length} 个参数键名`)
  }

  return {
    paramOptionsText,
    collapsedParamIds,
    getParamUiId,
    isParamCollapsed,
    toggleParamCollapsed,
    collapseAllParams,
    expandAllParams,
    paramPairs,
    addParam,
    removeParam,
    duplicateParam,
    syncParamOptionsText: syncParamOptionsTextFromParams,
    syncParamKeysFromCode,
    mergeParamsWithCode,
    onOptionsTextChange,
    syncOptionsFromText
  }
}
