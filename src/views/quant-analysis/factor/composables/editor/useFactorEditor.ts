/**
 * 因子编辑器 Composable（增强版）
 * ==============================
 * 封装 Monaco 编辑器初始化 + factor DSL/Python 语言 + 自动补全 + 悬浮文档
 * + 实时校验 + Python 模式支持 + 编辑规则
 */
import { ref } from 'vue'
import * as monaco from 'monaco-editor'
import editorWorker from 'monaco-editor/esm/vs/editor/editor.worker?worker'
import { OPERATORS, DATA_COLUMNS, FACTOR_CONSTANTS } from '../../constants/factor-language'
import { factorApi } from '@/api/quant/factor'

// ── MonacoEnvironment ────────────────────────────────────────────────────────
self.MonacoEnvironment = {
  getWorker() {
    return new editorWorker()
  }
}

// ── 语言/主题注册（只注册一次）──────────────────────────────────────────────────
let registered = false

interface RuleField {
  name: string
  syntax?: string
  description?: string
  level?: number | string
  category?: string
  severity?: 'error' | 'warning'
  message?: string
  suggestion?: string
  [k: string]: unknown
}

interface EditingRuleSet {
  allowed_operators?: RuleField[]
  allowed_columns?: RuleField[]
  allowed_constants?: RuleField[]
  forbidden_imports?: RuleField[]
  forbidden_builtins?: RuleField[]
  [k: string]: unknown
}

interface EditingRules {
  formula?: EditingRuleSet
  python?: EditingRuleSet
  [k: string]: unknown
}

let editingRulesCache: EditingRules | null = null

