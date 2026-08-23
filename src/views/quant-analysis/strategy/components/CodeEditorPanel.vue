<template>
  <ErrorBoundary fallback-title="策略代码编辑器加载失败">
    <div class="sr-code-shell">
      <div class="sr-code-header">
        <div>
          <label class="quant-label">策略代码 / 伪代码</label>
          <p class="sr-section-helper">支持 Backtrader 语法高亮，适合直接沉淀策略骨架与伪代码。</p>
        </div>
        <div class="sr-code-actions">
          <span class="sr-code-hint">支持 Backtrader 语法高亮</span>
          <button class="sr-param-toolbar-btn" type="button" @click="$emit('sync-from-code')">
            <i class="ri-code-s-slash-line"></i>
            <span>按代码同步键名</span>
          </button>
          <button class="sr-param-toolbar-btn" type="button" @click="$emit('generate-from-code')">
            <i class="ri-magic-line"></i>
            <span>从代码生成草稿</span>
          </button>
        </div>
      </div>
      <div ref="codeEditorRef" class="sr-code-editor"></div>
      <el-input
        v-if="!isEditorReady"
        v-model="localCode"
        type="textarea"
        :rows="12"
        class="sr-code-fallback"
        placeholder="Monaco 尚未就绪时，这里可直接输入策略代码 / 伪代码"
        @input="handleCodeInput"
      />
    </div>
  </ErrorBoundary>
</template>

<script setup lang="ts">
  import { ref, onMounted, onBeforeUnmount, watch } from 'vue'
  import * as monaco from 'monaco-editor'
  import editorWorker from 'monaco-editor/esm/vs/editor/editor.worker?worker'
  import ErrorBoundary from '@/components/core/feedback/ErrorBoundary.vue'

  // Configure Monaco workers
  self.MonacoEnvironment = {
    getWorker(_, _label) {
      return new editorWorker()
    }
  }

  const props = defineProps<{
    modelValue: string
  }>()

  const emit = defineEmits<{
    'update:modelValue': [value: string]
    'editor-ready': []
    'sync-from-code': []
    'generate-from-code': []
  }>()

  const codeEditorRef = ref<HTMLElement>()
  const localCode = ref(props.modelValue)
  const isEditorReady = ref(false) // 内部状态：编辑器是否就绪
  let editorInstance: monaco.editor.IStandaloneCodeEditor | null = null
  // 防止 setValue 触发 onDidChangeModelContent 反向覆盖父组件传入的值
  let isProgrammaticUpdate = false

  watch(
    () => props.modelValue,
    (val) => {
      localCode.value = val
      if (editorInstance && editorInstance.getValue() !== val) {
        isProgrammaticUpdate = true
        editorInstance.setValue(val)
        isProgrammaticUpdate = false
      }
    }
  )

  function initEditor(initialCode: string): void {
    if (!codeEditorRef.value) return

    editorInstance = monaco.editor.create(codeEditorRef.value, {
      value: initialCode,
      language: 'python',
      theme: 'vs-dark',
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
      // 程序化 setValue（来自外部 prop 更新）时不反向 emit，避免循环覆盖
      if (isProgrammaticUpdate) return
      const code = editorInstance!.getValue()
      localCode.value = code
      emit('update:modelValue', code)
    })

    isEditorReady.value = true // 标记编辑器就绪，隐藏 textarea
    emit('editor-ready')
  }

  function updateEditor(code: string): void {
    if (editorInstance && editorInstance.getValue() !== code) {
      isProgrammaticUpdate = true
      editorInstance.setValue(code)
      isProgrammaticUpdate = false
    }
  }

  function forceLayoutEditor(): void {
    editorInstance?.layout()
  }

  function disposeEditor(): void {
    editorInstance?.dispose()
    editorInstance = null
  }

  function handleCodeInput(value: string): void {
    emit('update:modelValue', value)
  }

  onMounted(() => {
    initEditor(props.modelValue)
  })

  onBeforeUnmount(() => {
    disposeEditor()
  })

  defineExpose({
    initEditor,
    updateEditor,
    forceLayoutEditor,
    disposeEditor
  })
</script>

<style lang="scss" scoped>
  .sr-code-shell {
    display: flex;
    flex-direction: column;
    gap: 12px;
  }

  .sr-code-header {
    display: flex;
    gap: 16px;
    align-items: flex-start;
    justify-content: space-between;
  }

  .sr-code-actions {
    display: flex;
    flex-shrink: 0;
    gap: 12px;
    align-items: center;
  }

  .sr-code-hint {
    font-size: 12px;
    color: var(--sr-text-sub, var(--art-gray-600));
  }

  .sr-param-toolbar-btn {
    display: inline-flex;
    gap: 6px;
    align-items: center;
    padding: 6px 12px;
    font-size: 13px;
    color: var(--sr-text-main, var(--art-gray-800));
    cursor: pointer;
    background: var(--sr-panel, #fff);
    border: 1px solid var(--sr-border, var(--art-gray-300));
    border-radius: 6px;
    transition: all 0.2s;

    &:hover {
      color: var(--sr-accent, var(--art-primary));
      border-color: var(--sr-accent, var(--art-primary));
    }

    i {
      font-size: 16px;
    }
  }

  .sr-code-editor {
    flex: 1;
    min-height: 520px;
    overflow: hidden;
    border: 1px solid var(--sr-border, var(--art-gray-300));
    border-radius: 8px;
  }

  .sr-code-fallback {
    font-family: var(--quant-font-mono);
    font-size: 13px;
    line-height: 1.6;
  }
</style>
