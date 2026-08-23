/**
 * Monaco 代码编辑器 Composable
 * 边界清晰，无共享状态依赖
 */
import { nextTick, ref } from 'vue'
import { watch } from 'vue'
import editorWorker from 'monaco-editor/esm/vs/editor/editor.worker?worker'

// ── MonacoEnvironment 初始化（只在未配置时注入，避免覆盖 SQL Console 的完整配置）──
if (typeof window !== 'undefined' && !window.MonacoEnvironment) {
  window.MonacoEnvironment = {
    getWorker(_moduleId: string, _label: string) {
      return new editorWorker()
    }
  }
}

export interface MonacoEditorInstance {
  getValue(): string
  setValue(value: string): void
  layout(dimension?: { width: number; height: number }): void
  focus(): void
  revealLine(lineNumber: number): void
  setScrollTop(scrollTop: number): void
  setScrollLeft(scrollLeft: number): void
  dispose(): void
  onDidChangeModelContent(listener: () => void): { dispose(): void }
}

export function useMonacoEditor(onCodeChange: (code: string) => void) {
  const codeEditorRef = ref<HTMLElement>()
  const editorReady = ref(false)
  const fallbackMode = ref(false) // Monaco 加载失败时启用 textarea 降级

  let editor: MonacoEditorInstance | null = null
  let _editorSyncing = false // 防止 setValue ↔ watch 死循环

  // ─── 强制重新计算布局 ────────────────────────────────────────
  const forceLayoutEditor = () => {
    nextTick(() => {
      if (!editor || !codeEditorRef.value) return
      const rect = codeEditorRef.value.getBoundingClientRect()
      const width = Math.max(Math.floor(rect.width || codeEditorRef.value.clientWidth || 0), 320)
      const height = Math.max(Math.floor(rect.height || codeEditorRef.value.clientHeight || 0), 320)
      editor.layout({ width, height })
      editor.revealLine(1)
      editor.setScrollTop(0)
      editor.setScrollLeft(0)
    })
  }

  // ─── 外部更新编辑器内容 ──────────────────────────────────────
  const updateEditor = (code: string) => {
    if (!editor) return
    const apply = () => {
      _editorSyncing = true
      editor!.setValue(code)
      _editorSyncing = false
      forceLayoutEditor()
    }
    if (editorReady.value) {
      apply()
    } else {
      // Monaco 尚未就绪，等待后再重试
      const unwatch = watch(editorReady, (ready) => {
        if (ready) {
          unwatch()
          nextTick(() => apply())
        }
      })
    }
  }

  // ─── 初始化编辑器 ────────────────────────────────────────────
  const initEditor = async (initialCode: string) => {
    if (!codeEditorRef.value) return

    try {
      editorReady.value = false
      const monaco = await import('monaco-editor')

      // 注册 backtrader 语言
      monaco.languages.register({ id: 'backtrader' })
      monaco.languages.setMonarchTokensProvider('backtrader', {
        tokenizer: {
          root: [
            [/#.*$/, 'comment'],
            [/""".*?"""/, 'string'],
            [/'[^']*'/, 'string'],
            [/"[^"]*"/, 'string'],
            [
              /\b(class|def|if|elif|else|for|while|return|import|from|as|try|except|finally|with|pass|break|continue|and|or|not|in|is|None|True|False)\b/,
              'keyword'
            ],
            [/\b(self|cls|args|kwargs)\b/, 'variable'],
            [
              /\b(print|len|range|str|int|float|list|dict|set|tuple|abs|min|max|sum|sorted|open)\b/,
              'function'
            ],
            [/\b(\d+\.?\d*)\b/, 'number']
          ]
        }
      })

      // 自定义暗色主题
      monaco.editor.defineTheme('quant-dark', {
        base: 'vs-dark',
        inherit: true,
        rules: [
          { token: 'keyword', foreground: 'c678dd', fontStyle: 'bold' },
          { token: 'string', foreground: '98c379' },
          { token: 'comment', foreground: '5c6370', fontStyle: 'italic' },
          { token: 'number', foreground: 'd19a66' },
          { token: 'function', foreground: '61afef' },
          { token: 'variable', foreground: 'e5c07b' }
        ],
        colors: {
          'editor.background': '#111827',
          'editor.foreground': '#cbd5e1',
          'editorLineNumber.foreground': '#475569',
          'editorCursor.foreground': '#38bdf8',
          'editor.selectionBackground': '#1e293b'
        }
      })

      editor = monaco.editor.create(codeEditorRef.value, {
        value: initialCode,
        language: 'backtrader',
        theme: 'quant-dark',
        minimap: { enabled: false },
        fontSize: 13,
        lineNumbers: 'on',
        scrollBeyondLastLine: false,
        wordWrap: 'on',
        automaticLayout: true,
        tabSize: 4,
        insertSpaces: true,
        renderLineHighlight: 'line',
        folding: true,
        lineDecorationsWidth: 10,
        padding: { top: 14, bottom: 14 }
        // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
      } as any) as MonacoEditorInstance

      editorReady.value = true
      forceLayoutEditor()
      window.addEventListener('resize', forceLayoutEditor)

      // 监听用户输入 → 回写 draft.code
      editor.onDidChangeModelContent(() => {
        if (!_editorSyncing && editor) {
          onCodeChange(editor.getValue())
        }
      })
    } catch (err) {
      editorReady.value = false
      fallbackMode.value = true
      console.warn('Monaco Editor 加载失败，使用普通文本框', err)
    }
  }

  // ─── 清理 ───────────────────────────────────────────────────
  const dispose = () => {
    if (editor) {
      editor.dispose()
      editor = null
    }
    window.removeEventListener('resize', forceLayoutEditor)
  }

  return {
    codeEditorRef,
    editorReady,
    fallbackMode,
    initEditor,
    forceLayoutEditor,
    updateEditor,
    dispose
  }
}
