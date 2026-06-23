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
        <el-option label="引擎策略库" value="engine" />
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
      <span class="sr-lib-toolbar-count">{{ lib.mergedLibraryItems.value.length }}</span>
    </div>

    <!-- 统一策略列表 -->
    <div class="sr-library-list">
      <template v-for="entry in lib.mergedLibraryItems.value" :key="entry.key">
        <!-- ── 我的策略条目 ──────────────── -->
        <div
          v-if="entry.source === 'mine'"
          class="sr-library-item"
          :class="{
            'is-active': entry.item.id === lib.selectedId.value,
            'is-selected': lib.selectedStrategies.value.includes(entry.item.id)
          }"
        >
          <button type="button" class="sr-library-item__main" @click="handleItemClick(entry.item)">
            <div class="sr-library-item__head sr-library-item__head--content">
              <strong>{{ entry.item.name }}</strong>
            </div>
            <p class="sr-library-item__summary">{{ entry.item.summary || '暂无描述' }}</p>
            <div class="sr-library-item__tags">
              <el-tag
                v-for="tag in (entry.item.tags || []).slice(0, 3)"
                :key="tag"
                size="small"
                type="info"
                >{{ tag }}</el-tag
              >
              <span v-if="(entry.item.tags || []).length > 3" class="sr-tags-more"
                >+{{ (entry.item.tags || []).length - 3 }}</span
              >
            </div>
            <div class="sr-library-item__meta sr-library-item__meta--summary">
              <span><i class="ri-folder-line"></i> {{ lib.getDisplayCategory(entry.item) }}</span>
              <span
                ><i class="ri-price-tag-3-line"></i>
                {{ lib.getDisplaySourceLabel(entry.item) }}</span
              >
              <span><i class="ri-stock-line"></i> {{ lib.getDisplayAssetType(entry.item) }}</span>
              <span><i class="ri-time-line"></i> {{ lib.getDisplayUpdatedAt(entry.item) }}</span>
              <span
                ><i class="ri-settings-3-line"></i>
                {{ lib.getDisplayParamCount(entry.item) }} 个参数</span
              >
              <span
                class="sr-score-tag"
                :style="{
                  color: lib.getScoreGradeColor(entry.item.scoreGrade),
                  background: lib.getScoreGradeBg(entry.item.scoreGrade)
                }"
              >
                <i class="ri-medal-line"></i>
                {{ entry.item.scoreGrade ? `${entry.item.scoreGrade}` : '' }}
                {{
                  entry.item.latestBacktestScore !== undefined &&
                  entry.item.latestBacktestScore !== null
                    ? `${entry.item.latestBacktestScore}分`
                    : '待评估'
                }}
              </span>
            </div>
            <div class="sr-library-item__meta sr-library-item__meta--actions">
              <el-tag size="small" :type="getStrategyStatusType(entry.item)">
                {{ getStrategyStatusLabel(entry.item) }}
              </el-tag>
              <span v-if="entry.item.isArchived" class="sr-archived-badge"
                ><i class="ri-archive-line"></i> 已归档</span
              >
              <span class="sr-library-item__version">{{ lib.getDisplayVersion(entry.item) }}</span>
              <div v-if="mode === 'research'" class="sr-library-item__actions">
                <el-tooltip v-if="entry.item.latestBacktestId" content="API 评分">
                  <el-button
                    size="small"
                    text
                    type="warning"
                    :loading="lib.apiScoringLoading.value === entry.item.id"
                    @click.stop="lib.fetchApiScore(entry.item)"
                  >
                    <i class="ri-star-line"></i>
                  </el-button>
                </el-tooltip>
                <el-tooltip content="选中到回测">
                  <el-button
                    size="small"
                    text
                    type="primary"
                    @click.stop="lib.selectForBacktest(entry.item)"
                  >
                    <i class="ri-play-line"></i>
                  </el-button>
                </el-tooltip>
                <el-tooltip content="查看代码">
                  <el-button size="small" text @click.stop="handlePreviewCode(entry.item)">
                    <i class="ri-eye-line"></i>
                  </el-button>
                </el-tooltip>
                <el-tooltip content="复制">
                  <el-button size="small" text @click.stop="lib.duplicateStrategy(entry.item)">
                    <i class="ri-file-copy-line"></i>
                  </el-button>
                </el-tooltip>
                <span @click.stop>
                  <el-popconfirm
                    title="确定永久删除？策略代码和版本历史将不可恢复！"
                    confirm-button-text="确认删除"
                    cancel-button-text="取消"
                    @confirm="lib.removeStrategy(entry.item.id)"
                  >
                    <template #reference>
                      <el-button size="small" text type="danger"
                        ><i class="ri-delete-bin-line"></i
                      ></el-button>
                    </template>
                  </el-popconfirm>
                </span>
              </div>
            </div>
            <div
              v-if="entry.item.latestBacktestId || entry.item.factorResearchLinks?.length"
              class="sr-library-item__extra"
            >
              <span v-if="entry.item.latestBacktestId"
                ><i class="ri-flask-line"></i> 最近回测：{{ entry.item.latestBacktestId }}</span
              >
              <span v-if="entry.item.factorResearchLinks?.length"
                ><i class="ri-flashlight-line"></i> 关联因子：{{
                  entry.item.factorResearchLinks.length
                }}</span
              >
            </div>
          </button>
        </div>

        <!-- ── 引擎策略库条目 ──────── -->
        <div
          v-else
          class="sr-library-item sr-library-item--engine"
          :class="{
            'is-active': lib.engineSelectedId.value === entry.item.id,
            'is-special-data': entry.item.requires_special_data
          }"
        >
          <button
            type="button"
            class="sr-library-item__main"
            @click="handleEngineItemClick(entry.item)"
          >
            <div class="sr-library-item__banner">
              <span class="sr-source-badge sr-source-badge--engine"
                ><i class="ri-cpu-line"></i> 引擎策略</span
              >
              <span
                v-if="entry.item.requires_special_data"
                class="sr-source-badge sr-source-badge--special"
                ><i class="ri-database-2-line"></i> 需特殊数据</span
              >
              <span v-else class="sr-source-badge sr-source-badge--ready"
                ><i class="ri-line-chart-line"></i> 标准 OHLCV</span
              >
            </div>
            <div class="sr-library-item__head sr-library-item__head--content">
              <strong>{{ entry.item.name }}</strong>
            </div>
            <p class="sr-library-item__summary">{{ entry.item.description || '暂无描述' }}</p>
            <div class="sr-library-item__meta sr-library-item__meta--summary">
              <span><i class="ri-folder-line"></i> {{ lib.getDisplayCategory(entry.item) }}</span>
              <span><i class="ri-stock-line"></i> {{ lib.getDisplayAssetType(entry.item) }}</span>
              <span><i class="ri-time-line"></i> {{ lib.getDisplayUpdatedAt(entry.item) }}</span>
              <span
                ><i class="ri-settings-3-line"></i>
                {{ lib.getDisplayParamCount(entry.item) }} 个参数</span
              >
            </div>
            <div
              v-if="entry.item.requires_special_data"
              class="sr-library-item__notice sr-library-item__notice--warning"
            >
              <i class="ri-alert-line"></i>
              <span>依赖扩展数据列，普通行情数据下会被阻止回测。</span>
            </div>
            <div v-else class="sr-library-item__notice sr-library-item__notice--normal">
              <i class="ri-checkbox-circle-line"></i>
              <span>可直接使用常规 OHLCV 数据执行回测。</span>
            </div>
            <div class="sr-library-item__meta sr-library-item__meta--actions">
              <el-tag size="small" type="success">可进入回测</el-tag>
              <span class="sr-library-item__version">{{ lib.getDisplayVersion(entry.item) }}</span>
              <div v-if="mode === 'research'" class="sr-library-item__actions">
                <el-tooltip content="直接回测">
                  <el-button
                    size="small"
                    text
                    type="primary"
                    @click.stop="lib.goBacktestWithEngine(entry.item)"
                  >
                    <i class="ri-play-line"></i>
                  </el-button>
                </el-tooltip>
                <el-tooltip content="查看代码">
                  <el-button
                    size="small"
                    text
                    :loading="lib.codePreviewLoading.value === entry.item.id"
                    @click.stop="handlePreviewEngineCode(entry.item)"
                  >
                    <i class="ri-eye-line"></i>
                  </el-button>
                </el-tooltip>
                <el-tooltip content="复制到我的策略">
                  <el-button
                    size="small"
                    text
                    @click.stop="lib.duplicateEngineStrategy(entry.item)"
                  >
                    <i class="ri-file-copy-line"></i>
                  </el-button>
                </el-tooltip>
              </div>
              <div v-else class="sr-library-item__actions">
                <el-tag size="small" type="info">在策略研究页导入</el-tag>
              </div>
            </div>
          </button>
        </div>
      </template>

      <!-- 空状态 -->
      <div v-if="lib.mergedLibraryItems.value.length === 0" class="sr-empty">
        <i class="ri-file-search-line"></i>
        <p>未找到匹配的策略</p>
        <el-button v-if="mode === 'research'" size="small" @click="$emit('create-strategy')"
          >新建策略</el-button
        >
      </div>
    </div>
  </el-drawer>
