<template>
  <ErrorBoundary fallback-title="SQL 编辑器加载失败">
    <div class="editor-wrapper">
      <MonacoEditorAsync
        ref="editorRef"
        :wrapper-style="{ height: '100%' }"
        :value="modelValue"
        :language="language"
        :theme="editorTheme"
        :options="editorOptions as any"
        @update:value="handleChange"
        @keydown="handleKeyDown"
        @mount="handleEditorMounted"
      />
      <div v-if="!modelValue" class="editor-placeholder">请输入Postgre SQL 进行查询</div>
    </div>
    <template #fallback>
      <div class="editor-fallback">
        <ElAlert type="warning" :closable="false" class="mb-2">
          代码编辑器加载失败，已切换为文本模式。刷新页面可重试。
        </ElAlert>
        <ElInput
          :model-value="modelValue"
          type="textarea"
          :rows="16"
          placeholder="请输入 SQL 查询"
          @update:model-value="handleChange"
          @keydown="handleKeyDown"
        />
      </div>
    </template>
  </ErrorBoundary>
</template>

<script setup lang="ts">
  // 审计#9: 类型错误已修复
  import { ref, computed, onMounted, defineAsyncComponent } from 'vue'
  import { ElMessage, ElInput, ElAlert } from 'element-plus'
  import { fetchDatabaseMetadata } from '@/api/other/data-center'
  import { useSettingStore } from '@/store/modules/setting'
  import ErrorBoundary from '@/components/core/feedback/ErrorBoundary.vue'

  const MonacoEditorAsync = defineAsyncComponent(() => import('@guolao/vue-monaco-editor'))
  const monacoSetupPromise = import('@/utils/monaco-sql-setup')

  const props = withDefaults(
    defineProps<{
      modelValue: string
      language?: string
      readOnly?: boolean
    }>(),
    {
      language: 'pgsql',
      readOnly: false
    }
  )

  const emit = defineEmits<{
    (e: 'update:modelValue', value: string): void
    (e: 'execute', sql: string): void
  }>()

  const settingStore = useSettingStore()

  const editorRef = ref<InstanceType<typeof MonacoEditorAsync> | null>(null) // Monaco Editor 异步组件实例

  // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
  let editorInstance: any = null

  const editorOptions = ref({
    automaticLayout: true,
    minimap: { enabled: false },
    fontSize: 13,
    border: false,
    lineNumbers: 'on',
    roundedSelection: false,
    scrollBeyondLastLine: false,
    readOnly: props.readOnly,
    fixedOverflowWidgets: true, // 修复提示框被遮挡问题
    // SQL 相关提示选项（确保开启）
    suggestOnTriggerCharacters: true,
    quickSuggestions: true,
    wordBasedSuggestions: true
  })

  const editorTheme = computed(() => {
    return settingStore.systemThemeType === 'dark' ? 'vs-dark' : 'vs'
  })

  const handleChange = (val: string) => {
    emit('update:modelValue', val)
  }

  const handleEditorMounted = (editor: unknown) => {
    if (!editor) {
      return
    }

    // eslint-disable-next-line @typescript-eslint/no-explicit-any
    editorInstance = editor as any

    if (typeof editorInstance.addAction !== 'function') {
      return
    }

    // 注册右键菜单 Run Query
    editorInstance.addAction({
      id: 'run-query-action',
      label: 'Run Query',
      keybindings: [
        // Ctrl+Enter / Cmd+Enter
        // 2048 = KeyMod.CtrlCmd，3 = KeyCode.Enter（Monaco 内部常量）
        // 等价于：monaco.KeyMod.CtrlCmd | monaco.KeyCode.Enter
        2048 | 3 // Ctrl+Enter（Win/Linux） / Cmd+Enter（macOS）
      ],
      contextMenuGroupId: '1_modification',
      contextMenuOrder: 2,
      run: () => {
        triggerExecute()
      }
    })
  }

  // 获取选中的 SQL 或整个 SQL
  const getSelectedSql = () => {
    if (editorInstance) {
      const selection = editorInstance.getSelection()
      const model = editorInstance.getModel()
      if (selection && model && !selection.isEmpty()) {
        return model.getValueInRange(selection)
      }
    }
    return props.modelValue
  }

  const triggerExecute = () => {
    const sql = getSelectedSql()
    if (!sql.trim()) {
      ElMessage.warning('请输入 SQL 查询')
      return
    }
    emit('execute', sql)
  }

  const handleKeyDown = (event: Event | KeyboardEvent) => {
    const e = event as KeyboardEvent
    // Ctrl+Enter 或 Cmd+Enter 执行
    if ((e.ctrlKey || e.metaKey) && e.key === 'Enter') {
      e.preventDefault()
      triggerExecute()
    }
    // Shift+Enter 执行
    if (e.shiftKey && e.key === 'Enter') {
      e.preventDefault()
      triggerExecute()
    }
    // Ctrl+Shift+F 格式化
    if ((e.ctrlKey || e.metaKey) && e.shiftKey && e.key === 'F') {
      e.preventDefault()
      handleFormat()
    }
  }

  const handleFormat = async () => {
    if (!props.modelValue.trim()) {
      return
    }

    try {
      const { format } = await import('sql-formatter')
      const formattedSql = format(props.modelValue, {
        language: 'postgresql',
        tabWidth: 2,
        keywordCase: 'upper',
        linesBetweenQueries: 1
      })
      emit('update:modelValue', formattedSql)
    } catch (error) {
      console.error('SQL 格式化失败:', error)
      ElMessage.error('SQL 格式化失败')
    }
  }

  const handleClear = () => {
    emit('update:modelValue', '')
  }

  defineExpose({
    format: handleFormat,
    clear: handleClear,
    getSqlToExecute: getSelectedSql
  })

  onMounted(async () => {
    try {
      const [{ registerSqlMetadata }, metadata] = await Promise.all([
        monacoSetupPromise,
        fetchDatabaseMetadata()
      ])
      registerSqlMetadata(metadata)
    } catch (error) {
      console.error('Failed to load database metadata:', error)
    }
  })
