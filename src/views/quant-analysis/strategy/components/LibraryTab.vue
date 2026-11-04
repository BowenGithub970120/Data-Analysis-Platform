<template>
  <div class="sr-library-tab">
    <!-- 统一搜索 + 来源筛选 -->
    <div class="sr-lib-toolbar">
      <el-input
        v-model="lib.libraryKeyword.value"
        :placeholder="toolbarPlaceholder"
        clearable
        size="small"
      >
        <template #prefix><i class="ri-search-line"></i></template>
      </el-input>
      <el-select
        v-if="!onlyResearch"
        v-model="lib.librarySource.value"
        placeholder="全部来源"
        clearable
        size="small"
        style="width: 130px"
      >
        <el-option label="我的策略" value="mine" />
        <el-option label="策略库" value="engine" />
      </el-select>
      <el-select
        v-model="lib.libraryCategory.value"
        placeholder="全部分类"
        clearable
        size="small"
        style="width: 120px"
      >
        <el-option
          v-for="cat in lib.allLibraryCategories.value"
          :key="cat"
          :label="cat"
          :value="cat"
        />
      </el-select>
      <el-tooltip v-if="showArchivedButton" content="显示已归档策略">
        <el-button
          size="small"
          :type="lib.showArchived.value ? 'warning' : 'default'"
          @click="lib.showArchived.value = !lib.showArchived.value"
        >
          <i :class="lib.showArchived.value ? 'ri-eye-close-line' : 'ri-eye-line'"></i>
        </el-button>
      </el-tooltip>
      <el-button size="small" type="primary" plain @click="importDialogVisible = true">
        <i class="ri-upload-2-line"></i> 导入策略
      </el-button>
      <span class="sr-lib-toolbar-count">{{ lib.mergedLibraryItems.value.length }}</span>
    </div>

    <!-- 统一策略列表 -->
    <div class="sr-library-list">
      <template v-for="entry in lib.mergedLibraryItems.value" :key="entry.key">
        <MyStrategyCard
          v-if="entry.source === 'mine'"
          :entry="entry"
          :lib="lib"
          :mode="mode"
          @click="handleItemClick"
          @preview-code="handlePreviewCode"
        />
        <EngineStrategyCard
          v-else
          :entry="entry"
          :lib="lib"
          :mode="mode"
          @click="handleEngineItemClick"
          @preview-code="handlePreviewEngineCode"
        />
      </template>

      <!-- 空状态 -->
      <div v-if="lib.mergedLibraryItems.value.length === 0" class="sr-empty">
        <i class="ri-file-search-line"></i>
        <p>未找到匹配的策略</p>
        <el-button
          v-if="mode === 'research' && canCreateStrategy"
          size="small"
          @click="emit('create-strategy')"
          >新建策略</el-button
        >
      </div>
    </div>

    <!-- 导入策略 Dialog -->
    <el-dialog
      v-model="importDialogVisible"
      title="导入策略"
      width="min(600px, calc(100vw - 32px))"
      append-to-body
    >
      <div class="sr-import-dialog">
        <p class="sr-import-hint">
          <i class="ri-information-line"></i> 粘贴策略分享 JSON 配置（包含 strategy
          字段的结构），解析成功后将输出策略对象。
        </p>
        <el-input
          v-model="importJsonText"
          type="textarea"
          :rows="12"
          placeholder='{"version":"1.0.0","strategy":{"name":"...","params":{...},"entryRules":[...]}}'
          class="sr-import-textarea"
        />
      </div>
      <template #footer>
        <el-button @click="importDialogVisible = false">取消</el-button>
        <el-button type="primary" :loading="share.importing.value" @click="handleImport">
          <i class="ri-check-line"></i> 确认导入
        </el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
  import { computed, nextTick, ref } from 'vue'
  import { ElMessage } from '@/utils/element'
  import type { ResearchStrategy } from '@/strategies'
  import type { EngineStrategyMeta } from '@/constants/engine-strategies'
  import type { useStrategyLibrary } from '../composables/useStrategyLibrary'
  import { useStrategyShare } from '../composables/useStrategyShare'
  import { useButtonPermission } from '@/composables/useButtonPermission'
  import MyStrategyCard from './MyStrategyCard.vue'
  import EngineStrategyCard from './EngineStrategyCard.vue'

  type StrategyLibrary = ReturnType<typeof useStrategyLibrary>

  interface Props {
    mode: 'research' | 'chooser'
    onlyResearch: boolean
    showArchivedButton: boolean
    toolbarPlaceholder: string
  }

  const props = defineProps<Props>()

  // lib 为父级 composable 状态（共享响应式），以 v-model 双向绑定（vue/no-mutating-props 修复）
  const lib = defineModel<StrategyLibrary>('lib', { required: true })

  const emit = defineEmits<{
    close: []
    'create-strategy': []
    imported: []
  }>()

  const share = useStrategyShare()

  // 新建策略入口 → POST /api/strategy（后端挂 quant-analysis:strategy:add）
  const { hasPermission } = useButtonPermission()
  const canCreateStrategy = computed(() => hasPermission('quant-analysis:strategy:add'))

  // ── 导入策略 Dialog ─────────────────────────────────────────
  const importDialogVisible = ref(false)
  const importJsonText = ref('')

  async function handleImport() {
    if (!importJsonText.value.trim()) {
      ElMessage.warning('请粘贴策略 JSON 配置')
      return
    }
    const result = await share.importStrategy(importJsonText.value)
    if (result.success && result.strategy) {
      ElMessage.success(`策略「${result.strategy.name}」导入成功`)
      emit('imported')
      importJsonText.value = ''
      importDialogVisible.value = false
    }
  }

  // ── 预览代码（先关闭 drawer 再弹窗，避免 drawer 遮挡 dialog） ──
  const handlePreviewCode = (item: ResearchStrategy) => {
    emit('close')
    nextTick(() => {
      lib.value.previewStrategyCode(item)
    })
  }

  const handlePreviewEngineCode = (item: EngineStrategyMeta) => {
    emit('close')
    nextTick(() => {
      lib.value.previewEngineCode(item)
    })
  }

  // ── 处理我的策略条目点击 ─────────────────────────────────────
  const handleItemClick = async (item: ResearchStrategy) => {
    lib.value.handleSelectStrategy(item)
    if (props.mode === 'research') {
      await nextTick()
      await nextTick()
      emit('close')
    }
  }

  // ── 处理策略库条目点击 ─────────────────────────────────────
  const handleEngineItemClick = async (item: EngineStrategyMeta) => {
    if (props.mode === 'chooser' || props.onlyResearch) {
      ElMessage?.info(`策略库「${item.name}」请先在策略研究页导入后再选择`)
      return
    }
    await lib.value.loadEngineToEditor(item)
    if (props.mode === 'research') {
      await nextTick()
      await nextTick()
      emit('close')
    }
  }