function registerFactorLanguage(): void {
  if (registered) return
  registered = true

  // 1. 注册 factor 语言
  monaco.languages.register({ id: 'factor' })

  // 2. Monarch tokenizer
  const operatorNames = OPERATORS.map((o) => o.name)
  const operatorPattern = new RegExp('\\b(' + operatorNames.join('|') + ')\\b')

  monaco.languages.setMonarchTokensProvider('factor', {
    tokenizer: {
      root: [
        [/#.*$/, 'comment'],
        [/"""/, 'string'],
        [/'[^']*'/, 'string'],
        [/"[^"]*"/, 'string'],
        [operatorPattern, 'keyword'],
        [
          /\b(CLOSE|OPEN|HIGH|LOW|VOL|VOLUME|AMOUNT|DATE|CODE|CAP|TURNOVER|close|open|high|low|vol|volume|amount|date|code|cap|turnover)\b/,
          'variable'
        ],
        [/\b(True|False|None|nan|inf)\b/, 'constant'],
        [
          /\b(abs|round|min|max|sum|len|range|zip|enumerate|print|int|float|str|bool|list|tuple|dict)\b/,
          'function'
        ],
        [/\b(pd|np|math|Series|DataFrame)\b/, 'type'],
        [/\b(\d+\.?\d*)\b/, 'number']
      ]
    }
  })

  // 3. quant-dark 主题
  monaco.editor.defineTheme('quant-dark', {
    base: 'vs-dark',
    inherit: true,
    rules: [
      { token: 'keyword', foreground: 'c678dd', fontStyle: 'bold' },
      { token: 'string', foreground: '98c379' },
      { token: 'comment', foreground: '5c6370', fontStyle: 'italic' },
      { token: 'number', foreground: 'd19a66' },
      { token: 'function', foreground: '61afef' },
      { token: 'variable', foreground: 'e5c07b' },
      { token: 'constant', foreground: '56b6c2' },
      { token: 'type', foreground: 'e06c75' }
    ],
    colors: {
      'editor.background': '#111827',
      'editor.foreground': '#cbd5e1',
      'editorLineNumber.foreground': '#475569',
      'editorCursor.foreground': '#38bdf8',
      'editor.selectionBackground': '#1e293b'
    }
  })

  // 4. 自动补全
  monaco.languages.registerCompletionItemProvider('factor', {
    triggerCharacters: ['.', '('],
    provideCompletionItems(model, position) {
      const word = model.getWordUntilPosition(position)
      const range: monaco.IRange = {
        startLineNumber: position.lineNumber,
        endLineNumber: position.lineNumber,
        startColumn: word.startColumn,
        endColumn: word.endColumn
      }

      // 如果有编辑规则，使用规则中的算子；否则用静态数据
      const ops = editingRulesCache?.formula?.allowed_operators
      let opSuggestions: monaco.languages.CompletionItem[]

      if (ops && ops.length > 0) {
        opSuggestions = ops.map((op: RuleField) => ({
          label: op.name,
          kind: monaco.languages.CompletionItemKind.Function,
          insertText: (op.syntax ?? '').replace(/\(([^)]*)\)/, (_: string, args: string) => {
            const params = args.split(',').map((p: string, i: number) => `\${${i + 1}:${p.trim()}}`)
            return `(${params.join(', ')})`
          }),
          insertTextRules: monaco.languages.CompletionItemInsertTextRule.InsertAsSnippet,
          documentation: `${op.syntax}\n\n${op.description}`,
          detail: `L${op.level} ${op.category}`,
          range
        }))
      } else {
        opSuggestions = OPERATORS.map((op) => ({
          label: op.name,
          kind: monaco.languages.CompletionItemKind.Function,
          insertText: op.insertText,
          insertTextRules: monaco.languages.CompletionItemInsertTextRule.InsertAsSnippet,
          documentation: `${op.signature}\n\n${op.description}`,
          detail: `L${op.level} ${op.category}`,
          range
        }))
      }

      const suggestions: monaco.languages.CompletionItem[] = [
        ...opSuggestions,
        ...DATA_COLUMNS.map((col) => ({
          label: col,
          kind: monaco.languages.CompletionItemKind.Variable,
          insertText: col,
          documentation: 'DataFrame 数据列',
          range
        })),
        ...FACTOR_CONSTANTS.filter((c) => !DATA_COLUMNS.includes(c)).map((c) => ({
          label: c,
          kind: ['pd', 'np', 'math', 'Series', 'DataFrame'].includes(c)
            ? monaco.languages.CompletionItemKind.Module
            : ['True', 'False', 'None', 'nan', 'inf'].includes(c)
              ? monaco.languages.CompletionItemKind.Constant
              : monaco.languages.CompletionItemKind.Function,
          insertText: c,
          documentation: ['pd', 'np', 'math'].includes(c)
            ? 'Python 模块'
            : ['Series', 'DataFrame'].includes(c)
              ? 'pandas 数据类型'
              : ['True', 'False', 'None', 'nan', 'inf'].includes(c)
                ? '常量'
                : 'Python 内置函数',
          range
        }))
      ]

      return { suggestions }
    }
  })

  // 5. 悬浮文档
  monaco.languages.registerHoverProvider('factor', {
    provideHover(model, position) {
      const word = model.getWordAtPosition(position)
      if (!word) return null

      const op = OPERATORS.find((o) => o.name === word.word)
      if (op) {
        return {
          range: new monaco.Range(
            position.lineNumber,
            word.startColumn,
            position.lineNumber,
            word.endColumn
          ),
          contents: [
            { value: `**${op.signature}**` },
            { value: op.description },
            { value: `层级: L${op.level} | 分类: ${op.category}` }
          ]
        }
      }
      return null
    }
  })
}

// ── 实时校验 ─────────────────────────────────────────────────────────────────

function validateFormulaCode(code: string, rules?: EditingRuleSet): monaco.editor.IMarkerData[] {
  const markers: monaco.editor.IMarkerData[] = []
  const allowedNames = new Set([
    ...(rules?.allowed_operators || []).map((o: RuleField) => o.name),
    ...(rules?.allowed_columns || []).map((c: RuleField) => c.name),
    ...(rules?.allowed_constants || []).map((c: RuleField) => c.name),
    'True',
    'False',
    'None',
    'nan',
    'inf',
    'pd',
    'np',
    'math',
    'Series',
    'DataFrame',
    ...DATA_COLUMNS
  ])

  // 扫描所有标识符调用
  const identifierRegex = /\b([A-Za-z_]\w*)\s*\(/g
  let match: RegExpExecArray | null
  while ((match = identifierRegex.exec(code)) !== null) {
    const name = match[1]
    if (!allowedNames.has(name) && !allowedNames.has(name.toUpperCase())) {
      const line = code.substring(0, match.index).split('\n').length
      const lastNewline = code.lastIndexOf('\n', match.index)
      const col = match.index - lastNewline
      const similar = findSimilarOperator(name, rules?.allowed_operators || OPERATORS)
      markers.push({
        severity: monaco.MarkerSeverity.Error,
        message: similar
          ? `"${name}" 不是合法算子。是否要用 "${similar}"？`
          : `"${name}" 不是合法算子，请查看可用算子列表`,
        startLineNumber: line,
        startColumn: col,
        endLineNumber: line,
        endColumn: col + name.length
      })
    }
  }

  // 检测禁止模式
  if (/\bimport\s/.test(code)) {
    const line = code.split('\n').findIndex((l) => /\bimport\s/.test(l)) + 1
    markers.push({
      severity: monaco.MarkerSeverity.Error,
      message: '公式模式禁止使用 import 语句',
      startLineNumber: line,
      startColumn: 1,
      endLineNumber: line,
      endColumn: 20
    })
  }
  if (/\bclass\s/.test(code)) {
    const line = code.split('\n').findIndex((l) => /\bclass\s/.test(l)) + 1
    markers.push({
      severity: monaco.MarkerSeverity.Error,
      message: '公式模式禁止定义 class',
      startLineNumber: line,
      startColumn: 1,
      endLineNumber: line,
      endColumn: 20
    })
  }
  if (/\bdef\s/.test(code)) {
    const line = code.split('\n').findIndex((l) => /\bdef\s/.test(l)) + 1
    markers.push({
      severity: monaco.MarkerSeverity.Error,
      message: '公式模式禁止定义函数，请使用内置算子组合',
      startLineNumber: line,
      startColumn: 1,
      endLineNumber: line,
      endColumn: 20
    })
  }

  return markers
}

function validatePythonCode(code: string, rules?: EditingRuleSet): monaco.editor.IMarkerData[] {
  const markers: monaco.editor.IMarkerData[] = []

  // 禁止导入检测
  for (const forbidden of rules?.forbidden_imports || []) {
    const moduleName = forbidden.name.replace('no_', '')
    const regex = new RegExp(`\\bimport\\s+${moduleName}\\b|\\bfrom\\s+${moduleName}\\b`)
    const idx = code.search(regex)
    if (idx >= 0) {
      const line = code.substring(0, idx).split('\n').length
      markers.push({
        severity:
          forbidden.severity === 'error'
            ? monaco.MarkerSeverity.Error
            : monaco.MarkerSeverity.Warning,
        message: forbidden.message + (forbidden.suggestion ? ` ${forbidden.suggestion}` : ''),
        startLineNumber: line,
        startColumn: 1,
        endLineNumber: line,
        endColumn: 50
      })
    }
  }

  // 禁止内建函数检测
  for (const fb of rules?.forbidden_builtins || []) {
    const funcName = fb.name.replace('no_', '')
    const regex = new RegExp(`\\b${funcName}\\s*\\(`)
    const idx = code.search(regex)
    if (idx >= 0) {
      const line = code.substring(0, idx).split('\n').length
      markers.push({
        severity:
          fb.severity === 'error' ? monaco.MarkerSeverity.Error : monaco.MarkerSeverity.Warning,
        message: fb.message + (fb.suggestion ? ` ${fb.suggestion}` : ''),
        startLineNumber: line,
        startColumn: 1,
        endLineNumber: line,
        endColumn: 30
      })
    }
  }

  // 类结构检测
  if (!/class\s+\w+\s*\(\s*FactorBase\s*\)/.test(code)) {
    markers.push({
      severity: monaco.MarkerSeverity.Error,
      message: 'Python 因子必须定义继承 FactorBase 的类',
      startLineNumber: 1,
      startColumn: 1,
      endLineNumber: 1,
      endColumn: 1
    })
  }
  if (!/def\s+compute\s*\(\s*self\s*,\s*df\s*\)/.test(code)) {
    markers.push({
      severity: monaco.MarkerSeverity.Error,
      message: '必须实现 compute(self, df: pd.DataFrame) 方法',
      startLineNumber: 1,
      startColumn: 1,
      endLineNumber: 1,
      endColumn: 1
    })
  }

  return markers
}

function findSimilarOperator(input: string, operators: unknown[]): string | null {
  const upper = input.toUpperCase()
  let best: string | null = null
  let bestDist = 3
  for (const op of operators) {
    const opObj = op as { name?: unknown }
    const opName = typeof opObj.name === 'string' ? opObj.name : String(op)
    const d = levenshtein(upper, opName.toUpperCase())
    if (d > 0 && d < bestDist) {
      bestDist = d
      best = opName
    }
  }
  return best
}

function levenshtein(a: string, b: string): number {
  if (a.length < b.length) return levenshtein(b, a)
  if (!b.length) return a.length
  const prev = Array.from({ length: b.length + 1 }, (_, i) => i)
  for (let i = 0; i < a.length; i++) {
    const curr = [i + 1]
    for (let j = 0; j < b.length; j++) {
      curr[j + 1] = Math.min(prev[j + 1] + 1, curr[j] + 1, prev[j] + (a[i] === b[j] ? 0 : 1))
    }
    Object.assign(prev, curr)
  }
  return prev[b.length]
}

// ── Python 因子默认模板 ─────────────────────────────────────────────────────

const PYTHON_FACTOR_TEMPLATE = `from backend.modules.factor_engine.generate import FactorBase
import pandas as pd
import numpy as np

class MyCustomFactor(FactorBase):
    """在此编写你的因子逻辑"""
    name = "my_custom_factor"
    description = "自定义因子"
    category = "custom"

    def compute(self, df: pd.DataFrame) -> pd.Series:
        # 使用 df 的列：CLOSE, OPEN, HIGH, LOW, VOLUME, AMOUNT 等
        # 返回 pd.Series，长度须与 df 一致
        close = df["close"]
        result = (close - close.shift(1)) / close.shift(1).replace(0, float("nan"))
        return result
`

// ── Composable ────────────────────────────────────────────────────────────────

export function useFactorEditor() {
  const codeEditorRef = ref<HTMLElement>()
  const editorReady = ref(false)
  const formulaCode = ref('(CLOSE - REF(CLOSE, 1)) / REF(CLOSE, 1)  // 1日动量')
  const testResult = ref<TestFormulaResult | null>(null)
  const isTesting = ref(false)
  const isSaving = ref(false)
  const savedFactors = ref<FactorDefinitionItem[]>([])
  const codeType = ref<'公式' | 'Python'>('公式')
  // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 泛型 any（动态响应/引用，运行时结构未知）
  const editingRules = ref<any>(null)

  let editorInstance: monaco.editor.IStandaloneCodeEditor | null = null
  let isProgrammaticUpdate = false
  let validationTimer: ReturnType<typeof setTimeout> | null = null

  // ── 编辑规则加载 ───────────────────────────────────────────────────────

  async function loadEditingRules(): Promise<void> {
    try {
      const res = await factorApi.getEditingRules()
      // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
      editingRules.value = (res as any)?.data || res
      editingRulesCache = editingRules.value
    } catch (error: unknown) {
      console.error('[useFactorEditor->res] error:', error)
      // 规则加载失败不阻塞编辑器
    }
  }

  // ── 实时校验 ───────────────────────────────────────────────────────────

  function setupRealtimeValidation(editor: monaco.editor.IStandaloneCodeEditor): void {
    editor.onDidChangeModelContent(() => {
      if (validationTimer) clearTimeout(validationTimer)
      validationTimer = setTimeout(() => {
        const model = editor.getModel()
        if (!model) return
        const code = model.getValue()
        let markers: monaco.editor.IMarkerData[] = []

        if (codeType.value === '公式') {
          markers = validateFormulaCode(code, editingRules.value?.formula)
        } else {
          markers = validatePythonCode(code, editingRules.value?.python)
        }

        monaco.editor.setModelMarkers(model, 'factor-validator', markers)
      }, 300)
    })
  }

  // ── 后端校验错误映射到编辑器 ───────────────────────────────────────────

  function applyValidationErrors(errors: ValidationDetail[]): void {
    const model = editorInstance?.getModel()
    if (!model) return

    const markers: monaco.editor.IMarkerData[] = errors.map((err) => ({
      severity:
        err.severity === 'error' ? monaco.MarkerSeverity.Error : monaco.MarkerSeverity.Warning,
      message: err.suggestion ? `${err.message} ${err.suggestion}` : err.message,
      startLineNumber: err.line || 1,
      startColumn: err.column || 1,
      endLineNumber: err.line || 1,
      endColumn: (err.column || 1) + (err.node_repr?.length || 10)
    }))

    monaco.editor.setModelMarkers(model, 'factor-backend-validator', markers)
  }

  // ── 编辑器操作 ───────────────────────────────────────────────────────────

  function initEditor(initialCode: string): void {
    if (!codeEditorRef.value) return
    registerFactorLanguage()

    editorInstance = monaco.editor.create(codeEditorRef.value, {
      value: initialCode,
      language: codeType.value === 'Python' ? 'python' : 'factor',
      theme: 'quant-dark',
      minimap: { enabled: false },
      fontSize: 14,
      fontFamily: "'Fira Code', 'Consolas', monospace",
      lineNumbers: 'on',
      renderLineHighlight: 'line',
      automaticLayout: true,
      scrollBeyondLastLine: false,
      wordWrap: 'on',
      tabSize: 4,
      insertSpaces: true,
      padding: { top: 12, bottom: 12 }
    })

    editorInstance.onDidChangeModelContent(() => {
      if (isProgrammaticUpdate) return
      formulaCode.value = editorInstance!.getValue()
    })

    setupRealtimeValidation(editorInstance)
    editorReady.value = true
  }

  function updateEditor(code: string): void {
    if (editorInstance && editorInstance.getValue() !== code) {
      isProgrammaticUpdate = true
      editorInstance.setValue(code)
      isProgrammaticUpdate = false
    }
  }

  function switchCodeType(newType: '公式' | 'Python'): void {
    codeType.value = newType
    if (!editorInstance) return

    const model = editorInstance.getModel()
    if (!model) return

    // 切换 Monaco 语言
    monaco.editor.setModelLanguage(model, newType === 'Python' ? 'python' : 'factor')

    // 切换默认代码
    if (newType === 'Python' && (!formulaCode.value || formulaCode.value.startsWith('(CLOSE'))) {
      updateEditor(PYTHON_FACTOR_TEMPLATE)
      formulaCode.value = PYTHON_FACTOR_TEMPLATE
    } else if (newType === '公式' && formulaCode.value.includes('class ')) {
      updateEditor('(CLOSE - REF(CLOSE, 1)) / REF(CLOSE, 1)  // 1日动量')
      formulaCode.value = '(CLOSE - REF(CLOSE, 1)) / REF(CLOSE, 1)  // 1日动量'
    }

    // 清除旧的 Marker
    monaco.editor.setModelMarkers(model, 'factor-validator', [])
    monaco.editor.setModelMarkers(model, 'factor-backend-validator', [])
  }

  function forceLayoutEditor(): void {
    editorInstance?.layout()
  }

  function dispose(): void {
    if (validationTimer) clearTimeout(validationTimer)
    editorInstance?.dispose()
    editorInstance = null
  }

  // ── 因子业务操作 ─────────────────────────────────────────────────────────

  async function testFormula(): Promise<void> {
    isTesting.value = true
    try {
      const res = await factorApi.testFormula({
        formula: formulaCode.value,
        code_type: codeType.value
      })
      testResult.value = res as unknown as TestFormulaResult

      // 映射后端校验错误到编辑器
      // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
      const result = res as any
      if (result?.validation_errors?.length > 0) {
        applyValidationErrors(result.validation_errors)
      } else {
        // 清除后端 Marker
        const model = editorInstance?.getModel()
        if (model) {
          monaco.editor.setModelMarkers(model, 'factor-backend-validator', [])
        }
      }
    } catch (e: unknown) {
      testResult.value = { valid: false, error: String(e) }
    } finally {
      isTesting.value = false
    }
  }

  async function saveFactor(data: SaveFactorParams): Promise<void> {
    isSaving.value = true
    try {
      await factorApi.saveDefinition({
        ...data,
        code: formulaCode.value,
        code_type: codeType.value
      })
      // 刷新因子目录和全局列表（#1 闭环修复）
      const { loadFactorCatalog } = await import('../core/useFactorState')
      loadFactorCatalog()
      // 刷新编辑器的已保存列表
      await loadSavedFactors()
      // #2 三源统一：同步写入 factorLibrary（Pinia Store），使 Composition/Correlation 面板可见新因子
      const { useQuantFactorStore } = await import('@/store/modules/quant-factor')
      const factorStore = useQuantFactorStore()
      const exists = factorStore.factorLibrary.some((f) => f.name === data.name)
      if (!exists) {
        factorStore.addFactor({
          name: data.name,
          description: data.description || '',
          assetType: 'stock',
          icMean: 0,
          icIR: 0,
          icStd: 0,
          winRate: 0,
          icSeries: [],
          timestamps: [],
          researchConclusion: ''
        })
      }
    } finally {
      isSaving.value = false
    }
  }

  async function loadSavedFactors(): Promise<void> {
    try {
      const res = await factorApi.listDefinitions()
      savedFactors.value = (res as unknown as { items: FactorDefinitionItem[] })?.items || []
    } catch (error: unknown) {
      console.error('[useFactorEditor->res] error:', error)
      /* ignore */
    }
  }

  async function loadFactorToEditor(factorId: string): Promise<void> {
    try {
      const res = await factorApi.getDefinition(factorId)
      const def = res as unknown as FactorDefinitionItem
      if (def?.code) {
        // 切换 codeType
        if (def.code_type && def.code_type !== codeType.value) {
          switchCodeType(def.code_type as '公式' | 'Python')
        }
        updateEditor(def.code)
      }
    } catch (error: unknown) {
      console.error('[useFactorEditor->def] error:', error)
      /* ignore */
    }
  }

  return {
    codeEditorRef,
    editorReady,
    formulaCode,
    testResult,
    isTesting,
    isSaving,
    savedFactors,
    codeType,
    editingRules,
    initEditor,
    updateEditor,
    switchCodeType,
    forceLayoutEditor,
    dispose,
    testFormula,
    saveFactor,
    loadSavedFactors,
    loadFactorToEditor,
    loadEditingRules
  }
}

// ── 类型 ─────────────────────────────────────────────────────────────────────

interface TestFormulaResult {
  valid: boolean
  error?: string
  validation_errors?: ValidationDetail[]
  ic_mean?: number
  icir?: number
  ic_win_rate?: number
  sample_size?: number
  factor_stats?: Record<string, number>
}

interface ValidationDetail {
  rule_id: string
  severity: string
  node_type?: string
  node_repr?: string
  line: number
  column: number
  message: string
  suggestion?: string
}

interface FactorDefinitionItem {
  id: string
  name: string
  description: string
  category: string
  code_type: string
  code: string
  direction: string
  asset_class: string
  tags: string[]
  latest_ic_mean?: number
  latest_icir?: number
  latest_grade?: string
}

interface SaveFactorParams {
  name: string
  description?: string
  category?: string
  direction?: string
  asset_class?: string
  tags?: string[]
}
