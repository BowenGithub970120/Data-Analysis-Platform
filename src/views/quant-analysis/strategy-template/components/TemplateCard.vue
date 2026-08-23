<!--
  TemplateCard.vue — 策略模板卡片组件
  
  展示单个策略模板的核心信息：
  - 模板名称、分类标签、难度徽章
  - 描述、标签列表、使用次数
  - 操作：预览代码、克隆
  T04 P1-3
-->
<template>
  <div class="template-card" :class="{ 'template-card--lift': true }">
    <!-- 头部：名称 + 难度 -->
    <div class="template-card__header">
      <h3 class="template-card__name">{{ template.name }}</h3>
      <span class="template-card__difficulty" :class="difficultyClass">
        {{ difficultyLabel }}
      </span>
    </div>

    <!-- 分类标签 -->
    <div class="template-card__category">
      <el-tag size="small" :type="categoryTagType">
        {{ categoryLabel }}
      </el-tag>
    </div>

    <!-- 描述 -->
    <p class="template-card__desc">{{ template.description }}</p>

    <!-- 标签列表 -->
    <div class="template-card__tags">
      <el-tag
        v-for="tag in template.tags"
        :key="tag"
        size="small"
        class="template-card__tag-item"
        effect="plain"
      >
        {{ tag }}
      </el-tag>
    </div>

    <!-- 底部：使用次数 + 操作 -->
    <div class="template-card__footer">
      <span class="template-card__usage"> 已使用 {{ formattedUsageCount }} 次 </span>
      <div class="template-card__actions">
        <el-button size="small" text type="primary" @click="showCode = true"> 预览代码 </el-button>
        <el-button size="small" type="primary" @click="handleClone"> 克隆 </el-button>
      </div>
    </div>

    <!-- 代码预览弹窗 -->
    <el-dialog
      v-model="showCode"
      :title="`${template.name} — 策略代码`"
      width="700px"
      :close-on-click-modal="true"
      destroy-on-close
    >
      <div class="template-card__code-wrapper">
        <pre class="template-card__code"><code>{{ template.code }}</code></pre>
      </div>
      <template #footer>
        <el-button @click="showCode = false">关闭</el-button>
        <el-button type="primary" @click="handleCloneFromPreview"> 克隆此模板 </el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
  import { ref, computed } from 'vue'
  import type { StrategyTemplate } from '../types'

  interface Props {
    /** 策略模板数据 */
    template: StrategyTemplate
  }

  interface Emits {
    /** 克隆事件，携带模板 ID */
    (e: 'clone', templateId: string): void
  }

  const props = defineProps<Props>()
  const emit = defineEmits<Emits>()

  const showCode = ref<boolean>(false)

  // ── 难度映射 ──────────────────────────────

  const difficultyLabel = computed<string>(() => {
    const map: Record<string, string> = {
      beginner: '初级',
      intermediate: '中级',
      advanced: '高级'
    }
    return map[props.template.difficulty] || props.template.difficulty
  })

  const difficultyClass = computed<string>(() => {
    return `template-card__difficulty--${props.template.difficulty}`
  })

  // ── 分类映射 ──────────────────────────────

  const categoryLabel = computed<string>(() => {
    const map: Record<string, string> = {
      trend: '趋势',
      'mean-reversion': '均值回归',
      arbitrage: '套利',
      ml: '机器学习',
      custom: '自定义'
    }
    return map[props.template.category] || props.template.category
  })

  const categoryTagType = computed<'primary' | 'success' | 'warning' | 'danger' | 'info'>(() => {
    const map: Record<string, 'primary' | 'success' | 'warning' | 'danger' | 'info'> = {
      trend: 'primary',
      'mean-reversion': 'success',
      arbitrage: 'warning',
      ml: 'danger',
      custom: 'info'
    }
    return map[props.template.category] || 'info'
  })

  // ── 使用次数格式化 ────────────────────────

  const formattedUsageCount = computed<string>(() => {
    const count = props.template.usageCount
    if (count >= 1000) {
      return `${(count / 1000).toFixed(1)}k`
    }
    return String(count)
  })

  // ── 事件处理 ──────────────────────────────

  function handleClone(): void {
    emit('clone', props.template.id)
  }

  function handleCloneFromPreview(): void {
    showCode.value = false
    emit('clone', props.template.id)
  }
</script>

<style scoped lang="scss">
  .template-card {
    display: flex;
    flex-direction: column;
    background: var(--default-box-color);
    border: 1px solid var(--art-card-border);
    border-radius: var(--radius-lg, 12px);
    padding: 20px;
    box-shadow: var(--shadow-sm);
    transition:
      box-shadow 200ms ease,
      transform 200ms ease;
    height: 100%;

    &--lift:hover {
      transform: translateY(-2px);
      box-shadow: var(--shadow-md);
    }

    // ── 头部 ────────────────────────────────

    &__header {
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 8px;
      margin-bottom: 8px;
    }

    &__name {
      margin: 0;
      font-size: 1.125rem;
      font-weight: 600;
      color: var(--text-primary);
      line-height: 1.4;
      overflow: hidden;
      text-overflow: ellipsis;
      white-space: nowrap;
    }

    // ── 难度徽章 ────────────────────────────

    &__difficulty {
      flex-shrink: 0;
      display: inline-flex;
      align-items: center;
      height: 22px;
      padding: 0 8px;
      border-radius: 6px;
      font-size: 12px;
      font-weight: 500;
      white-space: nowrap;

      &--beginner {
        background: oklch(0.78 0.17 166.1 / 0.12);
        color: var(--art-success);
      }

      &--intermediate {
        background: oklch(0.78 0.14 75.5 / 0.12);
        color: var(--art-warning);
      }

      &--advanced {
        background: oklch(0.73 0.15 25.3 / 0.12);
        color: var(--art-error);
      }
    }

    // ── 分类 ────────────────────────────────

    &__category {
      margin-bottom: 12px;
    }

    // ── 描述 ────────────────────────────────

    &__desc {
      margin: 0 0 12px;
      font-size: 0.875rem;
      color: var(--text-secondary);
      line-height: 1.6;
      flex: 1;
      display: -webkit-box;
      -webkit-line-clamp: 3;
      -webkit-box-orient: vertical;
      overflow: hidden;
    }

    // ── 标签列表 ────────────────────────────

    &__tags {
      display: flex;
      flex-wrap: wrap;
      gap: 6px;
      margin-bottom: 16px;
    }

    &__tag-item {
      font-size: 12px;
    }

    // ── 底部 ────────────────────────────────

    &__footer {
      display: flex;
      align-items: center;
      justify-content: space-between;
      padding-top: 12px;
      border-top: 1px solid var(--art-card-border);
    }

    &__usage {
      font-size: 0.8125rem;
      color: var(--text-muted);
    }

    &__actions {
      display: flex;
      gap: 8px;
    }

    // ── 代码预览 ────────────────────────────

    &__code-wrapper {
      max-height: 400px;
      overflow: auto;
      border-radius: 8px;
    }

    &__code {
      margin: 0;
      padding: 16px;
      background: var(--art-gray-100);
      border-radius: 8px;
      font-family: var(--font-mono, 'JetBrains Mono', monospace);
      font-size: 13px;
      line-height: 1.6;
      color: var(--text-primary);
      white-space: pre-wrap;
      word-break: break-all;
      overflow-x: auto;
    }
  }
</style>