</script>

<style scoped lang="scss">
  .sr-lib-toolbar {
    display: flex;
    flex-wrap: wrap;
    gap: 10px;
    align-items: center;
    margin-bottom: 14px;

    .sr-lib-toolbar-count {
      margin-left: auto;
      font-size: 12px;
      color: var(--art-gray-500, var(--art-gray-700));
      white-space: nowrap;
    }
  }

  .sr-library-list {
    display: grid;
    grid-template-columns: repeat(auto-fill, minmax(300px, 1fr));
    gap: 12px;
    max-height: calc(100vh - 180px);
    padding-right: 4px;
    overflow-y: auto;

    &::-webkit-scrollbar {
      width: 4px;
    }

    &::-webkit-scrollbar-thumb {
      background: rgb(148 163 184 / 30%);
      border-radius: 4px;
    }
  }

  .sr-empty {
    display: flex;
    flex-direction: column;
    grid-column: 1 / -1;
    gap: 12px;
    align-items: center;
    justify-content: center;
    min-height: 220px;
    color: var(--art-gray-400, var(--art-gray-600));
    border: 1px dashed rgb(148 163 184 / 30%);
    border-radius: var(--radius-xl);

    i {
      font-size: 40px;
    }

    p {
      margin: 0;
      font-size: 14px;
    }
  }

  .sr-import-dialog {
    display: flex;
    flex-direction: column;
    gap: 12px;
  }

  .sr-import-hint {
    display: flex;
    gap: 6px;
    align-items: flex-start;
    padding: 10px 12px;
    margin: 0;
    font-size: 12px;
    line-height: 1.6;
    color: var(--art-gray-600, var(--art-gray-700));
    background: rgb(59 130 246 / 6%);
    border: 1px solid rgb(59 130 246 / 15%);
    border-radius: 8px;

    i {
      margin-top: 2px;
      color: var(--el-color-primary, var(--art-primary));
    }
  }

  .sr-import-textarea {
    :deep(.el-textarea__inner) {
      font-family: var(--font-mono, 'Cascadia Code', 'Fira Code', monospace);
      font-size: 12px;
    }
  }

  // ─── 暗黑模式覆盖 ────────────────────────────────
  :global(html.dark) & {
    .sr-lib-toolbar-count {
      color: var(--art-gray-400, var(--art-gray-600));
    }

    .sr-library-list {
      &::-webkit-scrollbar-thumb {
        background: rgb(148 163 184 / 20%);
      }
    }

    .sr-empty {
      color: var(--art-gray-400, var(--art-gray-600));
      border-color: rgb(148 163 184 / 20%);
    }

    .sr-import-hint {
      color: var(--art-gray-300, var(--art-gray-800));
      background: rgb(59 130 246 / 10%);
      border-color: rgb(59 130 246 / 20%);
    }
  }
</style>
