<!--
  策略模板库 — 主页面
  
  提供策略模板的浏览、筛选和克隆功能。
  - 分类筛选标签栏：全部/趋势/均值回归/套利/ML/自定义
  - 难度筛选：全部/初级/中级/高级
  - 模板卡片网格布局
  - 空状态提示
  T04 P1-3
-->
<template>
  <div class="strategy-template-page">
    <!-- 页面标题 -->
    <div class="strategy-template-page__hero">
      <h1 class="strategy-template-page__title">策略模板库</h1>
      <p class="strategy-template-page__subtitle">
        预置经典量化策略模板，支持一键克隆到我的策略，快速开始策略研发
      </p>
    </div>

    <!-- 筛选工具栏 -->
    <div class="strategy-template-page__filters">
      <!-- 分类筛选 -->
      <div class="strategy-template-page__filter-row">
        <span class="strategy-template-page__filter-label">分类：</span>
        <div class="strategy-template-page__filter-tags">
          <span
            v-for="cat in categoryOptions"
            :key="cat.value"
            class="strategy-template-page__filter-tag"
            :class="{ 'is-active': activeCategory === cat.value }"
            @click="setCategory(cat.value)"
          >
            {{ cat.label }}
          </span>
        </div>
      </div>

      <!-- 难度筛选 -->
      <div class="strategy-template-page__filter-row">
        <span class="strategy-template-page__filter-label">难度：</span>
        <div class="strategy-template-page__filter-tags">
          <span
            v-for="diff in difficultyOptions"
            :key="diff.value"
            class="strategy-template-page__filter-tag"
            :class="{ 'is-active': activeDifficulty === diff.value }"
            @click="setDifficulty(diff.value)"
          >
            {{ diff.label }}
          </span>
        </div>
      </div>
    </div>

    <!-- 加载状态 -->
    <div v-if="loading" class="strategy-template-page__loading">
      <el-skeleton :rows="4" animated />
    </div>

    <!-- 空状态 -->
    <el-empty
      v-else-if="filteredTemplates.length === 0"
      description="暂无匹配的策略模板"
      :image-size="120"
    />

    <!-- 模板卡片网格 -->
    <div v-else class="strategy-template-page__grid">
      <TemplateCard
        v-for="tpl in filteredTemplates"
        :key="tpl.id"
        :template="tpl"
        @clone="openCloneDialog"
      />
    </div>

    <!-- 克隆对话框 -->
    <TemplateCloneDialog
      :visible="cloneDialogVisible"
      :template="selectedTemplate"
      @confirm="handleCloneConfirm"
      @close="cloneDialogVisible = false"
    />
  </div>
</template>

