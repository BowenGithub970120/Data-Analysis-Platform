<template>
  <div class="filter-card">
    <div class="filter-card__header">
      <div>
        <h2 class="filter-card__title">数据源过滤配置</h2>
        <p class="filter-card__desc">为每个数据源独立设置过滤规则和关键词组</p>
      </div>
      <button class="btn-ghost btn-xs" @click="$emit('openTest')">测试标题</button>
    </div>

    <div v-if="configs.length === 0" class="filter-empty">加载中...</div>
    <div v-else class="spider-config-list">
      <div
        v-for="cfg in configs"
        :key="cfg.spider_name"
        class="spider-row"
        :class="{ 'spider-row--disabled': !cfg.enabled }"
      >
        <div class="spider-row__top">
          <div class="spider-row__info">
            <ElSwitch
              :model-value="cfg.enabled"
              size="small"
              @change="$emit('toggleEnabled', cfg)"
            />
            <div>
              <div class="spider-row__title">{{ cfg.spider_title }}</div>
              <div class="spider-row__slug">{{ cfg.spider_name }}</div>
            </div>
          </div>
          <div class="spider-row__threshold">
            <span class="text-xs sfc-muted">阈值</span>
            <select
              :value="cfg.min_score"
              class="select-sm"
              @change="$emit('updateMinScore', cfg, +($event.target as HTMLSelectElement).value)"
            >
              <option v-for="n in [1, 2, 3, 5, 8]" :key="n" :value="n">{{ n }}</option>
            </select>
          </div>
        </div>

        <!-- 关联关键词组 -->
        <div class="spider-row__groups">
          <template v-if="allGroups.length === 0">
            <span class="text-xs sfc-muted">暂无关键词组</span>
          </template>
          <template v-else>
            <button
              v-for="g in allGroups"
              :key="g.id"
              class="spider-group-chip"
              :class="{
                'is-active': cfg.group_ids.includes(g.id),
                'is-exclude': cfg.group_ids.includes(g.id) && g.is_exclude,
                'is-include': cfg.group_ids.includes(g.id) && !g.is_exclude
              }"
              @click="$emit('toggleGroup', cfg, g.id)"
            >
              <span
                class="spider-group-chip__dot"
                :class="g.is_exclude ? 'dot-danger' : 'dot-primary'"
              />
              {{ g.name }}
            </button>
          </template>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
  import { ElSwitch } from 'element-plus'

  interface FilterKeywordGroup {
    id: number
    name: string
    description?: string
    weight?: number
    is_exclude?: boolean
    keywords: string[]
  }

  interface FilterSpiderConfig {
    spider_name: string
    spider_title: string
    enabled: boolean
    min_score: number
    group_ids: number[]
  }

  defineProps<{
    configs: FilterSpiderConfig[]
    allGroups: FilterKeywordGroup[]
  }>()

  defineEmits<{
    (e: 'toggleEnabled', cfg: FilterSpiderConfig): void
    (e: 'updateMinScore', cfg: FilterSpiderConfig, val: number): void
    (e: 'toggleGroup', cfg: FilterSpiderConfig, groupId: number): void
    (e: 'openTest'): void
  }>()
</script>

<style scoped>
  /* 静默仪表：面板实底 + 细边；状态语义用 --state-*（AA），圆角只用 --radius-* */
  .filter-card {
    padding: 16px;
    background: var(--art-bg-panel);
    border: 1px solid var(--art-card-border);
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
    color: var(--art-gray-900);
  }

  .filter-card__desc {
    font-size: 0.75rem;
    color: var(--art-gray-600);
  }

  .filter-empty {
    padding: 32px 0;
    font-size: 0.8125rem;
    color: var(--art-gray-600);
    text-align: center;
  }

  .sfc-muted {
    font-size: 0.75rem;
    color: var(--art-gray-600);
  }

  /* 数据源配置列表 */
  .spider-config-list {
    display: flex;
    flex-direction: column;
    gap: 12px;
  }

  .spider-row {
    padding: 12px;
    background: var(--default-box-color);
    border: 1px solid var(--art-card-border);
    border-radius: var(--radius-md);
    transition: 160ms;
  }

  .spider-row--disabled {
    opacity: 0.5;
  }

  .spider-row__top {
    display: flex;
    gap: 12px;
    align-items: center;
    justify-content: space-between;
  }

  .spider-row__info {
    display: flex;
    gap: 8px;
    align-items: center;
    min-width: 0;
  }

  .spider-row__title {
    font-size: 0.8125rem;
    font-weight: 500;
    color: var(--art-gray-900);
  }

  .spider-row__slug {
    font-size: 0.6875rem;
    color: var(--art-gray-600);
  }

  .spider-row__threshold {
    display: flex;
    gap: 8px;
    align-items: center;
  }

  .select-sm {
    padding: 4px 8px;
    font-size: 0.8125rem;
    color: var(--art-gray-900);
    background: var(--default-box-color);
    border: 1px solid var(--default-border);
    border-radius: var(--radius-sm);
    transition: 160ms;
  }

  .spider-row__groups {
    display: flex;
    flex-wrap: wrap;
    gap: 6px;
    padding-top: 10px;
    margin-top: 10px;
    border-top: 1px solid var(--cc-hairline, var(--default-border));
  }

  .spider-group-chip {
    display: inline-flex;
    gap: 5px;
    align-items: center;
    padding: 3px 10px;
    font-size: 0.75rem;
    color: var(--art-gray-600);
    cursor: pointer;
    background: var(--art-bg-panel);
    border: 1px solid var(--default-border);
    border-radius: 999px;
    transition: 160ms;
  }

  .spider-group-chip:hover {
    color: var(--art-gray-900);
    border-color: var(--art-gray-500);
  }

  .spider-group-chip.is-active {
    color: var(--el-color-primary);
    background: color-mix(in oklch, var(--el-color-primary) 8%, transparent);
    border-color: color-mix(in oklch, var(--el-color-primary) 30%, transparent);
  }

  .spider-group-chip.is-exclude {
    color: var(--state-error);
    background: color-mix(in oklch, var(--state-error) 8%, transparent);
    border-color: color-mix(in oklch, var(--state-error) 30%, transparent);
  }

  .spider-group-chip.is-include {
    color: var(--state-success);
    background: color-mix(in oklch, var(--state-success) 8%, transparent);
    border-color: color-mix(in oklch, var(--state-success) 30%, transparent);
  }

  .spider-group-chip__dot {
    width: 6px;
    height: 6px;
    border-radius: 50%;
  }

  .spider-group-chip__dot.dot-primary {
    background: var(--el-color-primary);
  }

  .spider-group-chip__dot.dot-danger {
    background: var(--state-error);
  }

  /* 通用工具类 */
  .text-xs {
    font-size: 0.75rem;
  }

  .btn-ghost {
    padding: 4px 10px;
    font-size: 0.75rem;
    color: var(--art-gray-600);
    cursor: pointer;
    background: none;
    border: 1px solid var(--default-border);
    border-radius: var(--radius-sm);
    transition: 160ms;
  }

  .btn-ghost:hover {
    color: var(--art-gray-900);
    border-color: var(--art-gray-500);
  }

  .btn-xs {
    padding: 4px 8px;
    font-size: 0.75rem;
  }

  .filter-card :focus-visible,
  .select-sm:focus-visible,
  .spider-group-chip:focus-visible {
    outline: 2px solid var(--el-color-primary);
    outline-offset: 2px;
  }

  @media (prefers-reduced-motion: reduce) {
    .filter-card * {
      transition-duration: 0.01ms;
      animation-duration: 0.01ms;
    }
  }
</style>
