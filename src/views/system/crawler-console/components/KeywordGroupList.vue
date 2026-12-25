<template>
  <div class="filter-card">
    <div class="filter-card__header">
      <div>
        <h2 class="filter-card__title">关键词组</h2>
        <p class="filter-card__desc">{{ groups.length }} 个词组 · 点击右上角关联到数据源</p>
      </div>
      <button class="btn-primary btn-xs" @click="$emit('createGroup')">+ 新建组</button>
    </div>

    <ElEmpty v-if="groups.length === 0" :image-size="60">
      <template #description>
        <div class="text-xs text-text-muted">暂无关键词组</div>
        <ElButton size="small" class="mt-2" @click="$emit('createGroup')">新建关键词组</ElButton>
      </template>
    </ElEmpty>

    <div v-else class="keyword-group-list">
      <div
        v-for="g in groups"
        :key="g.id"
        class="keyword-group-item"
        :class="{ 'is-selected': expandedGroupId === g.id }"
      >
        <div class="keyword-group-item__bar">
          <button class="keyword-group-item__toggle" @click="$emit('toggleExpand', g.id)">
            <span
              class="keyword-group-item__chevron"
              :class="{ 'is-open': expandedGroupId === g.id }"
              >▸</span
            >
            <span
              class="keyword-group-item__weight"
              :class="g.is_exclude ? 'badge-danger' : 'badge-primary'"
            >
              {{ g.is_exclude ? '排除' : '+' + (g.weight ?? 2) }}
            </span>
            <span class="keyword-group-item__name">{{ g.name }}</span>
            <span class="keyword-group-item__count">{{ g.keywords.length }} 词</span>
          </button>
          <div class="keyword-group-item__actions">
            <button class="action-btn" title="编辑" @click.stop="$emit('editGroup', g)">✎</button>
            <button
              class="action-btn action-btn--danger"
              title="删除"
              @click.stop="$emit('deleteGroup', g)"
              >✕</button
            >
          </div>
        </div>

        <!-- 展开：关键词预览 -->
        <div v-if="expandedGroupId === g.id" class="keyword-group-item__keywords">
          <template v-if="g.keywords.length === 0">
            <span class="text-xs text-text-muted">暂无关键词</span>
          </template>
          <template v-else>
            <span
              v-for="kw in g.keywords"
              :key="kw"
              class="kw-tag"
              :class="g.is_exclude ? 'kw-tag--exclude' : 'kw-tag--include'"
              >{{ kw }}</span
            >
          </template>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
  interface FilterKeywordGroup {
    id: number
    name: string
    description?: string
    weight?: number
    is_exclude?: boolean
    keywords: string[]
  }

  defineProps<{
    groups: FilterKeywordGroup[]
    expandedGroupId: number | null
  }>()

  defineEmits<{
    (e: 'createGroup'): void
    (e: 'editGroup', group: FilterKeywordGroup): void
    (e: 'deleteGroup', group: FilterKeywordGroup): void
    (e: 'toggleExpand', groupId: number): void
  }>()
</script>