<script setup lang="ts">
  import { ref, computed, onMounted } from 'vue'
  import { ElMessage } from '@/utils/element'
  import TemplateCard from './components/TemplateCard.vue'
  import TemplateCloneDialog from './components/TemplateCloneDialog.vue'
  import { useTemplateLibrary } from './composables/useTemplateLibrary'
  import type { StrategyTemplate, CategoryOption, DifficultyOption } from './types'

  const { templates, loading, fetchTemplates, cloneTemplate } = useTemplateLibrary()

  // ── 筛选状态 ──────────────────────────────

  const activeCategory = ref<string>('')
  const activeDifficulty = ref<string>('')

  const categoryOptions: CategoryOption[] = [
    { label: '全部', value: '' },
    { label: '趋势', value: 'trend' },
    { label: '均值回归', value: 'mean-reversion' },
    { label: '套利', value: 'arbitrage' },
    { label: '机器学习', value: 'ml' },
    { label: '自定义', value: 'custom' }
  ]

  const difficultyOptions: DifficultyOption[] = [
    { label: '全部', value: '' },
    { label: '初级', value: 'beginner' },
    { label: '中级', value: 'intermediate' },
    { label: '高级', value: 'advanced' }
  ]

  // ── 克隆状态 ──────────────────────────────

  const cloneDialogVisible = ref<boolean>(false)
  const selectedTemplate = ref<StrategyTemplate | null>(null)

  // ── 筛选后的模板列表 ──────────────────────

  const filteredTemplates = computed<StrategyTemplate[]>(() => {
    let result = templates.value
    if (activeCategory.value) {
      result = result.filter((t) => t.category === activeCategory.value)
    }
    if (activeDifficulty.value) {
      result = result.filter((t) => t.difficulty === activeDifficulty.value)
    }
    return result
  })

  // ── 筛选方法 ──────────────────────────────

  function setCategory(value: string): void {
    activeCategory.value = value
    fetchTemplates(value || undefined, activeDifficulty.value || undefined)
  }

  function setDifficulty(value: string): void {
    activeDifficulty.value = value
    fetchTemplates(activeCategory.value || undefined, value || undefined)
  }

  // ── 克隆方法 ──────────────────────────────

  function openCloneDialog(templateId: string): void {
    const tpl = templates.value.find((t) => t.id === templateId)
    if (tpl) {
      selectedTemplate.value = tpl
      cloneDialogVisible.value = true
    }
  }

  async function handleCloneConfirm(newStrategyName: string): Promise<void> {
    if (!selectedTemplate.value) return
    const result = await cloneTemplate(selectedTemplate.value.id, newStrategyName)
    if (result) {
      cloneDialogVisible.value = false
      selectedTemplate.value = null
      ElMessage.success(`策略「${newStrategyName}」已从模板克隆成功`)
    }
  }

  // ── 初始化 ────────────────────────────────

  onMounted(() => {
    fetchTemplates()
  })
</script>

<style scoped lang="scss">
  .strategy-template-page {
    padding: 24px;
    max-width: 1440px;
    margin: 0 auto;

    // ── Hero 区 ──────────────────────────────

    &__hero {
      margin-bottom: 24px;
    }

    &__title {
      margin: 0 0 8px;
      font-size: 1.875rem;
      font-weight: 800;
      color: var(--text-primary);
      line-height: 1.1;
      letter-spacing: -0.02em;
    }

    &__subtitle {
      margin: 0;
      font-size: 0.875rem;
      color: var(--text-muted);
      line-height: 1.7;
    }

    // ── 筛选工具栏 ───────────────────────────

    &__filters {
      display: flex;
      flex-direction: column;
      gap: 12px;
      margin-bottom: 24px;
      padding: 16px;
      background: var(--default-box-color);
      border: 1px solid var(--art-card-border);
      border-radius: var(--radius-lg, 12px);
    }

    &__filter-row {
      display: flex;
      align-items: center;
      gap: 12px;
    }

    &__filter-label {
      flex-shrink: 0;
      font-size: 0.875rem;
      font-weight: 500;
      color: var(--text-secondary);
      min-width: 48px;
    }

    &__filter-tags {
      display: flex;
      flex-wrap: wrap;
      gap: 8px;
    }

    &__filter-tag {
      display: inline-flex;
      align-items: center;
      height: 30px;
      padding: 0 14px;
      border-radius: 8px;
      font-size: 13px;
      font-weight: 500;
      color: var(--text-secondary);
      background: var(--art-gray-200);
      border: 1px solid transparent;
      cursor: pointer;
      transition: all 150ms ease;
      user-select: none;

      &:hover {
        color: var(--text-primary);
        background: var(--art-hover-color);
      }

      &.is-active {
        color: var(--art-primary);
        background: oklch(0.7 0.23 260 / 0.1);
        border-color: oklch(0.7 0.23 260 / 0.3);
      }
    }

    // ── 加载状态 ─────────────────────────────

    &__loading {
      padding: 40px 0;
    }

    // ── 卡片网格 ─────────────────────────────

    &__grid {
      display: grid;
      grid-template-columns: repeat(3, 1fr);
      gap: 16px;

      // 响应式：平板 2 列
      @media (max-width: 1023px) {
        grid-template-columns: repeat(2, 1fr);
      }

      // 响应式：手机 1 列
      @media (max-width: 767px) {
        grid-template-columns: 1fr;
      }
    }
  }
</style>
