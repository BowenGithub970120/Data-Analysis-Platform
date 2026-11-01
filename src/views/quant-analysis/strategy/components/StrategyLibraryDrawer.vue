<template>
  <el-drawer
    :model-value="modelValue"
    :size="drawerSize"
    direction="rtl"
    append-to-body
    :class="drawerClass"
    destroy-on-close
    @update:model-value="$emit('update:modelValue', $event)"
  >
    <template #header>
      <div class="sr-drawer-header">
        <i class="ri-layout-right-line"></i>
        <span>{{ drawerTitle }}</span>
        <span v-if="drawerSubtitle" class="sr-drawer-subtitle">{{ drawerSubtitle }}</span>
      </div>
    </template>

    <!-- ── 策略列表（我的策略 / 策略库）──────────────────── -->
    <LibraryTab
      v-model:lib="lib"
      :mode="mode"
      :only-research="onlyResearch"
      :show-archived-button="showArchivedButton"
      :toolbar-placeholder="toolbarPlaceholder"
      @close="$emit('update:modelValue', false)"
      @create-strategy="$emit('create-strategy')"
    />
  </el-drawer>
</template>

<script setup lang="ts">
  import { computed, onMounted, watch } from 'vue'
  import { useStrategyLibrary } from '../composables/useStrategyLibrary'
  import type { ResearchStrategy } from '@/strategies'
  import LibraryTab from './LibraryTab.vue'

  interface Props {
    modelValue: boolean
    /** 模式：research=策略研究页(完整功能) / chooser=选择器(简化) */
    mode?: 'research' | 'chooser'
    /** 只显示研究策略，隐藏策略库（用于选择器模式） */
    onlyResearch?: boolean
    /** 当前已选中的策略ID（选择器模式高亮用） */
    activeStrategyId?: string
    /** 抽屉标题 */
    drawerTitle?: string
    /** 抽屉副标题 */
    drawerSubtitle?: string
    /** 搜索框占位符 */
    toolbarPlaceholder?: string
    /** 传给 composable：加载到编辑器 */
    loadToEditor?: (strategy: ResearchStrategy) => void
    /** 传给 composable：生成稳定 ID */
    generateStableId?: (prefix: string) => string
  }

  const props = withDefaults(defineProps<Props>(), {
    mode: 'research',
    onlyResearch: false,
    activeStrategyId: '',
    drawerTitle: '策略库',
    drawerSubtitle: '我的策略与策略库可先查看、选择，再进入回测',
    toolbarPlaceholder: '搜索策略名称 / 描述 / 分类',
    loadToEditor: () => {},
    generateStableId: () => `strategy-${Date.now()}`
  })

  const emit = defineEmits<{
    'update:modelValue': [value: boolean]
    'create-strategy': []
    'preview-code': [title: string, content: string]
    select: [strategy: ResearchStrategy]
  }>()

  // ── 动态计算 drawer 尺寸和 class ─────────────────────────────
  const drawerSize = computed(() => (props.onlyResearch ? '70%' : '80%'))
  const drawerClass = computed(() =>
    props.onlyResearch ? 'sr-library-drawer-chooser' : 'sr-library-drawer-wide'
  )

  // ── 是否显示"归档"按钮 ──────────────────────────────────────
  const showArchivedButton = computed(() => {
    if (props.onlyResearch) return true
    return !props.onlyResearch
  })

  // ── Composable ────────────────────────────────────────────────
  const lib = useStrategyLibrary({
    mode: props.mode,
    loadToEditor: props.loadToEditor,
    generateStableId: props.generateStableId,
    onPreviewCode: (title: string, content: string) => {
      emit('preview-code', title, content)
    },
    onSelect: (strategy: ResearchStrategy) => {
      emit('select', strategy)
      emit('update:modelValue', false)
    }
  })

  // ── 监听 props 变化，同步到 composable ──────────────────────
  watch(
    () => props.mode,
    () => {
      // 如果需要在模式变化时重新加载数据，可以在这里处理
    }
  )

  // ── 加载策略库 ────────────────────────────────────────────────
  onMounted(() => {
    if (!props.onlyResearch) {
      lib.loadEngineLibrary()
    }
  })
</script>

<style scoped lang="scss">
  .sr-drawer-header {
    display: flex;
    gap: 8px;
    align-items: center;
    font-size: 16px;
    font-weight: 700;
    color: var(--art-gray-900, var(--art-gray-900));

    i {
      font-size: 20px;
      color: var(--el-color-primary, var(--art-primary));
    }

    .sr-drawer-subtitle {
      margin-left: 8px;
      font-size: 12px;
      font-weight: 400;
      color: var(--art-gray-500, var(--art-gray-700));
    }
  }

  // ─── 暗黑模式覆盖 ────────────────────────────────
  :global(html.dark) & {
    .sr-drawer-header {
      color: var(--art-gray-100, var(--art-gray-100));

      i {
        color: var(--el-color-primary, var(--art-primary));
      }

      .sr-drawer-subtitle {
        color: var(--art-gray-400, var(--art-gray-600));
      }
    }
  }
</style>