</template>

<script setup lang="ts">
  import { computed, nextTick, onMounted, watch } from 'vue'
  import {
    useStrategyLibrary,
    type UseStrategyLibraryOptions
  } from '../composables/useStrategyLibrary'
  import { strategyStatusMeta } from '../utils/strategyTransformers'
  import type { ResearchStrategy } from '@/strategies'
  import type { EngineStrategyMeta } from '@/constants/engineStrategies'

  interface Props {
    modelValue: boolean
    /** 模式：research=策略研究页(完整功能) / chooser=选择器(简化) */
    mode?: 'research' | 'chooser'
    /** 只显示研究策略，隐藏引擎策略库（用于选择器模式） */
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
    drawerSubtitle: '我的策略与引擎策略库可先查看、选择，再进入回测',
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
    const src = '' // 这里可以从 lib.librarySource 读取，但为了简化直接显示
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
      // chooser 模式：选中后关闭抽屉并 emit select
      emit('select', strategy)
      emit('update:modelValue', false)
    }
  })

  // ── 监听 props 变化，同步到 composable ──────────────────────
  watch(
    () => props.mode,
    (newMode) => {
      // 如果需要在模式变化时重新加载数据，可以在这里处理
    }
  )

  // ── 预览代码（先关闭 drawer 再弹窗，避免 drawer 遮挡 dialog） ──
  const handlePreviewCode = (item: ResearchStrategy) => {
    // 先关闭 drawer，确保 el-dialog 渲染在最上层
    emit('update:modelValue', false)
    nextTick(() => {
      lib.previewStrategyCode(item)
    })
  }

  const handlePreviewEngineCode = (item: EngineStrategyMeta) => {
    emit('update:modelValue', false)
    nextTick(() => {
      lib.previewEngineCode(item)
    })
  }

  // ── 处理我的策略条目点击 ─────────────────────────────────────
  const handleItemClick = async (item: ResearchStrategy) => {
    lib.handleSelectStrategy(item)
    if (props.mode === 'research') {
      // 双重 nextTick 确保：store 写入 → watch 回调 → 组件重渲染 → DOM 更新 全部完成后再关 drawer
      await nextTick()
      await nextTick()
      emit('update:modelValue', false)
    }
  }

  // ── 处理引擎策略条目点击 ─────────────────────────────────────
  const handleEngineItemClick = async (item: EngineStrategyMeta) => {
    if (props.mode === 'chooser') {
      ElMessage?.info(`引擎策略「${item.name}」请先在策略研究页导入后再选择`)
      return
    }
    // research 模式：先异步加载引擎代码到编辑器，等 DOM 更新后再关 drawer
    await lib.loadEngineToEditor(item)
    if (props.mode === 'research') {
      await nextTick()
      await nextTick()
      emit('update:modelValue', false)
    }
  }

  // ── 辅助函数：获取策略状态标签类型和标签 ──────────────────────
  const getStrategyStatusType = (item: ResearchStrategy) => {
    if (item.status === 'ready_for_backtest') return 'success'
    return strategyStatusMeta(item.status).type
  }

  const getStrategyStatusLabel = (item: ResearchStrategy) => {
    if (item.status === 'ready_for_backtest') return '可进入回测'
    return strategyStatusMeta(item.status).label
  }

  // ── 加载引擎策略库 ────────────────────────────────────────────
  onMounted(() => {
    if (!props.onlyResearch) {
      lib.loadEngineLibrary()
    }
  })