<style scoped>
  .filter-card {
    padding: 16px;
    background: var(--bg-panel, rgb(255 255 255 / 3%));
    border: 1px solid rgb(255 255 255 / 7%);
    border-radius: var(--radius-lg);
  }

  .filter-card__header {
    display: flex;
    gap: 12px;
    align-items: flex-start;
    justify-content: space-between;
    margin-bottom: 14px;
  }

  .filter-card__title {
    margin-bottom: 2px;
    font-size: 0.875rem;
    font-weight: 600;
    color: var(--text-primary);
  }

  .filter-card__desc {
    font-size: 0.75rem;
    color: var(--text-muted);
  }

  .filter-empty {
    padding: 32px 0;
    font-size: 0.8125rem;
    color: var(--text-muted);
    text-align: center;
  }

  /* 关键词组列表 */
  .keyword-group-list {
    display: flex;
    flex-direction: column;
    gap: 4px;
  }

  .keyword-group-item {
    border: 1px solid transparent;
    border-radius: var(--radius-lg);
    transition: all 0.15s ease;
  }

  .keyword-group-item.is-selected {
    background: rgb(255 255 255 / 2%);
    border-color: rgb(255 255 255 / 8%);
  }

  .keyword-group-item__bar {
    display: flex;
    align-items: center;
    justify-content: space-between;
    padding: 8px 4px 8px 8px;
  }

  .keyword-group-item__toggle {
    display: flex;
    flex: 1;
    gap: 8px;
    align-items: center;
    min-width: 0;
    padding: 0;
    color: inherit;
    text-align: left;
    cursor: pointer;
    background: none;
    border: none;
  }

  .keyword-group-item__chevron {
    flex-shrink: 0;
    width: 12px;
    font-size: 10px;
    color: var(--text-muted);
    text-align: center;
    transition: transform 0.15s ease;
  }

  .keyword-group-item__chevron.is-open {
    transform: rotate(90deg);
  }

  .keyword-group-item__weight {
    flex-shrink: 0;
    padding: 1px 6px;
    font-size: 0.6875rem;
    border-radius: 4px;
  }

  .keyword-group-item__weight.badge-primary {
    color: var(--primary, #409eff);
    background: rgb(64 158 255 / 10%);
  }

  .keyword-group-item__weight.badge-danger {
    color: var(--danger, #f56c6c);
    background: rgb(245 108 108 / 10%);
  }

  .keyword-group-item__name {
    overflow: hidden;
    font-size: 0.8125rem;
    color: var(--text-primary);
    text-overflow: ellipsis;
    white-space: nowrap;
  }

  .keyword-group-item__count {
    flex-shrink: 0;
    font-size: 0.6875rem;
    color: var(--text-muted);
  }

  .keyword-group-item__actions {
    display: flex;
    flex-shrink: 0;
    gap: 4px;
  }

  .action-btn {
    display: flex;
    align-items: center;
    justify-content: center;
    width: 24px;
    height: 24px;
    font-size: 0.75rem;
    color: var(--text-muted);
    cursor: pointer;
    background: none;
    border: 1px solid rgb(255 255 255 / 10%);
    border-radius: 4px;
    transition: all 0.15s ease;
  }

  .action-btn:hover {
    color: var(--text-primary);
    border-color: rgb(255 255 255 / 25%);
  }

  .action-btn--danger:hover {
    color: var(--danger, #f56c6c);
    background: rgb(245 108 108 / 8%);
    border-color: rgb(245 108 108 / 40%);
  }

  /* 展开的关键词 */
  .keyword-group-item__keywords {
    display: flex;
    flex-wrap: wrap;
    gap: 4px;
    padding: 4px 8px 10px 28px;
  }

  .kw-tag {
    display: inline-flex;
    padding: 2px 8px;
    font-size: 0.6875rem;
    border: 1px solid;
    border-radius: 4px;
  }

  .kw-tag--include {
    color: var(--success, #67c23a);
    background: rgb(103 194 58 / 6%);
    border-color: rgb(103 194 58 / 20%);
  }

  .kw-tag--exclude {
    color: var(--danger, #f56c6c);
    background: rgb(245 108 108 / 6%);
    border-color: rgb(245 108 108 / 20%);
  }

  /* 通用工具类 */
  .text-xs {
    font-size: 0.75rem;
  }

  .text-text-muted {
    color: var(--text-muted);
  }

  .btn-primary {
    padding: 6px 16px;
    font-size: 0.8125rem;
    color: var(--text-inverse);
    cursor: pointer;
    background: var(--primary, #409eff);
    border: none;
    border-radius: 6px;
  }

  .btn-primary:hover {
    opacity: 0.85;
  }

  .btn-xs {
    padding: 4px 12px;
    font-size: 0.75rem;
  }
</style>