</script>

<style scoped lang="scss">
  .editor-fallback {
    padding: 12px;

    .mb-2 {
      margin-bottom: 8px;
    }
  }

  .editor-wrapper {
    position: relative; // 确保 placeholder 绝对定位基于此容器
    flex: 1;
    height: 100%;
    min-height: 0;
    overflow: hidden;

    .editor-placeholder {
      position: absolute;
      top: 0;
      left: 63px; // 避开行号
      z-index: 10;
      font-family: var(--font-mono);
      font-size: 13px;
      color: var(--art-gray-600);
      pointer-events: none; // 让点击穿透到编辑器
    }
  }
</style>

<style lang="scss">
  // 全局 Monaco Editor 样式覆盖
  // 注意：开启 fixedOverflowWidgets: true 后，suggest-widget 会被移动到 body 下，
  // 此时不再是 .monaco-editor 的子元素，所以需要直接选中 .suggest-widget
  .suggest-widget {
    z-index: 99999 !important;
    // 确保有背景色，防止透明
    background-color: var(--el-bg-color-overlay) !important;
    border: 1px solid var(--el-border-color-lighter) !important;
    box-shadow: var(--el-box-shadow-light) !important;

    // 提示列表样式优化
    .monaco-list {
      // 选中行背景色 - 使用 Element Plus 主题色 (浅色)
      .monaco-list-row.focused {
        color: var(--el-text-color-primary) !important;
        background-color: var(--el-color-primary-light-9) !important;

        // 选中项文字颜色优化
        .monaco-highlighted-label {
          color: var(--el-color-primary);
        }
      }

      // 将提示详情（类型信息）右对齐
      // 使用 Flex 布局实现，避免修改 position 导致虚拟滚动失效
      .monaco-list-row {
        .monaco-icon-label {
          width: 100% !important;

          .monaco-icon-label-container {
            display: flex !important;
            width: 100% !important;

            // 名字部分：自然生长，但不要挤占描述
            .monaco-icon-name-container {
              flex: 0 1 auto !important;
              overflow: hidden;
              text-overflow: ellipsis;
            }

            // 描述部分（类型）：强制靠右
            .monaco-icon-description-container {
              flex: 1 0 auto !important; // 允许占据剩余空间
              padding-left: 10px;
              margin-left: auto !important;
              text-align: right !important;
              white-space: nowrap;
              opacity: 0.6;
            }
          }
        }
      }
    }

    // 右侧详情框样式
    .details {
      z-index: 99999 !important;
      background-color: var(--el-bg-color-overlay) !important;
      border: 1px solid var(--el-border-color-lighter) !important;
      box-shadow: var(--el-box-shadow-light) !important;
    }
  }
</style>