</script>

<style scoped lang="scss">
  .sr-drawer-header {
    display: flex;
    align-items: center;
    gap: 8px;
    font-size: 16px;
    font-weight: 700;
    color: var(--art-gray-900, var(--art-gray-900));

    i {
      font-size: 20px;
      color: var(--el-color-primary, var(--art-primary));
    }

    .sr-drawer-subtitle {
      font-size: 12px;
      font-weight: 400;
      color: var(--art-gray-500, var(--art-gray-700));
      margin-left: 8px;
    }
  }

  .sr-lib-toolbar {
    display: flex;
    align-items: center;
    gap: 10px;
    margin-bottom: 14px;
    flex-wrap: wrap;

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
    overflow-y: auto;
    padding-right: 4px;

    &::-webkit-scrollbar {
      width: 4px;
    }
    &::-webkit-scrollbar-thumb {
      background: rgba(148, 163, 184, 0.3);
      border-radius: 4px;
    }
  }

  .sr-library-item {
    position: relative;
    border: 1px solid rgba(148, 163, 184, 0.2);
    border-radius: 16px;
    background: linear-gradient(180deg, rgba(255, 255, 255, 0.96), rgba(248, 250, 252, 0.98));
    box-shadow: 0 4px 16px rgba(15, 23, 42, 0.05);
    transition:
      transform 0.18s ease,
      box-shadow 0.18s ease,
      border-color 0.18s ease;
    overflow: hidden;

    &::before {
      content: '';
      position: absolute;
      inset: 0 auto 0 0;
      width: 4px;
      background: linear-gradient(180deg, rgba(37, 99, 235, 0.25), rgba(14, 165, 233, 0.06));
    }

    &:hover {
      transform: translateY(-2px);
      box-shadow: 0 12px 28px rgba(37, 99, 235, 0.12);
    }
    &.is-active {
      border-color: rgba(37, 99, 235, 0.45);
      background: linear-gradient(180deg, rgba(239, 246, 255, 0.98), rgba(219, 234, 254, 0.95));
      box-shadow: 0 12px 28px rgba(37, 99, 235, 0.16);
    }

    &.is-special-data {
      border-color: rgba(217, 119, 6, 0.25);
      background: linear-gradient(180deg, rgba(255, 251, 235, 0.98), rgba(255, 247, 237, 0.94));
      &::before {
        background: linear-gradient(180deg, var(--art-warning), #ea580c);
      }
      &:hover {
        box-shadow: 0 12px 28px rgba(245, 158, 11, 0.14);
      }
    }

    &--engine::before {
      background: linear-gradient(180deg, rgba(37, 99, 235, 0.35), rgba(6, 182, 212, 0.12));
    }
  }

  .sr-library-item__main {
    width: 100%;
    text-align: left;
    border: none;
    background: transparent;
    padding: 14px 16px 14px 20px;
    cursor: pointer;
    display: flex;
    flex-direction: column;
    gap: 8px;
  }

  .sr-library-item__head {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 8px;
  }
  .sr-library-item__head strong {
    font-size: 14px;
    color: var(--art-gray-900, var(--art-gray-900));
    line-height: 1.4;
  }

  .sr-library-item__banner {
    display: flex;
    flex-wrap: wrap;
    gap: 6px;
    margin-bottom: 4px;
  }

  .sr-source-badge {
    display: inline-flex;
    align-items: center;
    gap: 5px;
    padding: 0 9px;
    min-height: 26px;
    border-radius: 999px;
    font-size: 11px;
    font-weight: 700;
    letter-spacing: 0.02em;
    border: 1px solid transparent;

    &--engine {
      background: rgba(37, 99, 235, 0.1);
      color: var(--el-color-primary, var(--art-primary));
      border-color: rgba(37, 99, 235, 0.18);
    }
    &--special {
      background: rgba(245, 158, 11, 0.14);
      color: var(--el-color-warning, var(--art-warning));
      border-color: rgba(245, 158, 11, 0.24);
    }
    &--ready {
      background: rgba(34, 197, 94, 0.1);
      color: var(--el-color-success, var(--art-success));
      border-color: rgba(34, 197, 94, 0.2);
    }
  }

  .sr-library-item__summary {
    margin: 0;
    font-size: 12px;
    line-height: 1.6;
    color: var(--art-gray-600, var(--art-gray-700));
    display: -webkit-box;
    -webkit-line-clamp: 2;
    -webkit-box-orient: vertical;
    overflow: hidden;
  }

  .sr-library-item__tags {
    display: flex;
    flex-wrap: wrap;
    gap: 4px;
    align-items: center;
  }

  .sr-tags-more {
    font-size: 11px;
    color: var(--art-gray-500, var(--art-gray-700));
  }

  .sr-library-item__meta {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 8px;
    font-size: 11px;
    color: var(--art-gray-500, var(--art-gray-700));

    i {
      margin-right: 2px;
    }

    &--summary {
    }
    &--actions {
      margin-top: 2px;
      padding-top: 8px;
      border-top: 1px solid rgba(148, 163, 184, 0.12);
      justify-content: space-between;
    }
  }

  .sr-score-tag {
    display: inline-flex;
    align-items: center;
    gap: 3px;
    padding: 1px 7px;
    border-radius: 8px;
    font-size: 11px;
    font-weight: 600;
    white-space: nowrap;
    transition: background 0.2s ease;
  }

  .sr-library-item__version {
    font-size: 11px;
    color: var(--art-gray-400, var(--art-gray-600));
  }

  .sr-library-item__actions {
    display: flex;
    gap: 2px;
  }

  .sr-library-item__notice {
    display: flex;
    align-items: flex-start;
    gap: 6px;
    padding: 8px 10px;
    border-radius: 10px;
    font-size: 11px;
    line-height: 1.5;
    border: 1px solid transparent;

    i {
      margin-top: 1px;
      flex-shrink: 0;
    }

    &--warning {
      background: rgba(245, 158, 11, 0.1);
      color: var(--el-color-warning, #9a3412);
      border-color: rgba(245, 158, 11, 0.18);
    }

    &--normal {
      background: rgba(34, 197, 94, 0.08);
      color: var(--el-color-success, #166534);
      border-color: rgba(34, 197, 94, 0.16);
    }
  }

  .sr-empty {
    grid-column: 1 / -1;
    min-height: 220px;
    display: flex;
    flex-direction: column;
    align-items: center;
    justify-content: center;
    gap: 12px;
    border: 1px dashed rgba(148, 163, 184, 0.3);
    border-radius: 18px;
    color: var(--art-gray-400, var(--art-gray-600));

    i {
      font-size: 40px;
    }
    p {
      font-size: 14px;
      margin: 0;
    }
  }

  .sr-archived-badge {
    display: inline-flex;
    align-items: center;
    gap: 4px;
    font-size: 11px;
    color: var(--art-gray-400, var(--art-gray-600));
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

    .sr-lib-toolbar-count {
      color: var(--art-gray-400, var(--art-gray-600));
    }

    .sr-library-list {
      &::-webkit-scrollbar-thumb {
        background: rgba(148, 163, 184, 0.2);
      }
    }

    .sr-library-item {
      border-color: rgba(148, 163, 184, 0.15);
      background: linear-gradient(180deg, rgba(30, 41, 59, 0.95), rgba(15, 23, 42, 0.98));
      box-shadow: 0 4px 16px rgba(0, 0, 0, 0.2);

      &::before {
        background: linear-gradient(180deg, rgba(59, 130, 246, 0.3), rgba(14, 165, 233, 0.08));
      }

      &:hover {
        box-shadow: 0 12px 28px rgba(59, 130, 246, 0.15);
      }
      &.is-active {
        border-color: rgba(59, 130, 246, 0.5);
        background: linear-gradient(180deg, rgba(30, 58, 138, 0.5), rgba(30, 41, 59, 0.95));
        box-shadow: 0 12px 28px rgba(59, 130, 246, 0.2);
      }

      &--engine::before {
        background: linear-gradient(180deg, rgba(59, 130, 246, 0.4), rgba(6, 182, 212, 0.15));
      }
    }

    .sr-library-item__head strong {
      color: var(--art-gray-100, var(--art-gray-100));
    }
    .sr-library-item__summary {
      color: var(--art-gray-300, var(--art-gray-800));
    }
    .sr-library-item__meta {
      color: var(--art-gray-400, var(--art-gray-600));
      border-top-color: rgba(148, 163, 184, 0.1);
    }
    .sr-library-item__version {
      color: var(--art-gray-500, var(--art-gray-700));
    }
    .sr-tags-more {
      color: var(--art-gray-400, var(--art-gray-600));
    }
    .sr-empty {
      border-color: rgba(148, 163, 184, 0.2);
      color: var(--art-gray-400, var(--art-gray-600));
    }
    .sr-archived-badge {
      color: var(--art-gray-400, var(--art-gray-600));
    }

    .sr-source-badge {
      &--engine {
        background: rgba(59, 130, 246, 0.15);
        color: var(--el-color-primary, var(--art-primary));
        border-color: rgba(59, 130, 246, 0.25);
      }
      &--special {
        background: rgba(245, 158, 11, 0.15);
        color: var(--el-color-warning, var(--art-warning));
        border-color: rgba(245, 158, 11, 0.25);
      }
      &--ready {
        background: rgba(34, 197, 94, 0.15);
        color: var(--el-color-success, var(--art-success));
        border-color: rgba(34, 197, 94, 0.25);
      }
    }

    .sr-library-item__notice {
      &--warning {
        background: rgba(245, 158, 11, 0.12);
        color: var(--el-color-warning, var(--art-warning));
        border-color: rgba(245, 158, 11, 0.2);
      }
      &--normal {
        background: rgba(34, 197, 94, 0.1);
        color: var(--el-color-success, var(--art-success));
        border-color: rgba(34, 197, 94, 0.2);
      }
    }

    .sr-score-tag {
      opacity: 0.9;
    }
  }
</style>
