<template>
  <div class="sr-templates-tab">
    <div class="sr-lib-toolbar">
      <el-input
        v-model="tpl.templateKeyword.value"
        placeholder="搜索模板名称 / 描述 / 标签"
        clearable
        size="small"
      >
        <template #prefix><i class="ri-search-line"></i></template>
      </el-input>
      <el-select
        v-model="tpl.templateCategory.value"
        placeholder="全部分类"
        clearable
        size="small"
        style="width: 130px"
      >
        <el-option
          v-for="cat in STRATEGY_CATEGORIES"
          :key="cat.value"
          :label="cat.label"
          :value="cat.value"
        />
      </el-select>
      <el-select
        v-model="tpl.templateDifficulty.value"
        placeholder="全部难度"
        clearable
        size="small"
        style="width: 100px"
      >
        <el-option label="入门" value="beginner" />
        <el-option label="进阶" value="intermediate" />
        <el-option label="高级" value="advanced" />
      </el-select>
      <span class="sr-lib-toolbar-count">{{ tpl.filteredTemplates.value.length }}</span>
    </div>

    <div class="sr-library-list">
      <div
        v-for="tplItem in tpl.filteredTemplates.value"
        :key="tplItem.id"
        class="sr-library-item sr-library-item--template"
      >
        <button
          type="button"
          class="sr-library-item__main"
          @click="tpl.showTemplateDetail(tplItem)"
        >
          <div class="sr-library-item__banner">
            <span
              class="sr-source-badge"
              :style="{
                color: tpl.getTemplateCategoryColor(tplItem.category),
                background: `${tpl.getTemplateCategoryColor(tplItem.category)}15`,
                borderColor: `${tpl.getTemplateCategoryColor(tplItem.category)}30`
              }"
            >
              {{ tpl.getTemplateCategoryLabel(tplItem.category) }}
            </span>
            <span
              class="sr-source-badge"
              :style="{
                color: STRATEGY_DIFFICULTY_LABELS[tplItem.difficulty].color,
                background: `${STRATEGY_DIFFICULTY_LABELS[tplItem.difficulty].color}15`,
                borderColor: `${STRATEGY_DIFFICULTY_LABELS[tplItem.difficulty].color}30`
              }"
            >
              {{ STRATEGY_DIFFICULTY_LABELS[tplItem.difficulty].label }}
            </span>
          </div>
          <div class="sr-library-item__head sr-library-item__head--content">
            <strong>{{ tplItem.name }}</strong>
          </div>
          <p class="sr-library-item__summary">{{ tplItem.description }}</p>
          <div class="sr-library-item__tags">
            <el-tag v-for="tag in tplItem.tags" :key="tag" size="small" type="info">{{
              tag
            }}</el-tag>
          </div>
          <div class="sr-library-item__meta sr-library-item__meta--summary">
            <span><i class="ri-compass-3-line"></i> {{ tplItem.suitableFor }}</span>
          </div>
          <div class="sr-library-item__meta sr-library-item__meta--actions">
            <span class="sr-library-item__version"
              >{{ tpl.getTemplateCodeLines(tplItem) }} 行代码</span
            >
            <div class="sr-library-item__actions">
              <el-tooltip content="查看详情">
                <el-button size="small" text @click.stop="tpl.showTemplateDetail(tplItem)">
                  <i class="ri-eye-line"></i>
                </el-button>
              </el-tooltip>
              <el-tooltip content="克隆到我的策略">
                <el-button
                  size="small"
                  text
                  type="primary"
                  @click.stop="tpl.cloneTemplate(tplItem)"
                >
                  <i class="ri-file-copy-line"></i>
                </el-button>
              </el-tooltip>
            </div>
          </div>
        </button>
      </div>

      <div v-if="tpl.filteredTemplates.value.length === 0" class="sr-empty">
        <i class="ri-lightbulb-flash-line"></i>
        <p>未找到匹配的策略模板</p>
      </div>
    </div>

    <!-- 模板详情弹窗 -->
    <el-dialog
      v-model="tpl.templateDetailVisible.value"
      :title="tpl.templateDetail.value?.name"
      width="640px"
      append-to-body
    >
      <template v-if="tpl.templateDetail.value">
        <div class="stp-detail">
          <p class="stp-detail__desc">{{ tpl.templateDetail.value.description }}</p>

          <div class="stp-detail__section">
            <h4>策略逻辑</h4>
            <p>{{ tpl.templateDetail.value.logic }}</p>
          </div>

          <div class="stp-detail__section">
            <h4>适用场景</h4>
            <p>{{ tpl.templateDetail.value.suitableFor }}</p>
          </div>

          <div class="stp-detail__section">
            <h4>标签</h4>
            <div class="flex flex-wrap gap-2">
              <el-tag v-for="tag in tpl.templateDetail.value.tags" :key="tag" size="small">{{
                tag
              }}</el-tag>
            </div>
          </div>

          <div class="stp-detail__section">
            <h4>策略代码预览</h4>
            <pre class="stp-code-preview">{{ tpl.templateDetail.value.code }}</pre>
          </div>

          <div class="stp-detail__section stp-detail__risk">
            <h4>⚠️ 风险提示</h4>
            <p>{{ tpl.templateDetail.value.riskNote }}</p>
          </div>
        </div>
      </template>
      <template #footer>
        <el-button @click="tpl.templateDetailVisible.value = false">关闭</el-button>
        <el-button
          type="primary"
          @click="
            (tpl.templateDetail.value && tpl.cloneTemplate(tpl.templateDetail.value),
            (tpl.templateDetailVisible.value = false))
          "
        >
          <i class="ri-file-copy-line"></i> 克隆到我的策略
        </el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
  import { STRATEGY_CATEGORIES, STRATEGY_DIFFICULTY_LABELS } from '../constants/strategy-templates'
  import { useStrategyTemplates } from '../composables/useStrategyTemplates'

  const emit = defineEmits<{
    close: []
  }>()

  const tpl = useStrategyTemplates({
    onClose: () => emit('close')
  })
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

  .sr-library-item {
    position: relative;
    overflow: hidden;
    background: linear-gradient(180deg, rgb(255 255 255 / 96%), rgb(248 250 252 / 98%));
    border: 1px solid rgb(148 163 184 / 20%);
    border-radius: 16px;
    box-shadow: var(--shadow-md);
    transition:
      transform 0.18s ease,
      box-shadow 0.18s ease,
      border-color 0.18s ease;

    &::before {
      position: absolute;
      inset: 0 auto 0 0;
      width: 4px;
      content: '';
    }

    &--template::before {
      background: linear-gradient(180deg, rgb(139 92 246 / 35%), rgb(168 85 247 / 10%));
    }

    &:hover {
      box-shadow: 0 12px 28px var(--art-primary);
      transform: translateY(-2px);
    }

    &.is-active {
      background: linear-gradient(180deg, rgb(239 246 255 / 98%), rgb(219 234 254 / 95%));
      border-color: rgb(37 99 235 / 45%);
      box-shadow: 0 12px 28px var(--art-primary);
    }
  }

  .sr-library-item__main {
    display: flex;
    flex-direction: column;
    gap: 8px;
    width: 100%;
    padding: 14px 16px 14px 20px;
    text-align: left;
    cursor: pointer;
    background: transparent;
    border: none;
  }

  .sr-library-item__head {
    display: flex;
    gap: 8px;
    align-items: center;
    justify-content: space-between;
  }

  .sr-library-item__head strong {
    font-size: 14px;
    line-height: 1.4;
    color: var(--art-gray-900, var(--art-gray-900));
  }

  .sr-library-item__banner {
    display: flex;
    flex-wrap: wrap;
    gap: 6px;
    margin-bottom: 4px;
  }

  .sr-source-badge {
    display: inline-flex;
    gap: 5px;
    align-items: center;
    min-height: 26px;
    padding: 0 9px;
    font-size: 11px;
    font-weight: 700;
    letter-spacing: 0.02em;
    border: 1px solid transparent;
    border-radius: 999px;
  }

  .sr-library-item__summary {
    display: -webkit-box;
    margin: 0;
    overflow: hidden;
    font-size: 12px;
    line-height: 1.6;
    color: var(--art-gray-600, var(--art-gray-700));
    -webkit-line-clamp: 2;
    -webkit-box-orient: vertical;
  }

  .sr-library-item__tags {
    display: flex;
    flex-wrap: wrap;
    gap: 4px;
    align-items: center;
  }

  .sr-library-item__meta {
    display: flex;
    flex-wrap: wrap;
    gap: 8px;
    align-items: center;
    font-size: 11px;
    color: var(--art-gray-500, var(--art-gray-700));

    i {
      margin-right: 2px;
    }

    &--actions {
      justify-content: space-between;
      padding-top: 8px;
      margin-top: 2px;
      border-top: 1px solid rgb(148 163 184 / 12%);
    }
  }

  .sr-library-item__version {
    font-size: 11px;
    color: var(--art-gray-400, var(--art-gray-600));
  }

  .sr-library-item__actions {
    display: flex;
    gap: 2px;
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

  // 模板代码预览
  .stp-code-preview {
    max-height: 300px;
    padding: 14px;
    margin: 0;
    overflow: auto;
    font-family: var(--font-mono, 'Cascadia Code', 'Fira Code', monospace);
    font-size: 12px;
    line-height: 1.6;
    color: var(--art-gray-700, var(--art-gray-300));
    white-space: pre;
    background: rgb(15 23 42 / 4%);
    border: 1px solid rgb(148 163 184 / 15%);
    border-radius: 10px;

    &::-webkit-scrollbar {
      width: 4px;
      height: 4px;
    }

    &::-webkit-scrollbar-thumb {
      background: rgb(148 163 184 / 25%);
      border-radius: 4px;
    }
  }

  // 复用因子分析模板的详情样式
  .stp-detail {
    line-height: 1.7;
  }

  .stp-detail__desc {
    margin-bottom: 16px;
    color: var(--art-gray-600, var(--art-gray-400));
  }

  .stp-detail__section {
    margin-bottom: 16px;

    h4 {
      margin-bottom: 6px;
      font-size: 13px;
      font-weight: 700;
      color: var(--art-gray-700, var(--art-gray-300));
    }

    p {
      margin: 0;
      font-size: 13px;
      color: var(--art-gray-600, var(--art-gray-400));
    }
  }

  .stp-detail__risk {
    padding: 12px;
    background: rgb(239 68 68 / 5%);
    border: 1px solid rgb(239 68 68 / 10%);
    border-radius: 8px;

    h4 {
      color: var(--art-error, #ef4444);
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

    .sr-library-item {
      background: linear-gradient(180deg, rgb(30 41 59 / 95%), rgb(15 23 42 / 98%));
      border-color: rgb(148 163 184 / 15%);
      box-shadow: var(--shadow-lg);

      &::before {
        background: linear-gradient(180deg, rgb(59 130 246 / 30%), rgb(14 165 233 / 8%));
      }

      &:hover {
        box-shadow: 0 12px 28px var(--art-primary);
      }

      &.is-active {
        background: linear-gradient(180deg, rgb(30 58 138 / 50%), rgb(30 41 59 / 95%));
        border-color: rgb(59 130 246 / 50%);
        box-shadow: 0 12px 28px var(--art-primary);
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
      border-top-color: rgb(148 163 184 / 10%);
    }

    .sr-library-item__version {
      color: var(--art-gray-500, var(--art-gray-700));
    }

    .sr-empty {
      color: var(--art-gray-400, var(--art-gray-600));
      border-color: rgb(148 163 184 / 20%);
    }

    .stp-code-preview {
      color: var(--art-gray-300, var(--art-gray-300));
      background: rgb(15 23 42 / 30%);
      border-color: rgb(148 163 184 / 12%);
    }
  }
</style>
